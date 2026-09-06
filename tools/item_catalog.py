# -*- coding: utf-8 -*-
"""Catalogue Nez's own item art against the official D2R item models.

Every Nez item that ships its own inventory picture needs a *dropped* 3D
model, and D2R cannot take new meshes, so each one borrows an official
item's model.  Today that borrowing is crude (100 items use the herb, 82 the
amulet, ~215 have no definition at all and fall back to the default unit).

This renders the Nez inventory art and the classic inventory art of every
official item that has a D2R model, then shortlists official items whose
inventory silhouette resembles each Nez item's.  Inventory pictures are the
right thing to compare: D2R's dropped models were authored from the same
classic items, and both sides are drawn in the same style and scale.

Usage: python item_catalog.py [--top 6]
Writes build/item-catalog/{nez,official}/*.png and item_matches.json.
"""
import argparse
import csv
import json
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dc6sprite as dc6                      # noqa: E402
import match_donors                          # noqa: E402  (descriptor/distance)
from mpqlib import MPQ                       # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, "build", "d2r33", "nez", "nez.mpq")
OFFICIAL_EXCEL = os.path.join(ROOT, "vanilla", "D2R-3.3.93787", "data", "data", "global", "excel")
OFFICIAL_STRINGS = os.path.join(ROOT, "vanilla", "D2R-3.3.93787", "data", "data", "local", "lng", "strings")
OFFICIAL_ITEMS_JSON = os.path.join(ROOT, "vanilla", "D2R-3.3.93787", "data", "data", "hd", "items", "items.json")
OFFICIAL_HD_ITEMS = os.path.join(ROOT, "d2r_data", "data", "data", "hd", "items")
NEZ_DC6 = os.path.join(ROOT, "extracted", "data", "global", "items")
MOD_STRINGS = os.path.join(ROOT, "tools", "mod-strings.json")
REPORT = os.path.join(ROOT, "build", "d2r33", "nez", "build-report.json")
PALETTE = os.path.join(ROOT, "vanilla", "act1-pal.dat")
D2 = r"E:\GAMES\Diablo II"
OUT = os.path.join(ROOT, "build", "item-catalog")

TABLES = (("weapons", "Weapons", "weapon"), ("armor", "Armor", "armor"), ("misc", "Misc", "misc"))


def read_tsv(path):
    with open(path, encoding="utf-8", errors="replace", newline="") as f:
        rows = list(csv.reader(f, delimiter="\t"))
    return rows[0], rows[1:]


def cell(header, row, name):
    idx = {h.lower(): i for i, h in enumerate(header)}.get(name.lower())
    return row[idx].strip() if idx is not None and idx < len(row) else ""


def official_names():
    names = {}
    for fn in sorted(os.listdir(OFFICIAL_STRINGS)):
        if not fn.endswith(".json"):
            continue
        data = json.load(open(os.path.join(OFFICIAL_STRINGS, fn), encoding="utf-8-sig"))
        if not isinstance(data, list):
            continue
        for e in data:
            key = str(e.get("Key", "")).lower()
            if key and key not in names:
                names[key] = e.get("enUS", "")
    return names


def nez_name_resolver():
    mod = {k.lower(): v for k, v in json.load(open(MOD_STRINGS, encoding="utf-8")).items()}
    aliases = json.load(open(REPORT, encoding="utf-8")).get("namespaced_string_aliases", {})
    aliases = {k.lower(): v.lower() for k, v in aliases.items()}
    official = official_names()

    def resolve(key):
        k = key.lower()
        if k in aliases:
            k = aliases[k]
        text = mod.get(k) or official.get(k) or key
        return text.replace("Ã¿", "ÿ").split("\n")[0]
    return resolve


def png_from_dc6(data, palette, path):
    frames = dc6.parse_dc6(data)
    rgba, w, h = dc6.atlas_rgba(frames[:1], palette)
    dc6.write_png(path, rgba, w, h)
    return w, h


def mask_from_png(path):
    return match_donors.read_png_alpha(path)


