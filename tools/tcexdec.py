# -*- coding: utf-8 -*-
"""Dedicated treasureclassex.bin decoder.
Record (736 B): name char[32] | picks i32 @32 | header u16s @36..55
(group/level/unique/set/rare/magic/nodrop located by decoy voting) |
Item1-10 as char[64] @56+64*i | Prob1-10 as u32 @696+4*i."""
import sys, os, struct, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bindec import read_bin, read_txt, zstr

OUT = r'C:\Project2\nez109\extracted\decompiled'

def run():
    recs, R = read_bin('treasureclassex')
    hdr, tdata = read_txt('treasureclassex')
    hl = [h.lower() for h in hdr]
    byname = {}
    for bi, rec in enumerate(recs):
        nm = zstr(rec, 0, 32)
        if nm:
            byname.setdefault(nm.lower(), bi)
    # locate header int columns by voting over name-matched vanilla rows
    HDR_COLS = ['group', 'level', 'unique', 'set', 'rare', 'magic', 'nodrop']
    pairs = []
    for r in tdata:
        nm = r[0].strip().lower()
        if nm in byname:
            pairs.append((r, recs[byname[nm]]))
    spec = {}
    for cname in HDR_COLS:
        if cname not in hl:
            continue
        ci = hl.index(cname)
        best = (0, None)
        for off in range(36, 55):
            ok = 0
            for tr, rec in pairs:
                v = tr[ci].strip() if len(tr) > ci else ''
                want = int(v) if v.lstrip('-').isdigit() else 0
                if struct.unpack_from('<H', rec, off)[0] == want:
                    ok += 1
            if ok > best[0]:
                best = (ok, off)
        spec[cname] = best[1]
        print('  header %-7s -> u16@%s (%.2f)' % (cname, best[1], best[0] / max(len(pairs), 1)))

    rows = []
    for rec in recs:
        row = [''] * len(hdr)
        def setc(name, val):
            if name in hl:
                row[hl.index(name)] = str(val)
        nm = zstr(rec, 0, 32) or ''
        setc('treasure class', nm)
        picks = struct.unpack_from('<i', rec, 32)[0]
        setc('picks', picks if picks else '')
        for cname, off in spec.items():
            if off is None:
                continue
            v = struct.unpack_from('<H', rec, off)[0]
            setc(cname, v if v else '')
        for i in range(10):
            item = zstr(rec, 56 + 64 * i, 64) or ''
            prob = struct.unpack_from('<I', rec, 696 + 4 * i)[0]
            setc('item%d' % (i + 1), item)
            setc('prob%d' % (i + 1), prob if item else '')
        rows.append(row)
    with open(os.path.join(OUT, 'treasureclassex.txt'), 'w', encoding='cp1252',
              errors='replace', newline='') as f:
        f.write('\t'.join(hdr) + '\r\n')
        for r in rows:
            f.write('\t'.join(r) + '\r\n')
    print('treasureclassex rows written:', len(rows))
    # sanity: self-reference check
    names = {r[hl.index('treasure class')].strip().lower() for r in rows}
    bad = 0
    for r in rows:
        nm = r[hl.index('treasure class')].strip().lower()
        for i in range(10):
            v = r[hl.index('item%d' % (i + 1))].strip().lower()
            if v and v == nm:
                bad += 1
    print('self-references:', bad)

if __name__ == '__main__':
    run()
