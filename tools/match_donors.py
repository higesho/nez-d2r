# -*- coding: utf-8 -*-
"""Propose kitbash donors for the mod's cut-content monsters.

Compares each cut-content creature's silhouette against the 191 shipped
monsters D2R has an HD model for, so the 56 can be triaged into "edit an
existing mesh" versus "generate from scratch" without eyeballing 56 x 191
pairs by hand.

Matching is deliberately shape-only and scale-invariant: what matters for a
kitbash is body plan (biped / quadruped / winged / serpentine), not colour
or size.  Each silhouette is reduced to a normalised occupancy grid plus a
few gross proportions, and scored by a weighted distance.  Treat the output
as a shortlist to look at, not a verdict.

Usage: python match_donors.py [--top 4]
"""
import argparse
import json
import os
import struct
import sys
import zlib

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

CUT_DIR = "build/monster-catalog"
OFFICIAL_DIR = "build/official-monsters"
GRID = 16          # occupancy grid resolution per axis
KNOWN = {"0A", "13", "BK", "GO"}    # tokens that map to shipped monsters


def read_png_alpha(path):
    """Minimal PNG reader for the RGBA files this project writes."""
    data = open(path, "rb").read()
    pos, width, height, idat = 8, 0, 0, b""
    while pos < len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        tag = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + length]
        if tag == b"IHDR":
            width, height = struct.unpack(">II", body[:8])
        elif tag == b"IDAT":
            idat += body
        elif tag == b"IEND":
            break
        pos += 12 + length
    raw = zlib.decompress(idat)
    stride = width * 4
    out = np.zeros((height, width, 4), dtype=np.uint8)
    prev = np.zeros(stride, dtype=np.uint8)
    p = 0
    for y in range(height):
        filt = raw[p]; p += 1
        line = np.frombuffer(raw[p:p + stride], dtype=np.uint8).copy(); p += stride
        if filt == 1:
            for i in range(4, stride):
                line[i] = (line[i] + line[i - 4]) & 0xFF
        elif filt == 2:
            line = (line + prev) & 0xFF
        elif filt == 3:
            for i in range(stride):
                left = line[i - 4] if i >= 4 else 0
                line[i] = (line[i] + ((int(left) + int(prev[i])) >> 1)) & 0xFF
        elif filt == 4:
            for i in range(stride):
                a = int(line[i - 4]) if i >= 4 else 0
                b = int(prev[i])
                c = int(prev[i - 4]) if i >= 4 else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pred = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pred) & 0xFF
        out[y] = line.reshape(width, 4)
        prev = line
    return out[..., 3] > 0


