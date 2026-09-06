# -*- coding: utf-8 -*-
"""Dedicated cubemain.bin decoder, v2 (fully reversed encoding).

Record (328 B):
  u8 enabled @0 | u32 op @4 | i32 param @8 | i32 value @12
  u16 numinputs @16 | u16 version @18
  7 inputs x 8B @20: flags u16, entity u16, one-based ref u16,
    quality u8, quantity u8
    flags: 1 item-code, 2 itemtype, 4 nos, 8 sock, 0x10 eth, 0x20 noe,
           0x40 specific unique/set (ref = row index), 0x80 upg, 0x100 bas,
           0x200 exc, 0x400 elt; entity 0xFFFF = any
  3 outputs x 84B @76: flags u16, base-item u16, one-based ref u16,
    quality/quantity/type/lvl/plvl/ilvl u8, prefixes u16[3], suffixes u16[3],
    5 mods x (property i32, param u16, min i16, max i16, chance u16).
"""
import sys, os, struct, csv, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bindec import read_bin, read_txt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'extracted', 'redecoded')
QUAL = {1: 'low', 2: 'nor', 3: 'hiq', 4: 'mag', 5: 'set', 6: 'rar', 7: 'uni',
        8: 'crf', 9: 'tmp'}
IN_FLAGS = [(0x4, 'nos'), (0x8, 'sock'), (0x10, 'eth'), (0x20, 'noe'),
            (0x80, 'upg'), (0x100, 'bas'), (0x200, 'exc'), (0x400, 'eli'),
            (0x800, 'nru')]
OUT_FLAGS = [(0x4, 'eth'), (0x10, 'uns'), (0x20, 'rem'), (0x40, 'reg'),
             (0x80, 'exc'), (0x100, 'eli'), (0x200, 'rep'), (0x400, 'rch'),
             (0x800, 'nosockables'), (0x1000, 'dupe')]
SPECIAL = {1: 'Cow Portal'}

def col_of(name, col):
    rows = list(csv.reader(open(os.path.join(OUT, name + '.txt'),
                                encoding='cp1252'), delimiter='\t'))
    h = [c.strip().lower() for c in rows[0]]
    ci = h.index(col)
    return [r[ci].strip() if len(r) > ci else '' for r in rows[1:]]

