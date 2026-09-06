"""Recover a loaded animdata.d2 table from a D2R process dump.

animdata.d2 layout: 256 buckets; each = u32 count followed by count records of
160 bytes (char name[8], u32 frames, u32 speed, u8 flags[144]).  Bucket index =
sum of the upper-cased name bytes mod 256.  D2R keeps the raw file in memory,
so the table is found by scanning for a plausible bucket-0 header and validating
the whole structure.

Usage: python extract_animdata.py <dump> <out.d2> [--hint reference.d2]
"""
import mmap, struct, sys, re

REC = 160

def bucket_of(name: bytes) -> int:
    return sum(name.upper()) % 256

def parse(buf, off, limit=4096 * REC + 1024):
    pos = off; records = []
    for bucket in range(256):
        if pos + 4 > len(buf):
            return None
        n = struct.unpack_from("<I", buf, pos)[0]; pos += 4
        if n > 400:
            return None
        for _ in range(n):
            rec = buf[pos: pos + REC]
            if len(rec) < REC:
                return None
            name = rec[:8].split(b"\0")[0]
            if not (2 <= len(name) <= 8) or not re.fullmatch(rb"[ -~]+", name) or bucket_of(name) != bucket:
                return None
            records.append((bucket, rec))
            pos += REC
    return records, pos - off

def main():
    dump, out = sys.argv[1], sys.argv[2]
    hint = sys.argv[sys.argv.index("--hint") + 1] if "--hint" in sys.argv else None
    f = open(dump, "rb"); mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    candidates = []
    if hint:
        h = open(hint, "rb").read()
        first = h[4:12]  # name of the first record of bucket 0 in the reference file
        i = mm.find(first)
        while i != -1:
            candidates.append(i - 4); i = mm.find(first, i + 1)
    # fall back: locate a Warlock record and scan backwards for a valid table start
    if not candidates:
        anchor = mm.find(b"WKWL1HS\x00")
        if anchor != -1:
            lo = max(0, anchor - 4200 * REC)
            for s in range(anchor, lo, -4):
                n = struct.unpack_from("<I", mm, s)[0]
                if n == 0 or n > 400:
                    continue
                name = mm[s + 4: s + 12].split(b"\0")[0]
                if 2 <= len(name) <= 8 and bucket_of(name) == 0 and re.fullmatch(rb"[ -~]+", name):
                    candidates.append(s)
    seen = set(); tables = []
    for c in candidates:
        if c < 0 or c in seen:
            continue
        seen.add(c)
        res = parse(mm, c)
        if res:
            records, size = res
            tables.append((c, size, records))
    print("valid tables found:", [(hex(c), size, len(r)) for c, size, r in tables])
    if not tables:
        return 1
    off, size, records = max(tables, key=lambda t: len(t[2]))
    data = bytes(mm[off: off + size])
    open(out, "wb").write(data)
    names = [r[:8].split(b"\0")[0].decode() for _, r in records]
    toks = sorted({n[:2] for n in names})
    print(f"wrote {out}: {len(records)} records, {size} bytes, {len(toks)} tokens")
    wk = sorted(n for n in names if n.startswith("WK"))
    print("WK records:", len(wk), wk[:12], "...")
    return 0

if __name__ == "__main__":
    sys.exit(main())
