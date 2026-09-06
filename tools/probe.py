# -*- coding: utf-8 -*-
import sys, collections, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mpqlib import MPQ, FLAG_IMPLODE, FLAG_COMPRESS, FLAG_ENCRYPTED, FLAG_SINGLE_UNIT, FLAG_EXISTS

m = MPQ(r'C:\Project2\nez109\Nez mod 1.10\nez109.mpq')
print('sector size:', m.sector_size)
print('blocks:', m.block_count, 'hash slots:', m.hash_count)

flag_hist = collections.Counter()
for pos, cs, fs, fl in m.block_table:
    if fl & FLAG_EXISTS:
        parts = []
        if fl & FLAG_IMPLODE: parts.append('IMPLODE')
        if fl & FLAG_COMPRESS: parts.append('COMPRESS')
        if fl & FLAG_ENCRYPTED: parts.append('ENC')
        if fl & FLAG_SINGLE_UNIT: parts.append('SINGLE')
        flag_hist['+'.join(parts) or 'STORED'] += 1
print('flag combos:', dict(flag_hist))

try:
    names = m.listfile()
    print('listfile entries:', len(names))
    ext = collections.Counter()
    for n in names:
        e = n.rsplit('.', 1)[-1].lower() if '.' in n else '(none)'
        ext[e] += 1
    for e, c in ext.most_common():
        print('  .%s: %d' % (e, c))
    with open(r'C:\Project2\nez109\tools\listfile.txt', 'w', encoding='utf-8') as f:
        f.write('\n'.join(sorted(names)))
    print('listfile saved')
except Exception as ex:
    print('listfile FAILED:', type(ex).__name__, ex)