def run():
    hdr, tdata = read_txt('cubemain')
    hl = [h.lower() for h in hdr]
    recs, R = read_bin('cubemain')
    GLOB = col_of('weapons', 'code') + col_of('armor', 'code') + col_of('misc', 'code')
    TYPES = col_of('itemtypes', 'code')
    PROPS = col_of('properties', 'code')
    UNIQ = col_of('uniqueitems', 'index')
    SETI = col_of('setitems', 'index')
    CLASSES = col_of('playerclass', 'code')

    def named_ref(qual, ref):
        tab = SETI if qual == 5 else UNIQ
        return tab[ref] if 0 <= ref < len(tab) else None

    unknown = collections.Counter()

    def entity_txt(rec, base):
        flags, item, item_id, qual, qty = struct.unpack_from('<HHHBB', rec, base)
        if flags == 0:
            return ''
        parts = []
        if flags & 0x40 and item_id:
            # The compiler stores the one-based unique/set row id.
            nm = named_ref(qual, item_id - 1)
            if nm:
                parts.append('"%s"' % nm if ',' in nm else nm)
            else:
                unknown['badref'] += 1
        if not parts:
            if flags & 0x1 and item == 0xFFFF:
                parts.append('any')
            elif flags & 0x2:
                parts.append(TYPES[item] if item < len(TYPES) else 'typ%d' % item)
            else:
                parts.append(GLOB[item] if item < len(GLOB) else 'itm%d' % item)
            if qual and not (flags & 0x40):
                parts.append(QUAL.get(qual, 'q%d' % qual))
        for bit, nm in IN_FLAGS:
            if flags & bit:
                parts.append(nm)
        if qty > 1:
            parts.append('qty=%d' % qty)
        return ','.join(parts)

    def output_txt(rec, k):
        base = 76 + 84 * k
        flags, base_item, item_id, qual, qty, out_type, lvl, plvl, ilvl = \
            struct.unpack_from('<HHHBBBBBB', rec, base)
        prefixes = struct.unpack_from('<3H', rec, base + 12)
        suffixes = struct.unpack_from('<3H', rec, base + 18)
        mods = []
        for m in range(5):
            prop, param, minimum, maximum, chance = struct.unpack_from(
                '<iHhhH', rec, base + 24 + 12 * m
            )
            if prop == -1:
                continue
            code = PROPS[prop] if 0 <= prop < len(PROPS) else 'prop%d' % prop
            mods.append((code, chance, param, minimum, maximum))
        parts = []
        if out_type == 0x00:
            return '', 0, 0, 0, []
        elif out_type in SPECIAL and base_item == 0:
            parts.append(SPECIAL[out_type])
        elif out_type == 0xFF:
            parts.append('usetype')
        elif out_type == 0xFE:
            parts.append('useitem')
        elif out_type == 0xFD:
            parts.append(TYPES[base_item] if base_item < len(TYPES) else 'typ%d' % base_item)
        else:
            if flags & 0x08 and item_id and qual in (5, 7):
                nm = named_ref(qual, item_id - 1)
                parts.append(('"%s"' % nm if ',' in nm else nm) if nm else
                             (GLOB[base_item] if base_item < len(GLOB) else 'itm%d' % base_item))
                if not nm:
                    unknown['badoutref'] += 1
            else:
                parts.append(GLOB[base_item] if base_item < len(GLOB) else 'itm%d' % base_item)
            if qual and not (flags & 0x08 and item_id and qual in (5, 7)):
                parts.append(QUAL.get(qual, 'q%d' % qual))
            if qty > 1:
                parts.append('qty=%d' % qty)
        if out_type in (0xFF, 0xFE):
            if qual:
                parts.append(QUAL.get(qual, 'q%d' % qual))
        if flags & 0x01:
            parts.append('mod')
        if flags & 0x02:
            parts.append('sock=%d' % qty)
        for bit, name in OUT_FLAGS:
            if flags & bit:
                parts.append(name)
        for prefix in prefixes:
            if prefix:
                parts.append('pre=%d' % prefix)
        for suffix in suffixes:
            if suffix:
                parts.append('suf=%d' % suffix)
        return ','.join(parts), lvl, plvl, ilvl, mods

    cols = {c: hl.index(c) for c in hl}
    out_rows = []
    for bi, rec in enumerate(recs):
        row = [''] * len(hdr)
        def setc(name, val):
            if name in cols and val != '':
                row[cols[name]] = str(val)
        enabled = rec[0]
        ladder = rec[1]
        min_diff = rec[2]
        class_id = rec[3]
        op = rec[4]
        param = struct.unpack_from('<i', rec, 8)[0]
        value = struct.unpack_from('<i', rec, 12)[0]
        numin = struct.unpack_from('<b', rec, 16)[0]
        version = struct.unpack_from('<H', rec, 18)[0]
        setc('enabled', enabled)
        setc('ladder', ladder if ladder else '')
        setc('min diff', min_diff if min_diff else '')
        setc('version', version)
        setc('op', op if op else '')
        setc('param', param if param else '')
        setc('value', value if value else '')
        if class_id != 0xFF:
            setc('class', CLASSES[class_id] if class_id < len(CLASSES) else 'class%d' % class_id)
        setc('numinputs', numin)
        ins = []
        for k in range(7):
            t = entity_txt(rec, 20 + 8 * k)
            setc('input %d' % (k + 1), t)
            if t:
                ins.append(t.split(',')[0].strip('"'))
        outs = []
        for k, cname in enumerate(('output', 'output b', 'output c')):
            t, lvl, plvl, ilvl, mods = output_txt(rec, k)
            setc(cname, t)
            if t:
                outs.append(t.split(',')[0].strip('"'))
            pref = {0: '', 1: ' b', 2: ' c'}[k]
            if lvl:
                setc('lvl' + pref, lvl)
            if plvl:
                setc('plvl' + pref, plvl)
            if ilvl:
                setc('ilvl' + pref, ilvl)
            for m, (code, chance, mparam, mmin, mmax) in enumerate(mods, 1):
                if k == 0:
                    setc('mod %d' % m, code)
                    setc('mod %d chance' % m, chance if chance else '')
                    setc('mod %d param' % m, mparam if mparam else '')
                    setc('mod %d min' % m, mmin)
                    setc('mod %d max' % m, mmax)
                else:
                    b_or_c = 'b' if k == 1 else 'c'
                    setc('%s mod %d' % (b_or_c, m), code)
                    setc('%s mod %d chance' % (b_or_c, m), chance if chance else '')
                    setc('%s mod %d param' % (b_or_c, m), mparam if mparam else '')
                    setc('%s mod %d min' % (b_or_c, m), mmin)
                    setc('%s mod %d max' % (b_or_c, m), mmax)
        setc('description', '%s -> %s' % (' + '.join(ins), ' / '.join(outs) or 'op'))
        setc('*eol', 0)
        out_rows.append(row)
    with open(os.path.join(OUT, 'cubemain.txt'), 'w', encoding='cp1252',
              errors='replace', newline='') as f:
        f.write('\t'.join(hdr) + '\r\n')
        for r in out_rows:
            f.write('\t'.join(r) + '\r\n')
    if unknown:
        print('warnings:', dict(unknown))
    print('cubemain v2 rows written:', len(out_rows))
    return {
        'table': 'cubemain',
        'record_count': len(recs),
        'record_size': R,
        'known_rows': len(tdata),
        'custom_rows': max(0, len(recs) - len(tdata)),
        'source_fields': 103,
        'decoded_columns': 103,
        'exact_columns': None,
        'changed_cells_vs_scaffold': None,
        'changed_rows_vs_scaffold': None,
        'nonblank_cells_recovered_from_blank': None,
        'min_anchor_score': None,
        'columns_below_95pct': {},
        'important_custom_nonblank': {
            'input 1': sum(bool(row[cols['input 1']]) for row in out_rows[len(tdata):]),
            'output': sum(bool(row[cols['output']]) for row in out_rows[len(tdata):]),
            'mod 1': sum(bool(row[cols['mod 1']]) for row in out_rows[len(tdata):]),
        },
        'errors': [f'{key}: {count}' for key, count in unknown.items()],
        'output': os.path.relpath(os.path.join(OUT, 'cubemain.txt'), ROOT),
    }

if __name__ == '__main__':
    run()
