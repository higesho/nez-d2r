# -*- coding: utf-8 -*-
"""Static audit of the built mod against ESR (a working 3.x mod) without
launching the game: row-count limits, cross-file reference integrity, and
numeric-range outliers."""
import csv, os, collections, sys

BUILD = r'C:\Project2\nez109\build\nez\nez.mpq\data\global\excel'
ESR = r'D:\Diablo II Resurrected\mods\Eastern_Sun_Resurrected\Eastern_Sun_Resurrected.mpq\data\global\excel'
VAN = r'C:\Project2\nez109\vanilla\D2R-Excel-main\base'

def load(p):
    with open(p, encoding='cp1252', errors='replace', newline='') as f:
        rows = [r for r in csv.reader(f, delimiter='\t')]
    hdr = [c.strip() for c in rows[0]]
    data = [r for r in rows[1:] if r and any(c.strip() for c in r)]
    return hdr, data

def datarows(rows):
    return [r for r in rows if r and r[0].strip() and r[0].strip().lower() != 'expansion']

def col(hdr):
    return {h.strip().lower(): i for i, h in enumerate(hdr) if h.strip()}

print('=' * 70)
print('A. ROW COUNTS (ours vs ESR working 3.x vs vanilla 2.7 base)')
print('=' * 70)
print('%-22s %7s %7s %7s  %s' % ('file', 'ours', 'ESR', 'vanilla', 'flag'))
over = []
for fn in sorted(os.listdir(BUILD)):
    if not fn.endswith('.txt'):
        continue
    oh, od = load(os.path.join(BUILD, fn))
    n_o = len(datarows(od))
    n_e = n_v = '-'
    if os.path.exists(os.path.join(ESR, fn)):
        _, ed = load(os.path.join(ESR, fn))
        n_e = len(datarows(ed))
    if os.path.exists(os.path.join(VAN, fn)):
        _, vd = load(os.path.join(VAN, fn))
        n_v = len(datarows(vd))
    flag = ''
    if isinstance(n_e, int) and n_o > n_e:
        flag = '<<< EXCEEDS ESR by %d' % (n_o - n_e)
        over.append((fn, n_o, n_e))
    print('%-22s %7d %7s %7s  %s' % (fn, n_o, n_e, n_v, flag))

print()
print('=' * 70)
print('B. CROSS-REFERENCE INTEGRITY')
print('=' * 70)

cache = {}
def get(fn):
    if fn not in cache:
        cache[fn] = load(os.path.join(BUILD, fn))
    return cache[fn]

def colvals(fn, cname):
    hdr, data = get(fn)
    c = col(hdr)
    if cname.lower() not in c:
        return set()
    i = c[cname.lower()]
    return {r[i].strip().lower() for r in data if len(r) > i and r[i].strip()}

def check(src_fn, src_cols, dst_fn, dst_col, allow=()):
    hdr, data = get(src_fn)
    c = col(hdr)
    universe = colvals(dst_fn, dst_col) | {a.lower() for a in allow}
    bad = collections.Counter()
    for cn in src_cols:
        if cn.lower() not in c:
            continue
        i = c[cn.lower()]
        for r in data:
            if len(r) > i:
                v = r[i].strip().lower()
                if v and v not in universe:
                    bad[(cn, v)] += 1
    if bad:
        tot = sum(bad.values())
        print('%s -> %s.%s : %d dangling refs, %d distinct' %
              (src_fn, dst_fn, dst_col, tot, len(bad)))
        for (cn, v), n in bad.most_common(6):
            print('    %-16s %-28r x%d' % (cn, v, n))

# monstats family
check('monstats.txt', ['monstatsex'], 'monstats2.txt', 'id')
check('monstats.txt', ['monsound', 'umonsound'], 'monsounds.txt', 'id')
check('monstats.txt', ['montype'], 'montype.txt', 'type')
check('monstats.txt', ['monprop'], 'monprop.txt', 'id')
check('monstats.txt', ['minion1', 'minion2'], 'monstats.txt', 'id')
check('monstats.txt', ['skill1', 'skill2', 'skill3', 'skill4', 'skill5',
                       'skill6', 'skill7', 'skill8', 'skilldamage'], 'skills.txt', 'skill')
