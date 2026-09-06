# -*- coding: utf-8 -*-
"""Rosetta decompiler for D2 1.10 excel .bin files.

The mod's MPQ ships vanilla 1.10 txt files ("decoy") plus the real mod data as
compiled bins (u32 count + fixed-size records, strings inline, calc expressions
as offsets into *code.bin blobs). Since most vanilla rows survive inside the mod
bins, we can *derive* each file's record layout by voting: for every txt column,
find the (offset, type) whose decoded values best match the vanilla txt values
across aligned rows. The derived layout then decompiles every record, including
the mod's additions.
"""
import struct, csv, os, collections

XL = r'C:\Project2\nez109\extracted\data\global\excel'

def read_txt(name):
    p = os.path.join(XL, name + '.txt')
    with open(p, encoding='cp1252', errors='replace', newline='') as f:
        rows = [r for r in csv.reader(f, delimiter='\t')]
    hdr = [c.strip() for c in rows[0]]
    data = [r + [''] * (len(hdr) - len(r)) for r in rows[1:] if any(c.strip() for c in r)]
    return hdr, data

def read_bin(name):
    p = os.path.join(XL, name + '.bin')
    raw = open(p, 'rb').read()
    count = struct.unpack('<I', raw[:4])[0]
    R = (len(raw) - 4) // count
    assert 4 + R * count == len(raw), name
    recs = [raw[4 + i * R:4 + (i + 1) * R] for i in range(count)]
    return recs, R

BIN_SOURCE = {}  # txt name -> bin name override (e.g. split-compiled files)

def zstr(buf, off, maxlen=64):
    end = buf.find(b'\x00', off, off + maxlen)
    if end < 0:
        return None
    try:
        return buf[off:end].decode('cp1252')
    except UnicodeDecodeError:
        return None

def fourcc(buf, off):
    b = buf[off:off + 4]
    s = b.rstrip(b'\x00 ')
    if not s:
        return ''
    try:
        t = s.decode('ascii')
    except UnicodeDecodeError:
        return None
    return t if all(32 < ord(c) < 127 for c in t) else None

# ---- column value parsing from txt ----
def txt_int(v):
    v = v.strip()
    if v == '':
        return 0
    try:
        return int(v)
    except ValueError:
        return None

# ---- candidate scoring ----
INT_TYPES = [('u8', 1), ('u16', 2), ('u32', 4), ('i32', 4), ('i16', 2), ('i8', 1)]

def read_int(rec, off, typ):
    if typ == 'u8':
        return rec[off]
    if typ == 'i8':
        v = rec[off]
        return v - 256 if v >= 128 else v
    if typ == 'u16':
        return struct.unpack_from('<H', rec, off)[0]
    if typ == 'i16':
        return struct.unpack_from('<h', rec, off)[0]
    if typ == 'u32':
        return struct.unpack_from('<I', rec, off)[0]
    if typ == 'i32':
        return struct.unpack_from('<i', rec, off)[0]

D2R_BASE = r'C:\Project2\nez109\vanilla\D2R-Excel-main\base'

def read_d2r_txt(name):
    p = os.path.join(D2R_BASE, name + '.txt')
    if not os.path.exists(p):
        return None, None
    with open(p, encoding='cp1252', errors='replace', newline='') as f:
        rows = [r for r in csv.reader(f, delimiter='\t')]
    hdr = [c.strip() for c in rows[0]]
    data = [r + [''] * (len(hdr) - len(r)) for r in rows[1:] if any(c.strip() for c in r)]
    return hdr, data

def bijection_score(tvals, brecs, R):
    """Find (off, typ) where the bin value is a function of the txt value:
    identical txt strings always map to one bin value, distinct txt strings to
    distinct bin values. Returns (score, spec, mapping)."""
    groups = collections.defaultdict(list)
    for i, tv in enumerate(tvals):
        groups[tv.lower()].append(i)
    if len(groups) < 3:
        return (0, None, None)
    best = (0, None, None)
    for typ, size in (('u16', 2), ('u32', 4), ('i32', 4), ('u8', 1)):
        for off in range(0, R - size + 1):
            vals = []
            try:
                for rec in brecs:
                    vals.append(read_int(rec, off, typ))
            except struct.error:
                continue
            fwd = {}
            ok = 0
            used = {}
            good = True
            for tv, idxs in groups.items():
                vs = {vals[i] for i in idxs}
                if len(vs) != 1:
                    continue
                v = vs.pop()
                if v in used and used[v] != tv:
                    continue
                used[v] = tv
                fwd[tv] = v
                ok += len(idxs)
            if ok > best[0]:
                best = (ok, (typ, off), fwd)
    return best

