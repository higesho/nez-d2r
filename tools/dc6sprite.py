# -*- coding: utf-8 -*-
"""DC6 (paletted legacy frames) -> D2R SpA1 sprite (RGBA) converter.

DC6 layout (per dschu012/dc6png):
  header 0x18: version, flags, encoding, termination, directions, framesPerDir
  u32 framePointers[dirs*frames]
  frame header 0x20: flip, width, height, offsetX, offsetY, unk, nextBlock, length
  RLE: 0x80 = end of line (rows stored bottom-up), high bit = transparent run
       of (n & 0x7F), else n literal palette bytes. Palette index 0 = transparent.

SpA1 sprite (per eezstreet/D2RModding-SpriteEdit saveAsSprite):
  0x00 'SpA1' | 0x04 u16 version=31 | 0x06 u16 frame_width | 0x08 i32 total_w
  0x0C i32 h | 0x14 u32 frame_count | pixels RGBA at 0x28
"""
import struct, zlib, os

def load_palette(path):
    with open(path, 'rb') as f:
        raw = f.read()
    # pal.dat is BGR
    return [(raw[i*3+2], raw[i*3+1], raw[i*3]) for i in range(256)]

class DC6Frame:
    __slots__ = ('width', 'height', 'offx', 'offy', 'rows')
    def __init__(self, buf):
        (flip, self.width, self.height, self.offx, self.offy,
         unk, nextblock, length) = struct.unpack_from('<IIIiiIII', buf, 0)
        self.rows = [bytearray(self.width) for _ in range(self.height)]
        x, y = 0, self.height - 1
        i = 0x20
        end = 0x20 + length
        while i < end and y >= 0:
            b = buf[i]; i += 1
            if b == 0x80:
                x = 0; y -= 1
            elif b & 0x80:
                x += b & 0x7F
            else:
                self.rows[y][x:x+b] = buf[i:i+b]
                x += b; i += b
    def rgba(self, palette):
        out = bytearray(self.width * self.height * 4)
        for y in range(self.height):
            row = self.rows[y]
            base = y * self.width * 4
            for x in range(self.width):
                idx = row[x]
                if idx == 0:
                    continue
                r, g, b = palette[idx]
                o = base + x * 4
                out[o] = r; out[o+1] = g; out[o+2] = b; out[o+3] = 255
        return bytes(out)

def parse_dc6(data):
    version, flags, encoding, term, dirs, fpd = struct.unpack_from('<IIIIII', data, 0)
    n = dirs * fpd
    ptrs = struct.unpack_from('<%dI' % n, data, 0x18)
    frames = []
    for i in range(n):
        endp = ptrs[i+1] if i + 1 < n else len(data)
        frames.append(DC6Frame(data[ptrs[i]:endp]))
    return frames

def atlas_rgba(frames, palette, cell_w=None, cell_h=None):
    """Place frames left-to-right in fixed-size cells (top-left anchored)."""
    if cell_w is None:
        cell_w = max(f.width for f in frames)
    if cell_h is None:
        cell_h = max(f.height for f in frames)
    total_w = cell_w * len(frames)
    out = bytearray(total_w * cell_h * 4)
    for fi, f in enumerate(frames):
        rgba = f.rgba(palette)
        for y in range(min(f.height, cell_h)):
            src = y * f.width * 4
            dst = (y * total_w + fi * cell_w) * 4
            n = min(f.width, cell_w) * 4
            out[dst:dst+n] = rgba[src:src+n]
    return bytes(out), total_w, cell_h

def write_sprite(path, rgba, width, height, frame_count=1, frame_w=None, offset=(0, 0)):
    """Write a D2R SpA1 sprite.

    ``frame_w`` is the drawn width of one frame.  D2R derives the cell start
    from the frame index (u0 = index / frame_count) but the sampled width from
    this field (u1 = u0 + frame_w / width), so a sheet may pad each cell -- the
    official skill sheets are 132px cells holding 130px frames.  Defaults to an
    unpadded strip.  ``offset`` is the (x, y) the engine subtracts from the draw
    position (D2R.exe 0x5e0996: x -= offset.x * uiScale), so a negative value
    shifts the image right/down; official sprites all ship zeros.
    """
    frames = max(frame_count, 1)
    if frame_w is None:
        frame_w = width // frames
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(b'SpA1')
        f.write(struct.pack('<HH', 31, frame_w))
        f.write(struct.pack('<ii', width, height))
        f.write(struct.pack('<hh', offset[0], offset[1]))
        f.write(struct.pack('<I', frames))
        # official SpA1 headers: 8 zero bytes, RGBA payload size at 0x20, bpp (4) at 0x24
        f.write(b'\x00' * 8)
        f.write(struct.pack('<II', width * height * 4, 4))
        f.write(rgba)

def downscale_half(rgba, w, h):
    nw, nh = max(w // 2, 1), max(h // 2, 1)
    out = bytearray(nw * nh * 4)
    for y in range(nh):
        for x in range(nw):
            acc = [0, 0, 0, 0]
            for dy in (0, 1):
                for dx in (0, 1):
                    sx = min(x*2+dx, w-1); sy = min(y*2+dy, h-1)
                    o = (sy * w + sx) * 4
                    for c in range(4):
                        acc[c] += rgba[o+c]
            o = (y * nw + x) * 4
            for c in range(4):
                out[o+c] = acc[c] // 4
    return bytes(out), nw, nh

def write_png(path, rgba, w, h):
    """Minimal PNG writer for visual verification."""
    raw = b''.join(b'\x00' + rgba[y*w*4:(y+1)*w*4] for y in range(h))
    comp = zlib.compress(raw, 9)
    def chunk(tag, data):
        c = tag + data
        return struct.pack('>I', len(data)) + c + struct.pack('>I', zlib.crc32(c) & 0xFFFFFFFF)
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n')
        f.write(chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)))
        f.write(chunk(b'IDAT', comp))
        f.write(chunk(b'IEND', b''))
