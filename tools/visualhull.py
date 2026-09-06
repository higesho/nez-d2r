# -*- coding: utf-8 -*-
"""Carve a visual hull from a monster's 8 sprite directions.

D2's sprites were pre-rendered from real 3D models through a fixed camera,
so the eight directions of one animation frame are a calibrated multi-view
set: 45 degrees of azimuth apart, one shared elevation, orthographic.  That
is enough to intersect the silhouette cones and recover a solid whose
proportions are derived rather than guessed -- which is what an orthographic
elevation of the creature needs, since no sprite ever sees it from the side.

Camera model (Z up, orthographic):

    u =  -X sin(phi) + Y cos(phi)
    v =   X cos(phi) sin(t) + Y sin(phi) sin(t) - Z cos(t)

where phi is the direction's azimuth and t the elevation.  u/v are in the
sprite's own pixel frame, measured from the base point the DCC offsets are
relative to, so silhouettes from different directions line up without any
extra registration.

What this does NOT recover: concavities.  A visual hull is the intersection
of silhouette cones, so eye sockets, open mouths and the gap between a wing
and the body fill in solid.  Treat the result as correct proportions and
outline, not as finished geometry.

Usage: python visualhull.py TOKEN [--elev 30] [--res 160] [--out DIR]
"""
import argparse
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dccdec
from dc6sprite import write_png
from threeview import compose, palette, pick_mode, safe, token_files

# Direction index 6 faces the camera; indices step 45 degrees (see threeview).
FRONT_INDEX = 6


def silhouettes(token, pal):
    """Decode all directions of the token's idle animation.

    Returns a list of (mask, left, top) with mask[y][x] True where opaque.
    """
    files = token_files(token)
    mode, group = pick_mode(files, token)
    if not group:
        raise SystemExit(f"{token}: no animation found")
    head = dccdec.header(open(group[0], "rb").read())
    ndirs = head[0] if head else 8

    out = []
    for d in range(ndirs):
        # compose() returns the composited indexed image for one direction,
        # but drops the offsets, so decode the primary layer for those.
        result = compose(group, token, d, pal)
        if not result:
            raise SystemExit(f"{token}: direction {d} failed to decode")
        indexed, w, h = result
        frames, fw, fh, left, top = dccdec.decode_direction(
            open(sorted(group)[0], "rb").read(), d)
        mask = (np.frombuffer(bytes(indexed), dtype=np.uint8)
                .reshape(h, w) != 0)
        out.append((mask, left, top))
    return mode, out


def carve(views, elevation_deg, resolution):
    """Intersect the silhouette cones into a voxel occupancy grid."""
    t = math.radians(elevation_deg)
    sin_t, cos_t = math.sin(t), math.cos(t)
    n = len(views)

    # Bound the volume from the sprites: horizontal half-extent from the
    # widest view, height from the tallest once un-compressed by cos(t).
    radius = max(max(abs(left), abs(left + m.shape[1])) for m, left, _ in views)
    top_min = min(top for _, _, top in views)
    bottom_max = max(top + m.shape[0] for m, _, top in views)
    height = (bottom_max - top_min) / max(cos_t, 1e-6)
    z_hi = height * 0.75
    z_lo = -height * 0.25

    xs = np.linspace(-radius, radius, resolution)
    ys = np.linspace(-radius, radius, resolution)
    zs = np.linspace(z_lo, z_hi, resolution)
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing="ij")
    solid = np.ones(X.shape, dtype=bool)

    for i, (mask, left, top) in enumerate(views):
        phi = math.radians((i - FRONT_INDEX) % n * (360.0 / n))
        sin_p, cos_p = math.sin(phi), math.cos(phi)
        u = -X * sin_p + Y * cos_p
        v = X * cos_p * sin_t + Y * sin_p * sin_t - Z * cos_t
        px = np.rint(u - left).astype(np.int32)
        py = np.rint(v - top).astype(np.int32)
        h, w = mask.shape
        inside = (px >= 0) & (px < w) & (py >= 0) & (py < h)
        hit = np.zeros(X.shape, dtype=bool)
        hit[inside] = mask[py[inside], px[inside]]
        solid &= hit

    return solid, (xs, ys, zs)


def render(solid, axes, azimuth_deg, elevation_deg, size=None):
    """Orthographic render of the hull: depth-shaded, no lighting model."""
    xs, ys, zs = axes
    idx = np.argwhere(solid)
    if idx.size == 0:
        return None, 0, 0
    X = xs[idx[:, 0]]
    Y = ys[idx[:, 1]]
    Z = zs[idx[:, 2]]

    phi = math.radians(azimuth_deg)
    t = math.radians(elevation_deg)
    u = -X * math.sin(phi) + Y * math.cos(phi)
    v = X * math.cos(phi) * math.sin(t) + Y * math.sin(phi) * math.sin(t) - Z * math.cos(t)
    # Depth along the view direction, for shading.
    d = X * math.cos(phi) * math.cos(t) + Y * math.sin(phi) * math.cos(t) + Z * math.sin(t)

    pad = 4
    u0, v0 = u.min() - pad, v.min() - pad
    w = int(np.ceil(u.max() - u0)) + pad
    h = int(np.ceil(v.max() - v0)) + pad
    pu = np.clip(np.rint(u - u0).astype(np.int32), 0, w - 1)
    pv = np.clip(np.rint(v - v0).astype(np.int32), 0, h - 1)

    depth = np.full((h, w), -np.inf)
    np.maximum.at(depth, (pv, pu), d)
    filled = np.isfinite(depth)
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    if filled.any():
        dv = depth[filled]
        lo, hi = dv.min(), dv.max()
        shade = (dv - lo) / (hi - lo) if hi > lo else np.zeros_like(dv)
        grey = (60 + shade * 175).astype(np.uint8)
        rgba[..., 0][filled] = grey
        rgba[..., 1][filled] = grey
        rgba[..., 2][filled] = grey
        rgba[..., 3][filled] = 255
    return rgba.tobytes(), w, h


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("token")
    ap.add_argument("--elev", type=float, default=30.0,
                    help="sprite camera elevation in degrees")
    ap.add_argument("--res", type=int, default=160, help="voxel grid size")
    ap.add_argument("--out", default="build/hull")
    args = ap.parse_args()

    pal = palette()
    mode, views = silhouettes(args.token, pal)
    print(f"{args.token}: mode={mode} directions={len(views)}")
    for i, (m, left, top) in enumerate(views):
        print(f"   dir{i}: {m.shape[1]}x{m.shape[0]} offset=({left},{top}) "
              f"filled={m.mean()*100:.1f}%")

    solid, axes = carve(views, args.elev, args.res)
    occupancy = solid.mean() * 100
    print(f"hull: {solid.sum():,} / {solid.size:,} voxels ({occupancy:.2f}%)")
    if solid.sum() == 0:
        print("empty hull -- check the elevation or azimuth mapping")
        return

    out = os.path.join(args.out, safe(args.token))
    os.makedirs(out, exist_ok=True)
    # Orthographic elevations: front, side, back, plus the sprite's own angle
    # as a sanity check against the source art.
    shots = [("ortho_front", 0, 0), ("ortho_side", 90, 0), ("ortho_back", 180, 0),
             ("ortho_top", 0, 89), ("check_sprite_angle", 0, args.elev)]
    for name, az, el in shots:
        data, w, h = render(solid, axes, az, el)
        if data:
            path = os.path.join(out, f"{safe(args.token)}_{name}.png")
            write_png(path, data, w, h)
            print(f"   {name}: {w}x{h}")
    print(f"-> {out}")


if __name__ == "__main__":
    main()
