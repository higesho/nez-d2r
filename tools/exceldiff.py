# -*- coding: utf-8 -*-
"""Compare column headers: mod 1.10 txts vs vanilla D2R txts."""
import os

MOD = r'C:\Project2\nez109\extracted\data\global\excel'
VAN = r'C:\Project2\nez109\vanilla\D2R-Excel-main\base'

def headers(path):
    with open(path, 'rb') as f:
        line = f.readline()
    return [c.strip() for c in line.decode('cp1252', 'replace').rstrip('\r\n').split('\t')]

mod_files = {f.lower(): f for f in os.listdir(MOD) if f.lower().endswith('.txt')}
van_files = {f.lower(): f for f in os.listdir(VAN) if f.lower().endswith('.txt')}

print('%-22s %-5s %-5s  %s' % ('file', 'mod#', 'd2r#', 'notes'))
for lf in sorted(mod_files):
    mf = os.path.join(MOD, mod_files[lf])
    if lf not in van_files:
        print('%-22s %-5d %-5s  NOT IN D2R' % (lf, len(headers(mf)), '-'))
        continue
    vf = os.path.join(VAN, van_files[lf])
    mh = headers(mf)
    vh = headers(vf)
    mset = {h.lower() for h in mh if h and not h.startswith('*')}
    vset = {h.lower() for h in vh if h and not h.startswith('*')}
    missing = vset - mset   # D2R expects, mod lacks -> defaults
    extra = mset - vset     # mod has, D2R ignores
    note = ''
    if missing:
        note += 'MISSING(%d): %s ' % (len(missing), ','.join(sorted(missing)[:12]))
    if extra:
        note += '| extra(%d): %s' % (len(extra), ','.join(sorted(extra)[:8]))
    print('%-22s %-5d %-5d  %s' % (lf, len(mh), len(vh), note[:220]))

print()
print('--- in D2R base but not shipped by mod as txt (bins only or absent) ---')
for lf in sorted(van_files):
    if lf not in mod_files:
        print(' ', lf)
