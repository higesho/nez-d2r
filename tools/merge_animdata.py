"""Merge the official D2R animdata.d2 with the Nez-only records.

Official records win for every name they define (the Warlock token WK and any
3.x additions); records whose name only exists in the Nez file (Nez monster and
object tokens) are appended to their hash bucket.

Usage: python merge_animdata.py <official.d2> <nez.d2> <out.d2>
"""
import struct, sys

REC = 160

def load(path):
    b = open(path, "rb").read(); pos = 0; out = []
    for bucket in range(256):
        n = struct.unpack_from("<I", b, pos)[0]; pos += 4
        for _ in range(n):
            out.append((bucket, b[pos: pos + REC])); pos += REC
    return out

def name_of(rec): return rec[:8].split(b"\0")[0]

def merge(official_path, nez_path, out_path):
    official = load(official_path); nez = load(nez_path)
    known = {name_of(r) for _, r in official}
    buckets = [[] for _ in range(256)]
    for bucket, rec in official:
        buckets[bucket].append(rec)
    added = 0; extra_tokens = set()
    for bucket, rec in nez:
        nm = name_of(rec)
        if nm in known:
            continue
        known.add(nm); buckets[bucket].append(rec); added += 1; extra_tokens.add(nm[:2].decode("ascii", "replace"))
    out = bytearray()
    for recs in buckets:
        out += struct.pack("<I", len(recs))
        for rec in recs:
            out += rec
    open(out_path, "wb").write(out)
    return {"official": len(official), "nez": len(nez), "nez_only_added": added,
            "nez_only_tokens": len(extra_tokens), "total": sum(len(r) for r in buckets)}

if __name__ == "__main__":
    print(merge(*sys.argv[1:4]))
