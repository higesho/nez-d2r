# -*- coding: utf-8 -*-
"""Drive the Rosetta bin decompiler: derive layouts, build reference tables,
emit decompiled txt files to extracted/decompiled/."""
import sys, os, json, struct, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bindec import (derive_layout, read_txt, read_bin, read_int, zstr, fourcc,
                    txt_int)

OUTDIR = r'C:\Project2\nez109\extracted\decompiled'
LAYOUTDIR = r'C:\Project2\nez109\tools\layouts'

# file -> config
# key: alignment column (string/fourcc inline); key None => align by row index
# skip: columns not stored in bin (emit decoy value / ident pattern)
# pin: manually determined (type, offset)
# ident: {col: prefix} names to synthesize for mod-added rows
ITEM_PINS = {'cost': ('u32', 224)}
FILES = {
    'itemstatcost': {'key': None, 'skip': ('stat',), 'ident': {'stat': 'nez_stat'}},
    'states':       {'key': None, 'skip': ('state',), 'ident': {'state': 'nez_state'}},
    'overlay':      {'key': 'filename', 'skip': ('overlay',),
                     'ident': {'overlay': 'nez_ovl'}},
    'itemtypes': {'key': 'code', 'skip': ('itemtype',),
                  'ident': {'itemtype': 'nez_type'}},
    'misc':    {'key': 'code', 'skip': ('name',),
                'pin': dict(ITEM_PINS, levelreq=('u8', 319), rarity=('u8', 252)),
                'ident': {'name': 'nez_item'}},
    'weapons': {'key': 'code', 'skip': ('name', 'openbetagfx', 'special'),
                'pin': dict(ITEM_PINS), 'ident': {'name': 'nez_item'}},
    'armor':   {'key': 'code', 'skip': ('name', 'openbetagfx'),
                'pin': dict(ITEM_PINS), 'ident': {'name': 'nez_item'}},
}

def pinned_layout(layout, pin):
    for col, spec in (pin or {}).items():
        for k in list(layout):
            if k.lower() == col.lower():
                layout[k] = {'type': spec[0], 'off': spec[1], 'score': -1, 'src': 'pin'}
    return layout

def derive(name, cfg, verbose=True):
    calc_names = [c for c in ()]
    layout, align, ctx = derive_layout(
        name, key_col=cfg.get('key'), skip_cols=cfg.get('skip', ()),
        calc_cols=cfg.get('calccols', ()), ref_cols=cfg.get('ref', ()),
        verbose=verbose, decoy=cfg.get('decoy', 'mod'))
    pinned_layout(layout, cfg.get('pin'))
    return layout, align, ctx

def blank_style(hdr, tdata):
    """Per column: True if vanilla writes '' (not '0') for zero/absent values."""
    style = {}
    for ci, col in enumerate(hdr):
        blanks = zeros = 0
        for r in tdata:
            v = r[ci].strip()
            if v == '':
                blanks += 1
            elif v == '0':
                zeros += 1
        style[col] = blanks >= zeros
    return style

