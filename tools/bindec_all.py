# -*- coding: utf-8 -*-
"""Full decompilation pipeline: every excel bin -> extracted/decompiled/*.txt.

Order: identity tables first (properties, itemtypes, states, overlay, isc,
skilldesc, missiles, monstats, monstats2, sets, pettype, montype, monprop,
monai...), then everything that references them. Calc columns decompile via
calcdec using the *code.bin blobs.
"""
import sys, os, json, struct, collections, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bindec import (derive_layout, read_txt, read_d2r_txt, read_bin, read_int,
                    zstr, fourcc, txt_int)
import bindec
import calcdec
from calcdec import segment_starts
import bindec_run as BR
from bindec_run import (emit, save_layout, blank_style, Ref, ident_column,
                        build_tbl_maps, pin_tbl_ref, SENTINELS,
                        canonicalize_refs)

OUT = BR.OUTDIR
XL = BR.XL_DIR

# ---------------------------------------------------------------- helpers
def ref_vote(col, ctx, align, table, types=('u16', 'u8', 'u32')):
    """Find offset whose values resolve through `table` to the decoy strings."""
    hdr, tdata, recs, R = ctx
    hl = [h.lower() for h in hdr]
    if col.lower() not in hl:
        return None
    ci = hl.index(col.lower())
    pairs = [(ti, bi) for ti, bi in align.items() if tdata[ti][ci].strip()]
    if len(pairs) < 3:
        return None
    pairs = pairs[:250]
    tlow = {i: v.lower() for i, v in enumerate(table)}
    best = (0, None)
    for typ in types:
        size = 1 if typ.endswith('8') else (2 if typ.endswith('16') else 4)
        for off in range(0, R - size + 1):
            ok = 0
            for ti, bi in pairs:
                v = read_int(recs[bi], off, typ)
                if tlow.get(v) == tdata[ti][ci].strip().lower():
                    ok += 1
            if ok > best[0]:
                best = (ok, (typ, off))
    score, sp = best
    if sp and score >= len(pairs) * 0.4:
        return {'type': 'ref-' + sp[0], 'off': sp[1], 'score': score / len(pairs),
                'src': 'refvote', 'map': {}}
    return None

class Pipeline:
    def __init__(self):
        self.ref = Ref()
        self.results = {}
        self.emitted = {}
        id2key, key2id = build_tbl_maps()
        self.id2key = id2key
        def tbl_res(v):
            if v in (0xFFFF, 0xFFFFFFFF):
                return ''
            return id2key.get(v)
        self.ref.tbl_res = tbl_res
        # value -> key reverse map (levels display strings etc.)
        with open(r'C:\Project2\nez109\tools\mod-strings.json', encoding='utf-8') as f:
            mod = json.load(f)
        rev = {}
        for k, v in mod.items():
            rev.setdefault(v.strip().lower(), k)
        self.val2key = rev
        self.blobcache = {}

    def blob(self, fn):
        if fn not in self.blobcache:
            self.blobcache[fn] = open(os.path.join(XL, fn), 'rb').read()
        return self.blobcache[fn]

    def process(self, name, cfg):
        print('=== %s ===' % name)
        layout, align, ctx = BR.derive(name, cfg)
        # tbl-key columns
        for col in cfg.get('tblcols', ()):
            s = pin_tbl_ref(col, ctx, align)
            if s:
                for k in layout:
                    if k.lower() == col.lower():
                        layout[k] = s
        # resolver-validated ref pins
        for col, tname in (cfg.get('refpin') or {}).items():
            table = self.ref.tables.get(tname)
            if not table:
                continue
            s = ref_vote(col, ctx, align, table)
            if s:
                for k in layout:
                    if k.lower() == col.lower():
                        cur = layout[k]
                        cur_sc = cur.get('score', 0) if cur['type'] not in ('MISS', 'EMPTY') else -1
                        if s['score'] >= cur_sc or cur['type'] == 'MISS':
                            layout[k] = s
        for col, spec in (cfg.get('pin') or {}).items():
            for k in layout:
                if k.lower() == col.lower():
                    layout[k] = {'type': spec[0], 'off': spec[1], 'score': -1, 'src': 'pin'}
        # calcs
        if name in BR.CALC_BLOBS and cfg.get('calc', True):
            sk = self.ref.tables.get('skills')
            BR.setup_calcs(name, cfg, layout, align, ctx, sk or [])
        canonicalize_refs(name, layout, ctx, align, self.ref)
        self.results[name] = (layout, align, ctx)
        save_layout(name, layout)
        return layout, align, ctx

    def make_ident(self, name, col, prefix, tablename=None,
                   positional_first=False):
        layout, align, ctx = self.results[name]
        tab = ident_column(name, {}, layout, align, ctx, col, prefix,
                           positional_first=positional_first)
        self.ref.tables[tablename or name] = tab
        return tab

    def emit_file(self, name, cfg):
        layout, align, ctx = self.results[name]
        resolvers = {}
        for col, tname in (cfg.get('wire') or {}).items():
            if tname == '@tbl':
                resolvers[col] = self.ref.tbl_res
            else:
                resolvers[col] = self.ref.table_resolver(tname)
        calc_env = None
        if name in BR.CALC_BLOBS:
            blob = self.blob(BR.CALC_BLOBS[name])
            names = {'skill': self.ref.tables.get('skills', [])}
            varset = dict(BR.CALC_VARS.get(name, {}))
            def calc_env(spec, v, blob=blob, names=names, varset=varset):
                calcdec.VARS = varset
                return calcdec.decompile(blob, v, names)
        rows = emit(name, cfg, layout, align, ctx, resolvers=resolvers,
                    calc_env=calc_env)
        # post fixes: map display strings back to tbl keys
        hdr = ctx[0]
        hl = [h.lower() for h in hdr]
        for col in cfg.get('revkey', ()):
            if col.lower() not in hl:
                continue
            ci = hl.index(col.lower())
            for r in rows:
                v = r[ci].strip()
                if v and v.lower() in self.val2key:
                    r[ci] = self.val2key[v.lower()]
            with open(os.path.join(OUT, name + '.txt'), 'w', encoding='cp1252',
                      errors='replace', newline='') as f:
                f.write('\t'.join(hdr) + '\r\n')
                for r in rows:
                    f.write('\t'.join(r) + '\r\n')
        self.emitted[name] = rows
        return rows