def descriptor(mask):
    """Scale-invariant shape signature: occupancy grid + gross proportions."""
    ys, xs = np.nonzero(mask)
    if xs.size == 0:
        return None
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    crop = mask[y0:y1, x0:x1]
    h, w = crop.shape
    grid = np.zeros((GRID, GRID), dtype=np.float32)
    ry = np.linspace(0, h, GRID + 1).astype(int)
    rx = np.linspace(0, w, GRID + 1).astype(int)
    for j in range(GRID):
        for i in range(GRID):
            cell = crop[ry[j]:max(ry[j + 1], ry[j] + 1),
                        rx[i]:max(rx[i + 1], rx[i] + 1)]
            grid[j, i] = cell.mean() if cell.size else 0.0
    fill = crop.mean()
    aspect = w / h
    # Vertical mass profile: distinguishes top-heavy (winged) from
    # bottom-heavy (quadruped) creatures.
    rows = crop.mean(axis=1)
    thirds = [rows[:h // 3].mean(), rows[h // 3:2 * h // 3].mean(), rows[2 * h // 3:].mean()]
    return {"grid": grid, "fill": float(fill), "aspect": float(aspect),
            "thirds": [float(t) for t in thirds], "size": (int(w), int(h))}


def distance(a, b):
    grid = float(np.abs(a["grid"] - b["grid"]).mean())
    aspect = abs(np.log(a["aspect"] / b["aspect"]))
    thirds = float(np.abs(np.array(a["thirds"]) - np.array(b["thirds"])).mean())
    fill = abs(a["fill"] - b["fill"])
    return grid * 1.0 + aspect * 0.35 + thirds * 0.8 + fill * 0.3


ANIMATION_MODES = ("DD", "DT", "NU", "WL", "RN", "A1", "GH", "A2", "SC", "BL", "KB", "S1", "S2", "S3", "S4")
BUILD_EXCEL = "build/d2r33/nez/nez.mpq/data/global/excel"


def flagged_modes_by_token():
    """token -> set of modes the game opens for its monsters (MonStats2 flags
    of the built tables, KB folded into GH)."""
    import csv

    def read(name):
        with open(os.path.join(BUILD_EXCEL, name), encoding="utf-8", errors="replace", newline="") as f:
            rows = list(csv.reader(f, delimiter="\t"))
        return rows[0], rows[1:]

    sh, srows = read("MonStats.txt")
    si = {h.lower(): i for i, h in enumerate(sh)}
    xh, xrows = read("MonStats2.txt")
    xi = {h.lower(): i for i, h in enumerate(xh)}
    ex_by_id = {r[xi["id"]].strip().lower(): r for r in xrows if len(r) > xi["id"]}
    out = {}
    for r in srows:
        if len(r) <= si["monstatsex"]:
            continue
        token = r[si["code"]].strip().upper()
        ex = ex_by_id.get(r[si["monstatsex"]].strip().lower())
        if not token or ex is None:
            continue
        modes = out.setdefault(token, set())
        for m in ANIMATION_MODES:
            col = xi.get(f"m{m.lower()}")
            if col is not None and col < len(ex) and ex[col].strip() == "1":
                modes.add("GH" if m == "KB" else m)
    return {t: sorted(m) for t, m in out.items()}


def unsafe_to_token(name):
    out, i = "", 0
    while i < len(name):
        if name[i] == "_" and i + 3 <= len(name):
            try:
                out += chr(int(name[i + 1:i + 3], 16)); i += 3; continue
            except ValueError:
                pass
        out += name[i]; i += 1
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=4)
    ap.add_argument("--keep-missing", action="store_true",
                    help="offer donors lacking legacy modes too (flagged), since HD state machines carry all states")
    args = ap.parse_args()

    # A donor's skeleton carries its animation set, so a donor that never
    # attacks cannot host a monster that does -- and a missing mode the game
    # asks for is a crash, not just a visual gap (CURRENT_STATUS 11.12).
    body = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "body_plan.json"), encoding="utf-8"))
    donor_modes = json.load(open("build/donor_modes.json", encoding="utf-8"))
    # What the game will actually open for a monster is the set of modes
    # flagged in its MonStats2 row (after the build cleared the ones with no
    # legacy animation), not every mode the token's art happens to include.
    # KB plays from the GH file; SQ is not a COF mode.  Union over every
    # monster row that uses the token.
    nez_modes = flagged_modes_by_token()
    ATTACK = {"A1", "A2", "SC", "S1", "S2", "S3", "S4"}

    # Never offer NPCs, hirelings, summons or critters (monstats npc/interact/
    # inTown), nor models whose HD state machine lacks the core states; a
    # token is offered through its remaining monster models only.
    usable = json.load(open("build/npc_models.json", encoding="utf-8"))["usable_models_by_token"]

    official = {}
    index = json.load(open(os.path.join(OFFICIAL_DIR, "index.json"), encoding="utf-8"))
    rejected = 0
    for token, meta in index.items():
        path = os.path.join(OFFICIAL_DIR, meta["file"])
        if not os.path.exists(path):
            continue
        info = donor_modes.get(token)
        if not info or not info.get("attack") or not usable.get(token):
            rejected += 1
            continue
        meta = dict(meta, models=usable[token])
        d = descriptor(read_png_alpha(path))
        if d:
            official[token] = (d, meta, set(info["modes"]))
    print(f"donor descriptors: {len(official)} "
          f"({rejected} rejected for having no attack animation)")

    results = {}
    for f in sorted(os.listdir(CUT_DIR)):
        if not f.endswith(".png") or f.startswith("_test_"):
            continue
        token = unsafe_to_token(f[:-4])
        if token in KNOWN:
            continue
        d = descriptor(read_png_alpha(os.path.join(CUT_DIR, f)))
        if not d:
            continue
        needed = set(nez_modes.get(token, []))
        wanted = body["nez"].get(token, [])
        # Body plan first (a knight among knights, a beetle among beetles),
        # then shape within the class.  A donor missing a mode the monster
        # needs is not offered at all: the game asks for every mode a placed
        # monster has and halts on a missing one (CURRENT_STATUS 11.12).
        # Structures, traps and seated NPCs are never offered.
        scored = []
        for t, (od, meta, have) in official.items():
            missing = sorted(needed - have)
            if missing and not args.keep_missing:
                continue
            cls = body["official"].get(t, "")
            if cls == "object":
                continue
            rank = wanted.index(cls) if cls in wanted else len(wanted)
            scored.append((rank, distance(d, od), t, meta, cls, missing))
        scored.sort(key=lambda x: (x[0], x[1]))
        same = [x for x in scored if x[0] < len(wanted)]
        # Show the whole class when it is small, otherwise the closest shapes;
        # pad with other classes only when the class itself is too thin.
        picks = same[:args.top]
        if len(picks) < 3:
            picks += [x for x in scored if x[0] >= len(wanted)][:args.top - len(picks)]
        results[token] = {
            "size": d["size"],
            "needs": sorted(needed),
            "body": wanted,
            "candidates": [{"token": t, "score": round(s, 4),
                            "models": meta["models"][:3], "file": meta["file"],
                            "missing": missing, "body": cls,
                            "same_body": rank < len(wanted)}
                           for rank, s, t, meta, cls, missing in picks],
        }
        flag = "" if same else "  (同体型の候補なし)"
        print(f"{token:4s} {d['size'][0]:3d}x{d['size'][1]:3d} {'/'.join(wanted):22s} -> "
              + ", ".join(f"{t}:{cls}({s:.3f}){'!' if miss else ''}" for rank, s, t, _, cls, miss in picks) + flag)

    out = os.path.join(CUT_DIR, "donor_matches.json")
    json.dump(results, open(out, "w"), ensure_ascii=False, indent=1)
    print(f"\n{len(results)} cut-content monsters matched -> {out}")


if __name__ == "__main__":
    main()