def emit(name, cfg, layout, align, ctx, resolvers=None, calc_env=None,
         alt_recs=None):
    """Decompile all bin records to a txt in decoy column order."""
    hdr, tdata, recs, R = ctx
    hl = [h.lower() for h in hdr]
    style = blank_style(hdr, tdata)
    inv_align = {bi: ti for ti, bi in align.items()}
    resolvers = resolvers or {}
    ident = {k.lower(): v for k, v in (cfg.get('ident') or {}).items()}
    rows_out = []
    unresolved = collections.Counter()
    for bi, base_rec in enumerate(recs):
        ti = inv_align.get(bi)
        row = []
        for ci, col in enumerate(hdr):
            _spec = layout.get(col)
            if _spec and _spec.get('srcbin') and alt_recs:
                rec = alt_recs[_spec['srcbin']][bi]
            else:
                rec = base_rec
            cl = col.lower()
            spec = layout.get(col)
            if spec is not None and spec['type'] == 'calc' and 'off' in spec:
                v = struct.unpack_from('<i', rec, spec['off'])[0]
                if v == -1:
                    row.append('')
                else:
                    got, cerr = calc_env(spec, v) if calc_env else (None, 'no env')
                    if got is None:
                        unresolved[col] += 1
                        row.append('')
                    else:
                        row.append(got)
                continue
            if spec is None or spec['type'] in ('MISS', 'EMPTY', 'calc'):
                # not derivable: keep decoy value for vanilla rows
                if ti is not None:
                    row.append(tdata[ti][ci].strip())
                elif cl in ident:
                    row.append('%s%d' % (ident[cl], bi))
                else:
                    row.append('')
                continue
            t = spec['type']
            off = spec.get('off', 0)
            if t in ('str', 'code4'):
                v = fourcc(rec, off) if t == 'code4' else zstr(rec, off)
                row.append(v or '')
            elif t == 'bit':
                v = (rec[off] >> spec['bit']) & 1
                row.append('' if (v == 0 and style[col]) else str(v))
            elif t.startswith('ref-'):
                v = read_int(rec, off, t[4:])
                res = resolvers.get(cl)
                inv = spec.get('inv')
                if inv is None:
                    inv = {num: s for s, num in spec.get('map', {}).items()}
                    spec['inv'] = inv
                if v in inv:
                    row.append(inv[v])
                elif v == SENTINELS.get(t[4:]):
                    row.append('')
                elif res:
                    s = res(v)
                    if s is None:
                        unresolved[col] += 1
                        s = ''
                    row.append(s)
                else:
                    # unknown reference value
                    if ti is not None:
                        row.append(tdata[ti][ci].strip())
                    else:
                        unresolved[col] += 1
                        row.append('')
            else:
                v = read_int(rec, off, t)
                row.append('' if (v == 0 and style[col]) else str(v))
        rows_out.append(row)
    os.makedirs(OUTDIR, exist_ok=True)
    with open(os.path.join(OUTDIR, name + '.txt'), 'w', encoding='cp1252',
              errors='replace', newline='') as f:
        f.write('\t'.join(hdr) + '\r\n')
        for row in rows_out:
            f.write('\t'.join(row) + '\r\n')
    if unresolved:
        print('  emit %s: unresolved refs %s' % (name, dict(unresolved.most_common(8))))
    return rows_out

def save_layout(name, layout):
    os.makedirs(LAYOUTDIR, exist_ok=True)
    slim = {c: {k: v for k, v in s.items() if k not in ('map', 'inv')}
            for c, s in layout.items()}
    with open(os.path.join(LAYOUTDIR, name + '.json'), 'w', encoding='utf-8') as f:
        json.dump(slim, f, indent=1)

# ---------------------------------------------------------------- resolvers
class Ref:
    """Global reference tables built during Phase A."""
    def __init__(self):
        self.tables = {}   # name -> list index -> identifier string
    def table_resolver(self, tname):
        def res(v):
            t = self.tables.get(tname)
            if t is None:
                return None
            return t[v] if 0 <= v < len(t) else None
        return res

def ident_column(name, cfg, layout, align, ctx, col, prefix,
                 positional_first=False):
    """List: bin index -> identifier. Priority: inline string from the bin,
    then the key-aligned decoy value, then the decoy row at the same POSITION
    (legacy references are positional), then a synthesized name.
    positional_first: identity follows row position outright (files whose key
    column is non-unique, e.g. overlay filenames)."""
    hdr, tdata, recs, R = ctx
    hl = [h.lower() for h in hdr]
    ci = hl.index(col.lower())
    inv_align = {bi: ti for ti, bi in align.items()}
    if positional_first:
        pos = [ti for ti, r in enumerate(tdata)
               if (r[0] if r else '').strip().lower() != 'expansion']
        out = []
        for bi in range(len(recs)):
            if bi < len(pos):
                out.append(tdata[pos[bi]][ci].strip())
            else:
                out.append('%s%d' % (prefix, bi))
        return out
    # positional map skipping 'Expansion' separator rows (bins drop them)
    pos = [ti for ti, r in enumerate(tdata)
           if (r[0] if r else '').strip().lower() != 'expansion']
    out = []
    for bi, rec in enumerate(recs):
        ti = inv_align.get(bi)
        v = None
        spec = layout.get(hdr[ci])
        if spec and spec['type'] in ('str', 'code4'):
            v = fourcc(rec, spec['off']) if spec['type'] == 'code4' else zstr(rec, spec['off'])
        if not v and ti is not None:
            v = tdata[ti][ci].strip()
        if not v and bi < len(pos):
            v = tdata[pos[bi]][ci].strip()  # may legitimately stay empty
        if v:
            out.append(v)
        elif bi < len(pos) or (spec and spec['type'] in ('str', 'code4')):
            out.append('')
        else:
            out.append('%s%d' % (prefix, bi))
    return out

