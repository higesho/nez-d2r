"""Fill decrypted code pages from a full process dump, then show the code around
each Main Thread frame listed in a BlizzardError Crash.txt.

Usage: python halt_path.py <full.dmp> <Crash.txt> [--before N]
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mdump import MD
import dumpdis as dd

TEXT_RVA, TEXT_SIZE = 0x1000, 0x15cb6e0

def fill_text(md, base):
    path = os.path.join(dd.D, "D2R.text.bin")
    old = bytearray(open(path, "rb").read())
    filled = 0
    for off in range(0, TEXT_SIZE, 0x1000):
        chunk = md.read(base + TEXT_RVA + off, 0x1000)
        if chunk and any(chunk) and not any(old[off: off + len(chunk)]):
            old[off: off + len(chunk)] = chunk; filled += 1
    open(path, "wb").write(old)
    dd._blobs.clear()
    return filled

def main():
    dump, crash = sys.argv[1], sys.argv[2]
    before = int(sys.argv[sys.argv.index("--before") + 1]) if "--before" in sys.argv else 0x70
    md = MD(dump)
    base = next(b for b, s, n in md.modules if n.lower().endswith("d2r.exe"))
    print("base", hex(base), "| newly filled code pages:", fill_text(md, base))
    txt = open(crash, encoding="utf-8", errors="replace").read()
    main_block = txt.split('"Main Thread"')[1].split("<:Exception.Assertion>")[0] if '"Main Thread"' in txt else txt
    frames = [int(m.group(1), 16) - base for m in re.finditer(r'DBG-ADDR<([0-9A-F]+)>\("D2R\.exe"\)', main_block)]
    for i, rva in enumerate(frames[:8]):
        f = dd.func_of(rva)
        print(f"\n=== frame {i}: {rva:#x} in func {f[0]:#x}-{f[1]:#x} ===" if f else f"\n=== frame {i}: {rva:#x} ===")
        if f:
            strs = dd.strings_in_func(f[0], f[1], limit=10)
            if strs: print("  strings:", [s[:50] for _, s in strs])
        start = max(f[0], rva - before) if f else rva - before
        code = dd.read(start, rva - start + 8)
        if not any(code):
            print("  (code page not available)"); continue
        dd.disasm(start, rva + 8, marks={rva})

if __name__ == "__main__":
    main()