def load_official_pool(palette):
    """Official base items that own a D2R model, with rendered classic art."""
    asset_of = {}
    for entry in json.load(open(OFFICIAL_ITEMS_JSON, encoding="utf-8-sig")):
        for code, info in entry.items():
            asset_of[code.lower()] = info["asset"]
    names = official_names()

    archives = {}
    for name in ("Patch_D2.mpq", "d2exp.mpq", "d2data.mpq"):
        p = os.path.join(D2, name)
        if not os.path.exists(p):
            continue
        a = MPQ(p)
        for internal in a.listfile():
            k = internal.lower()
            if "\\items\\" in k and k.endswith(".dc6"):
                archives.setdefault(os.path.basename(k)[:-4], (a, internal))

    out_dir = os.path.join(OUT, "official")
    os.makedirs(out_dir, exist_ok=True)
    pool = []
    for table, _, cls in TABLES:
        header, rows = read_tsv(os.path.join(OFFICIAL_EXCEL, f"{table}.txt"))
        for row in rows:
            code = cell(header, row, "code").lower()
            inv = cell(header, row, "invfile").lower()
            if not code or code not in asset_of or not inv:
                continue
            asset = asset_of[code]
            unit = os.path.join(OFFICIAL_HD_ITEMS, cls, asset + ".json")
            if not os.path.isfile(unit):
                # Some assets live under another class directory.
                alt = [os.path.join(OFFICIAL_HD_ITEMS, c, asset + ".json") for c in ("weapon", "armor", "misc")]
                unit = next((u for u in alt if os.path.isfile(u)), None)
                if unit is None:
                    continue
            try:
                definition = json.load(open(unit, encoding="utf-8-sig"))
                model = definition["dependencies"]["models"][0]["path"]
            except (KeyError, IndexError, json.JSONDecodeError):
                continue
            if inv not in archives:
                continue
            png = os.path.join(out_dir, f"{code}.png")
            if not os.path.exists(png):
                archive, internal = archives[inv]
                try:
                    png_from_dc6(archive.read_file(internal), palette, png)
                except Exception:
                    continue
            d = match_donors.descriptor(mask_from_png(png))
            if not d:
                continue
            pool.append({
                "code": code,
                "name": names.get(cell(header, row, "namestr").lower(), "") or names.get(code, "") or code,
                "type": cell(header, row, "type"),
                "cls": cls,
                "w": int(cell(header, row, "invwidth") or 1),
                "h": int(cell(header, row, "invheight") or 1),
                "asset": asset,
                "model": model.split("data/hd/items/")[-1],
                "png": f"official/{code}.png",
                "desc": d,
            })
    return pool


def load_nez_items(palette):
    """Nez items whose inventory picture is Nez's own art."""
    official_inv = set()
    for table, _, _ in TABLES:
        header, rows = read_tsv(os.path.join(OFFICIAL_EXCEL, f"{table}.txt"))
        for col in ("invfile", "uniqueinvfile", "setinvfile", "flippyfile"):
            official_inv |= {cell(header, r, col).lower() for r in rows if cell(header, r, col)}
    dc6_files = {p[:-4].lower(): os.path.join(NEZ_DC6, p) for p in os.listdir(NEZ_DC6) if p.lower().endswith(".dc6")}
    resolve = nez_name_resolver()
    out_dir = os.path.join(OUT, "nez")
    os.makedirs(out_dir, exist_ok=True)
    items = []
    for table, built_name, cls in TABLES:
        header, rows = read_tsv(os.path.join(BUILD, "data", "global", "excel", f"{built_name}.txt"))
        for row in rows:
            code = cell(header, row, "code")
            inv = cell(header, row, "invfile").lower()
            if not code or not inv or inv in official_inv or inv not in dc6_files:
                continue
            asset = re.sub(r"[^a-z0-9_]+", "_", inv)
            png = os.path.join(out_dir, f"{asset}.png")
            if not os.path.exists(png):
                try:
                    png_from_dc6(open(dc6_files[inv], "rb").read(), palette, png)
                except Exception:
                    continue
            d = match_donors.descriptor(mask_from_png(png))
            if not d:
                continue
            unit = os.path.join(BUILD, "data", "hd", "items", cls, "nez", f"{asset}.json")
            current = None
            if os.path.isfile(unit):
                try:
                    current = json.load(open(unit, encoding="utf-8-sig"))["dependencies"]["models"][0]["path"].split("data/hd/items/")[-1]
                except (KeyError, IndexError, json.JSONDecodeError):
                    current = None
            items.append({
                "code": code,
                "name": resolve(cell(header, row, "namestr")),
                "type": cell(header, row, "type"),
                "cls": cls,
                "w": int(cell(header, row, "invwidth") or 1),
                "h": int(cell(header, row, "invheight") or 1),
                "invfile": inv,
                "asset": asset,
                "png": f"nez/{asset}.png",
                "current_model": current,
                "desc": d,
            })
    return items


