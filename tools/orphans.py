# -*- coding: utf-8 -*-
import sys, os, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mpqlib import MPQ, FLAG_ENCRYPTED, FLAG_IMPLODE, FLAG_COMPRESS, FLAG_EXISTS, decompress_sector

m = MPQ(r'C:\Project2\nez109\Nez mod 1.10\nez109.mpq')
names = m.listfile()

covered = {}
probe_extra = [n[:-4] + '.txt' for n in names if n.lower().endswith('.bin')]
probe_extra += [r'data\global\excel\TreasureClass.txt', r'data\global\excel\SoundEnviron.txt']
for n in names + ['(listfile)', '(attributes)', '(signature)'] + probe_extra:
    bi = m.find(n)
    if bi is not None:
        covered[bi] = n

# map hash entries to blocks for orphan hash info
orphan_hashes = {}
for he in m.hash_table:
    if he[4] not in (0xFFFFFFFF, 0xFFFFFFFE) and he[4] < m.block_count:
        orphan_hashes.setdefault(he[4], he)

print('%-5s %-9s %-9s %-10s %s' % ('blk', 'fsize', 'csize', 'flags', 'preview'))
for bi in range(m.block_count):
    if bi in covered:
        continue
    pos, cs, fs, fl = m.block_table[bi]
    if not (fl & FLAG_EXISTS):
        continue
    tag = []
    if fl & FLAG_ENCRYPTED:
        tag.append('ENC')
    preview = ''
    if not (fl & FLAG_ENCRYPTED):
        try:
            # read first sector only
            m.f.seek(pos)
            nsect = (fs + m.sector_size - 1) // m.sector_size
            raw = m.f.read((nsect + 1) * 4)
            offs = struct.unpack('<%dI' % (nsect + 1), raw)
            m.f.seek(pos + offs[0])
            chunk = m.f.read(offs[1] - offs[0])
            expect = min(m.sector_size, fs)
            if len(chunk) < expect:
                chunk = decompress_sector(chunk, expect, bool(fl & FLAG_IMPLODE))
            preview = repr(chunk[:90])
        except Exception as ex:
            preview = 'ERR %s: %s' % (type(ex).__name__, ex)
    print('%-5d %-9d %-9d 0x%08X %s %s' % (bi, fs, cs, fl, '+'.join(tag), preview))
