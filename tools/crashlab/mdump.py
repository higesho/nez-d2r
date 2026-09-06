"""Minimal minidump reader (no dependencies)."""
import struct, sys, mmap

STREAM_NAMES = {3: "ThreadList", 4: "ModuleList", 5: "MemoryList", 6: "Exception", 7: "SystemInfo",
                8: "ThreadExList", 9: "Memory64List", 15: "MiscInfo", 16: "MemoryInfoList",
                17: "ThreadInfoList", 21: "Unloaded", 22: "Handle"}

class MD:
    def __init__(self, path):
        self._f = open(path, "rb")
        self.buf = mmap.mmap(self._f.fileno(), 0, access=mmap.ACCESS_READ)
        b = self.buf
        sig, ver, nstreams, dir_rva, csum, ts, flags = struct.unpack_from("<IIIIIIQ", b, 0)
        assert sig == 0x504D444D, "not a minidump"
        self.flags = flags
        self.streams = {}
        for i in range(nstreams):
            st, size, rva = struct.unpack_from("<III", b, dir_rva + 12 * i)
            self.streams.setdefault(st, []).append((size, rva))
        self.modules = self._modules()
        self.mem = self._memory()

    def _str(self, rva):
        n = struct.unpack_from("<I", self.buf, rva)[0]
        return self.buf[rva + 4: rva + 4 + n].decode("utf-16-le", "replace")

    def _modules(self):
        out = []
        for size, rva in self.streams.get(4, []):
            n = struct.unpack_from("<I", self.buf, rva)[0]
            for i in range(n):
                off = rva + 4 + 108 * i
                base, simg, cs, ts, name_rva = struct.unpack_from("<QIIII", self.buf, off)
                out.append((base, simg, self._str(name_rva)))
        return out

    def _memory(self):
        ranges = []  # (start, size, file_off)
        for size, rva in self.streams.get(5, []):
            n = struct.unpack_from("<I", self.buf, rva)[0]
            for i in range(n):
                start, dsize, drva = struct.unpack_from("<QII", self.buf, rva + 4 + 16 * i)
                ranges.append((start, dsize, drva))
        for size, rva in self.streams.get(9, []):
            n, base_rva = struct.unpack_from("<QQ", self.buf, rva)
            off = base_rva
            for i in range(n):
                start, dsize = struct.unpack_from("<QQ", self.buf, rva + 16 + 16 * i)
                ranges.append((start, dsize, off))
                off += dsize
        ranges.sort()
        return ranges

    def read(self, addr, size):
        for start, dsize, foff in self.mem:
            if start <= addr < start + dsize:
                avail = min(size, start + dsize - addr)
                return self.buf[foff + (addr - start): foff + (addr - start) + avail]
        return None

    def module_for(self, addr):
        for base, simg, name in self.modules:
            if base <= addr < base + simg:
                return name.rsplit("\\", 1)[-1], addr - base
        return None, None

    def exception(self):
        size, rva = self.streams[6][0]
        tid = struct.unpack_from("<I", self.buf, rva)[0]
        code, eflags, erec, eaddr, nparams = struct.unpack_from("<IIQQI", self.buf, rva + 8)
        params = struct.unpack_from("<15Q", self.buf, rva + 8 + 32)
        csize, crva = struct.unpack_from("<II", self.buf, rva + 8 + 152)
        ctx = self.buf[crva: crva + csize]
        regs = {}
        names = ["Rax", "Rcx", "Rdx", "Rbx", "Rsp", "Rbp", "Rsi", "Rdi", "R8", "R9", "R10", "R11",
                 "R12", "R13", "R14", "R15", "Rip"]
        for i, nm in enumerate(names):
            regs[nm] = struct.unpack_from("<Q", ctx, 120 + 8 * i)[0]
        regs["EFlags"] = struct.unpack_from("<I", ctx, 68)[0]
        xmm = []
        for i in range(16):
            lo, hi = struct.unpack_from("<QQ", ctx, 416 + 16 * i)
            xmm.append((hi << 64) | lo)
        return dict(tid=tid, code=code, addr=eaddr, params=params[:nparams], regs=regs, xmm=xmm)

    def threads(self):
        out = []
        for size, rva in self.streams.get(3, []):
            n = struct.unpack_from("<I", self.buf, rva)[0]
            for i in range(n):
                off = rva + 4 + 48 * i
                tid, susp, pcls, pri, teb, sstart, ssize, srva, csize, crva = struct.unpack_from("<IIIIQQIIII", self.buf, off)
                out.append(dict(tid=tid, teb=teb, stack=(sstart, ssize, srva), ctx=(csize, crva)))
        return out


if __name__ == "__main__":
    md = MD(sys.argv[1])
    print("flags", hex(md.flags))
    for st, lst in sorted(md.streams.items()):
        print("stream", st, STREAM_NAMES.get(st, "?"), lst)
    for base, simg, name in md.modules:
        if any(k in name for k in ("D2R", "ntdll", "KERNEL32")):
            print(f"module {name}  base={base:#x} size={simg:#x}")
    tot = sum(s for _, s, _ in md.mem)
    print("memory ranges", len(md.mem), "total bytes", tot)
    ex = md.exception()
    print("exception tid", hex(ex["tid"]), "code", hex(ex["code"]), "addr", hex(ex["addr"]), "params", [hex(p) for p in ex["params"]])
    for k, v in ex["regs"].items():
        m, off = md.module_for(v)
        print(f"  {k:6s} {v:#018x}" + (f"  ({m}+{off:#x})" if m else ""))
    for i, x in enumerate(ex["xmm"][:6]):
        print(f"  XMM{i}: {x:032x}")