def type_families():
    """ItemType code -> the set of codes it inherits from (Equiv1/Equiv2),
    so Nez's own types (e.g. `aglv` gloves) still meet the official `glov`."""
    header, rows = read_tsv(os.path.join(BUILD, "data", "global", "excel", "ItemTypes.txt"))
    parents = {}
    for row in rows:
        code = cell(header, row, "Code").lower()
        if code:
            parents[code] = {p.lower() for p in (cell(header, row, "Equiv1"), cell(header, row, "Equiv2")) if p}
    fam = {}
    for code in parents:
        seen, stack = set(), [code]
        while stack:
            c = stack.pop()
            if c in seen:
                continue
            seen.add(c)
            stack.extend(parents.get(c, ()))
        fam[code] = seen
    return fam


FAMILIES = None
# Ancestors too broad to call two items "the same kind": everything is a
# weapon, armour or misc; melee/missile/blunt, class-item, socketable and
# secondary are umbrella nodes.  Potions, gems, charms, shields, helms, rods
# and the like stay -- sharing those is exactly what "same kind" means.
GENERIC = {"weap", "armo", "misc", "mele", "mis", "misl", "blun", "thro", "gen",
           "clas", "comb", "sock", "seco", "h2h2", "mcha", "play"}


def same_family(nez_types, off_type):
    """True when a Nez item type and an official one share a meaningful
    ancestor in ItemTypes (Nez gloves `aglv` -> `glov`, Nez gem `gemb` and
    official `gema` both under `gem`)."""
    global FAMILIES
    if FAMILIES is None:
        FAMILIES = type_families()
    off_fam = FAMILIES.get(off_type.lower(), {off_type.lower()}) - GENERIC
    for t in nez_types:
        if t and (FAMILIES.get(t, {t}) - GENERIC) & off_fam:
            return True
    return False


def score(nez, off):
    """Shape distance plus soft terms: a different inventory footprint or item
    class is unlikely to be the right model even when the outline happens to
    agree, and sharing an item-type family (gloves with gloves) is a strong
    hint the outline alone cannot give."""
    global FAMILIES
    if FAMILIES is None:
        FAMILIES = type_families()
    s = match_donors.distance(nez["desc"], off["desc"])
    s += 0.25 * (abs(nez["w"] - off["w"]) + abs(nez["h"] - off["h"]))
    if nez["cls"] != off["cls"]:
        s += 0.15
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=6)
    args = ap.parse_args()
    palette = dc6.load_palette(PALETTE)
    pool = load_official_pool(palette)
    print(f"official items with a D2R model and classic art: {len(pool)}")
    items = load_nez_items(palette)
    print(f"Nez items with their own inventory art: {len(items)}")
    # One decision per piece of art: many Nez items share an inventory picture
    # (and therefore one dropped-model definition), so group by asset.
    groups = {}
    for it in items:
        g = groups.setdefault(it["asset"], {
            "asset": it["asset"], "cls": it["cls"], "png": it["png"], "invfile": it["invfile"],
            "w": it["w"], "h": it["h"], "current_model": it["current_model"], "desc": it["desc"],
            "items": [],
        })
        g["items"].append({"code": it["code"], "name": it["name"], "type": it["type"]})
    results = []
    for g in groups.values():
        # Same kind of item first (a Nez glove picks among official gloves),
        # ordered by shape; only when no official model of that kind exists,
        # or to fill the list, fall back to look-alikes of other kinds.
        # Several official items share one model (all boots -> leather_boots);
        # the decision is about the model, so keep the best item per model.
        nez_types = {i["type"].lower() for i in g["items"]}
        ranked, seen = [], set()
        for want_same in (True, False):
            for o in sorted(pool, key=lambda o: score(g, o)):
                if same_family(nez_types, o["type"]) != want_same or o["model"] in seen:
                    continue
                seen.add(o["model"])
                ranked.append((o, want_same))
                if len(ranked) >= args.top:
                    break
            if len(ranked) >= args.top:
                break
        entry = {k: v for k, v in g.items() if k != "desc"}
        entry["candidates"] = [
            {**{k: v for k, v in o.items() if k != "desc"}, "score": round(score(g, o), 4), "same_kind": same}
            for o, same in ranked
        ]
        entry["same_kind_available"] = any(same for _, same in ranked)
        results.append(entry)
    results.sort(key=lambda e: (e["cls"], e["items"][0]["type"], e["items"][0]["name"]))
    os.makedirs(OUT, exist_ok=True)
    json.dump({"groups": results, "pool": [{k: v for k, v in o.items() if k != "desc"} for o in pool]},
              open(os.path.join(OUT, "item_matches.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    no_unit = sum(1 for e in results if not e["current_model"])
    print(f"{len(results)} pieces of Nez item art ({len(items)} items) matched "
          f"({no_unit} without a dropped-model definition) -> {os.path.join(OUT, 'item_matches.json')}")


if __name__ == "__main__":
    main()
