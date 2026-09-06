"""Disassembly helpers over the memory-dumped D2R.exe sections."""
import sys, re, struct, bisect, os
import capstone

D = r"C:/Project2/nez109/build/d2r-mem"
SECT = {".text": 0x1000, ".rdata": 0x15cd000, ".data": 0x197a000, ".pdata": 0x2612000}
IMG = 0x140000000
_blobs = {}

def blob(name):
    if name not in _blobs:
        _blobs[name] = open(os.path.join(D, f"D2R{name}.bin"), "rb").read()
    return _blobs[name]

def sect_of(rva):
    for nm, base in SECT.items():
        b = blob(nm)
        if base <= rva < base + len(b):
            return nm, base
    return None, None

def read(rva, n):
    nm, base = sect_of(rva)
    if nm is None:
        return b""
    b = blob(nm)
    return b[rva - base: rva - base + n]

# function table from .pdata
_funcs = None
def funcs():
    global _funcs
    if _funcs is None:
        p = blob(".pdata")
        lst = []
        for off in range(0, len(p) - 11, 12):
            b, e, u = struct.unpack_from("<III", p, off)
            if b == 0 and e == 0:
                break
            if 0x1000 <= b < e < 0x2000000:
                lst.append((b, e))
        lst.sort()
        _funcs = lst
    return _funcs

def func_of(rva):
    fl = funcs()
    starts = [f[0] for f in fl]
    i = bisect.bisect_right(starts, rva) - 1
    while i >= 0 and i >= bisect.bisect_right(starts, rva) - 40:
        b, e = fl[i]
        if b <= rva < e:
            return b, e
        i -= 1
    return None

def cstr(rva, maxlen=96):
    s = read(rva, maxlen)
    if not s:
        return None
    a = s.split(b"\0")[0]
    if len(a) >= 2 and all(32 <= c < 127 for c in a):
        return a.decode()
    if len(s) > 4 and s[1] == 0 and s[3] == 0 and 32 <= s[0] < 127 and 32 <= s[2] < 127:
        w = s.decode("utf-16-le", "replace").split("\0")[0]
        if len(w) >= 2:
            return "L" + w
    return None

cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
cs.detail = False

def disasm(start, end, marks=(), out=print):
    code = read(start, end - start)
    for ins in cs.disasm(code, IMG + start):
        r = ins.address - IMG
        extra = ""
        m = re.search(r"\[rip ([+-]) (0x[0-9a-f]+)\]", ins.op_str)
        if m:
            d = int(m.group(2), 16) * (1 if m.group(1) == "+" else -1)
            tgt = ins.address + ins.size + d - IMG
            s = cstr(tgt)
            nm, _ = sect_of(tgt)
            extra = f"   ; {tgt:#x}" + (f' "{s}"' if s else (f" ({nm})" if nm else ""))
        elif ins.mnemonic in ("call", "jmp") and ins.op_str.startswith("0x"):
            t = int(ins.op_str, 16) - IMG
            f = func_of(t)
            extra = f"   ; -> {t:#x}" + ("" if f and f[0] == t else f" (mid-func {f[0]:#x})" if f else "")
        flag = "   <==== " if r in marks else ""
        out(f"  {r:#x}: {ins.mnemonic} {ins.op_str}{extra}{flag}")

def disasm_func(rva, marks=()):
    f = func_of(rva)
    if not f:
        print("no function for", hex(rva)); return None
    b, e = f
    print(f"\n=== function {b:#x}-{e:#x} (size {e-b:#x}) ===")
    disasm(b, e, marks=set(marks) | {rva})
    return f

def xrefs_to(target, kinds=("lea", "mov", "cmp")):
    """Find rip-relative references to `target` RVA in .text."""
    text = blob(".text")
    base = SECT[".text"]
    hits = []
    # scan for disp32 values such that next_ip + disp == target; instruction ends 0..1 bytes after disp
    # brute force: for every offset o, disp = int32 at o; candidate next_ip = o+4 (+imm size if any)
    for extra in (0, 1, 4):
        want = None
        # next_ip = base + o + 4 + extra ; disp = target - next_ip
        # iterate over o where disp fits
        # compute disp for each o is O(n); do vectorized via bytes.find on packed values? Not possible for varying disp.
        pass
    # efficient: disp = target - (base + o + 4 + extra) => o = target - base - 4 - extra - disp; iterate candidate disps? no.
    # Instead scan with numpy if available
    try:
        import numpy as np
        arr = np.frombuffer(text, dtype=np.uint8)
        n = len(arr) - 4
        d = (arr[0:n].astype(np.int64) | (arr[1:n+1].astype(np.int64) << 8) | (arr[2:n+2].astype(np.int64) << 16) | (arr[3:n+3].astype(np.int64) << 24))
        d = np.where(d >= 2**31, d - 2**32, d)
        for extra in (0, 1, 2, 4):
            nxt = base + np.arange(n) + 4 + extra
            idx = np.nonzero(nxt + d == target)[0]
            for o in idx:
                hits.append((int(o), extra))
    except ImportError:
        for o in range(len(text) - 4):
            disp = struct.unpack_from("<i", text, o)[0]
            for extra in (0, 1, 2, 4):
                if base + o + 4 + extra + disp == target:
                    hits.append((o, extra))
    out = []
    for o, extra in hits:
        # instruction likely starts a few bytes before o; disassemble a small window to confirm
        st = max(0, o - 7)
        code = text[st: o + 4 + extra]
        found = None
        for k in range(0, 8):
            for ins in cs.disasm(code[k:], IMG + base + st + k):
                if ins.address - IMG + ins.size == base + o + 4 + extra and "rip" in ins.op_str:
                    found = ins
                    break
                if ins.address - IMG > base + o:
                    break
            if found:
                break
        if found:
            out.append((found.address - IMG, f"{found.mnemonic} {found.op_str}"))
    return sorted(set(out))

if __name__ == "__main__":
    for a in sys.argv[1:]:
        disasm_func(int(a, 16))

def strings_in_func(b, e, limit=40):
    code = read(b, e - b)
    out = []
    for ins in cs.disasm(code, IMG + b):
        m = re.search(r"\[rip ([+-]) (0x[0-9a-f]+)\]", ins.op_str)
        if m and ins.mnemonic in ("lea", "mov"):
            d = int(m.group(2), 16) * (1 if m.group(1) == "+" else -1)
            tgt = ins.address + ins.size + d - IMG
            s = cstr(tgt)
            if s:
                out.append((ins.address - IMG, s))
    return out[:limit]

def calls_in_func(b, e):
    code = read(b, e - b)
    out = []
    for ins in cs.disasm(code, IMG + b):
        if ins.mnemonic == "call" and ins.op_str.startswith("0x"):
            out.append((ins.address - IMG, int(ins.op_str, 16) - IMG))
    return out
