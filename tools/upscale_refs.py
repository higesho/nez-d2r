# -*- coding: utf-8 -*-
"""Integer-upscale the three-view reference sheets for AI upscaling.

The source sprites run from ~40px to ~280px on the long side, which is too
small and too inconsistent to feed an img2img upscaler directly.  This picks
a per-image integer factor with nearest-neighbour sampling, so pixel edges
stay crisp (no interpolation blur for the upscaler to bake in), and lands
every view in a comparable working resolution.

Usage: python upscale_refs.py [src_dir] [out_dir]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dccdec
from dc6sprite import write_png
from mpqlib import MPQ
from threeview import (ROOT, VIEWS, compose, palette, pick_mode, safe,
                       to_rgba, token_files)

TARGET_MIN = 640      # aim for at least this on the long side
TARGET_MAX = 1100     # but never blow past this


def factor_for(width, height):
    longest = max(width, height)
    if longest <= 0:
        return 1
    f = -(-TARGET_MIN // longest)              # ceil division
    if longest * f > TARGET_MAX:
        f = max(1, TARGET_MAX // longest)
    return max(1, f)


def scale_indexed(indexed, w, h, f):
    if f == 1:
        return indexed, w, h
    nw, nh = w * f, h * f
    out = bytearray(nw * nh)
    for y in range(nh):
        src = (y // f) * w
        dst = y * nw
        for x in range(nw):
            out[dst + x] = indexed[src + (x // f)]
    return out, nw, nh


def sheet(views, pal, path, gap):
    width = sum(v[1] for v in views) + gap * (len(views) + 1)
    height = max(v[2] for v in views) + gap * 2
    canvas = bytearray(width * height)
    x = gap
    for indexed, w, h in views:
        oy = height - gap - h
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
    out_dir = sys.argv[1] if len(sys.argv) > 1 else "build/threeview-x"
    os.makedirs(out_dir, exist_ok=True)
    pal = palette()
    tokens = sorted(t.upper() for t in os.listdir(ROOT)
                    if os.path.isdir(os.path.join(ROOT, t)))
    done = 0
    for token in tokens:
        files = token_files(token)
        mode, group = pick_mode(files, token)
        if not group:
            continue
        head = dccdec.header(open(group[0], "rb").read())
        ndirs = head[0] if head else 8

        raw = []
        for name, num, den in VIEWS:
            result = compose(group, token, ndirs * num // den, pal)
            if result:
                raw.append((name,) + result)
        if len(raw) != len(VIEWS):
            print(f"{token}: only {len(raw)}/{len(VIEWS)} views")
            continue

        # One factor per token so its three views stay to a common scale.
        f = min(factor_for(w, h) for _, _, w, h in raw)
        folder = os.path.join(out_dir, safe(token))
        os.makedirs(folder, exist_ok=True)
        scaled = []
        for name, indexed, w, h in raw:
            s, nw, nh = scale_indexed(indexed, w, h, f)
            write_png(os.path.join(folder, f"{safe(token)}_{name}_x{f}.png"),
                      to_rgba(s, pal), nw, nh)
            scaled.append((s, nw, nh))
        sw, sh = sheet(scaled, pal,
                       os.path.join(folder, f"{safe(token)}_sheet_x{f}.png"),
                       gap=12 * f)
        print(f"{token}: x{f} views {scaled[0][1]}x{scaled[0][2]} sheet {sw}x{sh}")
        done += 1
    print(f"\n{done}/{len(tokens)} tokens -> {out_dir}")


if __name__ == "__main__":
    main()
