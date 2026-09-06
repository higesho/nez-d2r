# -*- coding: utf-8 -*-
"""Minimal MPQ v1 reader for Diablo II era archives (pure stdlib)."""
import struct, zlib, bz2, os, sys

MPQ_MAGIC = b'MPQ\x1a'

FLAG_IMPLODE     = 0x00000100
FLAG_COMPRESS    = 0x00000200
FLAG_ENCRYPTED   = 0x00010000
FLAG_FIX_KEY     = 0x00020000
FLAG_SINGLE_UNIT = 0x01000000
FLAG_DELETE      = 0x02000000
FLAG_SECTOR_CRC  = 0x04000000
FLAG_EXISTS      = 0x80000000

# ---- crypt table ----
_crypt = [0] * 0x500
def _init_crypt():
    seed = 0x00100001
    for i in range(0x100):
        idx = i
        for _ in range(5):
            seed = (seed * 125 + 3) % 0x2AAAAB
            t1 = (seed & 0xFFFF) << 16
            seed = (seed * 125 + 3) % 0x2AAAAB
            t2 = seed & 0xFFFF
            _crypt[idx] = t1 | t2
            idx += 0x100
_init_crypt()

def hash_string(s, htype):
    seed1 = 0x7FED7FED
    seed2 = 0xEEEEEEEE
    for ch in s.upper().replace('/', '\\'):
        c = ord(ch)
        seed1 = (_crypt[(htype << 8) + c] ^ (seed1 + seed2)) & 0xFFFFFFFF
        seed2 = (c + seed1 + seed2 + (seed2 << 5) + 3) & 0xFFFFFFFF
    return seed1

def decrypt(data, key):
    """data: bytes (length multiple of 4), returns bytes"""
    n = len(data) // 4
    vals = list(struct.unpack('<%dI' % n, data[:n*4]))
    seed = 0xEEEEEEEE
    key = key & 0xFFFFFFFF
    out = []
    for v in vals:
        seed = (seed + _crypt[0x400 + (key & 0xFF)]) & 0xFFFFFFFF
        ch = v ^ ((key + seed) & 0xFFFFFFFF)
        ch &= 0xFFFFFFFF
        key = (((~key << 0x15) + 0x11111111) & 0xFFFFFFFF) | (key >> 0x0B)
        seed = (ch + seed + (seed << 5) + 3) & 0xFFFFFFFF
        out.append(ch)
    res = struct.pack('<%dI' % n, *out)
    return res + data[n*4:]

# ---- PKWARE DCL explode (loaded lazily from pkexplode.py if needed) ----
_explode = None
def pk_explode(data):
    global _explode
    if _explode is None:
        from pkexplode import explode as _e
        _explode = _e
    return _explode(data)

def _huff_decompress(data):
    from huffman import decompress as h
    return h(data)

def _adpcm_decompress(data, channels):
    from adpcm import decompress as a
    return a(data, channels)

def decompress_sector(data, out_size, imploded):
    if imploded:
        return pk_explode(data)
    if len(data) >= out_size:
        return data  # stored raw
    mask = data[0]
    buf = data[1:]
    # decompression order (reverse of compression): huffman/zlib/pkware/bzip2, then adpcm
    if mask & 0x10:
        buf = bz2.decompress(buf)
    if mask & 0x02:
        buf = zlib.decompress(buf)
    if mask & 0x08:
        buf = pk_explode(buf)
    if mask & 0x01:
        buf = _huff_decompress(buf)
    if mask & 0x80:
        buf = _adpcm_decompress(buf, 2)
    elif mask & 0x40:
        buf = _adpcm_decompress(buf, 1)
    known = 0x10 | 0x02 | 0x08 | 0x01 | 0x80 | 0x40
    if mask & ~known:
        raise ValueError('unknown compression mask 0x%02X' % mask)
    return buf

