# -*- coding: utf-8 -*-
"""Build the D2R port of Nezeramontias into build/nez/nez.mpq/.

- Excel txts: copy from extracted mod data with column remaps for D2R.
- Strings: merge mod tbl strings over vanilla D2R string jsons.
- Graphics/maps/animdata: copy as-is (legacy-mode assets).
"""
import csv, json, os, shutil, sys, io

ROOT = r'C:\Project2\nez109'
EXT = os.path.join(ROOT, 'extracted')
VAN_XL = os.path.join(ROOT, 'vanilla', 'D2R-Excel-main', 'base')
VAN_STR = os.path.join(ROOT, 'vanilla', 'D2R-main')
VAN_STR_LEG = os.path.join(ROOT, 'vanilla', 'D2R-Regacy-main')
OUT = os.path.join(ROOT, 'build', 'nez', 'nez.mpq')

# primary source: bins decompiled back to txt (the real mod data);
# DECOY_ONLY files fall back to the vanilla 1.10 txts shipped in the mpq
DEC_XL = os.path.join(EXT, 'decompiled')
DECOY_XL = os.path.join(EXT, 'data', 'global', 'excel')
DECOY_ONLY = {'experience.txt', 'monlvl.txt', 'monpreset.txt', 'inventory.txt',
              'automap.txt'}
MOD_XL = DEC_XL

def source_path(fn):
    p = os.path.join(DEC_XL, fn)
    if fn.lower() not in DECOY_ONLY and os.path.exists(p):
        return p
    return os.path.join(DECOY_XL, fn)

def read_tsv(path):
    with open(path, encoding='cp1252', errors='replace', newline='') as f:
        return [row for row in csv.reader(f, delimiter='\t')]