# ---------------------------------------------------------------- config
SOUND = 'sounds'
CFG = {
    # ---- phase 1: identity providers
    'itemstatcost': {'key': None, 'skip': ('stat',), 'ident': {'stat': 'nez_stat'},
                     'tblcols': ('descstrpos', 'descstrneg', 'descstr2',
                                 'dgrpstrpos', 'dgrpstrneg', 'dgrpstr2'),
                     'wire': {'maxstat': 'itemstatcost', 'op stat1': 'itemstatcost',
                              'op stat2': 'itemstatcost', 'op stat3': 'itemstatcost',
                              'itemevent1': 'events', 'itemevent2': 'events',
                              'descstrpos': '@tbl', 'descstrneg': '@tbl',
                              'descstr2': '@tbl', 'dgrpstrpos': '@tbl',
                              'dgrpstrneg': '@tbl', 'dgrpstr2': '@tbl'}},
    'states':  {'key': None, 'skip': ('state',), 'ident': {'state': 'nez_state'},
                'wire': {'overlay1': 'overlay', 'overlay2': 'overlay',
                         'overlay3': 'overlay', 'overlay4': 'overlay',
                         'castoverlay': 'overlay', 'removerlay': 'overlay',
                         'onsound': SOUND, 'offsound': SOUND,
                         'stat': 'itemstatcost',
                         'skill': 'skills', 'missile': 'missiles'}},
    'overlay': {'key': 'filename', 'skip': ('overlay',),
                'ident': {'overlay': 'nez_ovl'}},
    'itemtypes': {'key': 'code', 'skip': ('itemtype',),
                  'ident': {'itemtype': 'nez_type'},
                  'wire': {'equiv1': 'itemtypes', 'equiv2': 'itemtypes',
                           'quiver': 'itemtypes', 'shoots': 'itemtypes',
                           'storepage': 'storepage'}},
    'properties': {'key': None, 'skip': ('code',), 'ident': {'code': 'nez_prop'},
                   'wire': {'stat1': 'itemstatcost', 'stat2': 'itemstatcost',
                            'stat3': 'itemstatcost', 'stat4': 'itemstatcost',
                            'stat5': 'itemstatcost', 'stat6': 'itemstatcost',
                            'stat7': 'itemstatcost'}},
    'monstats2': {'key': None, 'skip': ('id',), 'ident': {'id': 'nez_mex'}},
    'monsounds': {'key': None, 'skip': ('id',), 'ident': {'id': 'nez_msnd'},
                  'wire': dict.fromkeys(
                      ['attack1', 'weapon1', 'attack2', 'weapon2', 'hitsound',
                       'deathsound', 'skill1', 'skill2', 'skill3', 'skill4',
                       'footstep', 'footsteplayer', 'neutral', 'init', 'taunt',
                       'flee'], SOUND)},
    'montype': {'key': None, 'skip': ('type',), 'ident': {'type': 'nez_mtype'},
                'wire': {'equiv1': 'montype', 'equiv2': 'montype',
                         'equiv3': 'montype'}},
    'monai': {'key': None},
    'monprop': {'key': None, 'skip': ('id',), 'ident': {'id': 'nez_mprop'},
                'refpin_late': {}, 'wire': {}},
    'skilldesc': {'key': None, 'skip': ('skilldesc',),
                  'ident': {'skilldesc': 'nez_skdesc'},
                  'tblcols': tuple(['str name', 'str short', 'str long',
                                    'str alt', 'str mana'] +
                                   ['desctexta%d' % i for i in range(1, 7)] +
                                   ['desctextb%d' % i for i in range(1, 7)] +
                                   ['dsc2texta%d' % i for i in range(1, 5)] +
                                   ['dsc2textb%d' % i for i in range(1, 5)] +
                                   ['dsc3texta%d' % i for i in range(1, 8)] +
                                   ['dsc3textb%d' % i for i in range(1, 8)])},
    'missiles': {'key': None, 'skip': ('missile',),
                 'ident': {'missile': 'nez_mis'},
                 'refpin': {'explosionmissile': 'missiles',
                            'submissile1': 'missiles', 'submissile2': 'missiles',
                            'submissile3': 'missiles', 'hitsubmissile1': 'missiles',
                            'hitsubmissile2': 'missiles', 'hitsubmissile3': 'missiles',
                            'hitsubmissile4': 'missiles',
                            'cltsubmissile1': 'missiles', 'cltsubmissile2': 'missiles',
                            'cltsubmissile3': 'missiles',
                            'clthitsubmissile1': 'missiles', 'clthitsubmissile2': 'missiles',
                            'clthitsubmissile3': 'missiles', 'clthitsubmissile4': 'missiles',
                            'travelsound': SOUND, 'hitsound': SOUND,
                            'progsound': SOUND, 'progoverlay': 'overlay',
                            'explosionsound': SOUND},
                 'wire': {'explosionmissile': 'missiles',
                          'submissile1': 'missiles', 'submissile2': 'missiles',
                          'submissile3': 'missiles', 'hitsubmissile1': 'missiles',
                          'hitsubmissile2': 'missiles', 'hitsubmissile3': 'missiles',
                          'hitsubmissile4': 'missiles',
                          'cltsubmissile1': 'missiles', 'cltsubmissile2': 'missiles',
                          'cltsubmissile3': 'missiles',
                          'clthitsubmissile1': 'missiles', 'clthitsubmissile2': 'missiles',
                          'clthitsubmissile3': 'missiles', 'clthitsubmissile4': 'missiles',
                          'travelsound': SOUND, 'hitsound': SOUND,
                          'progsound': SOUND, 'progoverlay': 'overlay',
                          'explosionsound': SOUND, 'etype': 'elemtypes_code'}},
    'monstats': {'key': None, 'skip': ('id',), 'ident': {'id': 'nez_mon'},
                 'refpin': {'monstatsex': 'monstats2', 'monprop': 'monprop_id',
                            'montype': 'montype', 'monsound': 'monsounds',
                            'umonsound': 'monsounds',
                            'skill1': 'skills', 'skill2': 'skills', 'skill3': 'skills',
                            'skill4': 'skills', 'skill5': 'skills', 'skill6': 'skills',
                            'skill7': 'skills', 'skill8': 'skills',
                            'skilldamage': 'skills',
                            'missa1': 'missiles', 'missa2': 'missiles',
                            'misss1': 'missiles', 'misss2': 'missiles',
                            'misss3': 'missiles', 'misss4': 'missiles',
                            'missc': 'missiles', 'misssq': 'missiles',
                            'minion1': 'monstats_id', 'minion2': 'monstats_id',
                            'treasureclass1': 'tcex', 'treasureclass2': 'tcex',
                            'treasureclass3': 'tcex', 'treasureclass4': 'tcex',
                            'treasureclass1(n)': 'tcex', 'treasureclass2(n)': 'tcex',
                            'treasureclass3(n)': 'tcex', 'treasureclass4(n)': 'tcex',
                            'treasureclass1(h)': 'tcex', 'treasureclass2(h)': 'tcex',
                            'treasureclass3(h)': 'tcex', 'treasureclass4(h)': 'tcex'},
                 'tblcols': ('namestr', 'descstr'),
                 'wire': {}},
    'skills': {'key': None, 'skip': ('skill',), 'ident': {'skill': 'nez_skill'},
               'pin_late': {'skilldesc': ('ref-u16', 12)},
               'refpin': {'skilldesc': 'skilldesc',
                          'srvmissile': 'missiles', 'srvmissilea': 'missiles',
                          'srvmissileb': 'missiles', 'srvmissilec': 'missiles',
                          'srvoverlay': 'overlay',
                          'cltmissile': 'missiles', 'cltmissilea': 'missiles',
                          'cltmissileb': 'missiles', 'cltmissilec': 'missiles',
                          'cltmissiled': 'missiles',
                          'cltoverlaya': 'overlay', 'cltoverlayb': 'overlay',
                          'castoverlay': 'overlay', 'tgtoverlay': 'overlay',
                          'prgoverlay': 'overlay',
                          'aurastate': 'states', 'auratargetstate': 'states',
                          'passivestate': 'states', 'aurastat1': 'itemstatcost',
                          'aurastat2': 'itemstatcost', 'aurastat3': 'itemstatcost',
                          'aurastat4': 'itemstatcost', 'aurastat5': 'itemstatcost',
                          'aurastat6': 'itemstatcost',
                          'passivestat1': 'itemstatcost', 'passivestat2': 'itemstatcost',
                          'passivestat3': 'itemstatcost', 'passivestat4': 'itemstatcost',
                          'passivestat5': 'itemstatcost',
                          'summon': 'monstats_id', 'pettype': 'pettype',
                          'sumskill1': 'skills', 'sumskill2': 'skills',
                          'sumskill3': 'skills', 'sumskill4': 'skills',
                          'sumskill5': 'skills',
                          'reqskill1': 'skills', 'reqskill2': 'skills',
                          'reqskill3': 'skills',
                          'sumumod': 'monumod_id', 'summode': 'monmode_code',
                          'stsound': SOUND, 'stsoundclass': SOUND,
                          'dosound': SOUND, 'dosound a': SOUND, 'dosound b': SOUND,
                          'castsound': SOUND, 'tgtsound': SOUND, 'prgsound': SOUND,
                          'itypea1': 'itemtypes', 'itypea2': 'itemtypes',
                          'itypea3': 'itemtypes', 'itypeb1': 'itemtypes',
                          'itypeb2': 'itemtypes', 'itypeb3': 'itemtypes',
                          'etypea1': 'itemtypes', 'etypea2': 'itemtypes',
                          'etypeb1': 'itemtypes', 'etypeb2': 'itemtypes'},
               'wire': {'etype': 'elemtypes_code'}},
    'pettype': {'key': None, 'skip': ('pet type',), 'ident': {'pet type': 'nez_pet'},
                'tblcols': ('name',), 'wire': {}},
    'sets': {'key': None, 'skip': ('index',), 'ident': {'index': 'nez_set'},
             'tblcols': ('name',), 'wire': {}},
    'elemtypes': {'key': None}, 'events': {'key': None}, 'monmode': {'key': None},
    'plrmode': {'key': None}, 'compcode': {'key': None}, 'misscalc': {'key': None},
    'skillcalc': {'key': None}, 'monplace': {'key': None},
    'monequip': {'key': None, 'refpin': {'monster': 'monstats_id'},
                 'wire': {'monster': 'monstats_id'}},
    'monlvl': {'key': None}, 'monumod': {'key': None}, 'monseq': {'key': None},
    'objects': {'key': None}, 'shrines': {'key': None}, 'npc': {'key': None},
    'books': {'key': None, 'tblcols': ('name',)},
    'itemratio': {'key': None}, 'difficultylevels': {'key': None},
    'inventory': {'key': None},
    'charstats': {'key': 'class',
                  'refpin': {'startskill': 'skills', 'skill 1': 'skills',
                             'skill 2': 'skills', 'skill 3': 'skills',
                             'skill 4': 'skills', 'skill 5': 'skills',
                             'skill 6': 'skills', 'skill 7': 'skills',
                             'skill 8': 'skills', 'skill 9': 'skills',
                             'skill 10': 'skills'},
                  'wire': {'startskill': 'skills'},
                  'tblcols': ('strallskills', 'strskilltab1', 'strskilltab2',
                              'strskilltab3', 'strclassonly')},
    'hireling': {'key': None,
                 'refpin': {'skill1': 'skills', 'skill2': 'skills',
                            'skill3': 'skills', 'skill4': 'skills',
                            'skill5': 'skills', 'skill6': 'skills',
                            'defaultchance': None},
                 'wire': {}, 'tblcols': ('namefirst', 'namelast')},
    'levels': {'key': None,
               'refpin': dict([('mon%d' % i, 'monstats_id') for i in range(1, 11)] +
                              [('nmon%d' % i, 'monstats_id') for i in range(1, 11)] +
                              [('umon%d' % i, 'monstats_id') for i in range(1, 11)] +
                              [('cmon%d' % i, 'monstats_id') for i in range(1, 5)]),
               'wire': {}, 'revkey': ('levelname', 'levelwarp', 'entryfile')},
    'lvlprest': {'key': None}, 'lvltypes': {'key': None},
    'lvlsub': {'key': None}, 'lvlmaze': {'key': None},
    'treasureclassex': {'key': 'treasure class'},
    'superuniques': {'key': None, 'skip': ('superunique',),
                     'ident': {'superunique': 'nez_su'},
                     'tblcols': ('name',),
                     'refpin': {'class': 'monstats_id', 'monsound': 'monsounds',
                                'tc': 'tcex', 'tc(n)': 'tcex', 'tc(h)': 'tcex'},
                     'wire': {'class': 'monstats_id', 'monsound': 'monsounds',
                              'tc': 'tcex', 'tc(n)': 'tcex', 'tc(h)': 'tcex'}},
    'gems': {'key': 'name',
             'refpin': dict([('weaponmod%dcode' % i, 'properties_code') for i in (1, 2, 3)] +
                            [('helmmod%dcode' % i, 'properties_code') for i in (1, 2, 3)] +
                            [('shieldmod%dcode' % i, 'properties_code') for i in (1, 2, 3)] +
                            [('code', 'items_global')]),
             'wire': {}},
    'weapons': {'key': 'code', 'skip': ('name', 'openbetagfx', 'special'),
                'pin': {'cost': ('u32', 224)}, 'ident': {'name': 'nez_item'},
                'tblcols': ('namestr',)},
    'armor': {'key': 'code', 'skip': ('name', 'openbetagfx'),
              'pin': {'cost': ('u32', 224)}, 'ident': {'name': 'nez_item'},
              'tblcols': ('namestr',)},
    'misc': {'key': 'code', 'skip': ('name',),
             'pin': {'cost': ('u32', 224), 'levelreq': ('u8', 319),
                     'rarity': ('u8', 252)},
             'ident': {'name': 'nez_item'}, 'tblcols': ('namestr', 'spelldescstr')},
    'uniqueitems': {'key': 'index',
                    'refpin': dict([('prop%d' % i, 'properties_code') for i in range(1, 13)]),
                    'wire': {}},
    'setitems': {'key': 'index',
                 'refpin': dict([('prop%d' % i, 'properties_code') for i in range(1, 10)] +
                                [('aprop%da' % i, 'properties_code') for i in range(1, 6)] +
                                [('aprop%db' % i, 'properties_code') for i in range(1, 6)] +
                                [('set', 'sets')]),
                 'wire': {'set': 'sets'}},
    'runes': {'key': 'name',
              'refpin': dict([('itype%d' % i, 'itemtypes') for i in range(1, 7)] +
                             [('etype%d' % i, 'itemtypes') for i in range(1, 4)] +
                             [('rune%d' % i, 'misc_code') for i in range(1, 7)] +
                             [('t1code%d' % i, 'properties_code') for i in range(1, 8)]),
              'wire': {}},
    'magicprefix': {'key': None, 'tblcols': ('name',),
                    'refpin': dict([('mod%dcode' % i, 'properties_code') for i in (1, 2, 3)] +
                                   [('itype%d' % i, 'itemtypes') for i in range(1, 8)] +
                                   [('etype%d' % i, 'itemtypes') for i in range(1, 6)]),
                    'wire': {}},
    'magicsuffix': {'key': None, 'tblcols': ('name',),
                    'refpin': dict([('mod%dcode' % i, 'properties_code') for i in (1, 2, 3)] +
                                   [('itype%d' % i, 'itemtypes') for i in range(1, 8)] +
                                   [('etype%d' % i, 'itemtypes') for i in range(1, 6)]),
                    'wire': {}},
    'automagic': {'key': None, 'decoy': 'd2r', 'tblcols': ('name',),
                  'refpin': dict([('mod%dcode' % i, 'properties_code') for i in (1, 2, 3)] +
                                 [('itype%d' % i, 'itemtypes') for i in range(1, 8)] +
                                 [('etype%d' % i, 'itemtypes') for i in range(1, 6)]),
                  'wire': {}},
    'gamble': {'key': 'code', 'decoy': 'd2r'},
    'belts': {'key': None, 'decoy': 'd2r'},
    'uniqueprefix': {'key': None, 'pin': {'name': ('ref-u16', 0)},
                     'wire': {'name': '@tbl'}},
    'uniquesuffix': {'key': None, 'pin': {'name': ('ref-u16', 0)},
                     'wire': {'name': '@tbl'}},
    'uniqueappellation': {'key': None, 'pin': {'name': ('ref-u16', 0)},
                          'wire': {'name': '@tbl'}},
}