check('monstats.txt', ['missa1', 'missa2', 'misss1', 'misss2', 'misss3',
                       'misss4', 'missc', 'misssq'], 'missiles.txt', 'missile')
tc_cols = [c1 for c1 in get('monstats.txt')[0]
           if c1.strip().lower().startswith('treasureclass')]
check('monstats.txt', tc_cols, 'treasureclassex.txt', 'treasure class')
# skills
check('skills.txt', ['skilldesc'], 'skilldesc.txt', 'skilldesc')
check('skills.txt', ['srvmissile', 'srvmissilea', 'srvmissileb', 'srvmissilec',
                     'cltmissile', 'cltmissilea', 'cltmissileb', 'cltmissilec',
                     'cltmissiled'], 'missiles.txt', 'missile')
check('skills.txt', ['aurastate', 'auratargetstate', 'passivestate'], 'states.txt', 'state')
check('skills.txt', ['summon'], 'monstats.txt', 'id')
check('skills.txt', ['pettype'], 'pettype.txt', 'pet type')
check('skills.txt', ['sumskill1', 'sumskill2', 'sumskill3', 'sumskill4',
                     'sumskill5', 'reqskill1', 'reqskill2', 'reqskill3'], 'skills.txt', 'skill')
check('skills.txt', ['aurastat1', 'aurastat2', 'aurastat3', 'aurastat4',
                     'aurastat5', 'aurastat6', 'passivestat1', 'passivestat2',
                     'passivestat3', 'passivestat4', 'passivestat5'],
      'itemstatcost.txt', 'stat')
check('skills.txt', ['itypea1', 'itypea2', 'itypea3', 'itypeb1', 'itypeb2',
                     'itypeb3', 'etypea1', 'etypea2', 'etypeb1', 'etypeb2'],
      'itemtypes.txt', 'code')
# states/overlay
check('states.txt', ['overlay1', 'overlay2', 'overlay3', 'overlay4',
                     'castoverlay', 'removerlay'], 'overlay.txt', 'overlay')
check('states.txt', ['stat'], 'itemstatcost.txt', 'stat')
# missiles
check('missiles.txt', ['explosionmissile', 'submissile1', 'submissile2', 'submissile3',
                       'hitsubmissile1', 'hitsubmissile2', 'hitsubmissile3', 'hitsubmissile4',
                       'cltsubmissile1', 'cltsubmissile2', 'cltsubmissile3',
                       'clthitsubmissile1', 'clthitsubmissile2', 'clthitsubmissile3',
                       'clthitsubmissile4'], 'missiles.txt', 'missile')
check('missiles.txt', ['progoverlay'], 'overlay.txt', 'overlay')
check('missiles.txt', ['etype'], 'elemtypes.txt', 'code')
# items
ALLCODES = colvals('weapons.txt', 'code') | colvals('armor.txt', 'code') | colvals('misc.txt', 'code')
def check_codes(src_fn, cols, extra=()):
    hdr, data = get(src_fn)
    c = col(hdr)
    bad = collections.Counter()
    for cn in cols:
        if cn.lower() not in c:
            continue
        i = c[cn.lower()]
        for r in data:
            if len(r) > i:
                v = r[i].strip().lower()
                if v and v not in ALLCODES and v not in extra:
                    bad[(cn, v)] += 1
    if bad:
        print('%s item-code refs: %d dangling, %d distinct' %
              (src_fn, sum(bad.values()), len(bad)))
        for (cn, v), n in bad.most_common(6):
            print('    %-16s %-28r x%d' % (cn, v, n))