def build_tbl_maps():
    """id -> key. Verified scheme: string.tbl idx + 0, patchstring idx + 10000,
    expansionstring idx + 20000 (bases confirmed against namestr@244)."""
    from tbl2json import parse_tbl
    base_dir = r'C:\Project2\nez109\extracted\data\local\LNG\ENG'
    tables = [('string.tbl', 0), ('expansionstring.tbl', 20000),
              ('patchstring.tbl', 10000)]
    id2key = {}
    key2id = {}
    for fn, base in tables:
        for idx, key, val in parse_tbl(os.path.join(base_dir, fn)):
            id2key[base + idx] = key
    for fn, base in tables:
        for idx, key, val in parse_tbl(os.path.join(base_dir, fn)):
            key2id[key.lower()] = base + idx
    return id2key, key2id

_WHERE = None
def tbl_where():
    global _WHERE
    if _WHERE is None:
        from tbl2json import parse_tbl
        base_dir = r'C:\Project2\nez109\extracted\data\local\LNG\ENG'
        _WHERE = {}
        for fn, base in [('string.tbl', 0), ('expansionstring.tbl', 20000),
                         ('patchstring.tbl', 10000)]:
            for idx, key, val in parse_tbl(os.path.join(base_dir, fn)):
                _WHERE.setdefault(key.lower(), set()).add(base + idx)
    return _WHERE

def pin_tbl_ref(col, ctx, align):
    """Locate a column holding tbl string ids (u16) by matching decoy keys."""
    hdr, tdata, recs, R = ctx
    hl = [h.lower() for h in hdr]
    if col.lower() not in hl:
        return None
    ci = hl.index(col.lower())
    where = tbl_where()
    pairs = []
    for ti, bi in align.items():
        key = tdata[ti][ci].strip().lower()
        if key and key in where:
            pairs.append((where[key], recs[bi]))
    if len(pairs) < 4:
        return None
    best = (0, None)
    for off in range(R - 1):
        ok = 0
        for ids, rec in pairs:
            if struct.unpack_from('<H', rec, off)[0] in ids:
                ok += 1
        if ok > best[0]:
            best = (ok, off)
    score, off = best
    if off is not None and score >= len(pairs) * 0.55:
        return {'type': 'ref-u16', 'off': off, 'score': score / len(pairs),
                'src': 'tblprobe', 'map': {}}
    return None

def phase_a():
    ref = Ref()
    results = {}
    for name in ['itemstatcost', 'states', 'itemtypes', 'overlay']:
        cfg = FILES[name]
        print('=== derive %s ===' % name)
        layout, align, ctx = derive(name, cfg)
        save_layout(name, layout)
        results[name] = (layout, align, ctx)
    ref.tables['itemstatcost'] = ident_column('itemstatcost', FILES['itemstatcost'],
                                              *results['itemstatcost'], 'stat', 'nez_stat')
    ref.tables['states'] = ident_column('states', FILES['states'],
                                        *results['states'], 'state', 'nez_state')
    ref.tables['itemtypes'] = ident_column('itemtypes', FILES['itemtypes'],
                                           *results['itemtypes'], 'code', 'nzt')
    ref.tables['overlay'] = ident_column('overlay', FILES['overlay'],
                                         *results['overlay'], 'overlay', 'nez_ovl')
    # sounds: mod bin row count == decoy row count -> decoy order is authoritative
    shdr, sdata = read_txt('sounds')
    shl = [h.lower() for h in shdr]
    si = shl.index('sound')
    ref.tables['sounds'] = [r[si].strip() for r in sdata]
    ehdr, edata = read_txt('events')
    ref.tables['events'] = [r[0].strip() for r in edata]
    # storepage codes from D2R base file (order matches legacy)
    from bindec import read_d2r_txt
    phdr, pdata = read_d2r_txt('storepage')
    if phdr:
        pl = [h.lower() for h in phdr]
        pi = pl.index('code')
        ref.tables['storepage'] = [r[pi].strip() for r in pdata]
    id2key, key2id = build_tbl_maps()
    ref.tables['tblkeys'] = id2key
    def tbl_res(v):
        if v in (0xFFFF, 0xFFFFFFFF):
            return ''
        return id2key.get(v)
    ref.tbl_res = tbl_res
    return ref, results

