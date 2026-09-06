"""Create D2R test characters for the Nez mod from existing save templates.

D2R 3.3 saves (version 105) are edited rather than written from scratch: the
template keeps its item list, appearance and skill data, and this tool
rewrites the character-stat section ("gf": level, experience, stat/skill
points, life/mana/stamina, gold), the header level/name/active act, the
quest flags (Act 1 finished, Act 2 open) and the waypoints (Acts 1-2), then
fixes the file size and checksum.

Stat bit widths come from the built ItemStatCost.txt (CSvBits) -- Nez widens
strength/energy/dexterity/vitality to 13 bits and level to 11 -- so the
result is only readable with the Nez mod (like every Nez character).

usage: python tools/make_test_saves.py [--out DIR]
"""
from __future__ import annotations

import argparse
import csv
import shutil
import struct
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXCEL = ROOT / "build" / "d2r33" / "nez" / "nez.mpq" / "data" / "global" / "excel"
SAVE_DIR = Path.home() / "Saved Games" / "Diablo II Resurrected" / "mods" / "nez"

# Version-105 header layout (measured on saves this mod created, 2026-09-06):
# 24 class, 27 level, 152 active difficulty/act (0x80 | act), 299 name[16],
# then "Woo!" quests at 403, "WS" waypoints at 701, "w4" NPCs at 782,
# "gf" stats at 833 (variable length), "if" skills, then items.
OFF_CLASS, OFF_LEVEL, OFF_ACT, OFF_NAME = 24, 27, 152, 299
OFF_QUESTS, OFF_WAYPOINTS, OFF_STATS = 403, 701, 833
CLASS_NAMES = ["Amazon", "Sorceress", "Necromancer", "Paladin", "Barbarian", "Druid", "Assassin", "Warlock"]
CLASS_COLUMNS = ["amazon", "sorceress", "necromancer", "paladin", "barbarian", "druid", "assassin", "warlock"]

# Templates: the level-1 characters found in the save folder (class read from
# the file, so any level-1 save of that class works).
TEMPLATES = {"Sorceress": "yrf.d2s", "Druid": "tyuioh.d2s", "Barbarian": "testxxxx.d2s",
             # no level-1 Necromancer exists: the Sorceress save is re-classed
             # (class byte + base attributes; the staff/scroll items stay)
             "Necromancer": "yrf.d2s"}

# (name, class, level, experience-or-None(=table value), gold, stash gold, act)
# Data 3: level 100 with the experience one point short of level 101.
CHARACTERS = [
    ("NezSorc", "Sorceress", 40, None, 400_000, 2_500_000, 2),
    ("NezDru", "Druid", 50, None, 500_000, 2_500_000, 2),
    ("NezBarCap", "Barbarian", 100, "next-1", 1_000_000, 2_500_000, 2),
    ("NezNec", "Necromancer", 50, None, 500_000, 2_500_000, 2),
    # level 250 with the experience one point short of 251 (header level is one byte)
    ("NezBarCapB", "Barbarian", 255, "next-1", 2_500_000, 2_500_000, 2),
]


def read_table(name: str):
    rows = list(csv.reader(open(EXCEL / name, encoding="utf-8"), delimiter="\t"))
    return {c.lower(): i for i, c in enumerate(rows[0])}, rows[1:]


def stat_widths() -> dict[int, int]:
    h, rows = read_table("ItemStatCost.txt")
    rows = [r for r in rows if r[h["stat"]].strip().lower() != "expansion"]
    return {i: int(r[h["csvbits"]]) for i, r in enumerate(rows[:16])}


def experience_for(level: int, cls: str) -> int:
    h, rows = read_table("Experience.txt")
    column = CLASS_COLUMNS[CLASS_NAMES.index(cls)]
    for r in rows:
        if r[h["level"]].strip() == str(level):
            return int(r[h[column]])
    raise ValueError(f"no experience row for level {level}")


def per_level(cls: str) -> dict[str, int]:
    h, rows = read_table("CharStats.txt")
    for r in rows:
        if r[h["class"]].strip() == cls:
            return {k: int(r[h[k]]) for k in ("statperlevel", "skillsperlevel", "lifeperlevel", "manaperlevel", "staminaperlevel")}
    raise ValueError(cls)


class BitWriter:
    def __init__(self) -> None:
        self.bits: list[int] = []

    def write(self, value: int, width: int) -> None:
        for k in range(width):
            self.bits.append((value >> k) & 1)

    def bytes(self) -> bytes:
        out = bytearray()
        for i in range(0, len(self.bits), 8):
            chunk = self.bits[i:i + 8]
            out.append(sum(bit << k for k, bit in enumerate(chunk)))
        return bytes(out)


def read_stats(data: bytes, widths: dict[int, int]) -> dict[int, int]:
    pos = (OFF_STATS + 2) * 8

    def read(n: int) -> int:
        nonlocal pos
        v = 0
        for k in range(n):
            v |= ((data[pos >> 3] >> (pos & 7)) & 1) << k
            pos += 1
        return v

    stats: dict[int, int] = {}
    while True:
        sid = read(9)
        if sid == 0x1FF:
            break
        stats[sid] = read(widths[sid])
    return stats


