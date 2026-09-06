# -*- coding: utf-8 -*-
"""Decode Diablo II DCC sprite animations to indexed-color frames.

DCC is the bit-packed animation format classic D2 uses for monsters and
characters (DC6, handled by dc6sprite.py, is the uncompressed sibling).
All frames of one direction share a frame buffer divided into 4x4 cells,
and decoding runs in two stages: first a "pixel buffer" of per-cell 4-entry
colour tables is built, then the frames are painted by reading 0/1/2-bit
indices into those tables.

Ported from the OpenDiablo2 reference decoder (d2common/d2fileformats/d2dcc),
which is the practical spec for the cell layout and stream ordering:
https://github.com/OpenDiablo2/OpenDiablo2

Callers colour the result with a palette; index 0 is transparent.
"""
import struct

# Field widths are stored as a 4-bit code indexing this table.
BIT_WIDTH = (0, 1, 2, 4, 6, 8, 10, 12, 14, 16, 20, 24, 26, 28, 30, 32)
PIXEL_MASK_BITS = (0, 1, 1, 2, 1, 2, 2, 3, 1, 2, 2, 3, 2, 3, 3, 4)
CELL_SIZE = 4


class BitReader:
    """LSB-first bit reader over a bytes object."""

    __slots__ = ("data", "pos")

    def __init__(self, data, bit_pos=0):
        self.data = data
        self.pos = bit_pos

    def read(self, n):
        if n <= 0:
            return 0
        value = 0
        data = self.data
        pos = self.pos
        for i in range(n):
            p = pos + i
            value |= ((data[p >> 3] >> (p & 7)) & 1) << i
        self.pos = pos + n
        return value

    def read_signed(self, n):
        if n <= 0:
            return 0
        value = self.read(n)
        if value & (1 << (n - 1)):
            value -= 1 << n
        return value

    def align(self):
        self.pos = (self.pos + 7) & ~7


class Frame:
    __slots__ = ("width", "height", "xoffset", "yoffset", "bottom_up",
                 "left", "top", "cols", "rows", "cells", "pixels")


class Cell:
    __slots__ = ("x", "y", "w", "h")

    def __init__(self, x, y, w, h):
        self.x, self.y, self.w, self.h = x, y, w, h


def _split(total, first=None):
    """Cell sizes along one axis: `first`, then 4s, then the remainder."""
    if first is None:
        count = 1 + (total - 1) // CELL_SIZE if total > 0 else 1
        if count == 1:
            return [total]
        return [CELL_SIZE] * (count - 1) + [total - CELL_SIZE * (count - 1)]
    if (total - first) <= 1:
        return [total]
    tmp = total - first - 1
    count = 2 + tmp // CELL_SIZE
    if tmp % CELL_SIZE == 0:
        count -= 1
    if count == 1:
        return [total]
    return [first] + [CELL_SIZE] * (count - 2) + [total - first - CELL_SIZE * (count - 2)]


