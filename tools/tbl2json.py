# -*- coding: utf-8 -*-
"""Parse D2 .tbl string tables and dump a merged key->value map for the mod.
Priority: patchstring > expansionstring > string (patch wins)."""
import struct, json, os, sys

BASE = r'C:\Project2\nez109\extracted\data\local\LNG\ENG'
OUT = r'C:\Project2\nez109\tools\mod-strings.json'

def parse_tbl(path):
    with open(path, 'rb') as f:
        data = f.read()
    crc, nodes_num = struct.unpack_from('<HH', data, 0)
    hash_size, = struct.unpack_from('<I', data, 4)
    version = data[8]
    data_start, hash_max_tries, file_size = struct.unpack_from('<III', data, 9)
    if file_size != len(data):
        raise ValueError('%s: size mismatch (%d != %d)' % (path, file_size, len(data)))
    # after 21-byte header: WORD indices[nodes_num], then hash nodes (17 bytes each)
    node_off = 21 + nodes_num * 2
    entries = []
    for i in range(hash_size):
        off = node_off + i * 17
        used = data[off]
        if not used:
            continue
        index, = struct.unpack_from('<H', data, off + 1)
        key_off, val_off = struct.unpack_from('<II', data, off + 7)
        val_len, = struct.unpack_from('<H', data, off + 15)
        key_end = data.index(b'\x00', key_off)
        val_end = data.index(b'\x00', val_off)
        key = data[key_off:key_end].decode('cp1252')
        raw_val = data[val_off:val_end]
        # Nez TBL values are UTF-8 (the colour code prefix is C3 BF = 'ÿ');
        # decoding them as cp1252 produced the double-encoded 'Ã¿c' that
        # broke item names twice (CURRENT_STATUS §11.29, audit B 7).
        try:
            val = raw_val.decode('utf-8')
        except UnicodeDecodeError:
            val = raw_val.decode('cp1252')
        entries.append((index, key, val))
    entries.sort()
    return entries

if __name__ == '__main__':
    merged = {}
    counts = {}
    for name in ['string.tbl', 'expansionstring.tbl', 'patchstring.tbl']:
        entries = parse_tbl(os.path.join(BASE, name))
        counts[name] = len(entries)
        for idx, key, val in entries:
            merged[key] = val  # later files override earlier

    print('entry counts:', counts)
    print('merged unique keys:', len(merged))
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(merged, f, ensure_ascii=False, indent=0)
    # spot samples
    for k in list(merged)[:5]:
        print(repr(k), '=>', repr(merged[k][:60]))
