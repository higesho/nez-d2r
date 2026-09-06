# -*- coding: utf-8 -*-
"""Build smooth reference images for image-to-3D generation.

The image encoder these models use (DINOv3, ~518px) was never trained on
hard pixel-step edges, so a nearest-neighbour upscale reads as high-frequency
noise and corrupts exactly the cue that matters most here -- the silhouette.
Lanczos resampling instead, which keeps the outline smooth and the interior
readable.

Alpha is carried through untouched: the sprites ship a pixel-exact mask, so
re-deriving it with a segmentation model can only lose fidelity.  A grey
composite is written alongside for workflows that want an opaque input --
mid-grey rather than white, so light edge pixels do not bleed into a halo.

Usage: python make_refs.py TOKEN [TOKEN ...] [--size 768] [--out DIR]
"""
import argparse
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dccdec
from threeview import (VIEWS, compose, palette, pick_mode, safe, to_rgba,
                       token_files)

GREY = (128, 128, 128, 255)


def build_view(group, token, ndirs, num, den, pal):
    result = compose(group, token, ndirs * num // den, pal)
    if not result:
        return None
    indexed, w, h = result
    return Image.frombytes("RGBA", (w, h), to_rgba(indexed, pal))


def fit(img, target):
    """Lanczos-resample so the long side lands on `target`, keeping aspect."""
    w, h = img.size
    scale = target / max(w, h)
    if scale <= 1.0:
        return img.copy()
    return img.resize((max(1, round(w * scale)), max(1, round(h * scale))),
                      Image.LANCZOS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tokens", nargs="+")
    ap.add_argument("--size", type=int, default=768)
    ap.add_argument("--out", default="build/refs")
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
        folder = os.path.join(args.out, safe(token))
        os.makedirs(folder, exist_ok=True)

        for name, num, den in VIEWS:
            img = build_view(group, token, ndirs, num, den, pal)
            if img is None:
                print(f"{token}/{name}: decode failed")
                continue
            big = fit(img, args.size)
            stem = os.path.join(folder, f"{safe(token)}_{name}")
            big.save(f"{stem}.png")
            flat = Image.new("RGBA", big.size, GREY)
            flat.alpha_composite(big)
            flat.convert("RGB").save(f"{stem}_grey.png")
            print(f"{token}/{name}: {img.size[0]}x{img.size[1]} -> "
                  f"{big.size[0]}x{big.size[1]}")
    print(f"\n-> {args.out}")


if __name__ == "__main__":
    main()