RESOLVER_WIRING = {
    'misc': {'type': 'itemtypes', 'type2': 'itemtypes',
             'dropsound': 'sounds', 'usesound': 'sounds',
             'state': 'states', 'cstate1': 'states', 'cstate2': 'states',
             'stat1': 'itemstatcost', 'stat2': 'itemstatcost', 'stat3': 'itemstatcost',
             'spelldescstr': '@tbl', 'namestr': '@tbl'},
    'itemtypes': {'equiv1': 'itemtypes', 'equiv2': 'itemtypes',
                  'quiver': 'itemtypes', 'shoots': 'itemtypes',
                  'storepage': 'storepage'},
    'itemstatcost': {'maxstat': 'itemstatcost', 'descstrpos': '@tbl',
                     'descstrneg': '@tbl', 'descstr2': '@tbl',
                     'dgrpstrpos': '@tbl', 'dgrpstrneg': '@tbl',
                     'dgrpstr2': '@tbl', 'op stat1': 'itemstatcost',
                     'op stat2': 'itemstatcost', 'op stat3': 'itemstatcost',
                     'itemevent1': 'events', 'itemevent2': 'events'},
    'states': {'overlay1': 'overlay', 'overlay2': 'overlay',
               'overlay3': 'overlay', 'overlay4': 'overlay',
               'castoverlay': 'overlay', 'removerlay': 'overlay',
               'onsound': 'sounds', 'offsound': 'sounds',
               'stat': 'itemstatcost'},
    'overlay': {},
}
RESOLVER_WIRING['weapons'] = dict(RESOLVER_WIRING['misc'])
RESOLVER_WIRING['armor'] = dict(RESOLVER_WIRING['misc'])

def merge_item_layouts(layouts):
    """weapons/armor/misc share one record struct; adopt each column's
    best-scoring spec across the three."""
    best = {}
    for L in layouts:
        for col, spec in L.items():
            cl = col.lower()
            sc = spec.get('score', 0) if spec['type'] not in ('MISS', 'EMPTY') else -1
            if cl not in best or sc > best[cl][1]:
                best[cl] = (spec, sc)
    for L in layouts:
        for col in list(L):
            cl = col.lower()
            spec, sc = best[cl]
            cur = L[col]
            cur_sc = cur.get('score', 0) if cur['type'] not in ('MISS', 'EMPTY') else -1
            if sc > cur_sc:
                L[col] = dict(spec)
    return layouts

def vote_int_concat(specs, col):
    """Combined int vote for one column across several (hdr,tdata,recs,align)."""
    from bindec import INT_TYPES
    pairs = []
    R = None
    for hdr, tdata, recs, RR, align in specs:
        hl = [h.lower() for h in hdr]
        if col.lower() not in hl:
            continue
        ci = hl.index(col.lower())
        R = RR
        for ti, bi in align.items():
            iv = txt_int(tdata[ti][ci])
            if iv is not None:
                pairs.append((iv, recs[bi]))
    if not pairs:
        return None
    best = (0, None)
    for typ, size in INT_TYPES:
        for off in range(0, R - size + 1):
            ok = sum(1 for iv, rec in pairs if read_int(rec, off, typ) == iv)
            if ok > best[0]:
                best = (ok, (typ, off))
    score, sp = best
    return {'type': sp[0], 'off': sp[1], 'score': score / len(pairs),
            'src': 'concat'} if sp and score >= len(pairs) * 0.5 else None

def wire(ref, name):
    out = {}
    for col, tname in (RESOLVER_WIRING.get(name) or {}).items():
        if tname is None:
            continue
        if tname == '@tbl':
            out[col] = ref.tbl_res
        else:
            out[col] = ref.table_resolver(tname)
    return out

SENTINELS = {'u8': 0xFF, 'u16': 0xFFFF, 'u32': 0xFFFFFFFF, 'i32': -1}

# ------------------------------------------------------------------ calcs
import calcdec
from calcdec import segment_starts, decompile as calc_decompile

