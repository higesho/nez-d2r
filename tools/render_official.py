# -*- coding: utf-8 -*-
"""Render the official D2 monsters that D2R ships an HD model for.

These are the kitbash donor pool: if one of the mod's cut-content creatures
resembles a shipped monster, reusing and editing that monster's existing D2R
mesh beats generating one, since the skeleton is being reused anyway.

D2R's HD models were authored from these same classic monsters, so comparing
in sprite space is a valid proxy for comparing the models themselves -- and
it is something we can actually do, without parsing D2R's model format.

Art is read straight out of the game MPQs in load order (patch wins), so
nothing has to be extracted to disk first.

Usage: python render_official.py [out_dir]
"""
import collections
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dccdec
from dc6sprite import write_png
from mpqlib import MPQ
from threeview import (LAYER_ORDER, MODE_ORDER, safe, strip_background,
                       to_rgba)

D2 = r"E:\GAMES\Diablo II"
ARCHIVES = ("Patch_D2.mpq", "d2exp.mpq", "d2data.mpq")
FRONT = 4


def open_archives():
    """Load order: the patch overrides the expansion, which overrides base."""
    entries = {}
    for name in ARCHIVES:
        path = os.path.join(D2, name)
        if not os.path.exists(path):
            continue
        archive = MPQ(path)
        for internal in archive.listfile():
            key = internal.lower()
            if "\\monsters\\" in key and key.endswith(".dcc"):
                entries.setdefault(key, (archive, internal))
    return entries


def group_by_token(entries):
    """token -> {mode: [(archive, path)]}, using the D2 filename layout
    <token:2><component:2><quality:3><mode:2><wclass:3>.dcc"""
    out = collections.defaultdict(lambda: collections.defaultdict(list))
    for key, value in entries.items():
        token = key.split("\\monsters\\")[1].split("\\")[0].upper()
        stem = os.path.basename(key)[:-4]
        rest = stem[len(token):]
        if len(rest) < 7:
            continue
        out[token][rest[5:7].lower()].append(value)
    return out


def layer_key(name, token):
    comp = os.path.basename(name).lower()[len(token):len(token) + 2]
    return LAYER_ORDER.index(comp) if comp in LAYER_ORDER else len(LAYER_ORDER)


def render(token, modes, pal, direction=FRONT):
    mode = next((m for m in MODE_ORDER if m in modes), None)
    if mode is None:
        mode = sorted(modes)[0] if modes else None
    if mode is None:
        return None
    group = sorted(modes[mode], key=lambda av: layer_key(av[1], token))[:8]

    layers = []
    for archive, internal in group:
        try:
            data = archive.read_file(internal)
        except Exception:
            continue
        head = dccdec.header(data)
        if not head:
            continue
        # D2 direction order is fixed and not clockwise (8 dirs: 0=SW 1=NW
        # 2=NE 3=SE 4=S 5=W 6=N 7=E; 16/32 keep those eight first), so the
        # camera-facing view is index 4 whenever the file has 8+ directions.
        idx = direction if head[0] >= 8 else 0
        try:
            frames, w, h, left, top = dccdec.decode_direction(data, idx)
        except Exception:
            continue
        if frames and w > 0 and h > 0:
            layers.append((strip_background(frames[0].pixels, w, h), w, h, left, top))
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
        ox, oy = lx - left, ly - top
        for y in range(h):
            row = y * w
            dst = (y + oy) * width + ox
            for x in range(w):
                v = px[row + x]
                if v:
                    canvas[dst + x] = v
    return canvas, width, height, mode


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else "build/official-monsters"
    os.makedirs(out_dir, exist_ok=True)
    donors = json.load(open("build/donor_tokens.json", encoding="utf-8"))["model_to_token"]
    wanted = sorted(set(donors.values()))

    pal = MPQ(os.path.join(D2, "d2data.mpq")).read_file(
        r"data\global\palette\ACT1\pal.dat")
    entries = open_archives()
    tokens = group_by_token(entries)
    print(f"archives: {len(entries)} monster DCCs, {len(tokens)} tokens; "
          f"rendering {len(wanted)} donor tokens")

    index = {}
    done = 0
    for token in wanted:
        modes = tokens.get(token)
        if not modes:
            print(f"{token}: no art")
            continue
        result = render(token, modes, pal)
        if not result:
            print(f"{token}: render failed")
            continue
        indexed, w, h, mode = result
        name = f"{safe(token)}.png"
        write_png(os.path.join(out_dir, name), to_rgba(indexed, pal), w, h)
        index[token] = {"file": name, "w": w, "h": h, "mode": mode,
                        "models": [m for m, t in donors.items() if t == token]}
        done += 1
        if done % 20 == 0:
            print(f"  ... {done}/{len(wanted)}")
    json.dump(index, open(os.path.join(out_dir, "index.json"), "w"),
              ensure_ascii=False, indent=1)
    print(f"\n{done}/{len(wanted)} rendered -> {out_dir}")


if __name__ == "__main__":
    main()