def build_stats(stats: dict[int, int], widths: dict[int, int]) -> bytes:
    w = BitWriter()
    for sid in sorted(stats):
        if stats[sid] == 0:
            continue
        w.write(sid, 9)
        w.write(stats[sid] & ((1 << widths[sid]) - 1), widths[sid])
    w.write(0x1FF, 9)
    return b"gf" + w.bytes()


def checksum(data: bytearray) -> int:
    total = 0
    for byte in data:
        total = ((total << 1) | (total >> 31)) & 0xFFFFFFFF
        total = (total + byte) & 0xFFFFFFFF
    return total


def make(template: Path, name: str, cls: str, level: int, exp_mode, gold: int, bank: int, act: int, out_dir: Path) -> Path:
    data = bytearray(template.read_bytes())
    assert struct.unpack_from("<I", data, 4)[0] == 105, "template is not a version-105 save"
    assert data[OFF_STATS:OFF_STATS + 2] == b"gf", "unexpected stats offset"
    widths = stat_widths()
    stats = read_stats(bytes(data), widths)
    if data[OFF_CLASS] != CLASS_NAMES.index(cls):
        # Re-class the template: class byte and the four base attributes.
        data[OFF_CLASS] = CLASS_NAMES.index(cls)
        h, rows = read_table("CharStats.txt")
        base = next(r for r in rows if r[h["class"]].strip() == cls)
        stats[0], stats[2], stats[1], stats[3] = int(base[h["str"]]), int(base[h["dex"]]), int(base[h["int"]]), int(base[h["vit"]])
    rates = per_level(cls)
    gained = level - 1
    experience = experience_for(level, cls) if exp_mode is None else experience_for(level + 1, cls) - 1
    life = (stats.get(7, 30 * 256) + rates["lifeperlevel"] * 256 * gained) + 400 * 256
    mana = (stats.get(9, 20 * 256) + rates["manaperlevel"] * 256 * gained) + 200 * 256
    stamina = stats.get(11, 80 * 256) + rates["staminaperlevel"] * 256 * gained
    stats.update({
        4: rates["statperlevel"] * gained,      # unspent stat points
        5: rates["skillsperlevel"] * gained,    # unspent skill points
        6: min(life, (1 << widths[6]) - 1), 7: min(life, (1 << widths[7]) - 1),
        8: min(mana, (1 << widths[8]) - 1), 9: min(mana, (1 << widths[9]) - 1),
        10: min(stamina, (1 << widths[10]) - 1), 11: min(stamina, (1 << widths[11]) - 1),
        12: level, 13: experience, 14: gold, 15: bank,
    })
    new_stats = build_stats(stats, widths)
    tail_start = data.find(b"if", OFF_STATS + 2)
    assert tail_start > 0, "skill section not found"
    data = data[:OFF_STATS] + new_stats + data[tail_start:]

    data[OFF_LEVEL] = level & 0xFF
    data[OFF_ACT] = 0x80 | (act - 1)
    data[OFF_NAME:OFF_NAME + 16] = name.encode("ascii").ljust(16, b"\0")

    # Quests, Normal difficulty: Act 1 introduced and all six quests done,
    # Act 2 travelled to and introduced.  (Standard 96-byte block per
    # difficulty: act1 intro @0, quests @2..12; act2 travel @16, intro @18.)
    q = OFF_QUESTS + 10
    struct.pack_into("<H", data, q + 0, 1)
    for k in range(6):
        struct.pack_into("<H", data, q + 2 + 2 * k, 0x1001)
    struct.pack_into("<H", data, q + 16, 1)
    struct.pack_into("<H", data, q + 18, 1)
    # Waypoints, Normal: after the "02 01" header, bit i = waypoint i
    # (Act 1 = bits 0-8, Act 2 = bits 9-17).
    w = OFF_WAYPOINTS + 8 + 2
    data[w] = 0xFF
    data[w + 1] = 0xFF
    data[w + 2] = 0x03

    struct.pack_into("<I", data, 8, len(data))
    struct.pack_into("<I", data, 12, 0)
    struct.pack_into("<I", data, 12, checksum(data))
    out = out_dir / f"{name}.d2s"
    out.write_bytes(bytes(data))
    return out


