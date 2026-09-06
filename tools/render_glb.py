# -*- coding: utf-8 -*-
"""Render a generated GLB to shaded PNGs so the result can be judged.

Point-splat with a z-buffer rather than a triangle rasteriser: the meshes
these models emit carry hundreds of thousands of vertices, dense enough that
splatting reads as a solid surface, and it keeps this to numpy with no
renderer dependency.  Shading is a simple headlight plus ambient, tinted by
the base colour texture sampled at each vertex's UV.

Usage: python render_glb.py MODEL.glb [--out DIR] [--size 460]
"""
import argparse
import io
import json
import math
import os
import struct
import sys

import numpy as np
from PIL import Image

VIEWS = [("front", 0.0), ("three_quarter", 40.0), ("side", 90.0), ("back", 180.0)]
ELEVATION = 12.0


def load_glb(path):
    data = open(path, "rb").read()
    total = struct.unpack("<I", data[8:12])[0]
    offset, js, binary = 12, None, None
    while offset < total:
        length, kind = struct.unpack("<I4s", data[offset:offset + 8])
        body = data[offset + 8:offset + 8 + length]
        if kind == b"JSON":
            js = json.loads(body.decode("utf-8"))
        elif kind[:3] == b"BIN":
            binary = body
        offset += 8 + length + ((4 - length % 4) % 4 if length % 4 else 0)
    return js, binary


DTYPE = {5120: np.int8, 5121: np.uint8, 5122: np.int16,
         5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def read_accessor(js, binary, index):
    acc = js["accessors"][index]
    view = js["bufferViews"][acc["bufferView"]]
    start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    n = NCOMP[acc["type"]]
    arr = np.frombuffer(binary, dtype=DTYPE[acc["componentType"]],
                        count=acc["count"] * n, offset=start)
    return arr.reshape(-1, n) if n > 1 else arr


def base_colour(js, binary, prim):
    """Vertex colours sampled from the base colour texture, if there is one."""
    mat = js.get("materials", [{}])[prim.get("material", 0)] if js.get("materials") else {}
    tex = mat.get("pbrMetallicRoughness", {}).get("baseColorTexture")
    if not tex or "TEXCOORD_0" not in prim["attributes"]:
        return None
    image = js["images"][js["textures"][tex["index"]]["source"]]
    view = js["bufferViews"][image["bufferView"]]
    start = view.get("byteOffset", 0)
    img = Image.open(io.BytesIO(binary[start:start + view["byteLength"]])).convert("RGB")
    pixels = np.asarray(img)
    uv = read_accessor(js, binary, prim["attributes"]["TEXCOORD_0"]).astype(np.float32)
    h, w = pixels.shape[:2]
    px = np.clip((uv[:, 0] % 1.0 * (w - 1)).astype(int), 0, w - 1)
    py = np.clip(((1.0 - uv[:, 1] % 1.0) * (h - 1)).astype(int), 0, h - 1)
    return pixels[py, px].astype(np.float32) / 255.0


def render(V, N, C, azimuth, elevation, size):
    a, e = math.radians(azimuth), math.radians(elevation)
    right = np.array([math.cos(a), 0.0, -math.sin(a)])
    up = np.array([-math.sin(a) * math.sin(e), math.cos(e), -math.cos(a) * math.sin(e)])
    fwd = np.cross(right, up)

    x, y, z = V @ right, V @ up, V @ fwd
    centre = np.array([(x.min() + x.max()) / 2, (y.min() + y.max()) / 2])
    span = max(x.max() - x.min(), y.max() - y.min()) * 1.12 or 1.0
    px = np.clip(((x - centre[0]) / span + 0.5) * (size - 1), 0, size - 1).astype(np.int32)
    py = np.clip((0.5 - (y - centre[1]) / span) * (size - 1), 0, size - 1).astype(np.int32)

    # Headlight plus a soft fill, so cavities stay readable.
    lit = np.clip(N @ fwd, 0, 1) * 0.68 + np.clip(N @ up, 0, 1) * 0.18 + 0.22
    rgb = (C if C is not None else np.full((len(V), 3), 0.72, np.float32)) * lit[:, None]

    flat = py * size + px
    depth = np.full(size * size, -np.inf, np.float32)
    np.maximum.at(depth, flat, z)
    keep = z >= depth[flat] - 1e-6
    canvas = np.zeros((size * size, 3), np.float32)
    canvas[flat[keep]] = np.clip(rgb[keep], 0, 1)
    hit = np.zeros(size * size, bool)
    hit[flat[keep]] = True
    out = np.full((size * size, 3), 0.09, np.float32)
    out[hit] = canvas[hit]
    return Image.fromarray((out.reshape(size, size, 3) * 255).astype(np.uint8))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--out", default="build/glb_render")
    ap.add_argument("--size", type=int, default=460)
    args = ap.parse_args()

    js, binary = load_glb(args.model)
    prim = js["meshes"][0]["primitives"][0]
    V = read_accessor(js, binary, prim["attributes"]["POSITION"]).astype(np.float32)
    N = (read_accessor(js, binary, prim["attributes"]["NORMAL"]).astype(np.float32)
         if "NORMAL" in prim["attributes"] else np.zeros_like(V))
    norm = np.linalg.norm(N, axis=1, keepdims=True)
    N = np.divide(N, np.where(norm == 0, 1, norm))
    C = base_colour(js, binary, prim)
    V = V - (V.min(0) + V.max(0)) / 2

    os.makedirs(args.out, exist_ok=True)
    stem = os.path.splitext(os.path.basename(args.model))[0]
    sheet = Image.new("RGB", (args.size * len(VIEWS), args.size), (23, 23, 23))
    for i, (name, azimuth) in enumerate(VIEWS):
        img = render(V, N, C, azimuth, ELEVATION, args.size)
        img.save(os.path.join(args.out, f"{stem}_{name}.png"))
        sheet.paste(img, (i * args.size, 0))
    path = os.path.join(args.out, f"{stem}_sheet.png")
    sheet.save(path)
    print(f"{stem}: {len(V):,} verts, texture={'yes' if C is not None else 'no'} -> {path}")


if __name__ == "__main__":
    main()
