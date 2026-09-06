# -*- coding: utf-8 -*-
"""Render front/side/back reference sheets for the Nez monster tokens.

These feed AI 3D reconstruction, so each token gets three clean views from
its idle (NU) animation, plus a combined sheet.

Direction indices were identified empirically against the Act 5 Barbarian
(token 0A): for an 8-direction file, 0 is the west-facing profile, 2 is the
back, 6 is the front.  Indices scale with the direction count, so a 16- or
32-direction file picks the equivalent angles.

Note the projection: D2 sprites are drawn from the game's fixed overhead
isometric camera, so "front" is a three-quarter down-angled view, not an
orthographic front elevation.  Anything reconstructing geometry from these
needs to know that.

Usage: python threeview.py [out_dir]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dccdec
from dc6sprite import write_png
from mpqlib import MPQ

D2 = r"E:\GAMES\Diablo II"
ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "extracted", "data", "global", "monsters")
MODE_ORDER = ("nu", "wl", "rn", "a1", "sc", "s1", "gh")
LAYER_ORDER = ("lg", "tr", "ra", "la", "rh", "lh", "sh", "hd",
               "s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8")
# Fractions of the direction count, from the 8-direction mapping above.
VIEWS = (("front", 6, 8), ("side", 0, 8), ("back", 2, 8))


def palette():
    return MPQ(os.path.join(D2, "d2data.mpq")).read_file(
        r"data\global\palette\ACT1\pal.dat")


def token_files(token):
    path = os.path.join(ROOT, token)
    if not os.path.isdir(path):
        path = os.path.join(ROOT, token.lower())
    out = []
    for base, _, files in os.walk(path):
        for f in files:
            if f.lower().endswith(".dcc"):
                out.append(os.path.join(base, f))
    return out


def pick_mode(files, token):
    by_mode = {}
    tl = len(token)
    for p in files:
        stem = os.path.basename(p).lower()[:-4]
        rest = stem[tl:]
        if len(rest) < 7:
            continue
        by_mode.setdefault(rest[5:7], []).append(p)
    for mode in MODE_ORDER:
        if mode in by_mode:
            return mode, by_mode[mode]
    if by_mode:
        m = sorted(by_mode)[0]
        return m, by_mode[m]
    return None, []


def layer_key(path, token):
    comp = os.path.basename(path).lower()[len(token):len(token) + 2]
    return LAYER_ORDER.index(comp) if comp in LAYER_ORDER else len(LAYER_ORDER)


def strip_background(indexed, width, height):
    """Remove a render background left baked into the sprite.

    Two of the cut-content tokens (DK, SV) were never cleaned up and carry a
    solid grey (palette index 219) behind the creature instead of
    transparency.  Only the region connected to the border is cleared, so a
    body that happens to use the same index keeps its pixels.
    """
    view = memoryview(indexed)
    border = [view[x] for x in range(width)]
    border += [view[(height - 1) * width + x] for x in range(width)]
    border += [view[y * width] for y in range(height)]
    border += [view[y * width + width - 1] for y in range(height)]
    if not border:
        return indexed
    dominant = max(set(border), key=border.count)
    if dominant == 0 or border.count(dominant) / len(border) <= 0.9:
        return indexed

    out = bytearray(indexed)
    stack = []
    for x in range(width):
        stack.append(x)
        stack.append((height - 1) * width + x)
    for y in range(height):
        stack.append(y * width)
        stack.append(y * width + width - 1)
    seen = bytearray(width * height)
    while stack:
        i = stack.pop()
        if seen[i] or out[i] != dominant:
            continue
        seen[i] = 1
        out[i] = 0
        x, y = i % width, i // width
        if x > 0:
            stack.append(i - 1)
        if x + 1 < width:
            stack.append(i + 1)
        if y > 0:
            stack.append(i - width)
        if y + 1 < height:
            stack.append(i + width)
    return out


def compose(group, token, direction, pal):
    """Composite a token's component layers for one direction; frame 0 (rest)."""
    layers = []
    for p in sorted(group, key=lambda x: layer_key(x, token))[:8]:
        data = open(p, "rb").read()
        head = dccdec.header(data)
        if not head:
            continue
        ndirs = head[0]
        idx = direction if direction < ndirs else direction % ndirs
        try:
            frames, w, h, left, top = dccdec.decode_direction(data, idx)
        except Exception:
            continue
        if frames and w > 0 and h > 0:
            layers.append((frames[0].pixels, w, h, left, top))
    if not layers:
        return None
    left = min(l[3] for l in layers)
    top = min(l[4] for l in layers)
    width = max(l[3] + l[1] for l in layers) - left
    height = max(l[4] + l[2] for l in layers) - top
    if width <= 0 or height <= 0 or width * height > 4_000_000:
        return None
    canvas = bytearray(width * height)
    for px, w, h, lx, ly in layers:
        px = strip_background(px, w, h)
        ox, oy = lx - left, ly - top
        for y in range(h):
            row = y * w
            dst = (y + oy) * width + ox
            for x in range(w):
                v = px[row + x]
                if v:
                    canvas[dst + x] = v
    return canvas, width, height


def to_rgba(indexed, pal):
    out = bytearray()
    for v in indexed:
        if v:
            out += bytes((pal[v * 3 + 2], pal[v * 3 + 1], pal[v * 3], 255))
        else:
            out += b"\x00\x00\x00\x00"
    return bytes(out)


def safe(token):
    return "".join(c if c.isalnum() else f"_{ord(c):02x}" for c in token)


def sheet(views, pal, path, gap=12):
    """Front | side | back on one row, aligned on a common baseline."""
    width = sum(v[1] for v in views) + gap * (len(views) + 1)
    height = max(v[2] for v in views) + gap * 2
    canvas = bytearray(width * height)
    x = gap
    for indexed, w, h in views:
        oy = height - gap - h            # baseline-aligned
        for y in range(h):
            src = y * w
            dst = (y + oy) * width + x
            for i in range(w):
                v = indexed[src + i]
                if v:
                    canvas[dst + i] = v
        x += w + gap
    write_png(path, to_rgba(canvas, pal), width, height)
    return width, height


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else "build/threeview"
    os.makedirs(out_dir, exist_ok=True)
    pal = palette()
    tokens = sorted(t.upper() for t in os.listdir(ROOT)
                    if os.path.isdir(os.path.join(ROOT, t)))
    done = 0
    for token in tokens:
        files = token_files(token)
        mode, group = pick_mode(files, token)
        if not group:
            print(f"{token}: no animation")
            continue
        head = dccdec.header(open(group[0], "rb").read())
        ndirs = head[0] if head else 8
        folder = os.path.join(out_dir, safe(token))
        os.makedirs(folder, exist_ok=True)
        rendered = []
        for name, num, den in VIEWS:
            result = compose(group, token, ndirs * num // den, pal)
            if not result:
                continue
            indexed, w, h = result
            write_png(os.path.join(folder, f"{safe(token)}_{name}.png"),
                      to_rgba(indexed, pal), w, h)
            rendered.append((indexed, w, h))
        if len(rendered) == len(VIEWS):
            sw, sh = sheet(rendered, pal,
                           os.path.join(folder, f"{safe(token)}_sheet.png"))
            print(f"{token}: {mode} {ndirs}dir sheet {sw}x{sh}")
            done += 1
        else:
            print(f"{token}: only {len(rendered)}/{len(VIEWS)} views")
    print(f"\n{done}/{len(tokens)} tokens -> {out_dir}")


if __name__ == "__main__":
    main()