CALC_BLOBS = {'skills': 'skillscode.bin', 'skilldesc': 'skilldesccode.bin',
              'missiles': 'misscode.bin', 'weapons': 'itemscode.bin',
              'armor': 'itemscode.bin', 'misc': 'itemscode.bin'}
CALC_VARS = {'skills': calcdec.SKILL_VARS, 'skilldesc': calcdec.SKILL_VARS,
             'missiles': calcdec.MISSILE_VARS, 'weapons': {}, 'armor': {},
             'misc': {}}

def setup_calcs(name, cfg, layout, align, ctx, skill_names):
    """Assign blob-offset record fields to the file's calc columns and rewrite
    their layout specs as {'type':'calc', 'off':..}."""
    import re as _re
    if name not in CALC_BLOBS:
        return
    blob = open(os.path.join(XL_DIR, CALC_BLOBS[name]), 'rb').read()
    hdr, tdata, recs, R = ctx
    hl = [h.lower() for h in hdr]
    starts = segment_starts(blob)
    sset = set(starts)
    calc_cols = [c for c in hdr if c and 'calc' in c.lower() and not c.startswith('*')]
    if not calc_cols:
        return
    offcols = []
    for off in range(0, R - 3):
        vals = [struct.unpack_from('<i', rec, off)[0] for rec in recs]
        nz = [v for v in vals if v not in (-1, 0)]
        if all(v == -1 or v in sset for v in vals) and (len(set(nz)) >= 2 or
                (len(set(nz)) >= 1 and len(calc_cols) <= 8)):
            offcols.append(off)
    calcdec.VARS = dict(CALC_VARS.get(name, {}))
    names = {'skill': skill_names}
    def norm(s):
        return _re.sub(r"[\s()]+", '', s).lower()
    n = min(len(tdata), len(recs))
    inv_align = dict(align)
    cache = {}
    def dec(off, ti):
        bi = inv_align.get(ti)
        if bi is None:
            return None
        if (off, ti) not in cache:
            v = struct.unpack_from('<i', recs[bi], off)[0]
            cache[(off, ti)] = None if v == -1 else calc_decompile(blob, v, names)[0]
        return cache[(off, ti)]
    assigned = {}
    used = set()
    scored = []
    for col in calc_cols:
        ci = hl.index(col.lower())
        best = (0, None)
        for off in offcols:
            s = 0
            for ti in range(min(len(tdata), n)):
                want = tdata[ti][ci].strip()
                if want:
                    got = dec(off, ti)
                    if got and norm(want) == norm(got):
                        s += 1
            if s > best[0]:
                best = (s, off)
        scored.append((best[0], col, best[1]))
    # assign by descending confidence, then leftover columns to leftover offsets in order
    for s, col, off in sorted(scored, reverse=True):
        if s > 0 and off is not None and off not in used:
            assigned[col] = off
            used.add(off)
    rest_cols = [c for c in calc_cols if c not in assigned]
    rest_offs = [o for o in offcols if o not in used]
    for col, off in zip(rest_cols, rest_offs):
        assigned[col] = off
    for col, off in assigned.items():
        layout[col] = {'type': 'calc', 'off': off, 'blobfile': CALC_BLOBS[name]}
    print('  calc columns assigned: %d/%d (offset fields found: %d)' %
          (len(assigned), len(calc_cols), len(offcols)))

XL_DIR = r'C:\Project2\nez109\extracted\data\global\excel'