class MPQ:
    def __init__(self, path):
        self.f = open(path, 'rb')
        hdr = self.f.read(32)
        if hdr[:4] != MPQ_MAGIC:
            raise ValueError('not an MPQ')
        (self.header_size, self.archive_size, self.fmt, self.block_shift,
         self.hash_pos, self.block_pos, self.hash_count, self.block_count) = \
            struct.unpack('<IIHHIIII', hdr[4:32])
        self.sector_size = 512 << self.block_shift
        # hash table
        self.f.seek(self.hash_pos)
        raw = self.f.read(self.hash_count * 16)
        raw = decrypt(raw, hash_string('(hash table)', 3))
        self.hash_table = [struct.unpack('<IIHHI', raw[i*16:(i+1)*16])
                           for i in range(self.hash_count)]  # (nameA, nameB, locale, platform, block_index)
        # block table
        self.f.seek(self.block_pos)
        raw = self.f.read(self.block_count * 16)
        raw = decrypt(raw, hash_string('(block table)', 3))
        self.block_table = [struct.unpack('<IIII', raw[i*16:(i+1)*16])
                            for i in range(self.block_count)]  # (pos, csize, fsize, flags)

    def find(self, name):
        idx = hash_string(name, 0) & (self.hash_count - 1)
        a = hash_string(name, 1)
        b = hash_string(name, 2)
        for i in range(self.hash_count):
            e = self.hash_table[(idx + i) & (self.hash_count - 1)]
            if e[4] == 0xFFFFFFFF:
                return None
            if e[4] == 0xFFFFFFFE:
                continue
            if e[0] == a and e[1] == b:
                return e[4]
        return None

    def read_file(self, name, block_index=None):
        if block_index is None:
            block_index = self.find(name)
            if block_index is None:
                raise KeyError(name)
        pos, csize, fsize, flags = self.block_table[block_index]
        if not (flags & FLAG_EXISTS) or (flags & FLAG_DELETE):
            raise KeyError('%s deleted' % name)
        self.f.seek(pos)
        key = None
        if flags & FLAG_ENCRYPTED:
            base = name.replace('/', '\\').rsplit('\\', 1)[-1]
            key = hash_string(base, 3)
            if flags & FLAG_FIX_KEY:
                key = ((key + pos) ^ fsize) & 0xFFFFFFFF
        compressed = flags & (FLAG_COMPRESS | FLAG_IMPLODE)
        imploded = bool(flags & FLAG_IMPLODE)
        if flags & FLAG_SINGLE_UNIT:
            data = self.f.read(csize)
            if key is not None:
                data = decrypt(data, key)
            if compressed and csize < fsize:
                data = decompress_sector(data, fsize, imploded)
            return data[:fsize]
        if not compressed:
            data = self.f.read(fsize)
            if key is not None:
                # sector-wise decryption
                out = bytearray()
                nsect = (fsize + self.sector_size - 1) // self.sector_size
                for i in range(nsect):
                    chunk = data[i*self.sector_size:(i+1)*self.sector_size]
                    out += decrypt(chunk, (key + i) & 0xFFFFFFFF)
                data = bytes(out)
            return data
        nsect = (fsize + self.sector_size - 1) // self.sector_size
        tbl_len = nsect + 1
        if flags & FLAG_SECTOR_CRC:
            tbl_len += 1
        raw = self.f.read(tbl_len * 4)
        if key is not None:
            raw = decrypt(raw, (key - 1) & 0xFFFFFFFF)
        offs = struct.unpack('<%dI' % tbl_len, raw)
        out = bytearray()
        for i in range(nsect):
            self.f.seek(pos + offs[i])
            chunk = self.f.read(offs[i+1] - offs[i])
            if key is not None:
                chunk = decrypt(chunk, (key + i) & 0xFFFFFFFF)
            expect = min(self.sector_size, fsize - i * self.sector_size)
            if len(chunk) < expect:
                chunk = decompress_sector(chunk, expect, imploded)
            out += chunk[:expect]
        return bytes(out)

    def listfile(self):
        data = self.read_file('(listfile)')
        names = data.replace(b'\r\n', b'\n').replace(b'\r', b'\n').split(b'\n')
        return [n.decode('latin-1') for n in names if n.strip()]
