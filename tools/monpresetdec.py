# -*- coding: utf-8 -*-
"""monpreset.bin: one u32 per row: [type u8][act u8][id u16].
type 1 = monstats Id, 2 = superuniques, 4 = monplace code. Act byte of 0
inherits the previous row's act (file is act-ordered)."""
import sys, os, struct, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bindec import read_txt, read_bin

OUT = r'C:\Project2\nez109\extracted\decompiled'

def col_of(path, col):
    rows = list(csv.reader(open(path, encoding='cp1252'), delimiter='\t'))
    h = [c.strip().lower() for c in rows[0]]
    ci = h.index(col)
    return [r[ci].strip() if len(r) > ci else '' for r in rows[1:]]

def run():
    recs, R = read_bin('monpreset')
    mon = col_of(os.path.join(OUT, 'monstats.txt'), 'id')
    su = col_of(os.path.join(OUT, 'superuniques.txt'), 'superunique')
    hdrp, place_rows = read_txt('monplace')
    places = [r[0].strip() for r in place_rows]
    rows = []
    act = 1
    unknown = 0
    for rec in recs:
        v = struct.unpack('<I', rec)[0]
        typ = v & 0xFF
        a = (v >> 8) & 0xFF
        idx = v >> 16
        if 1 <= a <= 5:
            act = a
        if typ == 1:
            place = mon[idx] if idx < len(mon) else ''
        elif typ == 2:
            place = su[idx] if idx < len(su) else ''
        elif typ == 4:
            place = places[idx] if idx < len(places) else ''
        else:
            place = ''
        if not place:
            unknown += 1
        rows.append((str(act), place))
    with open(os.path.join(OUT, 'monpreset.txt'), 'w', encoding='cp1252',
              newline='') as f:
        f.write('Act\tPlace\r\n')
        for a, p in rows:
            f.write('%s\t%s\r\n' % (a, p))
    print('monpreset rows:', len(rows), 'unresolved:', unknown)

if __name__ == '__main__':
    run()