def write_tsv(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='cp1252', errors='replace', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\r\n', quoting=csv.QUOTE_NONE, quotechar=None)
        for row in rows:
            w.writerow(row)

def colmap(header):
    return {h.strip().lower(): i for i, h in enumerate(header)}

def rename_cols(rows, renames):
    """renames: {oldlower: NewName}"""
    hdr = rows[0]
    for i, h in enumerate(hdr):
        key = h.strip().lower()
        if key in renames:
            hdr[i] = renames[key]
    return rows

def add_col(rows, name, valuefn):
    """valuefn(row_index, row, cm) -> str; row_index is 1-based data row."""
    hdr = rows[0]
    cm = colmap(hdr)
    hdr.append(name)
    for i, row in enumerate(rows[1:], 1):
        while len(row) < len(hdr) - 1:
            row.append('')
        row.append(valuefn(i, row, cm))
    return rows

def pad(rows):
    n = len(rows[0])
    for row in rows[1:]:
        while len(row) < n:
            row.append('')
    return rows

def is_sep(row):
    v = (row[0] if row else '').strip().lower()
    return v in ('expansion', 'elite', 'armor', 'rings', 'null', '*end*  do not remove', 'end')

# ---------------------------------------------------------------- excel
EXCLUDE = {'sounds.txt', 'soundenviron.txt', 'treasureclass.txt', 'uniquetitle.txt'}

def build_excel():
    outdir = os.path.join(OUT, 'data', 'global', 'excel')
    os.makedirs(outdir, exist_ok=True)
    report = []
    ship = {fn.lower() for fn in os.listdir(DEC_XL) if fn.lower().endswith('.txt')}
    for fn in DECOY_ONLY:
        if os.path.exists(os.path.join(DECOY_XL, fn)):
            ship.add(fn.lower())
    for lf in sorted(ship):
        if lf in EXCLUDE:
            report.append('%s: EXCLUDED' % lf)
            continue
        rows = read_tsv(source_path(lf))
        rows = [r for r in rows if r]  # drop empty lines
        fixer = FIXERS.get(lf)
        if fixer:
            rows = fixer(rows)
            report.append('%s: remapped' % lf)
        write_tsv(os.path.join(outdir, lf), pad(rows))
    return report

def fix_monstats(rows):
    ren = {'noshldblock': 'ShieldBlockOverride'}
    for n, d2r in (('1', ''), ('2', 'Champ'), ('3', 'Unique'), ('4', 'Quest')):
        ren['treasureclass%s' % n] = 'TreasureClass%s' % d2r
        ren['treasureclass%s(n)' % n] = 'TreasureClass%s(N)' % d2r
        ren['treasureclass%s(h)' % n] = 'TreasureClass%s(H)' % d2r
    return rename_cols(rows, ren)

def fix_levels(rows):
    ren = {'monlvl1': 'MonLvl', 'monlvl2': 'MonLvl(N)', 'monlvl3': 'MonLvl(H)',
           'monlvl1ex': 'MonLvlEx', 'monlvl2ex': 'MonLvlEx(N)', 'monlvl3ex': 'MonLvlEx(H)'}
    rows = rename_cols(rows, ren)
    van = read_tsv(os.path.join(VAN_XL, 'levels.txt'))
    vcm = colmap(van[0])
    ventry = {}
    for r in van[1:]:
        if len(r) > vcm['levelentry'] and r[vcm['id']].strip():
            ventry[r[vcm['id']].strip()] = r[vcm['levelentry']]
    cm = colmap(rows[0])
    def entry(i, row, cm2):
        lid = row[cm['id']].strip() if len(row) > cm['id'] else ''
        return ventry.get(lid, '')
    return add_col(rows, 'LevelEntry', entry)

def fix_skills(rows):
    return rename_cols(rows, {'delay': 'localdelay'})

def fix_itemtypes(rows):
    rows = rename_cols(rows, {'maxsock1': 'MaxSockets1', 'maxsock25': 'MaxSockets2',
                              'maxsock40': 'MaxSockets3'})
    cm = colmap(rows[0])
    ms1 = cm['maxsockets1']
    def th(v):
        def fn(i, row, cm2):
            has = len(row) > ms1 and row[ms1].strip() != ''
            return v if has else ''
        return fn
    rows = add_col(rows, 'MaxSocketsLevelThreshold1', th('25'))
    rows = add_col(rows, 'MaxSocketsLevelThreshold2', th('40'))
    return rows

def fix_runes(rows):
    # legacy 'Name' already holds the Runeword# string key, same as D2R's 'Name';
    # demote the legacy display-name helper column to a comment
    return rename_cols(rows, {'rune name': '*rune name'})

def fix_shrines(rows):
    return rename_cols(rows, {'shrine name': 'Name', 'view name': 'StringName',
                              'niftyphrase': 'StringPhrase'})

def fix_uniqueitems(rows):
    cm = colmap(rows[0])
    en = cm['enabled']
    idx = cm.get('index', 0)
    def val(row):
        return row[en].strip() if len(row) > en else ''
    def disabled(i, row, cm2):
        return '1' if val(row) == '0' else ''
    def spawnable(i, row, cm2):
        # the mod uses enabled values beyond 1; any nonzero means live
        v = val(row)
        has_name = len(row) > idx and row[idx].strip()
        return '1' if (v not in ('', '0') and has_name) else ''
    rows = add_col(rows, 'disabled', disabled)
    rows = add_col(rows, 'spawnable', spawnable)
    return rows

def fix_setitems(rows):
    cm = colmap(rows[0])
    idx = cm.get('index', 0)
    lvl = cm.get('lvl')
    def spawnable(i, row, cm2):
        name = row[idx].strip() if len(row) > idx else ''
        has_lvl = lvl is not None and len(row) > lvl and row[lvl].strip() != ''
        return '1' if (name and name.lower() != 'expansion' and has_lvl) else ''
    return add_col(rows, 'spawnable', spawnable)

def fix_hireling(rows):
    cm = colmap(rows[0])
    ri, rl = cm['resist'], cm['resist/lvl']
    def cp(src):
        def fn(i, row, cm2):
            return row[src] if len(row) > src else ''
        return fn
    for el in ('Fire', 'Cold', 'Lightning', 'Poison'):
        rows = add_col(rows, 'Resist%s' % el, cp(ri))
        rows = add_col(rows, 'Resist%s/Lvl' % el, cp(rl))
    return rows

def fix_charstats(rows):
    cm = colmap(rows[0])
    for n in range(1, 11):
        src = cm.get('item%d' % n)
        if src is None:
            continue
        def q(i, row, cm2, src=src):
            v = row[src].strip() if len(row) > src else ''
            return '2' if v and v != '0' else ''
        rows = add_col(rows, 'item%dquality' % n, q)
    return rows

def _anya_renames(rows):
    hdr = rows[0]
    for i, h in enumerate(hdr):
        hl = h.strip().lower()
        if hl.startswith('drehya'):
            hdr[i] = 'Anya' + h.strip()[6:]
    return rows

def fix_objects(rows):
    van = read_tsv(os.path.join(VAN_XL, 'objects.txt'))
    vcm = colmap(van[0])
    # vanilla D2R keeps an 'Expansion' separator row; the decompiled mod list
    # has none, so build an alignment that skips it
    vrows = van[1:]
    vmap = [i for i, r in enumerate(vrows)
            if (r[vcm['class']] if len(r) > vcm['class'] else '').strip().lower() != 'expansion'
            and (r[1].strip().lower() != 'expansion' if len(r) > 1 else True)]
    vclass = [vrows[i][vcm['class']] if len(vrows[i]) > vcm['class'] else ''
              for i in vmap]
    hdr = rows[0]
    hdr.insert(0, 'Class')
    has_expansion_in_mod = any((r[0] or '').strip().lower() == 'expansion' for r in rows[1:])
    k = 0
    for row in rows[1:]:
        if (row[0] or '').strip().lower() == 'expansion':
            row.insert(0, 'Expansion')
            continue
        cls = vclass[k] if k < len(vclass) else 'NEZ_OBJ_%d' % k
        row.insert(0, cls)
        k += 1
    cm = colmap(hdr)
    for i in range(k, len(vclass)):
        vrow = vrows[vmap[i]]
        new = [''] * len(hdr)
        for h, j in colmap(van[0]).items():
            if h in cm and j < len(vrow):
                new[cm[h]] = vrow[j]
        new[0] = vclass[i]
        rows.append(new)
    return rows

def fix_itemstatcost(rows):
    # HARD LIMIT: the stat table holds at most 512 rows (9-bit stat ids); the
    # mod already uses 511, so no vanilla/3.x stats can be appended. Ship as-is.
    n = len([r for r in rows[1:] if r and r[0].strip()])
    print('  itemstatcost: %d stats (limit 512), no appends' % n)
    return rows

FIXERS = {
    'monstats.txt': fix_monstats,
    'levels.txt': fix_levels,
    'skills.txt': fix_skills,
    'itemtypes.txt': fix_itemtypes,
    'runes.txt': fix_runes,
    'shrines.txt': fix_shrines,
    'uniqueitems.txt': fix_uniqueitems,
    'setitems.txt': fix_setitems,
    'hireling.txt': fix_hireling,
    'charstats.txt': fix_charstats,
    'weapons.txt': _anya_renames,
    'armor.txt': _anya_renames,
    'misc.txt': _anya_renames,
    'objects.txt': fix_objects,
    'itemstatcost.txt': fix_itemstatcost,
}

# ---------------------------------------------------------------- strings
STR_FILES = ['item-nameaffixes.json', 'item-names.json', 'item-runes.json',
             'levels.json', 'monsters.json', 'skills.json', 'ui.json']
LOCALES = ['enUS', 'zhTW', 'deDE', 'esES', 'frFR', 'itIT', 'koKR', 'plPL',
           'esMX', 'jaJP', 'ptBR', 'ruRU', 'zhCN']

def _category_sets():
    groups = {
        'skills.json': ['skills.txt', 'skilldesc.txt'],
        'monsters.json': ['monstats.txt', 'superuniques.txt', 'monpreset.txt'],
        'levels.json': ['levels.txt'],
        'item-runes.json': ['runes.txt'],
        'item-nameaffixes.json': ['magicprefix.txt', 'magicsuffix.txt',
                                  'uniqueprefix.txt', 'uniquesuffix.txt'],
        'item-names.json': ['weapons.txt', 'armor.txt', 'misc.txt', 'uniqueitems.txt',
                            'setitems.txt', 'sets.txt', 'gems.txt', 'itemtypes.txt',
                            'books.txt', 'objects.txt', 'shrines.txt'],
    }
    out = {}
    for jf, txts in groups.items():
        cells = set()
        for t in txts:
            p = os.path.join(MOD_XL, t)
            if not os.path.exists(p):
                continue
            for row in read_tsv(p)[1:]:
                for c in row:
                    c = c.strip().lower()
                    if c:
                        cells.add(c)
        out[jf] = cells
    return out

def load_json_lenient(path):
    with open(path, encoding='utf-8-sig') as f:
        text = f.read()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        import re
        return json.loads(re.sub(r',(\s*[\]}])', r'\1', text))

def build_strings(van_dir, out_subdir):
    with open(os.path.join(ROOT, 'tools', 'mod-strings.json'), encoding='utf-8') as f:
        mod = json.load(f)
    # supplementary vanilla key->enUS (covers files we don't ship)
    with open(os.path.join(ROOT, 'vanilla', 'localestrings-eng.json'), encoding='utf-8-sig') as f:
        extra_vanilla = {k.lower(): v for k, v in json.load(f).items()}

    files = {}
    keyloc = {}   # lowerkey -> (file, entry)
    max_id = 0
    for fn in STR_FILES:
        data = load_json_lenient(os.path.join(van_dir, fn))
        files[fn] = data
        for e in data:
            keyloc.setdefault(e['Key'].lower(), (fn, e))
            if isinstance(e.get('id'), int):
                max_id = max(max_id, e['id'])

    overrides = {}   # lowerkey -> value
    newkeys = {}     # lowerkey -> (origkey, value)
    same = 0
    for k, v in mod.items():
        kl = k.lower()
        if kl in keyloc:
            if keyloc[kl][1].get('enUS') == v:
                same += 1
            else:
                overrides[kl] = v
        elif kl in extra_vanilla:
            if extra_vanilla[kl] == v:
                same += 1
            else:
                newkeys[kl] = (k, v)   # lives in an unshipped file; add as new entry
        else:
            newkeys[kl] = (k, v)

    for kl, v in overrides.items():
        fn, e = keyloc[kl]
        for loc in LOCALES:
            e[loc] = v

    cats = _category_sets()
    order = ['skills.json', 'monsters.json', 'levels.json', 'item-runes.json',
             'item-nameaffixes.json', 'item-names.json']
    # Custom ids must not collide with ANY vanilla id (the game asserts on
    # duplicates). Vanilla 3.x allocates up to ~34k in string files and up to
    # 251,780 in commands.json, so allocate far above everything.
    next_id = 300000
    placed = {fn: 0 for fn in STR_FILES}
    for kl in sorted(newkeys):
        k, v = newkeys[kl]
        target = 'item-names.json'
        for fn in order:
            if kl in cats.get(fn, ()):
                target = fn
                break
        entry = {'id': next_id, 'Key': k}
        for loc in LOCALES:
            entry[loc] = v
        files[target].append(entry)
        placed[target] += 1
        next_id += 1

    outdir = os.path.join(OUT, 'data', 'local', 'lng', out_subdir)
    os.makedirs(outdir, exist_ok=True)
    for fn, data in files.items():
        with open(os.path.join(outdir, fn), 'w', encoding='utf-8-sig') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    print('  [%s] same=%d overrides=%d new=%d placed=%s' %
          (out_subdir, same, len(overrides), len(newkeys),
           {k: v for k, v in placed.items() if v}))

# ---------------------------------------------------------------- 3.x id-range backfill
ESR_XL = r'D:\Diablo II Resurrected\mods\Eastern_Sun_Resurrected\Eastern_Sun_Resurrected.mpq\data\global\excel'

# files whose rows are addressed by index and where the 3.x engine reaches ids
# beyond the 1.10 table; appended tail rows come from a working 3.x mod (ESR)
TAIL_BACKFILL = {
    'levels.txt': 'levels',
    'lvlmaze.txt': None,
    'monpreset.txt': None,
    'states.txt': None,
    'monai.txt': None,
    'events.txt': None,
    'monsounds.txt': None,
    'overlay.txt': None,
    'skillcalc.txt': None,
    'experience.txt': None,
    'lvlprest.txt': None,
}

def _sanitize_levels_tail(hdr, row):
    cm = {h.strip().lower(): i for i, h in enumerate(hdr)}
    for pre in ('mon', 'nmon', 'umon', 'cmon'):
        for n in range(1, 26):
            c = '%s%d' % (pre, n)
            if c in cm and len(row) > cm[c]:
                row[cm[c]] = ''
    return row

def backfill_tails(report):
    outdir = os.path.join(OUT, 'data', 'global', 'excel')
    for fn, mode in TAIL_BACKFILL.items():
        ours_p = os.path.join(outdir, fn)
        esr_p = os.path.join(ESR_XL, fn)
        if not (os.path.exists(ours_p) and os.path.exists(esr_p)):
            continue
        ours = read_tsv(ours_p)
        esr = read_tsv(esr_p)
        n_o, n_e = len(ours) - 1, len(esr) - 1
        if n_e <= n_o:
            continue
        cm = colmap(ours[0])
        ecm = colmap(esr[0])
        added = 0
        for r in esr[1 + n_o:]:
            new = [''] * len(ours[0])
            for h, j in ecm.items():
                if h in cm and j < len(r):
                    new[cm[h]] = r[j]
            if mode == 'levels':
                new = _sanitize_levels_tail(ours[0], new)
            ours.append(new)
            added += 1
        write_tsv(ours_p, pad(ours))
        report.append('%s: +%d tail rows (3.x id range)' % (fn, added))

# ---------------------------------------------------------------- HD
# data/hd/character/monsters.json: flat map "monstats Id" -> "Id whose HD model to use".
# Mod monsters reusing vanilla Ids are already covered by the vanilla table; the
# leftovers below borrow a lookalike vanilla model. 'xx'-token rows (invisible
# dummy monsters, invisible in legacy too) are deliberately left unmapped.
HD_MONSTER_ALIASES = {
    'evilhole2': 'evilhole1', 'evilhole3': 'evilhole1',
    'evilhole4': 'evilhole1', 'evilhole5': 'evilhole1',
    'wolfrider1': 'wraith1', 'wolfrider2': 'wraith1', 'wolfrider3': 'wraith1',
    'firebeast': 'willowisp1', 'iceglobe': 'willowisp1', 'poisonorb': 'willowisp1',
    'suckernest1': 'sucker1', 'suckernest2': 'sucker1',
    'suckernest3': 'sucker1', 'suckernest4': 'sucker1',
    'familiar': 'batdemon1',
    'chaoshorde1': 'megademon1', 'chaoshorde2': 'megademon1',
    'chaoshorde3': 'megademon1', 'chaoshorde4': 'megademon1',
}

def build_hd_monsters():
    hd = load_json_lenient(os.path.join(ROOT, 'vanilla', 'hd-monsters.json'))
    lower = {k.lower(): v for k, v in hd.items()}
    # vanilla D2R: token -> an hd-mapped monster id using it
    van = read_tsv(os.path.join(VAN_XL, 'monstats.txt'))
    vcm = colmap(van[0])
    tok_owner = {}
    for r in van[1:]:
        if len(r) <= vcm['code'] or not r[vcm['id']].strip():
            continue
        tok = r[vcm['code']].strip().lower()
        mid = r[vcm['id']].strip().lower()
        if tok and mid in lower and tok not in tok_owner:
            tok_owner[tok] = lower[mid]
    mod = read_tsv(source_path('monstats.txt'))
    mcm = colmap(mod[0])
    added = skipped = 0
    for r in mod[1:]:
        if len(r) <= mcm['baseid']:
            continue
        mid = r[mcm['id']].strip()
        if not mid or mid.lower() in lower or mid.lower() == 'expansion':
            continue
        tok = r[mcm['code']].strip().lower()
        base = r[mcm['baseid']].strip().lower()
        target = None
        if mid in HD_MONSTER_ALIASES:
            t = HD_MONSTER_ALIASES[mid].lower()
            target = lower.get(t, t)
        elif tok and tok != 'xx' and tok in tok_owner:
            target = tok_owner[tok]
        elif base and base in lower and base != mid.lower():
            target = lower[base]
        if target:
            hd[mid] = target
            lower[mid.lower()] = target
            added += 1
        else:
            skipped += 1
    outdir = os.path.join(OUT, 'data', 'hd', 'character')
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, 'monsters.json'), 'w', encoding='utf-8') as f:
        json.dump(hd, f, ensure_ascii=False, indent=1)
    print('  hd monsters.json: %d entries (+%d aliases, %d left unmapped)' %
          (len(hd), added, skipped))