def canonicalize_refs(name, layout, ctx, align, ref):
    """Fix off-by-one/width ambiguity in learned ref columns: among the
    (type, offset) variants that reproduce the vanilla txt<->bin mapping
    equally well, prefer the one whose values stay inside the target table
    for EVERY record (mod rows included)."""
    hdr, tdata, recs, R = ctx
    hl = [h.lower() for h in hdr]
    wiring = RESOLVER_WIRING.get(name) or {}
    pairs = list(align.items())
    for col, spec in layout.items():
        if not spec['type'].startswith('ref-'):
            continue
        tname = wiring.get(col.lower())
        if not tname or tname == '@tbl':
            continue
        size = len(ref.tables.get(tname, ())) or 65536
        t0, off0 = spec['type'][4:], spec['off']
        ci = hl.index(col.lower())

        def variant_score(t, off):
            sz = 1 if t.endswith('8') else (2 if t.endswith('16') else 4)
            if off < 0 or off + sz > R:
                return None
            groups = collections.defaultdict(set)
            for ti, bi in pairs:
                groups[tdata[ti][ci].strip().lower()].add(read_int(recs[bi], off, t))
            fwd, used, ok = {}, {}, 0
            for tv, vs in groups.items():
                if len(vs) != 1:
                    continue
                v = vs.pop()
                if v in used and used[v] != tv:
                    continue
                used[v] = tv
                fwd[tv] = v
            for ti, bi in pairs:
                tv = tdata[ti][ci].strip().lower()
                if fwd.get(tv) == read_int(recs[bi], off, t):
                    ok += 1
            sent = SENTINELS[t]
            bad = sum(1 for rec in recs
                      if read_int(rec, off, t) != sent and read_int(rec, off, t) >= size)
            return ok, bad, fwd

        base = variant_score(t0, off0)
        if base is None:
            continue
        cands = [(base[1], 0, t0, off0, base[2], base[0])]
        for t, off in [('u8', off0), ('u8', off0 + 1), ('u16', off0 + 1),
                       ('u16', off0 - 1), ('u16', off0)]:
            if (t, off) == (t0, off0):
                continue
            r = variant_score(t, off)
            if r and r[0] >= base[0]:
                cands.append((r[1], 1, t, off, r[2], r[0]))
        cands.sort(key=lambda x: (x[0], x[1]))
        bad, _, t, off, fwd, ok = cands[0]
        if (t, off) != (t0, off0):
            spec['type'] = 'ref-' + t
            spec['off'] = off
            spec['map'] = fwd
            spec.pop('inv', None)
            spec['canon'] = True
            print('    canon %s.%s -> %s@%d (in-range bad=%d)' % (name, col, t, off, bad))

if __name__ == '__main__':
    ref, results = phase_a()
    # derive the item trio, merge their shared-struct layouts, patch weak cols
    trio = {}
    for name in ['weapons', 'armor', 'misc']:
        print('=== derive %s ===' % name)
        trio[name] = derive(name, FILES[name])
    merge_item_layouts([trio[n][0] for n in trio])
    specs = [(t[2][0], t[2][1], t[2][2], t[2][3], t[1]) for t in trio.values()]
    for col in ['StrBonus', 'DexBonus', 'reqstr', 'reqdex', '2handmindam',
                '2handmaxdam', 'block', 'maxstack']:
        s = vote_int_concat(specs, col)
        if s:
            for name in trio:
                for k in trio[name][0]:
                    if k.lower() == col.lower():
                        old = trio[name][0][k]
                        old_sc = old.get('score', 0) if old['type'] not in ('MISS', 'EMPTY') else -1
                        if s['score'] > old_sc:
                            trio[name][0][k] = dict(s)
            print('  concat-vote %-12s -> %s@%d score=%.2f' %
                  (col, s['type'], s['off'], s['score']))
    # pin tbl-string reference columns found by direct probing
    for name in trio:
        layout, align, ctx = trio[name]
        for col in ['namestr', 'spelldescstr']:
            s = pin_tbl_ref(col, ctx, align)
            if s:
                for k in layout:
                    if k.lower() == col:
                        layout[k] = s
                print('  %s: pinned %s -> u16@%d (%.2f)' % (name, col, s['off'], s['score']))
    la, al, cx = results['itemstatcost']
    for col in ['descstrpos', 'descstrneg', 'descstr2', 'dgrpstrpos',
                'dgrpstrneg', 'dgrpstr2']:
        s = pin_tbl_ref(col, cx, al)
        if s:
            for k in la:
                if k.lower() == col:
                    la[k] = s
            print('  itemstatcost: pinned %s -> u16@%d (%.2f)' % (col, s['off'], s['score']))

    for name in ['itemstatcost', 'states', 'overlay', 'itemtypes']:
        print('=== emit %s ===' % name)
        layout, align, ctx = results[name]
        canonicalize_refs(name, layout, ctx, align, ref)
        emit(name, FILES[name], layout, align, ctx, resolvers=wire(ref, name))
    for name in ['weapons', 'armor', 'misc']:
        print('=== emit %s ===' % name)
        layout, align, ctx = trio[name]
        canonicalize_refs(name, layout, ctx, align, ref)
        save_layout(name, layout)
        emit(name, FILES[name], layout, align, ctx, resolvers=wire(ref, name))