PHASE1 = ['itemstatcost', 'states', 'overlay', 'itemtypes', 'properties',
          'monstats2', 'monsounds', 'montype', 'monai', 'monprop', 'skilldesc',
          'missiles', 'monstats', 'skills', 'pettype', 'sets', 'elemtypes',
          'events', 'monmode', 'plrmode']
PHASE2 = ['superuniques', 'weapons', 'armor', 'misc', 'gems',
          'uniqueitems', 'setitems', 'runes', 'magicprefix', 'magicsuffix',
          'automagic', 'gamble', 'belts', 'charstats', 'hireling',
          'monequip', 'monlvl', 'monumod', 'monseq', 'objects', 'shrines',
          'npc', 'books', 'itemratio', 'difficultylevels', 'inventory',
          'lvlprest', 'lvltypes', 'lvlsub', 'lvlmaze', 'monplace',
          'uniqueprefix', 'uniquesuffix', 'uniqueappellation', 'compcode',
          'misscalc', 'skillcalc']

def main():
    P = Pipeline()
    # events + sounds + storepage + elemtypes code tables from decoy
    shdr, sdata = read_txt('sounds')
    P.ref.tables['sounds'] = [r[[h.lower() for h in shdr].index('sound')].strip()
                              for r in sdata]
    ehdr, edata = read_txt('events')
    P.ref.tables['events'] = [r[0].strip() for r in edata]
    lhdr, ldata = read_txt('elemtypes')
    ecodei = [h.lower() for h in lhdr].index('code')
    P.ref.tables['elemtypes_code'] = [r[ecodei].strip() if len(r) > ecodei else ''
                                      for r in ldata]
    phdr, pdata = read_d2r_txt('storepage')
    if phdr:
        P.ref.tables['storepage'] = [r[[h.lower() for h in phdr].index('code')].strip()
                                     for r in pdata]

    # -------- phase 1
    order_pass1 = ['itemstatcost', 'states', 'overlay', 'itemtypes', 'properties',
                   'monstats2', 'monsounds', 'montype', 'monai', 'monprop',
                   'skilldesc', 'missiles', 'pettype', 'sets', 'elemtypes',
                   'events', 'monmode', 'plrmode', 'monstats', 'skills']
    for name in order_pass1:
        cfg = CFG.get(name, {'key': None})
        try:
            P.process(name, cfg)
        except Exception as ex:
            print('  !! %s failed: %s' % (name, ex))
            continue
        # identity tables as soon as available
        ident = cfg.get('ident') or {}
        for col, prefix in ident.items():
            tname = {'itemstatcost': 'itemstatcost', 'states': 'states',
                     'overlay': 'overlay', 'itemtypes': 'itemtypes_name',
                     'properties': 'properties_code', 'monstats2': 'monstats2',
                     'monsounds': 'monsounds', 'montype': 'montype',
                     'monprop': 'monprop_id', 'skilldesc': 'skilldesc',
                     'missiles': 'missiles', 'monstats': 'monstats_id',
                     'skills': 'skills', 'pettype': 'pettype',
                     'sets': 'sets'}.get(name, name)
            P.make_ident(name, col, prefix, tname,
                         positional_first=(name == 'overlay'))
            if name == 'overlay':
                # keep the emitted file's name column identical to the table
                pass
        if name == 'itemtypes':
            # references use the CODE column, not the display name
            P.make_ident('itemtypes', 'code', '', 'itemtypes')
    # monmode codes table for skills summode
    mmh, mmd = read_txt('monmode')
    P.ref.tables['monmode_code'] = [r[1].strip() if len(r) > 1 else '' for r in mmd]
    muh, mud = read_txt('monumod')
    P.ref.tables['monumod_id'] = [r[0].strip() for r in mud]

    # treasureclassex early: its TC names are inline and monstats needs them
    try:
        tc_cfg = CFG['treasureclassex']
        tl, ta, tctx = P.process('treasureclassex', tc_cfg)
        thdr = tctx[0]
        thl = [h.lower() for h in thdr]
        tci = thl.index('treasure class')
        spec = None
        for k, s in tl.items():
            if k.lower() == 'treasure class':
                spec = s
        tcnames = []
        for bi, rec in enumerate(tctx[2]):
            v = zstr(rec, spec['off']) if spec and spec['type'] == 'str' else None
            tcnames.append(v or 'nez_tc%d' % bi)
        P.ref.tables['tcex'] = tcnames
        rows = P.emit_file('treasureclassex', tc_cfg)
        # ItemN cells that reference another treasure class are stored as
        # numeric TC indexes in the bin; map them back to TC names
        tcl = [h.lower() for h in thdr]
        fixed = 0
        for i in range(1, 11):
            cn = 'item%d' % i
            if cn not in tcl:
                continue
            ci2 = tcl.index(cn)
            for r in rows:
                if len(r) > ci2 and r[ci2].strip().isdigit():
                    idx = int(r[ci2].strip())
                    if 0 <= idx < len(tcnames):
                        r[ci2] = tcnames[idx]
                        fixed += 1
        with open(os.path.join(OUT, 'treasureclassex.txt'), 'w',
                  encoding='cp1252', errors='replace', newline='') as f:
            f.write('\t'.join(thdr) + '\r\n')
            for r in rows:
                f.write('\t'.join(r) + '\r\n')
        print('  tcex: %d numeric item refs mapped to TC names' % fixed)
    except Exception as ex:
        print('  !! tcex early failed:', ex)

    # re-derive skills/monstats with refpins now that tables exist
    for name in ['monstats', 'skills', 'missiles', 'states']:
        cfg = CFG[name]
        if not cfg.get('refpin'):
            continue
        layout, align, ctx = P.results[name]
        for col, tname in cfg['refpin'].items():
            if tname is None:
                continue
            table = P.ref.tables.get(tname)
            if not table:
                continue
            s = ref_vote(col, ctx, align, table)
            if s:
                for k in layout:
                    if k.lower() == col.lower():
                        cur = layout[k]
                        cur_sc = cur.get('score', -1) if cur['type'] not in ('MISS', 'EMPTY') else -1
                        if s['score'] > cur_sc or cur['type'] in ('MISS', 'EMPTY'):
                            layout[k] = s
        for col, spec in (cfg.get('pin_late') or {}).items():
            for k in layout:
                if k.lower() == col.lower():
                    layout[k] = {'type': spec[0], 'off': spec[1], 'score': -1,
                                 'src': 'pin', 'map': {}}

    # wire+emit phase 1 files
    for name in order_pass1:
        cfg = CFG.get(name, {'key': None})
        if name not in P.results:
            continue
        wiring = dict(cfg.get('wire') or {})
        for col, tname in (cfg.get('refpin') or {}).items():
            if tname:
                wiring.setdefault(col, tname)
        cfg2 = dict(cfg)
        cfg2['wire'] = wiring
        try:
            rows = P.emit_file(name, cfg2)
            if name == 'overlay':
                # write the positional identity names into the file itself
                hdr = P.results[name][2][0]
                hl2 = [h.lower() for h in hdr]
                ci2 = hl2.index('overlay')
                tab = P.ref.tables['overlay']
                for bi, r in enumerate(rows):
                    if bi < len(tab):
                        r[ci2] = tab[bi]
                with open(os.path.join(OUT, 'overlay.txt'), 'w',
                          encoding='cp1252', errors='replace', newline='') as f:
                    f.write('\t'.join(hdr) + '\r\n')
                    for r in rows:
                        f.write('\t'.join(r) + '\r\n')
        except Exception as ex:
            print('  !! emit %s failed: %s' % (name, ex))

    # misc identity for runes refs
    mh_, md_ = P.results.get('misc', (None, None, None))[:2] if 'misc' in P.results else (None, None)

    # -------- phase 2
    for name in PHASE2:
        cfg = CFG.get(name, {'key': None})
        try:
            layout, align, ctx = P.process(name, cfg)
        except Exception as ex:
            print('  !! %s failed: %s' % (name, ex))
            continue
        for col, tname in (cfg.get('refpin') or {}).items():
            if tname is None:
                continue
            table = P.ref.tables.get(tname)
            if not table:
                continue
            s = ref_vote(col, ctx, align, table)
            if s:
                for k in layout:
                    if k.lower() == col.lower():
                        cur = layout[k]
                        cur_sc = cur.get('score', -1) if cur['type'] not in ('MISS', 'EMPTY') else -1
                        if s['score'] > cur_sc or cur['type'] in ('MISS', 'EMPTY'):
                            layout[k] = s
        wiring = dict(cfg.get('wire') or {})
        for col, tname in (cfg.get('refpin') or {}).items():
            if tname:
                wiring.setdefault(col, tname)
        cfg2 = dict(cfg)
        cfg2['wire'] = wiring
        try:
            P.emit_file(name, cfg2)
        except Exception as ex:
            print('  !! emit %s failed: %s' % (name, ex))
        if name == 'misc':
            hdr = ctx[0]
            hl = [h.lower() for h in hdr]
            ci = hl.index('code')
            P.ref.tables['misc_code'] = [r[ci] for r in P.emitted[name]]
            glob = []
            for it in ('weapons', 'armor', 'misc'):
                ih = [h.lower() for h in P.results[it][2][0]]
                ici = ih.index('code')
                glob += [r[ici] for r in P.emitted[it]]
            P.ref.tables['items_global'] = glob
        if name == 'uniqueitems':
            # u16-read parameters that are really negative i16 values
            hdr = ctx[0]
            hl = [h.lower() for h in hdr]
            rows = P.emitted[name]
            fixcols = [i for i, h in enumerate(hl)
                       if h.startswith(('par', 'min', 'max'))]
            n = 0
            for r in rows:
                for ci in fixcols:
                    if len(r) > ci and r[ci].strip().isdigit():
                        v = int(r[ci])
                        if v > 32767:
                            r[ci] = str(v - 65536)
                            n += 1
            with open(os.path.join(OUT, 'uniqueitems.txt'), 'w',
                      encoding='cp1252', errors='replace', newline='') as f:
                f.write('\t'.join(hdr) + '\r\n')
                for r in rows:
                    f.write('\t'.join(r) + '\r\n')
            if n:
                print('  uniqueitems: %d negative params fixed' % n)
        if name == 'charstats':
            # 1.10 uses '0' for empty starting-item slots; D2R wants blanks
            hdr = ctx[0]
            hl = [h.lower() for h in hdr]
            rows = P.emitted[name]
            for i in range(1, 11):
                for suffix in ('item%d' % i, 'item%dloc' % i, 'item%dcount' % i):
                    if suffix in hl:
                        ci = hl.index(suffix)
                        base = hl.index('item%d' % i)
                        for r in rows:
                            if len(r) > ci and len(r) > base and r[base].strip() in ('0', ''):
                                r[ci] = ''
            with open(os.path.join(OUT, 'charstats.txt'), 'w',
                      encoding='cp1252', errors='replace', newline='') as f:
                f.write('\t'.join(hdr) + '\r\n')
                for r in rows:
                    f.write('\t'.join(r) + '\r\n')
        if name == 'treasureclassex':
            hdr = ctx[0]
            hl = [h.lower() for h in hdr]
            ci = hl.index('treasure class')
            P.ref.tables['tcex'] = [r[ci] for r in P.emitted[name]]

    # ---- levels: split-compiled across levels.bin + leveldefs.bin
    print('=== levels (dual-bin) ===')
    cfg = CFG['levels']
    layout, align, ctx = P.process('levels', cfg)
    for col, tname in (cfg.get('refpin') or {}).items():
        table = P.ref.tables.get(tname)
        if not table:
            continue
        s = ref_vote(col, ctx, align, table)
        if s:
            for k in layout:
                if k.lower() == col.lower():
                    cur = layout[k]
                    cur_sc = cur.get('score', -1) if cur['type'] not in ('MISS', 'EMPTY') else -1
                    if s['score'] > cur_sc or cur['type'] in ('MISS', 'EMPTY'):
                        layout[k] = s
    layoutB, alignB, ctxB = derive_layout('levels', key_col=None,
                                          bin_name='leveldefs', verbose=False)
    ldrecs, _ = read_bin('leveldefs')
    adopted = 0
    for col, sB in layoutB.items():
        if sB['type'] in ('MISS', 'EMPTY'):
            continue
        sA = layout.get(col)
        scA = sA.get('score', -1) if sA and sA['type'] not in ('MISS', 'EMPTY') else -1
        if sB.get('score', 0) > max(scA, 0.55):
            sB = dict(sB)
            sB['srcbin'] = 'leveldefs'
            layout[col] = sB
            adopted += 1
    print('  adopted %d columns from leveldefs.bin' % adopted)
    save_layout('levels', layout)
    wiring = dict(cfg.get('wire') or {})
    for col, tname in (cfg.get('refpin') or {}).items():
        if tname:
            wiring.setdefault(col, tname)
    cfg2 = dict(cfg)
    cfg2['wire'] = wiring
    resolvers = {c: (P.ref.tbl_res if t == '@tbl' else P.ref.table_resolver(t))
                 for c, t in wiring.items()}
    rows = emit('levels', cfg2, layout, align, ctx, resolvers=resolvers,
                alt_recs={'leveldefs': ldrecs})
    hdr = ctx[0]
    hl = [h.lower() for h in hdr]
    for col in cfg.get('revkey', ()):
        if col.lower() not in hl:
            continue
        ci = hl.index(col.lower())
        for r in rows:
            v = r[ci].strip()
            if v and v.lower() in P.val2key:
                r[ci] = P.val2key[v.lower()]
    with open(os.path.join(OUT, 'levels.txt'), 'w', encoding='cp1252',
              errors='replace', newline='') as f:
        f.write('\t'.join(hdr) + '\r\n')
        for r in rows:
            f.write('\t'.join(r) + '\r\n')
    print('DONE')

if __name__ == '__main__':
    main()
