# -*- coding: utf-8 -*-
"""Render a contact sheet of the Nez monster art tokens.

The Nez MPQ bundles verbatim copies of classic D2 monster art, and all but
four of its tokens are art Blizzard shipped but never assigned to a monster
(cut content).  D2R has no HD model for those, so this renders each token's
sprite to PNG to show what they actually look like.

Usage: python monster_catalog.py [out_dir]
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
# Idle first, then motion, then an attack -- whichever the token actually has.
MODE_ORDER = ("nu", "wl", "rn", "a1", "a2", "sc", "s1", "gh", "dt")
# Rough back-to-front order for compositing component layers.
LAYER_ORDER = ("lg", "tr", "ra", "la", "rh", "lh", "sh", "hd",
               "s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8")


def palette():
    m = MPQ(os.path.join(D2, "d2data.mpq"))
    return m.read_file(r"data\global\palette\ACT1\pal.dat")


def token_files(token):
    path = os.path.join(ROOT, token)
    if not os.path.isdir(path):
        path = os.path.join(ROOT, token.lower())
    found = []
    for base, _, files in os.walk(path):
        for f in files:
            if f.lower().endswith(".dcc"):
                found.append(os.path.join(base, f))
    return found


def pick_mode(files, token):
    """Group a token's DCCs by animation mode, and choose one to render."""
    by_mode = {}
    tl = len(token)
    for p in files:
        stem = os.path.basename(p).lower()[:-4]
        if len(stem) < tl + 7:
            continue
        rest = stem[tl:]            # <component:2><quality:3><mode:2><wclass:3>
        mode = rest[5:7]
        by_mode.setdefault(mode, []).append(p)
    for mode in MODE_ORDER:
        if mode in by_mode:
            return mode, by_mode[mode]
    if by_mode:
        mode = sorted(by_mode)[0]
        return mode, by_mode[mode]
    return None, []


def layer_key(path, token):
    stem = os.path.basename(path).lower()[:-4]
    comp = stem[len(token):len(token) + 2]
    return LAYER_ORDER.index(comp) if comp in LAYER_ORDER else len(LAYER_ORDER)


FRONT = 4


def front_index(direction, ndirs):
    """D2 stores directions in a fixed order that is NOT clockwise: for 8
    directions 0=SW 1=NW 2=NE 3=SE 4=S 5=W 6=N 7=E, and 16/32-direction files
    keep those same eight first and interleave the finer steps after them.
    So the view facing the camera (south) is index 4 in every file with at
    least eight directions (checked by eye on the 5$ giant and DK knight:
    4 shows the face, 6 the back).  Single-direction files have only 0."""
    if ndirs < 8:
        return 0
    return direction


def render_token(token, pal, out_dir, direction=FRONT):
    files = token_files(token)
    if not files:
        return None
    mode, group = pick_mode(files, token)
    if not group:
        return None
    group.sort(key=lambda p: layer_key(p, token))

    layers = []
    for p in group[:8]:                      # cap: catalogs don't need 200 layers
        try:
            data = open(p, "rb").read()
            ndirs = data[2] if len(data) > 2 else 1
            frames, w, h, left, top = dccdec.decode_direction(data, front_index(direction, ndirs))
        except Exception:
            continue
        if not frames or w <= 0 or h <= 0:
            continue
        layers.append((frames, w, h, left, top))
    if not layers:
        return None

    left = min(l[3] for l in layers)
    top = min(l[4] for l in layers)
    right = max(l[3] + l[1] for l in layers)
    bottom = max(l[4] + l[2] for l in layers)
    width, height = right - left, bottom - top
    if width <= 0 or height <= 0 or width * height > 4_000_000:
        return None

    canvas = bytearray(width * height)
    for frames, w, h, lx, ly in layers:
        frame = frames[len(frames) // 2]     # mid-animation reads best
        ox, oy = lx - left, ly - top
        for y in range(h):
            src = y * w
            dst = (y + oy) * width + ox
            row = frame.pixels[src:src + w]
            for x, v in enumerate(row):
                if v:
                    canvas[dst + x] = v

    rgba = bytearray()
    for v in canvas:
        if v:
            rgba += bytes((pal[v * 3 + 2], pal[v * 3 + 1], pal[v * 3], 255))
        else:
            rgba += b"\x00\x00\x00\x00"
    safe = "".join(c if c.isalnum() else f"_{ord(c):02x}" for c in token)
    path = os.path.join(out_dir, f"{safe}.png")
    write_png(path, bytes(rgba), width, height)
    return {"token": token, "mode": mode, "file": path,
            "w": width, "h": height, "layers": len(layers)}


def sheet(entries, pal, out_path, cols=8, cell=140):
    """Tile the rendered tokens into one contact sheet."""
    rows = (len(entries) + cols - 1) // cols
    W, H = cols * cell, rows * cell
    canvas = bytearray(W * H * 4)
    for i, e in enumerate(entries):
        data = e.get("rgba")
        if not data:
            continue
        w, h = e["w"], e["h"]
        scale = min(1.0, (cell - 16) / max(w, h))
        nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
        cx = (i % cols) * cell + (cell - nw) // 2
        cy = (i // cols) * cell + (cell - nh) // 2
        for y in range(nh):
            sy = min(h - 1, int(y / scale))
            for x in range(nw):
                sx = min(w - 1, int(x / scale))
                si = (sy * w + sx) * 4
                if data[si + 3]:
                    di = ((cy + y) * W + cx + x) * 4
                    canvas[di:di + 4] = data[si:si + 4]
    write_png(out_path, bytes(canvas), W, H)


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else "build/monster-catalog"
    os.makedirs(out_dir, exist_ok=True)
    pal = palette()
    tokens = sorted(t.upper() for t in os.listdir(ROOT)
                    if os.path.isdir(os.path.join(ROOT, t)))
    entries = []
    for t in tokens:
        info = render_token(t, pal, out_dir)
        if info:
            with open(info["file"], "rb") as f:
                pass
            entries.append(info)
            print(f"{t}: {info['mode']} {info['w']}x{info['h']} layers={info['layers']}")
        else:
            print(f"{t}: FAILED")
    print(f"\n{len(entries)}/{len(tokens)} rendered -> {out_dir}")
    return entries


if __name__ == "__main__":
    main()
