# -*- coding: utf-8 -*-
"""Render a token's 8 directions onto one shared canvas.

Multi-view reconstruction needs the views to share a framing: if each
direction is cropped tight to its own silhouette, the apparent scale and
centre shift per view and the geometry no longer corresponds.  The sprites
carry per-direction offsets relative to a common base point, which is
exactly the registration needed, so every view is composited at its true
offset into the union bounding box and written at identical dimensions.

Usage: python make_refs8.py TOKEN [TOKEN ...] [--size 768] [--out DIR]
"""
import argparse
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dccdec
from threeview import (compose, palette, pick_mode, safe, strip_background,
                       to_rgba, token_files, layer_key)

GREY = (128, 128, 128, 255)


def direction_layers(group, token, direction):
    """Decoded layers for one direction, with their offsets kept."""
    layers = []
    for p in sorted(group, key=lambda x: layer_key(x, token))[:8]:
        data = open(p, "rb").read()
        head = dccdec.header(data)
        if not head:
            continue
        idx = direction if direction < head[0] else direction % head[0]
        try:
            frames, w, h, left, top = dccdec.decode_direction(data, idx)
        except Exception:
            continue
        if frames and w > 0 and h > 0:
            layers.append((strip_background(frames[0].pixels, w, h), w, h, left, top))
    return layers


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tokens", nargs="+")
    ap.add_argument("--size", type=int, default=768)
    ap.add_argument("--out", default="build/refs8")
    args = ap.parse_args()

    pal = palette()
    for token in args.tokens:
        files = token_files(token)
        mode, group = pick_mode(files, token)
        if not group:
            print(f"{token}: no animation")
            continue
        head = dccdec.header(open(group[0], "rb").read())
        ndirs = head[0] if head else 8

        per_dir = [direction_layers(group, token, d) for d in range(ndirs)]
        if not any(per_dir):
            print(f"{token}: nothing decoded")
            continue

        # One box that holds every direction, in base-point coordinates.
        left = min(l[3] for layers in per_dir for l in layers)
        top = min(l[4] for layers in per_dir for l in layers)
        right = max(l[3] + l[1] for layers in per_dir for l in layers)
        bottom = max(l[4] + l[2] for layers in per_dir for l in layers)
        width, height = right - left, bottom - top

        folder = os.path.join(args.out, safe(token))
        os.makedirs(folder, exist_ok=True)
        scale = args.size / max(width, height)
        target = (max(1, round(width * scale)), max(1, round(height * scale)))

        for d, layers in enumerate(per_dir):
            canvas = bytearray(width * height)
            for px, w, h, lx, ly in layers:
                ox, oy = lx - left, ly - top
                for y in range(h):
                    row = y * w
                    dst = (y + oy) * width + ox
                    for x in range(w):
                        v = px[row + x]
                        if v:
                            canvas[dst + x] = v
            img = Image.frombytes("RGBA", (width, height), to_rgba(canvas, pal))
            big = img.resize(target, Image.LANCZOS)
            stem = os.path.join(folder, f"{safe(token)}_d{d}")
            big.save(f"{stem}.png")
            flat = Image.new("RGBA", big.size, GREY)
            flat.alpha_composite(big)
            flat.convert("RGB").save(f"{stem}_grey.png")
        print(f"{token}: {ndirs} views, shared canvas {width}x{height} -> "
              f"{target[0]}x{target[1]}")
    print(f"-> {args.out}")


if __name__ == "__main__":
    main()
