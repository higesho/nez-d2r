# -*- coding: utf-8 -*-
"""Full column lists for files that need remapping decisions."""
import os

MOD = r'C:\Project2\nez109\extracted\data\global\excel'
VAN = r'C:\Project2\nez109\vanilla\D2R-Excel-main\base'

def headers(path):
    with open(path, 'rb') as f:
        line = f.readline()
    return [c.strip() for c in line.decode('cp1252', 'replace').rstrip('\r\n').split('\t')]

FILES = ['monstats.txt', 'levels.txt', 'skills.txt', 'itemtypes.txt', 'runes.txt',
         'shrines.txt', 'uniqueitems.txt', 'setitems.txt', 'states.txt', 'overlay.txt',
         'objects.txt', 'treasureclassex.txt', 'hireling.txt', 'missiles.txt']

for fn in FILES:
    mh = headers(os.path.join(MOD, fn))
    vh = headers(os.path.join(VAN, fn))
    mset = {h.lower() for h in mh if h and not h.startswith('*')}
    vset = {h.lower() for h in vh if h and not h.startswith('*')}
    print('=====', fn)
    print('  D2R-only :', sorted(vset - mset))
    print('  mod-only :', sorted(mset - vset))