def decode_direction(data, direction=0):
    """Decode one direction.

    Returns (frames, width, height, left, top); each frame carries a
    `pixels` bytes object of width*height palette indices.
    """
    if len(data) < 15 or data[0] != 0x74:
        raise ValueError("not a DCC file")
    directions = data[2]
    frames_per_dir = struct.unpack_from("<I", data, 3)[0]
    if not 0 <= direction < directions:
        raise ValueError(f"direction {direction} of {directions}")

    br = BitReader(data, struct.unpack_from("<I", data, 15 + direction * 4)[0] * 8)
    br.read(32)                                  # OutSizeCoded, unused
    compression = br.read(2)
    var0_bits = BIT_WIDTH[br.read(4)]
    width_bits = BIT_WIDTH[br.read(4)]
    height_bits = BIT_WIDTH[br.read(4)]
    xoff_bits = BIT_WIDTH[br.read(4)]
    yoff_bits = BIT_WIDTH[br.read(4)]
    optional_bits = BIT_WIDTH[br.read(4)]
    coded_bits = BIT_WIDTH[br.read(4)]

    frames = []
    for _ in range(frames_per_dir):
        f = Frame()
        br.read(var0_bits)
        f.width = br.read(width_bits)
        f.height = br.read(height_bits)
        f.xoffset = br.read_signed(xoff_bits)
        f.yoffset = br.read_signed(yoff_bits)
        n_optional = br.read(optional_bits)
        br.read(coded_bits)
        f.bottom_up = br.read(1) == 1
        f.left = f.xoffset
        f.top = f.yoffset if f.bottom_up else f.yoffset - f.height + 1
        if n_optional:
            raise NotImplementedError("optional frame data")
        frames.append(f)

    equal_size = br.read(20) if compression & 0x02 else 0
    mask_size = br.read(20)
    encoding_size = br.read(20) if compression & 0x01 else 0
    raw_size = br.read(20) if compression & 0x01 else 0
    palette = [i for i in range(256) if br.read(1)]

    equal = BitReader(data, br.pos)
    mask = BitReader(data, equal.pos + equal_size)
    encoding = BitReader(data, mask.pos + mask_size)
    raw = BitReader(data, encoding.pos + encoding_size)
    pcd = BitReader(data, raw.pos + raw_size)

    left = min(f.left for f in frames)
    top = min(f.top for f in frames)
    width = max(f.left + f.width for f in frames) - left
    height = max(f.top + f.height for f in frames) - top

    # Direction cell grid.
    dir_cols = _split(width)
    dir_rows = _split(height)
    ncols, nrows = len(dir_cols), len(dir_rows)

    # Per-frame cell layout.
    for f in frames:
        f.cols = _split(f.width, CELL_SIZE - ((f.left - left) % CELL_SIZE))
        f.rows = _split(f.height, CELL_SIZE - ((f.top - top) % CELL_SIZE))
        f.cells = []
        oy = f.top - top
        for ch in f.rows:
            ox = f.left - left
            for cw in f.cols:
                f.cells.append(Cell(ox, oy, cw, ch))
                ox += cw
            oy += ch

    # ---- stage 1: fill the pixel buffer -------------------------------
    pixel_buffer = []                       # (values[4], frame_idx, frame_cell_idx)
    cell_buffer = [None] * (ncols * nrows)  # direction cell -> last entry index
    for fi, f in enumerate(frames):
        origin_x = (f.left - left) // CELL_SIZE
        origin_y = (f.top - top) // CELL_SIZE
        for cy in range(len(f.rows)):
            for cx in range(len(f.cols)):
                current = origin_x + cx + (origin_y + cy) * ncols
                old = cell_buffer[current]
                if old is not None:
                    if equal_size > 0 and equal.read(1):
                        continue
                    pixel_mask = mask.read(4)
                else:
                    pixel_mask = 0x0F

                stack = [0, 0, 0, 0]
                last = 0
                n_bits = PIXEL_MASK_BITS[pixel_mask]
                enc = encoding.read(1) if (n_bits and encoding_size > 0) else 0
                decoded = 0
                for i in range(n_bits):
                    if enc:
                        stack[i] = raw.read(8)
                    else:
                        # Displacement chains may run past 255; compare the
                        # untruncated value, as the reference decoder does,
                        # or the run-terminating equality fires early.
                        value = last
                        d = pcd.read(4)
                        value += d
                        while d == 15:
                            d = pcd.read(4)
                            value += d
                        stack[i] = value
                    if stack[i] == last:
                        stack[i] = 0
                        break
                    last = stack[i]
                    decoded += 1

                values = [0, 0, 0, 0]
                idx = decoded - 1
                prev = pixel_buffer[old][0] if old is not None else (0, 0, 0, 0)
                for i in range(4):
                    if pixel_mask & (1 << i):
                        if idx >= 0:
                            values[i] = stack[idx]
                            idx -= 1
                        else:
                            values[i] = 0
                    else:
                        values[i] = prev[i]
                pixel_buffer.append((tuple(values), fi, cx + cy * len(f.cols)))
                cell_buffer[current] = len(pixel_buffer) - 1

    # Codes -> palette values (truncating to a byte here, as the reference
    # decoder does when it stores the stack into the pixel buffer).
    pixel_buffer = [
        (tuple(palette[v & 0xFF] if (v & 0xFF) < len(palette) else 0
               for v in values), fi, ci)
        for values, fi, ci in pixel_buffer
    ]

    # ---- stage 2: paint the frames ------------------------------------
    canvas = bytearray(width * height)
    last_cell = [None] * (ncols * nrows)     # direction cell -> Cell last drawn
    pb_idx = 0
    for fi, f in enumerate(frames):
        out = bytearray(width * height)
        for ci, cell in enumerate(f.cells):
            index = (cell.x // CELL_SIZE) + (cell.y // CELL_SIZE) * ncols
            prev = last_cell[index]
            entry = pixel_buffer[pb_idx] if pb_idx < len(pixel_buffer) else None
            if entry is None or entry[1] != fi or entry[2] != ci:
                # Cell unchanged: reuse what the buffer already holds.
                if prev is None or cell.w != prev.w or cell.h != prev.h:
                    for y in range(cell.h):
                        row = (cell.y + y) * width + cell.x
                        for x in range(cell.w):
                            canvas[row + x] = 0
                else:
                    for y in range(cell.h):
                        dst = (cell.y + y) * width + cell.x
                        src = (prev.y + y) * width + prev.x
                        canvas[dst:dst + cell.w] = canvas[src:src + cell.w]
                    for y in range(cell.h):
                        row = (cell.y + y) * width + cell.x
                        out[row:row + cell.w] = canvas[row:row + cell.w]
            else:
                values = entry[0]
                if values[0] == values[1]:
                    fill = values[0]
                    for y in range(cell.h):
                        row = (cell.y + y) * width + cell.x
                        for x in range(cell.w):
                            canvas[row + x] = fill
                else:
                    bits = 2 if values[1] != values[2] else 1
                    for y in range(cell.h):
                        row = (cell.y + y) * width + cell.x
                        for x in range(cell.w):
                            canvas[row + x] = values[pcd.read(bits)]
                for y in range(cell.h):
                    row = (cell.y + y) * width + cell.x
                    out[row:row + cell.w] = canvas[row:row + cell.w]
                pb_idx += 1
            last_cell[index] = cell
        f.pixels = bytes(out)

    return frames, width, height, left, top


def header(data):
    """Cheap structural read: (directions, frames_per_dir, final_dc6_size)."""
    if len(data) < 15 or data[0] != 0x74:
        return None
    return (data[2], struct.unpack_from("<I", data, 3)[0],
            struct.unpack_from("<I", data, 11)[0])