def bump(path: Path, level: int) -> None:
    """Raise an EXISTING character to `level` in place (items, quests,
    waypoints and everything else untouched): level, experience for that
    level, and the stat/skill points the skipped levels would have granted."""
    data = bytearray(path.read_bytes())
    assert struct.unpack_from("<I", data, 4)[0] == 105 and data[OFF_STATS:OFF_STATS + 2] == b"gf"
    cls = CLASS_NAMES[data[OFF_CLASS]]
    widths = stat_widths()
    stats = read_stats(bytes(data), widths)
    current = stats.get(12, 1)
    gained = max(0, level - current)
    rates = per_level(cls)
    stats[12] = level
    stats[13] = experience_for(level, cls)
    stats[4] = min(stats.get(4, 0) + rates["statperlevel"] * gained, (1 << widths[4]) - 1)
    stats[5] = min(stats.get(5, 0) + rates["skillsperlevel"] * gained, (1 << widths[5]) - 1)
    for cur, mx, rate in ((6, 7, "lifeperlevel"), (8, 9, "manaperlevel"), (10, 11, "staminaperlevel")):
        stats[mx] = min(stats.get(mx, 0) + rates[rate] * 256 * gained, (1 << widths[mx]) - 1)
        stats[cur] = stats[mx]
    new_stats = build_stats(stats, widths)
    tail_start = data.find(b"if", OFF_STATS + 2)
    data = data[:OFF_STATS] + new_stats + data[tail_start:]
    data[OFF_LEVEL] = level & 0xFF
    struct.pack_into("<I", data, 8, len(data))
    struct.pack_into("<I", data, 12, 0)
    struct.pack_into("<I", data, 12, checksum(data))
    backup = path.with_suffix(f".d2s.bak-{time.strftime('%Y%m%d-%H%M%S')}")
    shutil.copy2(path, backup)
    path.write_bytes(bytes(data))
    print(f"{path.name}: {cls} level {current} -> {level} (exp {stats[13]:,}, +{rates['statperlevel'] * gained} stat / +{rates['skillsperlevel'] * gained} skill points), backup {backup.name}")


def unlock_hell(path: Path) -> None:
    """Mark Normal and Nightmare as finished (every quest done, every waypoint
    open) and start the character in Hell Act 1.  The version-105 header
    keeps the v99 layout minus the 16-byte legacy name field, so the
    progression byte sits at 21 (v99: 37); 10 = Nightmare complete."""
    data = bytearray(path.read_bytes())
    quest_offsets = {1: (0, 2, 6), 2: (16, 18, 6), 3: (32, 34, 6), 4: (48, 50, 3), 5: (70, 72, 6)}
    quest_slots = {1: 2, 2: 20, 3: 36, 4: 52, 5: 82}
    for difficulty in (0, 1):
        base = OFF_QUESTS + 10 + 96 * difficulty
        for act, (travel, intro, count) in quest_offsets.items():
            if act > 1:
                struct.pack_into("<H", data, base + travel, 1)
            struct.pack_into("<H", data, base + intro, 1)
            for k in range(count):
                struct.pack_into("<H", data, base + quest_slots[act] + 2 * k, 0x1001)
        w = OFF_WAYPOINTS + 8 + 24 * difficulty + 2
        data[w:w + 5] = bytes([0xFF, 0xFF, 0xFF, 0xFF, 0x7F])  # 39 waypoints
    hell = OFF_QUESTS + 10 + 96 * 2
    struct.pack_into("<H", data, hell + 0, 1)
    w = OFF_WAYPOINTS + 8 + 24 * 2 + 2
    data[w] |= 0x01
    data[OFF_ACT] = 0
    data[OFF_ACT + 1] = 0
    data[OFF_ACT + 2] = 0x80
    if data[21] < 10:
        data[21] = 10
    struct.pack_into("<I", data, 8, len(data))
    struct.pack_into("<I", data, 12, 0)
    struct.pack_into("<I", data, 12, checksum(data))
    backup = path.with_suffix(f".d2s.bak-{time.strftime('%Y%m%d-%H%M%S')}")
    shutil.copy2(path, backup)
    path.write_bytes(bytes(data))
    print(f"{path.name}: Normal+Nightmare completed, Hell Act 1 active, backup {backup.name}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--unlock-hell", metavar="NAME", help="finish Normal/Nightmare for an existing character")
    parser.add_argument("--bump", nargs=2, metavar=("NAME", "LEVEL"), help="raise an existing character in place")
    parser.add_argument("--out", type=Path, default=SAVE_DIR)
    parser.add_argument("--templates", type=Path, default=SAVE_DIR)
    parser.add_argument("--only", nargs="*", default=None, help="character names to (re)create; default all")
    args = parser.parse_args()
    if args.unlock_hell:
        unlock_hell(args.out / f"{args.unlock_hell}.d2s")
        return
    if args.bump:
        bump(args.out / f"{args.bump[0]}.d2s", int(args.bump[1]))
        return
    args.out.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    for name, cls, level, exp_mode, gold, bank, act in CHARACTERS:
        if args.only is not None and name not in args.only:
            continue
        template = args.templates / TEMPLATES[cls]
        target = args.out / f"{name}.d2s"
        if target.exists():
            backup = target.with_suffix(f".d2s.bak-{stamp}")
            shutil.copy2(target, backup)
            print(f"existing {target.name} backed up to {backup.name}")
        out = make(template, name, cls, level, exp_mode, gold, bank, act, args.out)
        print(f"{out.name}: {cls} level {level}, template {template.name}, {out.stat().st_size} bytes")


if __name__ == "__main__":
    main()
