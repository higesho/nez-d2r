import sys, os, re, struct
import pefile, capstone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mdump import MD

EXE = r"<Steam>/steamapps/common/Diablo II Resurrected/D2R.exe"
DMP = r"C:/Users/<you>/AppData/Local/Temp/BlizzardError/2026-09-03 12.25.48 b552a228/Minidump.dmp"
CRASH_TXT = DMP.replace("Minidump.dmp", "Crash.txt")

pe = pefile.PE(EXE, fast_load=True)
data = open(EXE, "rb").read()
IMG_BASE = pe.OPTIONAL_HEADER.ImageBase

def rva2off(rva):
    return pe.get_offset_from_rva(rva)

md = MD(DMP)
base = [b for b, s, n in md.modules if n.endswith("D2R.exe")][0]
print("runtime base", hex(base), "pe imagebase", hex(IMG_BASE))

# stack frames from Crash.txt (main thread block)
txt = open(CRASH_TXT, encoding="utf-8", errors="replace").read()
main = txt.split('"Main Thread"')[1].split("<:Exception.Assertion>")[0]
frames = [(int(m.group(1), 16), m.group(2)) for m in re.finditer(r"DBG-ADDR<([0-9A-F]+)>\(\"([^\"]+)\"\)", main)]
print("frames (RVA in D2R.exe):")
for a, m in frames:
    if m == "D2R.exe":
        print(f"  {a - base:#x}")

cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
cs.detail = True

def disasm(rva_start, rva_end, mark=None):
    off = rva2off(rva_start)
    code = data[off: off + (rva_end - rva_start)]
    for ins in cs.disasm(code, IMG_BASE + rva_start):
        rva = ins.address - IMG_BASE
        flag = " <== CRASH" if mark is not None and rva == mark else ""
        extra = ""
        # annotate rip-relative string refs
        m = re.search(r"\[rip \+ (0x[0-9a-f]+)\]", ins.op_str)
        if m:
            tgt = ins.address + ins.size + int(m.group(1), 16) - IMG_BASE
            try:
                o = rva2off(tgt)
                s = data[o:o + 48]
                if all(32 <= c < 127 for c in s[:8]):
                    extra = "  ; " + s.split(b"\0")[0][:48].decode("ascii", "replace")
                elif s[:2] != b"\0\0" and all((c == 0 or 32 <= c < 127) for c in s[:16:1]):
                    extra = "  ; L" + s[:48].decode("utf-16-le", "replace").split("\0")[0]
            except Exception:
                pass
        print(f"  {rva:#x}: {ins.mnemonic} {ins.op_str}{extra}{flag}")

crash = 0x6d063f
print("\n=== around crash site ===")
disasm(crash - 0xA0, crash + 0x40, mark=crash)
print("\n=== caller site (0x6d03d3) ===")
disasm(0x6d03d3 - 0x60, 0x6d03d3 + 0x10, mark=0x6d03d3)

# find strings and xrefs
def find_str(s):
    hits = []
    i = data.find(s.encode())
    while i != -1:
        hits.append(i)
        i = data.find(s.encode(), i + 1)
    return hits

for s in ["Failed to lookup stat", "PlayerLoadDesc", "Unexpected season number", "Failed to read item", "item-names", "lootfilter", "Loot filter", ".fltr"]:
    hits = find_str(s)
    print(f"\nstring {s!r}: {len(hits)} hits")
    for h in hits[:4]:
        try:
            rva = pe.get_rva_from_offset(h)
        except Exception:
            continue
        ctx = data[h - 8: h + 64]
        print(f"  file {h:#x} rva {rva:#x}: {ctx!r}")
