# -*- coding: utf-8 -*-
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mpqlib import MPQ

m = MPQ(r'C:\Project2\nez109\Nez mod 1.10\nez109.mpq')
names = m.listfile()

# which block indices are accounted for by listed names + (listfile)?
covered = set()
for n in names + ['(listfile)', '(attributes)', '(signature)']:
    bi = m.find(n)
    if bi is not None:
        covered.add(bi)
print('blocks total:', m.block_count, 'covered by names:', len(covered),
      'orphans:', m.block_count - len(covered))

# candidate txt names based on shipped bins
bins = [n for n in names if n.lower().endswith('.bin')]
cands = []
for b in bins:
    base = b[:-4]
    cands.append(base + '.txt')
# other well-known files
extra = [
    r'data\global\excel\TreasureClass.txt',
    r'data\global\excel\SoundEnviron.txt',
    r'data\global\excel\UniqueApellation.txt',
    r'data\global\excel\armtype.txt',
    r'data\global\excel\CharTemplate.txt',
    r'data\local\LNG\ENG\string.tbl',
    r'data\local\font\latin\font8.dc6',
    r'data\global\palette\ACT1\pal.dat',
    r'data\global\palette\ACT2\pal.dat',
    r'data\global\palette\ACT3\pal.dat',
    r'data\global\palette\ACT4\pal.dat',
    r'data\global\palette\ACT5\pal.dat',
    r'data\global\palette\fechar\pal.dat',
    r'data\global\excel\dbcode.bin',
    r'patch.txt', r'readme.txt', r'version.txt',
]
found = []
for c in cands + extra:
    bi = m.find(c)
    if bi is not None and bi not in covered:
        found.append((c, bi))
        covered.add(bi)
print('newly found by name probing: %d' % len(found))
for c, bi in found:
    pos, cs, fs, fl = m.block_table[bi]
    print('  %-55s fsize=%d flags=0x%08X' % (c, fs, fl))
print('orphans remaining:', m.block_count - len(covered))
