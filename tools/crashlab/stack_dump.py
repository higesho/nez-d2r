import sys, os, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mdump import MD
DMP = r"C:/Users/<you>/AppData/Local/Temp/BlizzardError/2026-09-03 12.25.48 b552a228/Minidump.dmp"
md = MD(DMP)
ex = md.exception()
regs = ex["regs"]
rsp = regs["Rsp"]
print("memory ranges containing registers:")
for k, v in regs.items():
    r = md.read(v, 16)
    print(f"  {k:5s} {v:#018x} captured={'yes' if r else 'no'}")
# fault address = R11 + RDX + 4 ?
print("R11+RDX+4 =", hex((regs["R11"] + regs["Rdx"] + 4) & 0xFFFFFFFFFFFFFFFF), "fault", hex(ex["params"][1]))
print("\n=== stack from RSP (qwords) ===")
buf = md.read(rsp, 0x300)
for i in range(0, len(buf) - 7, 8):
    v = struct.unpack_from("<Q", buf, i)[0]
    m, off = md.module_for(v)
    note = f"{m}+{off:#x}" if m else ""
    if not note and md.read(v, 8):
        note = "-> captured mem"
    asc = struct.pack("<Q", v)
    asc_s = "".join(chr(c) if 32 <= c < 127 else "." for c in asc)
    print(f"  rsp+{i:03x} {v:#018x} {asc_s}  {note}")
print("\n=== memory around R11 (table base?) ===")
b = md.read(regs["R11"], 64)
print(b.hex() if b else "not captured")
print("=== memory at RDI (byte ptr) ===")
b = md.read(regs["Rdi"] - 32, 96)
print(b.hex() if b else "not captured")
print("=== memory at R13 ===")
b = md.read(regs["R13"], 96)
print(b.hex() if b else "not captured")
print("\n=== captured ranges near heap 0x232... ===")
for start, size, foff in md.mem:
    if 0x23200000000 <= start < 0x23300000000:
        print(f"  {start:#x} +{size:#x}")