UNITDEF = ('{"dependencies":{"particles":[],"models":[{"path":"data/hd/items/%(vp)s/%(va)s/%(vb)s.model"}],'
           '"skeletons":[{"path":"data/hd/items/dropped_items/skeleton/dropped_items.skeleton"}],'
           '"animations":[],"textures":[{"path":"data/hd/items/%(vp)s/%(va)s/%(vc)s_%(vb)s_ALB.texture"},'
           '{"path":"data/hd/items/%(vp)s/%(va)s/%(vc)s_%(vb)s_NRM.texture"},'
           '{"path":"data/hd/items/%(vp)s/%(va)s/%(vc)s_%(vb)s_ORM.texture"}],'
           '"physics":[],"json":[{"path":"data/hd/items/dropped_items/dropped_items_nw.json"}],'
           '"variantdata":[],"objecteffects":[],"other":[]},"type":"UnitDefinition",'
           '"name":"%(nm)s","entities":[{"type":"Entity","name":"entity_root","id":%(id)d,'
           '"components":[{"type":"UnitRootComponent","name":"component_root",'
           '"state_machine_filename":"data/hd/items/dropped_items/dropped_items_nw.json",'
           '"doNotInheritRotation":false,"rotationOverride":{"x":0.0,"y":0.3826834,"z":0.0,"w":0.9238795},'
           '"doNotUseHDHeight":false,"hideAllMeshWhenInOpenedMode":false,"onCreateEventName":"","animations":[]},'
           '{"type":"SkeletonDefinitionComponent","name":"component_skeleton",'
           '"filename":"data/hd/items/dropped_items/skeleton/dropped_items.skeleton"},'
           '{"type":"ModelDefinitionComponent","name":"component_model_definition",'
           '"filename":"data/hd/items/%(vp)s/%(va)s/%(vb)s.model","visibleLayers":1,"lightMask":19,"shadowMask":3,'
           '"ghostShadows":false,"floorModel":false,"terrainBlendEnableYUpBlend":false,"terrainBlendMode":1}]}]}')