def derive_layout(name, key_col=None, sample=500, verbose=True,
                  align=None, string_cols=(), skip_cols=(), calc_cols=(),
                  ref_cols=(), code_blob=None, decoy='mod', bin_name=None):
    """Returns (layout, alignment) where layout maps column -> spec dict."""
    if decoy == 'd2r':
        hdr, tdata = read_d2r_txt(name)
        if hdr is None:
            raise FileNotFoundError('no d2r reference for %s' % name)
    else:
        hdr, tdata = read_txt(name)
    recs, R = read_bin(bin_name or name)
    hl = [h.lower() for h in hdr]

    # ---------- alignment ----------
    if align is None and key_col is not None:
        ki = hl.index(key_col.lower())
        keyvals = [r[ki].strip() for r in tdata]
        uniq = {v for v, n in collections.Counter(k.lower() for k in keyvals if k).items() if n == 1}
        best = None
        is4 = all(len(k) <= 4 for k in keyvals if k)
        for off in range(0, R - 3):
            hits = {}
            for ri, rec in enumerate(recs):
                v = fourcc(rec, off) if is4 else zstr(rec, off)
                if v:
                    vl = v.lower()
                    if vl in uniq and vl not in hits:
                        hits[vl] = ri
            if best is None or len(hits) > len(best[1]):
                best = (off, hits)
                if len(hits) >= len(uniq) * 0.98:
                    break
        off, hits = best
        align = {}
        for ti, r in enumerate(tdata):
            kv = r[ki].strip().lower()
            if kv in hits:
                align[ti] = hits[kv]
        if verbose:
            print('  key %r at offset %d: aligned %d/%d vanilla rows' %
                  (key_col, off, len(align), len(tdata)))
    elif align is None:
        # identity alignment; bins drop 'Expansion' separator rows
        keep = [ti for ti, r in enumerate(tdata)
                if (r[0] if r else '').strip().lower() != 'expansion']
        align = {}
        for bi, ti in enumerate(keep):
            if bi >= len(recs):
                break
            align[ti] = bi

    pairs = list(align.items())[:sample]

    # secondary reference: vanilla D2R values keyed by key_col (or by index)
    d2r_by_key = {}
    d2r_by_index = {}
    d2r_hl = []
    dhdr, ddata = read_d2r_txt(name)
    if dhdr:
        d2r_hl = [h.lower() for h in dhdr]
        if key_col is not None and key_col.lower() in d2r_hl:
            dki = d2r_hl.index(key_col.lower())
            for r in ddata:
                d2r_by_key.setdefault(r[dki].strip().lower(), r)
        elif key_col is None:
            d2r_by_index = {i: r for i, r in enumerate(ddata)}

    def vote_int(vals_recs):
        known = [(iv, rec) for iv, rec in vals_recs if iv is not None]
        if not known:
            return 0, None, 0
        distinct = {iv for iv, _ in known}
        best = (0, None)
        for typ, size in INT_TYPES:
            for off in range(0, R - size + 1):
                ok = 0
                for iv, rec in known:
                    if read_int(rec, off, typ) == iv:
                        ok += 1
                if ok > best[0]:
                    best = (ok, (typ, off))
                    if ok == len(known):
                        break
            if best[0] == len(known):
                break
        if distinct <= {0, 1} and best[0] < len(known):
            for off in range(0, R):
                for bit in range(8):
                    ok = sum(1 for iv, rec in known if ((rec[off] >> bit) & 1) == iv)
                    if ok > best[0]:
                        best = (ok, ('bit', off, bit))
        return best[0], best[1], len(known)

    def vote_string(tvals, brecs, is4):
        n_nonempty = sum(1 for v in tvals if v != '')
        best = (0, None)
        for off in range(0, R - 3):
            ok = ok_ne = 0
            for tv, rec in zip(tvals, brecs):
                rv = fourcc(rec, off) if is4 else zstr(rec, off)
                if tv == '':
                    if rv == '' or rv is None:
                        ok += 1
                elif rv is not None and rv.lower() == tv.lower():
                    ok += 1
                    ok_ne += 1
            # a string column must match on real values, not just empties
            if n_nonempty and ok_ne < n_nonempty * 0.6:
                continue
            if ok > best[0]:
                best = (ok, ('code4' if is4 else 'str', off))
                if ok == len(tvals):
                    break
        return best

    layout = {}
    ki_txt = hl.index(key_col.lower()) if key_col else None
    for ci, col in enumerate(hdr):
        cl = col.lower()
        if not col or col.startswith('*') or cl in (c.lower() for c in skip_cols):
            continue
        tvals = [tdata[ti][ci].strip() for ti, _ in pairs]
        brecs = [recs[bi] for _, bi in pairs]
        nonempty = [v for v in tvals if v != '']
        if cl in (c.lower() for c in calc_cols):
            layout[col] = {'type': 'calc'}
            continue
        is_ref = cl in (c.lower() for c in ref_cols)
        stringish = nonempty and all(txt_int(v) is None for v in nonempty)
        if is_ref or stringish:
            spec = None
            if not is_ref:
                is4 = all(len(v) <= 4 for v in nonempty)
                score, sp = vote_string(tvals, brecs, is4)
                if sp and score >= len(pairs) * 0.90:
                    spec = {'type': sp[0], 'off': sp[1], 'score': score / len(pairs)}
            if spec is None and (is_ref or stringish):
                ok, sp, fwd = bijection_score(tvals, brecs, R)
                if sp and ok >= len(pairs) * 0.80:
                    spec = {'type': 'ref-' + sp[0], 'off': sp[1],
                            'score': ok / len(pairs), 'map': fwd}
            layout[col] = spec or {'type': 'MISS', 'score': 0}
            continue
        ivals = [txt_int(v) for v in tvals]
        if not any(iv is not None for iv in ivals):
            layout[col] = {'type': 'EMPTY'}
            continue
        score, sp, n = vote_int(list(zip(ivals, brecs)))
        src = 'decoy'
        if sp is None or score < n * 0.90:
            # secondary: vote with D2R vanilla values
            dvals = None
            if (d2r_by_key or d2r_by_index) and cl in d2r_hl:
                dci = d2r_hl.index(cl)
                dvals = []
                for ti, _ in pairs:
                    if d2r_by_key and ki_txt is not None:
                        dr = d2r_by_key.get(tdata[ti][ki_txt].strip().lower())
                    else:
                        dr = d2r_by_index.get(ti)
                    dvals.append(txt_int(dr[dci]) if dr and dci < len(dr) else None)
                s2, sp2, n2 = vote_int(list(zip(dvals, brecs)))
                if n2 and sp2 and s2 / n2 > (score / n if n else 0):
                    score, sp, n, src = s2, sp2, n2, 'd2r'
        numeric = sum(1 for v in nonempty if txt_int(v) is not None) >= len(nonempty) * 0.9 if nonempty else True
        if (sp is None or score < n * 0.75) and not numeric:
            ok, sp3, fwd = bijection_score(tvals, brecs, R)
            if sp3 and ok >= len(pairs) * 0.85:
                layout[col] = {'type': 'ref-' + sp3[0], 'off': sp3[1],
                               'score': ok / len(pairs), 'map': fwd}
                continue
        if sp and score >= n * 0.75:
            d = {'type': sp[0], 'off': sp[1], 'score': score / n, 'src': src}
            if sp[0] == 'bit':
                d['bit'] = sp[2]
            layout[col] = d
        elif sp and score >= n * 0.50:
            d = {'type': sp[0], 'off': sp[1], 'score': score / n, 'src': src + '-weak'}
            if sp[0] == 'bit':
                d['bit'] = sp[2]
            layout[col] = d
        else:
            layout[col] = {'type': 'MISS', 'score': (score / n) if n else 0, 'best': sp}
    # resolve ref columns that collided on the same offset (e.g. dropsound vs
    # usesound): keep the first, re-vote the second excluding claimed offsets
    claimed = {}
    for ci, col in enumerate(hdr):
        s = layout.get(col)
        if not s or not s['type'].startswith('ref-'):
            continue
        key = s['off']
        if key not in claimed:
            claimed[key] = col
            continue
        tvals = [tdata[ti][ci].strip() for ti, _ in pairs]
        brecs = [recs[bi] for _, bi in pairs]
        groups = collections.defaultdict(list)
        for i, tv in enumerate(tvals):
            groups[tv.lower()].append(i)
        best = (0, None, None)
        for typ, size in (('u16', 2), ('u32', 4), ('u8', 1)):
            for off in range(0, R - size + 1):
                if off == key:
                    continue
                vals = [read_int(rec, off, typ) for rec in brecs]
                fwd, used, ok = {}, {}, 0
                for tv, idxs in groups.items():
                    vs = {vals[i] for i in idxs}
                    if len(vs) != 1:
                        continue
                    v = vs.pop()
                    if v in used and used[v] != tv:
                        continue
                    used[v] = tv
                    fwd[tv] = v
                    ok += len(idxs)
                if ok > best[0]:
                    best = (ok, (typ, off), fwd)
        if best[1] and best[0] >= len(pairs) * 0.80:
            layout[col] = {'type': 'ref-' + best[1][0], 'off': best[1][1],
                           'score': best[0] / len(pairs), 'map': best[2],
                           'dedup': True}
    if verbose:
        miss = [c for c, s in layout.items() if s['type'] == 'MISS']
        low = [(c, round(s.get('score', 1), 2)) for c, s in layout.items()
               if s.get('score', 1) < 0.95 and s['type'] not in ('MISS', 'EMPTY', 'calc')]
        print('  layout: %d cols, %d MISS %s' % (len(layout), len(miss), miss[:12]))
        if low:
            print('  low-confidence:', low[:12])
    return layout, align, (hdr, tdata, recs, R)
