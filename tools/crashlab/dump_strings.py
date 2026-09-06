"""List interesting strings captured in a BlizzardError minidump.

Usage: python dump_strings.py <Minidump.dmp> [regex]
Default regex picks file paths and mod/HD asset names.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mdump import MD

DEFAULT = r"\.ds1|\.dt1|tiles|/env/|preset|nez|mods[/\\]|\.json|objects[/\\]|Bivouac|camp|\.cof|\.dcc|\.dc6|\.d2|excel"


def main() -> None:
    md = MD(sys.argv[1])
    pattern = re.compile(sys.argv[2] if len(sys.argv) > 2 else DEFAULT, re.I)
    hits: dict[str, int] = {}
    for start, size, foff in md.mem:
        buf = md.buf[foff:foff + size]
        for m in re.finditer(rb"[\x20-\x7e]{5,220}", buf):
            s = m.group().decode()
            if pattern.search(s):
                hits[s] = hits.get(s, 0) + 1
        for m in re.finditer(rb"(?:[\x20-\x7e]\x00){5,220}", buf):
            s = m.group().decode("utf-16-le")
            if pattern.search(s):
                hits["L" + s] = hits.get("L" + s, 0) + 1
    for s, n in sorted(hits.items(), key=lambda kv: (-kv[1], kv[0]))[:120]:
        print(n, s[:200])
    print("captured ranges:", len(md.mem))


if __name__ == "__main__":
    main()