def build_hd_items():
    sys.path.insert(0, os.path.join(ROOT, 'tools'))
    from dc6sprite import load_palette, parse_dc6, atlas_rgba, write_sprite, downscale_half
    pal = load_palette(os.path.join(ROOT, 'vanilla', 'act1-pal.dat'))
    itemsdir = os.path.join(EXT, 'data', 'global', 'items')
    dc6 = {fn[:-4].lower(): os.path.join(itemsdir, fn)
           for fn in os.listdir(itemsdir) if fn.lower().endswith('.dc6')}
    van_inv = set()
    van_class = {}   # vanilla code -> weapon/armor/misc
    van_type = {}    # vanilla code -> type code
    for f, prefix in [('weapons.txt', 'weapon'), ('armor.txt', 'armor'),
                      ('misc.txt', 'misc')]:
        rows = read_tsv(os.path.join(VAN_XL, f))
        cm = colmap(rows[0])
        for c in ('invfile', 'uniqueinvfile', 'setinvfile', 'flippyfile'):
            if c in cm:
                for r in rows[1:]:
                    if len(r) > cm[c] and r[cm[c]].strip():
                        van_inv.add(r[cm[c]].strip().lower())
        for r in rows[1:]:
            if len(r) > cm['type'] and r[cm['code']].strip():
                code = r[cm['code']].strip().lower()
                van_class[code] = prefix
                van_type[code] = r[cm['type']].strip().lower()
    import re as _re
    items_map = {}
    txt = open(os.path.join(ROOT, 'vanilla', 'items-magicpot.json'),
               encoding='utf-8-sig').read()
    data = json.loads(_re.sub(r',(\s*[\]}])', r'\1', txt))
    for e in data:
        for k, v in e.items():
            if k.lower() != 'mfp':
                items_map[k.lower()] = v.get('asset')
    # type -> representative vanilla code that has an items.json asset
    type_rep = {}
    for code, t in van_type.items():
        if code in items_map and t not in type_rep:
            type_rep[t] = code
    # mod itemtype equiv chains
    trows = read_tsv(source_path('itemtypes.txt'))
    tcm = colmap(trows[0])
    equiv = {}
    for r in trows[1:]:
        if len(r) > tcm['code'] and r[tcm['code']].strip():
            equiv[r[tcm['code']].strip().lower()] = [
                r[tcm[c]].strip().lower() for c in ('equiv1', 'equiv2')
                if c in tcm and len(r) > tcm[c] and r[tcm[c]].strip()]
    def rep_for_type(t):
        seen = set()
        queue = [t]
        while queue:
            cur = queue.pop(0)
            if cur in seen:
                continue
            seen.add(cur)
            if cur in type_rep:
                return type_rep[cur]
            queue.extend(equiv.get(cur, []))
        return 'amu'
    out_items = dict(items_map)   # code -> asset (lower keys)
    sprites = ground = plain = fail = 0
    uid = 900000000
    for f, prefix in [('weapons.txt', 'weapon'), ('armor.txt', 'armor'),
                      ('misc.txt', 'misc')]:
        rows = read_tsv(source_path(f))
        cm = colmap(rows[0])
        for r in rows[1:]:
            if len(r) <= max(cm['invfile'], cm['type']):
                continue
            code = r[cm['code']].strip().lower()
            if not code or code in ('expansion',):
                continue
            inv = r[cm['invfile']].strip().lower()
            custom_art = inv and inv not in van_inv and inv in dc6
            if code in items_map and not custom_art:
                continue
            rep = code if code in items_map else rep_for_type(r[cm['type']].strip().lower())
            van_asset = items_map.get(rep) or items_map['amu']
            vprefix = van_class.get(rep, 'misc')
            if not custom_art:
                out_items[code] = van_asset
                plain += 1
                continue
            asset = 'nez/%s' % _re.sub(r'[^a-z0-9_]+', '_', inv)
            out_items[code] = asset
            try:
                frames = parse_dc6(open(dc6[inv], 'rb').read())
                rgba, w, h = atlas_rgba(frames[:1], pal)
                sp = os.path.join(OUT, 'data', 'hd', 'global', 'ui', 'items',
                                  prefix, *asset.split('/'))
                write_sprite(sp + '.sprite', rgba, w, h, 1)
                lr, lw, lh = downscale_half(rgba, w, h)
                write_sprite(sp + '.lowend.sprite', lr, lw, lh, 1)
                sprites += 1
            except Exception:
                fail += 1
            va = van_asset
            vb = va.split('/')[-1]
            gp = os.path.join(OUT, 'data', 'hd', 'items', prefix, *asset.split('/'))
            os.makedirs(os.path.dirname(gp), exist_ok=True)
            uid += 1
            with open(gp + '.json', 'w', encoding='utf-8') as fj:
                fj.write(UNITDEF % {'vp': vprefix, 'va': va, 'vb': vb,
                                    'vc': vprefix if vprefix != 'weapon' else 'weapon',
                                    'nm': asset.split('/')[-1], 'id': uid})
            ground += 1
    arr = [{k: {'asset': v}} for k, v in sorted(out_items.items())]
    outp = os.path.join(OUT, 'data', 'hd', 'items')
    os.makedirs(outp, exist_ok=True)
    with open(os.path.join(outp, 'items.json'), 'w', encoding='utf-8') as f:
        json.dump(arr, f, indent=1)
    print('  hd items: %d aliases, %d custom sprites, %d ground defs, %d failed'
          % (plain, sprites, ground, fail))

