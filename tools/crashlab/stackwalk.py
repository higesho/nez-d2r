"""List likely call frames of every thread in a D2R minidump.

Frames are recovered by scanning each thread's stack for return addresses
that land in D2R.exe .text right after a call instruction (checked against
the decrypted code dumped to build/d2r-mem).  Usage:
  python stackwalk.py <dump> [--threads N] [--frames N]
"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mdump import MD
import dumpdis as dd

def is_call_return(rva):
    # E8 rel32 (5 bytes) or FF /2 forms (2..7 bytes)
    for size in (5, 2, 3, 4, 6, 7):
        b = dd.read(rva - size, size)
        if len(b) != size:
            continue
        if size == 5 and b[0] == 0xE8:
            return True
        if b[0] == 0xFF and (b[1] >> 3) & 7 == 2:
            return True
        if size >= 3 and b[0] in (0x41, 0x48, 0x49) and b[1] == 0xFF and (b[2] >> 3) & 7 == 2:
            return True
    return False

def main():
    path = sys.argv[1]
    nthreads = int(sys.argv[sys.argv.index("--threads") + 1]) if "--threads" in sys.argv else 6
    nframes = int(sys.argv[sys.argv.index("--frames") + 1]) if "--frames" in sys.argv else 24
    md = MD(path)
    base = next(b for b, s, n in md.modules if n.lower().endswith("d2r.exe"))
    print("D2R.exe base", hex(base))
    text_lo, text_hi = base + dd.SECT[".text"], base + dd.SECT[".text"] + len(dd.blob(".text"))
    threads = md.threads()
    # context RIP/RSP per thread
    def ctx(t):
        size, rva = t["ctx"]
        c = md.buf[rva: rva + size]
        rip = struct.unpack_from("<Q", c, 248)[0] if size >= 256 else 0
        rsp = struct.unpack_from("<Q", c, 152)[0] if size >= 160 else 0
        return rip, rsp
    # main thread first (lowest stack base is not reliable; use the one with the most D2R frames)
    results = []
    for t in threads:
        rip, rsp = ctx(t)
        sstart, ssize, srva = t["stack"]
        stack = md.read(sstart, ssize) or b""
        frames = []
        m, off = md.module_for(rip)
        frames.append((rip, f"{m}+{off:#x}" if m else "?", "RIP"))
        start = max(0, rsp - sstart) if sstart <= rsp < sstart + ssize else 0
        for i in range(start - start % 8, len(stack) - 7, 8):
            v = struct.unpack_from("<Q", stack, i)[0]
            if text_lo <= v < text_hi and is_call_return(v - base):
                f = dd.func_of(v - base)
                frames.append((v, f"D2R.exe+{v - base:#x}" + (f" (func {f[0]:#x})" if f else ""), f"rsp+{i - start:#x}"))
            elif v and not (text_lo <= v < text_hi):
                m2, off2 = md.module_for(v)
                if m2 and not m2.lower().startswith("d2r"):
                    frames.append((v, f"{m2}+{off2:#x}", f"rsp+{i - start:#x}"))
        d2r_frames = sum(1 for _, s, _ in frames if s.startswith("D2R.exe"))
        results.append((d2r_frames, t, rip, frames))
    results.sort(key=lambda r: -r[0])
    for d2r_frames, t, rip, frames in results[:nthreads]:
        print(f"\n=== thread {t['tid']:#x} rip {rip:#x} ({d2r_frames} D2R frames) ===")
        for v, s, where in frames[:nframes]:
            print(f"  {where:>10s} {v:#018x} {s}")

if __name__ == "__main__":
    main()