types = colvals('itemtypes.txt', 'code')
check('weapons.txt', ['type', 'type2'], 'itemtypes.txt', 'code')
check('armor.txt', ['type', 'type2'], 'itemtypes.txt', 'code')
check('misc.txt', ['type', 'type2'], 'itemtypes.txt', 'code')
check_codes('uniqueitems.txt', ['code'])
check_codes('setitems.txt', ['item'])
check('setitems.txt', ['set'], 'sets.txt', 'index')
props = colvals('properties.txt', 'code')
def check_props(src_fn, cols):
    hdr, data = get(src_fn)
    c = col(hdr)
    bad = collections.Counter()
    for cn in cols:
        if cn.lower() not in c:
            continue
        i = c[cn.lower()]
        for r in data:
            if len(r) > i:
                v = r[i].strip().lower()
                if v and v not in props:
                    bad[(cn, v)] += 1
    if bad:
        print('%s property refs: %d dangling, %d distinct' %
              (src_fn, sum(bad.values()), len(bad)))
        for (cn, v), n in bad.most_common(6):
            print('    %-16s %-28r x%d' % (cn, v, n))
check_props('uniqueitems.txt', ['prop%d' % i for i in range(1, 13)])
check_props('setitems.txt', ['prop%d' % i for i in range(1, 10)] +
            ['aprop%da' % i for i in range(1, 6)] + ['aprop%db' % i for i in range(1, 6)])
check_props('gems.txt', ['weaponmod%dcode' % i for i in (1, 2, 3)] +
            ['helmmod%dcode' % i for i in (1, 2, 3)] +
            ['shieldmod%dcode' % i for i in (1, 2, 3)])
check_props('magicprefix.txt', ['mod%dcode' % i for i in (1, 2, 3)])
check_props('magicsuffix.txt', ['mod%dcode' % i for i in (1, 2, 3)])
check_props('automagic.txt', ['mod%dcode' % i for i in (1, 2, 3)])
check_props('runes.txt', ['t1code%d' % i for i in range(1, 8)])
check_props('sets.txt', ['pcode%da' % i for i in (2, 3, 4, 5)] +
            ['pcode%db' % i for i in (2, 3, 4, 5)] +
            ['fcode%da' % i for i in (1, 2, 3, 4, 5, 6, 7, 8)] +
            ['fcode%db' % i for i in (1, 2, 3, 4, 5, 6, 7, 8)])
check('runes.txt', ['itype1', 'itype2', 'itype3', 'itype4', 'itype5', 'itype6',
                    'etype1', 'etype2', 'etype3'], 'itemtypes.txt', 'code')
runecodes = {('r%02d' % i) for i in range(1, 34)}
check_codes('runes.txt', ['rune1', 'rune2', 'rune3', 'rune4', 'rune5', 'rune6'])
check('magicprefix.txt', ['itype1', 'itype2', 'itype3', 'itype4', 'itype5',
                          'itype6', 'itype7', 'etype1', 'etype2', 'etype3',
                          'etype4', 'etype5'], 'itemtypes.txt', 'code')
check('magicsuffix.txt', ['itype1', 'itype2', 'itype3', 'itype4', 'itype5',
                          'itype6', 'itype7', 'etype1', 'etype2', 'etype3',
                          'etype4', 'etype5'], 'itemtypes.txt', 'code')
check('itemtypes.txt', ['equiv1', 'equiv2', 'quiver', 'shoots'], 'itemtypes.txt', 'code')
check_codes('gamble.txt', ['code'])
check_codes('charstats.txt', ['item%d' % i for i in range(1, 11)])
check('charstats.txt', ['skill %d' % i for i in range(1, 11)] + ['startskill'],
      'skills.txt', 'skill')
check('hireling.txt', ['skill%d' % i for i in range(1, 7)], 'skills.txt', 'skill')
# levels & tc
check('levels.txt', ['mon%d' % i for i in range(1, 11)] +
      ['nmon%d' % i for i in range(1, 11)] + ['umon%d' % i for i in range(1, 11)],
      'monstats.txt', 'id')
