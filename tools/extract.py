# -*- coding: utf-8 -*-
"""Extract nez109.mpq fully to <repo>/extracted/.

Usage:  python tools/extract.py [nez109.mpq] [dest]

Both arguments default to the repository layout, so a plain
``python tools/extract.py`` works from a fresh clone as long as the
original MPQ sits at 'Nez mod 1.10/nez109.mpq'.
"""
import sys, os, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mpqlib import MPQ, FLAG_ENCRYPTED, FLAG_EXISTS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'Nez mod 1.10', 'nez109.mpq')
DST = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, 'extracted')

if not os.path.isfile(SRC):
    sys.exit('nez109.mpq not found: %s' % SRC)

m = MPQ(SRC)
names = m.listfile()
probe = [n[:-4] + '.txt' for n in names if n.lower().endswith('.bin')]
probe += [r'data\global\excel\TreasureClass.txt', r'data\global\excel\SoundEnviron.txt']
for p in probe:
    if m.find(p) is not None and p not in names:
        names.append(p)

covered = set()
ok = fail = 0
errors = []
for n in names:
    bi = m.find(n)
    if bi is None:
        continue
    covered.add(bi)
    try:
        data = m.read_file(n, bi)
        out = os.path.join(DST, n.replace('\\', os.sep))
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, 'wb') as f:
            f.write(data)
        ok += 1
    except Exception as ex:
        fail += 1
        errors.append('%s: %s %s' % (n, type(ex).__name__, ex))

# orphan blocks (unencrypted only)
for n in ['(listfile)', '(attributes)', '(signature)']:
    bi = m.find(n)
    if bi is not None:
        covered.add(bi)
orph_ok = orph_skip = 0
for bi in range(m.block_count):
    if bi in covered:
        continue
    pos, cs, fs, fl = m.block_table[bi]
    if not (fl & FLAG_EXISTS):
        continue
    if fl & FLAG_ENCRYPTED:
        orph_skip += 1
        continue
    try:
        data = m.read_file('__orphan__', bi)
        out = os.path.join(DST, '_orphans', 'blk%04d.bin' % bi)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, 'wb') as f:
            f.write(data)
        orph_ok += 1
    except Exception as ex:
        errors.append('orphan blk%d: %s %s' % (bi, type(ex).__name__, ex))

print('named files extracted: %d, failed: %d' % (ok, fail))
print('orphans extracted: %d, skipped (encrypted, no name): %d' % (orph_ok, orph_skip))
if errors:
    print('--- errors ---')
    for e in errors[:40]:
        print(' ', e)