# ---------------------------------------------------------------- assets
SKIP_EXT = {'.bak', '.gif', '.bin'}
SKIP_NAMES = {'frames.txt', 'animdata lines.txt'}

def copy_assets():
    n = 0
    src_global = os.path.join(EXT, 'data', 'global')
    for dirpath, dirnames, filenames in os.walk(src_global):
        rel = os.path.relpath(dirpath, src_global)
        if rel.split(os.sep)[0].lower() == 'excel':
            continue
        for fn in filenames:
            lf = fn.lower()
            ext = os.path.splitext(lf)[1]
            if ext in SKIP_EXT or lf in SKIP_NAMES:
                continue
            s = os.path.join(dirpath, fn)
            d = os.path.join(OUT, 'data', 'global', rel, fn) if rel != '.' \
                else os.path.join(OUT, 'data', 'global', fn)
            os.makedirs(os.path.dirname(d), exist_ok=True)
            shutil.copy2(s, d)
            n += 1
    print('  assets copied:', n)

# ---------------------------------------------------------------- main
def main():
    if os.path.exists(os.path.join(ROOT, 'build')):
        shutil.rmtree(os.path.join(ROOT, 'build'))
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, 'modinfo.json'), 'w', encoding='utf-8') as f:
        json.dump({'name': 'nez', 'savepath': 'nez/'}, f, indent=2)
    print('excel...')
    rep = build_excel()
    backfill_tails(rep)
    for line in rep:
        print('  ' + line)
    print('strings...')
    build_strings(VAN_STR, 'strings')
    build_strings(VAN_STR_LEG, 'strings-legacy')
    print('hd...')
    build_hd_monsters()
    build_hd_items()
    print('assets...')
    copy_assets()
    print('done ->', OUT)

if __name__ == '__main__':
    main()