check('superuniques.txt', ['class'], 'monstats.txt', 'id')
check('superuniques.txt', ['monsound'], 'monsounds.txt', 'id')
check('superuniques.txt', ['tc', 'tc(n)', 'tc(h)'], 'treasureclassex.txt', 'treasure class')
# treasureclassex item cells reference codes OR other TC names
tch, tcd = get('treasureclassex.txt')
tcc = col(tch)
tcnames = colvals('treasureclassex.txt', 'treasure class')
bad = collections.Counter()
for i in range(1, 11):
    cn = 'item%d' % i
    if cn not in tcc:
        continue
    ci = tcc[cn]
    for r in tcd:
        if len(r) > ci:
            v = r[ci].strip().lower()
            if not v:
                continue
            basecode = v.split(',')[0].strip('"')
            if basecode and basecode not in ALLCODES and basecode not in tcnames:
                bad[basecode] += 1
if bad:
    print('treasureclassex Item refs: %d dangling, %d distinct' % (sum(bad.values()), len(bad)))
    for v, n in bad.most_common(8):
        print('    %-28r x%d' % (v, n))
# cubemain
cbh, cbd = get('cubemain.txt')
cbc = col(cbh)
bad = collections.Counter()
special = {'cow portal', 'any', 'usetype', 'useitem'}
for cn in ['input %d' % i for i in range(1, 8)] + ['output', 'output b', 'output c']:
    if cn not in cbc:
        continue
    ci = cbc[cn]
    for r in cbd:
        if len(r) > ci:
            v = r[ci].strip().strip('"').lower()
            if not v:
                continue
            base = v.split(',')[0].strip()
            if base and base not in ALLCODES and base not in types and base not in special:
                bad[(cn, base)] += 1
if bad:
    print('cubemain entity refs: %d dangling, %d distinct' % (sum(bad.values()), len(bad)))
    for (cn, v), n in bad.most_common(10):
        print('    %-10s %-24r x%d' % (cn, v, n))

print()
print('=' * 70)
print('C. NUMERIC OUTLIERS vs ESR (strong signals only)')
print('=' * 70)
def numeric_outliers(fn):
    if not os.path.exists(os.path.join(ESR, fn)):
        return
    oh, od = load(os.path.join(BUILD, fn))
    ehd, ed = load(os.path.join(ESR, fn))
    oc, ec = col(oh), col(ehd)
    shared = [c1 for c1 in oc if c1 in ec and not c1.startswith('*')]
    msgs = []
    for c1 in shared:
        def vals(data, i):
            out = []
            for r in data:
                if len(r) > i:
                    v = r[i].strip()
                    if v and (v.isdigit() or (v.startswith('-') and v[1:].isdigit())):
                        out.append(int(v))
            return out
        ov = vals(od, oc[c1])
        ev = vals(ed, ec[c1])
        if not ov or not ev:
            continue
        if max(ov) > max(max(ev), 10) * 50:
            msgs.append('  %-20s ours max=%d vs ESR max=%d' % (c1, max(ov), max(ev)))
        if min(ov) < 0 and min(ev) >= 0 and min(ov) < -1:
            msgs.append('  %-20s ours min=%d vs ESR min=%d' % (c1, min(ov), min(ev)))
    if msgs:
        print(fn + ':')
        for m in msgs[:8]:
            print(m)

for fn in ['runes.txt', 'uniqueitems.txt', 'setitems.txt', 'magicprefix.txt',
           'magicsuffix.txt', 'automagic.txt', 'gamble.txt', 'charstats.txt',
           'hireling.txt', 'npc.txt', 'itemratio.txt', 'difficultylevels.txt',
           'levels.txt', 'cubemain.txt', 'sets.txt', 'books.txt', 'shrines.txt']:
    numeric_outliers(fn)
print('AUDIT DONE')
