# -*- coding: utf-8 -*-
"""Build Nezeramontias on top of the local D2R 3.3.93787 data.

The 3.3 data layout has two independent Excel roots:

* data/global/excel/base -- Classic / Expansion
* data/global/excel      -- Reign of the Warlock

This builder treats both official roots as immutable baselines.  It overlays
the recovered 1.10 Nezeramontias values on matching legacy rows, retains every
3.3-only row, then appends Nez-only rows after the official region.  No output
from the old heuristic decoder is used.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import shutil
import struct
from collections import defaultdict
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "extracted" / "redecoded"
EXTRACTED_DATA = ROOT / "extracted" / "data"
OFFICIAL_DATA = ROOT / "vanilla" / "D2R-3.3.93787" / "data" / "data"
OFFICIAL_TOP = OFFICIAL_DATA / "global" / "excel"
OFFICIAL_BASE = OFFICIAL_TOP / "base"
OLD_BUILD = ROOT / "build" / "nez" / "nez.mpq"
DEFAULT_OUT = ROOT / "build" / "d2r33" / "nez" / "nez.mpq"
STRING_ID_MODULUS = 65536
CUSTOM_STRING_ID_MIN = 30000
CUSTOM_STRING_ID_MAX = STRING_ID_MODULUS - 1


# Although the legacy save field can represent ids 0..510, D2R 3.3.93787 was
# empirically found to hang at Battle.net connection as soon as ItemStatCost
# reaches 509 rows.  508 rows (ids 0..507) reaches character selection.
# D2R 3.3 consumes 368 rows and Nez has 152 custom rows, so twelve custom stats
# whose properties have no external use are omitted to stay at 508 rows.
DROP_STATS = {
    "nez_stat360", "nez_stat361", "nez_stat382", "nez_stat386",
    "nez_stat414", "nez_stat418", "nez_stat419", "nez_stat420",
    "nez_stat427", "nez_stat434", "nez_stat435", "nez_stat445",
    # nez_stat480 and its only property nez_prop345 have no consumer
    # references; dropped to keep headroom for a custom stat row (currently
    # nez_stat389b, the Kill Count counter -- see implement_soul_killcount_split).
    "nez_stat480",
}
DROP_PROPERTIES = {
    "nez_prop275", "nez_prop274", "nez_prop326", "nez_prop366",
    "nez_prop297", "nez_prop283", "nez_prop284", "nez_prop285",
    "nez_prop373", "nez_prop380", "nez_prop381",
    "nez_prop345",
}

# Some legacy Nez skill icons address cells that D2R 3.3 cannot resolve in
# the HD skill UI and halt when entering the online character screen.  Use a
# semantically close official class icon until dedicated HD icons are made.
SKILLDESC_ICON_FALLBACKS = {
    "nez_skdesc441": "26",  # Elemental Strike -> Druid Fire Claws icon
}

# Runtime-proven D2R 3.3 compatibility fallbacks for legacy Levels rows.
# Keep each affected field explicit so the remaining Nez level data stays
# available and individual fields can be reintroduced after companion assets
# and references have been converted.
LEVELS_FIELD_FALLBACKS = {
    # The Nez-only eighth Rogue Encampment exit is not yet independently
    # validated with converted map/warp assets, so retain the official slot.
    "1": {
        "Vis7": "0",
        "Warp7": "-1",
        "MonUMin": "",
        "LevelEntry": "EnteringTheRogueEncampment",
    },
    # A profile containing only this modified row crashes D2R 3.3.93787.
    # Restore all sixteen differing fields to the official Cave 1 baseline;
    # the Nez monster/density changes can be reintroduced field by field.
    "8": {
        "MonLvlEx(N)": "36",
        "MonLvlEx(H)": "79",
        "MonDen": "600",
        "MonDen(N)": "600",
        "MonDen(H)": "600",
        "MonUMin": "",
        "MonUMax": "",
        "MonUMin(N)": "",
        "MonUMax(N)": "",
        "MonUMin(H)": "",
        "MonUMax(H)": "",
        "NumMon": "3",
        "mon4": "",
        "nmon4": "",
        "umon4": "",
        "LevelEntry": "EnteringTheDenOfEvilInQuest",
    },
    # Preset levels whose DS1 is a file D2R ships itself.  Nez resized these
    # levels for its own (classic 1.10) copies of the DS1, but D2R does not
    # take the mod's copy -- it loads its own re-authored file -- and the room
    # builder halts when Levels SizeX/SizeY disagree with that file
    # (Cold Plains crash 2026-09-05 13:00/13:47: level 13 expected 38 wide,
    # D2R's CaveRoom2 is 24; D2R.exe+0x2e3e8a).  Keep the official sizes.
    "13": {  # Cave Level 2 (Act1/Caves/CaveRoom2.ds1)
        "SizeX": "24", "SizeY": "24", "SizeX(N)": "24", "SizeY(N)": "24", "SizeX(H)": "24", "SizeY(H)": "24",
    },
    "73": {  # Duriel's Lair (Act2/Tomb/Duriel.ds1)
        "SizeX": "32", "SizeY": "47", "SizeX(N)": "32", "SizeY(N)": "47", "SizeX(H)": "32", "SizeY(H)": "47",
    },
    "93": {  # Sewers Level 2 treasure (Act3/Sewer/SewerTreasure1.ds1)
        "SizeX": "18", "SizeY": "22", "SizeX(N)": "18", "SizeY(N)": "22", "SizeX(H)": "18", "SizeY(H)": "22",
    },
    # Catacombs 4 (Andariel) is D2R's own Andy3.ds1, whose up-stairs belong to
    # link slot 0.  Nez linked back to Catacombs 2 through slot 1 (warp 55),
    # so D2R crashed while pre-building level 37 near the Catacombs 2 stairs
    # (GitHub issue #1).  Keep the Nez 35 -> 37 route, but on slot 0 with the
    # normal Catacombs up-stairs warp.
    "37": {"Vis0": "35", "Warp0": "17", "Vis1": "0", "Warp1": "-1"},
}

# Source-side tables that are obsolete, compiler helpers, or not semantically
# compatible with their similarly named modern table.  The official file is
# left to the game instead of overlaying the old BIN.
SKIP_SOURCE = {
    "arena", "chartemplate", "hiredesc", "leveldefs", "levels_merged",
    "monitempercent", "objtype", "uniquetitle",
}

# Tables in which row order is itself the identity.  Known 1.10 rows overlay
# positionally, modern official tail rows remain, and Nez rows are appended.
POSITIONAL = {
    "automagic", "automap", "belts", "books", "cubemain", "gamble",
    "lowqualityitems", "magicprefix", "magicsuffix", "monumod",
    "objects", "objgroup", "qualityitems", "rareprefix", "raresuffix",
    "shrines", "uniqueappellation", "uniqueprefix", "uniquesuffix",
}

# Root/base may deliberately differ for these non-save-index tables.
NO_MODE_PADDING = {"cubemain", "gamble", "sounds", "soundenviron", "treasureclassex"}

# UI-geometry tables whose Nez values assume expanded panels D2R HD does not
# render; keep official coordinates until HD panel definitions are authored.
# 2026-09-06: Nez's panel sizes (inventory 10x6, cube 10x8) are now applied;
# the HD panels are re-laid out by apply_nez_panel_sizes() (JSON layouts),
# classic-mode panels are left as they are (user decision).
FORCE_OFFICIAL_LAYOUT: set[str] = set()
HD_LAYOUTS_SRC = ROOT / "d2r_data" / "data" / "data" / "global" / "ui" / "Layouts"

# Soul-count / kill-count material split (2026-09-03, audited/corrected):
# keep the medallion's two original, independent axes independent (see
# NEZ_REINTRODUCTION_PLAN.md D1) instead of collapsing them onto one
# counter.  "Soul Count" (nez_stat389, drives the medallion's own 12
# bonuses) keeps its existing recipe and stays fed by monster-specific
# souls (the 1600+ named "<Monster> Soul" uniques, ItemType 'soul').
#
# "Kill Count" was originally unused186, meant to be set by an on-kill aura
# (nez_skill675) -- confirmed by live testing that this does not accumulate
# in D2R.  An independent audit found unused186 is shaped like a
# CHARACTER-level stat (Saved=1/CSvBits=32/direct=1, the same shape as
# vanilla `experience`), matching NEZ_REINTRODUCTION_PLAN.md D1's own prior
# note that it is a "character stat" incremented via the aura's
# aurastat1/aurastatcalc1 -- i.e. granting it onto an ITEM via the cube was
# never the right mechanism, and the "no Save Bits" theory from an earlier
# pass here was an unproven, likely-wrong diagnosis for why that attempt
# produced no visible change (filling Save Bits in and re-testing did not
# help either, which is itself evidence against that theory).
#
# Rather than keep chasing unused186, Kill Count is reimplemented on
# nez_stat389b: a new stat cloned wholesale from nez_stat389 (proven by a
# live test to accumulate +1 per cube use and display correctly).  It is
# fed by the plain/generic soul (sulg), split into its own ItemType
# ('gsol', a clone of 'soul') so its recipe can never collide with the
# monster-soul recipe.  One plain soul grants +1, exactly like nez_stat389.
#
# The 16 itemstatcost rows that read op_base=unused186 (medallion's "Kills"
# display, nez_stat482, plus 14 rows granting real bonuses on ~30 unique
# and 9 set items, e.g. mindamage/maxdamage, elemental masteries,
# item_goldbonus) are repointed at nez_stat389b, with op_param left
# UNCHANGED from the original data.  An earlier pass here subtracted 7 from
# every op_param (a ~100x rescale) on the theory that a soul was meant to
# drop ~1/100 as often as a kill; the audit found that ratio has no basis
# anywhere in the actual data (no monster anywhere references the "Generic
# Soul Spawner" treasure classes it was guessed from) -- so that rescale
# was an unrequested, unsupported balance change affecting real item power,
# not a correction, and has been reverted.  It also found nez_stat482's
# blank op_param in the source was the ORIGINAL, INTENTIONAL design (op=2
# with no param is a direct 1:1 passthrough of the granted base value, the
# natural way to show a raw counter), not a gap needing a borrowed value --
# so it is left blank here too, same as every other row.  The real-world
# soul drop rate (and therefore the actual bonus pace these 14 rows should
# have) is an open balance question for a real (non-test) drop design, not
# something to guess at in this function.
#
# unused186 itself is retired (dropped from APPEND_ORPHAN_KNOWN) and its
# freed row is what nez_stat389b occupies, keeping the table at exactly
# 508.  The now-pointless kill-skill grant (nez_skill675, aurastat1=
# unused186) is removed from the mdsd->shd recipe and its aurastat1
# cleared, so nothing references the retired stat (verified by an
# exhaustive text search of the built output, not just by construction).
#
# Known follow-ups, not yet done: (1) nez_stat389b shares nez_stat389's
# description string, so the medallion currently shows two indistinguishable
# "N Souls" lines -- needs its own string.  (2) TEST_GUARANTEE_SOUL_DROP
# below is the ONLY thing that currently makes sulg obtainable at all; no
# monster in the original data ever drops it once that test flag is
# removed, so a real drop path still needs designing.
NEW_GENERIC_SOUL_ITEMTYPE = "gsol"
NEW_KILLCOUNT_STAT = "nez_stat389b"
NEW_KILLCOUNT_PROPERTY = "nez_prop484"

# Plain souls replace the kill counter Nez could not port: one drops per
# SOUL_DROP_ONE_IN kills and counts as 1, so the bonuses it drives -- written
# for a per-kill counter -- are shifted by exactly log2 of that rate to keep
# the original pacing.  A power of two makes the conversion exact, since
# op_param is a binary shift (verified against official "per level" stats,
# which all use param 3 = the well-known 1/8 unit).
SOUL_DROP_ONE_IN = 1024
# 2026-09-05 (user decision): the counter is kept in KILL units again.  Each
# Soul Shard fed to the medallion adds SOUL_DROP_ONE_IN to nez_stat389b (cube
# recipe mod min/max), the stat is shown as "Kill Count" and the Nez op_param
# values stay exactly as written, so no shift is applied any more.  The
# separate "Kills" display row (nez_stat482, an op copy of the counter that
# only computed while the medallion sat in the inventory: cube 0 / inventory
# = shard count) is hidden.  Save bits go 20 -> 24 (vanilla's maximum,
# item_lightcolor) so the counter holds 16.7M kills = 16,383 shards.
SOUL_COUNTER_SHIFT = 0
KILLCOUNT_SAVE_BITS = "24"
KILLS_DISPLAY_STAT = "nez_stat482"

# Souls share one invfile in the Nez data (invsple, whose art it does not
# ship), so all 1,600 of them draw the same substitute.  Give the plain soul
# and the monster souls each their own piece of Nez art instead.
PLAIN_SOUL_INVFILE = "RedGem"
MONSTER_SOUL_INVFILE = "gem_greenprism"
# The plain soul is renamed "Soul Shard" so it reads as the currency it now
# is, and its counter on the medallion gets its own line instead of sharing
# nez_stat389's "N Souls".  Both keys are new (no Nez or official collision)
# and are folded into the mod string set at build time.
PLAIN_SOUL_NAME_KEY = "nezSoulShard"
PLAIN_SOUL_COUNT_KEY = "nezKillCount"
EXTRA_MOD_STRINGS = {
    PLAIN_SOUL_NAME_KEY: "Soul Shard",
    PLAIN_SOUL_COUNT_KEY: "Kill Count",
}
# Souls borrow the small charm's geometry, and the glow D2R puts on dropped
# gold, so a soul is visible on the ground (the game has no loot beam).
SOUL_ITEM_DONOR = "misc/charm/charm_small.json"
SOUL_ITEM_VFX = "data/hd/vfx/personal/emennillo/RnD_goldLight.particles"


def implement_soul_killcount_split(
    out: Path,
    built: dict[str, tuple[list[str], list[list[str]]]],
    top_files: dict[str, Path],
    base_files: dict[str, Path],
    log: list[str],
) -> None:
    for mode, files in (("root", top_files), ("base", base_files)):
        it_header, it_rows = built[f"{mode}/itemtypes"]
        it_map = header_map(it_header)
        misc_header, misc_rows = built[f"{mode}/misc"]
        misc_map = header_map(misc_header)
        prop_header, prop_rows = built[f"{mode}/properties"]
        prop_map = header_map(prop_header)
        cube_header, cube_rows = built[f"{mode}/cubemain"]
        cube_map = header_map(cube_header)
        stat_header, stat_rows = built[f"{mode}/itemstatcost"]
        stat_map = header_map(stat_header)
        skill_header, skill_rows = built[f"{mode}/skills"]
        skill_map = header_map(skill_header)

        # 1. Clone the 'soul' ItemType as 'gsol' (generic/plain soul) so it
        #    keeps identical equip/store/gfx behavior but no longer shares a
        #    type with the monster-specific souls.
        soul_row = next(r for r in it_rows if value_at(it_header, r, "code").strip() == "soul")
        gsol_row = list(soul_row)
        gsol_row[it_map[norm("code")]] = NEW_GENERIC_SOUL_ITEMTYPE
        # The copied "soul" type rolls one of three pictures (VarInvGfx=3);
        # the plain soul must always show its own art (PLAIN_SOUL_INVFILE).
        if norm("varinvgfx") in it_map:
            gsol_row[it_map[norm("varinvgfx")]] = "0"
            for k in range(1, 7):
                if norm(f"invgfx{k}") in it_map:
                    gsol_row[it_map[norm(f"invgfx{k}")]] = ""
        it_rows.append(gsol_row)

        # 2. Move sulg (plain soul) onto the new ItemType.
        sulg_row = next(r for r in misc_rows if value_at(misc_header, r, "code").strip() == "sulg")
        sulg_row[misc_map[norm("type")]] = NEW_GENERIC_SOUL_ITEMTYPE
        sulg_row[misc_map[norm("namestr")]] = PLAIN_SOUL_NAME_KEY

        # 3. Clone nez_stat389 (proven working) as the new Kill Count stat,
        #    occupying the row unused186 is about to vacate.
        template_stat = next(r for r in stat_rows if value_at(stat_header, r, "stat").strip() == "nez_stat389")
        new_stat = list(template_stat)
        new_stat[stat_map[norm("stat")]] = NEW_KILLCOUNT_STAT
        new_stat[stat_map[norm("descstrpos")]] = PLAIN_SOUL_COUNT_KEY
        new_stat[stat_map[norm("descstrneg")]] = PLAIN_SOUL_COUNT_KEY
        new_stat[stat_map[norm("save bits")]] = KILLCOUNT_SAVE_BITS
        stat_rows.append(new_stat)

        # 3b. Hide the redundant "Kills" op-display row (see the note at
        #     SOUL_COUNTER_SHIFT); the Kill Count row itself shows the value.
        for row in stat_rows:
            if value_at(stat_header, row, "stat").strip() == KILLS_DISPLAY_STAT:
                for column in ("descpriority", "descfunc", "descval", "descstrpos", "descstrneg", "op", "op param", "op base"):
                    if norm(column) in stat_map:
                        row[stat_map[norm(column)]] = ""

        # 4. Repoint the 16 unused186-driven rows (medallion's "Kills" plus
        #    14 real bonuses on ~30 unique/9 set items) at the new stat.
        #    op_param is intentionally left untouched -- see the module
        #    comment above for why an earlier rescale here was wrong.
        op_base_col = stat_map[norm("op base")]
        repointed = 0
        for row in stat_rows:
            if value_at(stat_header, row, "op base").strip() != "unused186":
                continue
            row[op_base_col] = NEW_KILLCOUNT_STAT
            repointed += 1

        # 4b. Rescale those bonuses for the new counter.  They were written
        #     against a per-kill counter; a plain soul stands for
        #     SOUL_DROP_ONE_IN kills, so shifting op_param down by its log2
        #     reproduces the original curve exactly.  nez_stat482 keeps its
        #     blank param: that row displays the raw count.
        op_param_col = stat_map[norm("op param")]
        rescaled = 0
        for row in stat_rows:
            if value_at(stat_header, row, "op base").strip() != NEW_KILLCOUNT_STAT:
                continue
            current = value_at(stat_header, row, "op param").strip()
            if not current.isdigit():
                continue
            row[op_param_col] = str(max(0, int(current) - SOUL_COUNTER_SHIFT))
            rescaled += 1

        # 4c. Souls all share one invfile whose art Nez never shipped; give
        #     the plain soul and the monster souls a piece of Nez art each.
        sulg_row[misc_map[norm("invfile")]] = PLAIN_SOUL_INVFILE
        recoloured = 0
        for row in misc_rows:
            if value_at(misc_header, row, "type").strip().lower() == "soul":
                row[misc_map[norm("invfile")]] = MONSTER_SOUL_INVFILE
                recoloured += 1

        # 5. New property: func1=1 (the same "add stat1, value supplied by
        #    the cube recipe's mod min/max" function nez_prop333 uses for
        #    nez_stat389), targeting the new stat.
        template_prop = next(r for r in prop_rows if value_at(prop_header, r, "code").strip() == "nez_prop333")
        new_prop = list(template_prop)
        new_prop[prop_map[norm("code")]] = NEW_KILLCOUNT_PROPERTY
        new_prop[prop_map[norm("stat1")]] = NEW_KILLCOUNT_STAT
        prop_rows.append(new_prop)

        # 6. New cube recipe: shd + gsol -> useitem, +1 Kill Count.  Cloned
        #    from "shd + soul -> useitem" so it carries the same
        #    enabled/class/output plumbing and grant size (min=max=1).
        template_recipe = next(
            r for r in cube_rows
            if value_at(cube_header, r, "description").strip() == "shd + soul -> useitem"
        )
        new_recipe = list(template_recipe)
        new_recipe[cube_map[norm("description")]] = "shd + gsol -> useitem"
        new_recipe[cube_map[norm("input 2")]] = NEW_GENERIC_SOUL_ITEMTYPE
        new_recipe[cube_map[norm("mod 1")]] = NEW_KILLCOUNT_PROPERTY
        # One shard stands for SOUL_DROP_ONE_IN kills: grant that many.
        new_recipe[cube_map[norm("mod 1 min")]] = str(SOUL_DROP_ONE_IN)
        new_recipe[cube_map[norm("mod 1 max")]] = str(SOUL_DROP_ONE_IN)
        cube_rows.append(new_recipe)

        # 7. Retire the now-pointless kill-skill grant: the medallion no
        #    longer needs an on-kill aura, so stop granting nez_skill675
        #    from the mdsd->shd recipe, and clear its aurastat1 so nothing
        #    references the retired unused186 stat.
        medallion_recipe = next(
            (r for r in cube_rows
             if value_at(cube_header, r, "description").strip() == "mdsd -> Soul Hunter Medallion"),
            None,
        )
        if medallion_recipe is not None and value_at(cube_header, medallion_recipe, "mod 1").strip() == "kill-skill":
            for col in ("mod 1", "mod 1 param", "mod 1 min", "mod 1 max"):
                medallion_recipe[cube_map[norm(col)]] = ""
        for row in skill_rows:
            if value_at(skill_header, row, "skill").strip() == "nez_skill675":
                aurastat_col = skill_map.get(norm("aurastat1"))
                if aurastat_col is not None:
                    row[aurastat_col] = ""

        target = out / "data" / "global" / "excel"
        if mode == "base":
            target = target / "base"
        write_tsv(target / files["itemtypes"].name, it_header, it_rows)
        write_tsv(target / files["misc"].name, misc_header, misc_rows)
        write_tsv(target / files["properties"].name, prop_header, prop_rows)
        write_tsv(target / files["cubemain"].name, cube_header, cube_rows)
        write_tsv(target / files["itemstatcost"].name, stat_header, stat_rows)
        write_tsv(target / files["skills"].name, skill_header, skill_rows)
        log.append(
            f"soul/killcount split ({mode}): new stat {NEW_KILLCOUNT_STAT} "
            f"(clone of nez_stat389) replaces unused186 (retired -- wrong "
            f"mechanism for an item-granted counter, see module comment); "
            f"new ItemType '{NEW_GENERIC_SOUL_ITEMTYPE}' for plain soul "
            f"(sulg); new property {NEW_KILLCOUNT_PROPERTY} (+1 per soul); "
            f"{repointed} rows repointed, {rescaled} rescaled by -{SOUL_COUNTER_SHIFT} "
            f"(1 soul = {SOUL_DROP_ONE_IN} kills, so the original per-kill curve is kept); "
            f"plain soul art -> {PLAIN_SOUL_INVFILE}, {recoloured} monster souls -> "
            f"{MONSTER_SOUL_INVFILE}; kill-skill aura retired from the medallion recipe"
        )


# TEMPORARY TEST-ONLY (2026-09-03): the soul-counter reimplementation needed
# to confirm the Horadric Cube's "shd + soul -> useitem" recipe actually
# accumulates nez_stat389 on repeated use in D2R 3.3, rather than overwriting
# it (confirmed).  Guarantees a plain soul (sulg) drops from Blood Moor's
# common monsters so this is a quick test instead of ~100 kills per soul.
# IMPORTANT: this is currently the ONLY way sulg (and therefore Kill Count,
# see implement_soul_killcount_split) is obtainable at all -- an audit found
# no monster in the original Nez data references the "Generic Soul Spawner"
# treasure classes sulg drops from.  A real drop path is still an open
# design question; do not flip this off without one.  Flip to False (or
# delete this flag, apply_soul_drop_test_override, and its call site) only
# once a real drop path replaces it.
TEST_GUARANTEE_SOUL_DROP = False  # superseded by implement_soul_drop()

# Tables where Nez inserted its own rows inside the "known" 1.10 prefix (rows
# with no official 3.3 key).  These must be appended as Nez content instead of
# dropped.  Value None keeps every orphan; a set keeps only those keys.
# - treasureclassex: all Nez custom drop tables (Generic Soul Spawner, ...).
# unused186 (the soul/kill counter D2R renamed at that index -- 3.3 index 186
# is bonus_maxdamage) is deliberately NOT restored here.  It turns out to be
# shaped like a CHARACTER-level stat (an on-kill aura target), not an
# item-grantable one, so cube-crafting a value onto an item was never the
# right mechanism for it regardless of its exact column configuration -- see
# implement_soul_killcount_split for the replacement (nez_stat389b), which
# reuses this freed row so the table stays at 508.
APPEND_ORPHAN_KNOWN: dict[str, set[str] | None] = {
    "treasureclassex": None,
}

# Identity columns for tables where names/codes survive the 1.10 -> 3.3 jump.
KEY_COLUMNS = {
    "armor": ("code",),
    "armtype": ("code",),
    "bodylocs": ("code",),
    "charstats": ("class",),
    "colors": ("code",),
    "compcode": ("code",),
    "composit": ("code",),
    "difficultylevels": ("name",),
    "elemtypes": ("code",),
    "events": ("event",),
    "experience": ("level",),
    "gems": ("code",),
    "hireling": ("id", "level", "difficulty"),
    "hitclass": ("code",),
    "inventory": ("class",),
    "itemratio": ("version", "uber", "classspecific"),
    "itemstatcost": ("stat",),
    "itemtypes": ("code",),
    "levels": ("id",),
    "lvlmaze": ("level",),
    "lvlprest": ("def",),
    "lvlsub": ("type",),
    "lvltypes": ("id",),
    "lvlwarp": ("id",),
    "misc": ("code",),
    "misscalc": ("code",),
    "missiles": ("missile",),
    "monai": ("ai",),
    "monequip": ("monster", "oninit", "level"),
    "monlvl": ("level",),
    "monmode": ("code",),
    "monplace": ("code",),
    "monpreset": ("act", "place"),
    "monprop": ("id",),
    "monseq": ("sequence", "mode", "frame", "event"),
    "monsounds": ("id",),
    "monstats": ("id",),
    "monstats2": ("id",),
    "montype": ("type",),
    "npc": ("npc",),
    "objmode": ("code",),
    "overlay": ("overlay",),
    "pettype": ("pettype",),
    "playerclass": ("code",),
    "plrmode": ("code",),
    "plrtype": ("code",),
    "properties": ("code",),
    "runes": ("name",),
    "setitems": ("index",),
    "sets": ("index",),
    "skillcalc": ("code",),
    "skilldesc": ("skilldesc",),
    "skills": ("skill",),
    "states": ("state",),
    "storepage": ("code",),
    "superuniques": ("superunique",),
    "treasureclassex": ("treasureclass",),
    "uniqueitems": ("index",),
    "weapons": ("code",),
}

LOCALES = (
    "enUS", "zhTW", "deDE", "esES", "frFR", "itIT", "koKR",
    "plPL", "esMX", "jaJP", "ptBR", "ruRU", "zhCN",
)

STRING_GROUPS = {
    "skills.json": ("skills", "skilldesc"),
    "monsters.json": ("monstats", "superuniques", "monpreset"),
    "levels.json": ("levels",),
    "item-runes.json": ("runes",),
    "item-nameaffixes.json": (
        "magicprefix", "magicsuffix", "uniqueprefix", "uniquesuffix",
        "uniqueappellation",
    ),
    "item-names.json": (
        "weapons", "armor", "misc", "uniqueitems", "setitems", "sets",
        "gems", "itemtypes", "books", "objects", "shrines",
    ),
}

# Columns whose cells are localization keys rather than gameplay identities.
# A callable-style marker is handled explicitly for SkillDesc's many text keys.
STRING_COLUMNS = {
    "armor": ("namestr",),
    "weapons": ("namestr",),
    "misc": ("namestr", "spelldescstr", "spelldescstr2"),
    "charstats": (
        "strallskills", "strskilltab1", "strskilltab2", "strskilltab3",
        "strclassonly",
    ),
    "gems": ("name",),
    "itemstatcost": (
        "descstrpos", "descstrneg", "descstr2",
        "dgrpstrpos", "dgrpstrneg", "dgrpstr2",
    ),
    "itemtypes": ("itemtype",),
    "magicprefix": ("name",),
    "magicsuffix": ("name",),
    "automagic": ("name",),
    "monstats": ("namestr", "descstr"),
    "pettype": ("name",),
    "runes": ("name",),
    "setitems": ("index",),
    "sets": ("index", "name"),
    "shrines": (
        "shrinename", "viewname", "niftyphrase",
        "name", "stringname", "stringphrase",
    ),
    "superuniques": ("name",),
    "uniqueappellation": ("name",),
    "uniqueitems": ("index",),
    "uniqueprefix": ("name",),
    "uniquesuffix": ("name",),
    "levels": ("levelname", "levelwarp", "entryfile", "levelentry"),
}


def norm(value: str) -> str:
    """Normalize headers/identity values without conflating meaningful text."""
    return re.sub(r"[^a-z0-9]+", "", value.lstrip("*").strip().lower())


def read_tsv(path: Path) -> tuple[list[str], list[list[str]]]:
    with path.open("r", encoding="cp1252", errors="replace", newline="") as stream:
        rows = list(csv.reader(stream, delimiter="\t"))
    if not rows:
        raise ValueError(f"empty table: {path}")
    header = rows[0]
    width = len(header)
    result: list[list[str]] = []
    for row in rows[1:]:
        row = (row + [""] * width)[:width]
        if not any(cell.strip() for cell in row):
            continue
        # Textual Expansion separator rows are not compiled into records.  By
        # removing them in every input, physical positions match engine ids.
        if row and row[0].strip().lower() == "expansion":
            continue
        result.append(row)
    return header, result


def write_tsv(path: Path, header: list[str], rows: list[list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    width = len(header)
    with path.open("w", encoding="cp1252", errors="replace", newline="") as stream:
        writer = csv.writer(
            stream, delimiter="\t", lineterminator="\r\n",
            quoting=csv.QUOTE_NONE, quotechar=None,
        )
        writer.writerow(header)
        for row in rows:
            writer.writerow((row + [""] * width)[:width])


def official_files(directory: Path) -> dict[str, Path]:
    return {path.stem.lower(): path for path in directory.glob("*.txt")}


def source_files() -> dict[str, Path]:
    result = {path.stem.lower(): path for path in SOURCE.glob("*.txt")}
    result["levels"] = SOURCE / "levels_merged.txt"
    return result


def source_report() -> dict[str, dict]:
    data = json.loads((SOURCE / "report.json").read_text(encoding="utf-8"))
    return {entry["table"].lower(): entry for entry in data}


LEGACY_EXCEL = ROOT / "extracted" / "data" / "global" / "excel"


def legacy_files() -> dict[str, Path]:
    """Vanilla 1.10 TXT shipped inside the Nez MPQ (the decoy copies)."""
    if not LEGACY_EXCEL.is_dir():
        return {}
    return {path.stem.lower(): path for path in LEGACY_EXCEL.glob("*.txt")}


def legacy_equal(a: str, b: str) -> bool:
    """Compare a redecoded Nez cell with the 1.10 TXT cell.

    The redecoder reads narrow signed fields as unsigned, so a 1.10 ``-1``
    surfaces as ``255`` / ``65535`` / ``4294967295`` (misc.txt spellicon,
    missiles SrcDamage).  Those are the same value, not a Nez change."""
    a = a.strip()
    b = b.strip()
    if a == b or (a in ("", "0") and b in ("", "0")):
        return True
    try:
        na, nb = int(a), int(b)
    except ValueError:
        return False
    return nb < 0 and na in (nb + 0x100, nb + 0x10000, nb + 0x100000000)


def legacy_aligned(
    table: str, source_header: list[str], known: list[list[str]],
    legacy_header: list[str], legacy_rows: list[list[str]],
) -> bool:
    """True when the known Nez rows and the 1.10 vanilla rows line up one-to-one."""
    if not known or len(known) != len(legacy_rows):
        return False
    if table in POSITIONAL:
        # Positional tables are merged by row number against the official
        # file as well; the first column may be free text (cubemain).
        return True
    keyed = table in KEY_COLUMNS
    for source_row, legacy_row in zip(known, legacy_rows):
        if keyed:
            source_key = row_key(table, source_header, source_row)
            legacy_key = row_key(table, legacy_header, legacy_row)
            # A blank identity (levels row 0 has no Id in the redecode) is not
            # evidence of misalignment; every other row must match.
            if source_key is not None and legacy_key is not None and source_key != legacy_key:
                return False
        elif norm(source_row[0]) != norm(legacy_row[0]):
            return False
    return True


def strip_legacy_values(
    table: str, source_header: list[str], known: list[list[str]],
    legacy_header: list[str], legacy_rows: list[list[str]],
) -> tuple[list[list[str]], int]:
    """Three-way merge for the official region.

    A known-row cell that merely repeats the 1.10 vanilla value is not a Nez
    customisation, so it is blanked here and the official 3.3 baseline value
    survives the overlay.  This keeps D2R engine changes that Nez never
    touched: renumbered state/description functions (states.txt
    ``skilldelay`` setfunc 19 became the Warlock ``bind_demon`` function in
    3.3), ``.flac`` sound paths, 3.x stack sizes, string keys, and so on.
    Cells Nez actually changed still win.
    """
    legacy_index = {source_header_name(table, name): i for i, name in enumerate(legacy_header)}
    # Identity columns must survive untouched: merge_table matches official
    # rows by them, and a blanked key would drop the whole Nez overlay.
    identity = {norm(column) for column in KEY_COLUMNS.get(table, ())}
    keyed = table in KEY_COLUMNS and table not in POSITIONAL
    # Columns whose blank is authoritative (level monster lists) must keep
    # their Nez value even when it equals 1.10 vanilla: project_row copies
    # them verbatim, so blanking here would erase the monster.
    authoritative = AUTHORITATIVE_BLANK_COLUMNS.get(table, ())
    columns = [
        (i, legacy_index.get(source_header_name(table, name)))
        for i, name in enumerate(source_header)
        if (keyed or i != 0) and source_header_name(table, name) not in identity
        and norm(name) not in authoritative
    ]
    stripped: list[list[str]] = []
    count = 0
    cleared = 0
    wrapped_columns: set[int] = set()
    decoded = decoded_columns(table)
    zero_names = zero_index_names()
    for source_row, legacy_row in zip(known, legacy_rows):
        row = list(source_row)
        for i, j in columns:
            if j is None or i >= len(row) or j >= len(legacy_row):
                continue
            if (not row[i].strip() and legacy_row[j].strip() and norm(source_header[i]) in decoded
                    and legacy_row[j].strip().lower() not in zero_names
                    and norm(source_header[i]) not in NO_CLEAR_COLUMNS.get(table, ())):
                # (A 1.10 value that is row 0 of its catalog -- ac, Attack,
                # skeleton1, Civerb's Vestments, none -- is stored as 0 in
                # the BIN, indistinguishable from empty, so it is kept.)
                # Nez emptied a cell 1.10 had filled (the BIN really holds
                # 0 / -1 there): that is a Nez change, not a gap for the 3.3
                # value to fill.  Audit B 1b/3b/3c: prerequisite skills
                # removed, missile damage moved onto skills, golem
                # resistances, Diablo's drain -- 1,186 cells had silently
                # reverted to 3.3.  Only decoded columns qualify; a column
                # the BIN does not carry says nothing about Nez's intent.
                row[i] = CLEAR_SENTINEL
                cleared += 1
                continue
            if row[i].strip() and legacy_equal(row[i], legacy_row[j]):
                if row[i].strip() != legacy_row[j].strip() and legacy_row[j].strip().startswith("-"):
                    wrapped_columns.add(i)
                row[i] = ""
                count += 1
        stripped.append(row)
    strip_legacy_values.wrapped_columns = wrapped_columns
    strip_legacy_values.cleared = cleared
    return stripped, count


UNSIGNED_WRAPS = {"255": "-1", "65535": "-1", "4294967295": "-1"}


def normalize_wrapped_columns(rows: list[list[str]], columns: set[int]) -> int:
    """Nez-only rows never meet the 1.10 comparison, so apply the same
    signed-field correction to columns proven to wrap in the official region
    (misc spellicon, missiles SrcDamage)."""
    fixed = 0
    for row in rows:
        for i in columns:
            if i < len(row) and row[i].strip() in UNSIGNED_WRAPS:
                row[i] = UNSIGNED_WRAPS[row[i].strip()]
                fixed += 1
    return fixed


ITEMTYPE_PLACEHOLDER_RE = re.compile(r"^nez_type(\d+)$")


def itemtype_placeholder_map(sources: dict[str, Path]) -> dict[str, str]:
    """Map ``nez_typeNNN`` placeholders to the real ItemTypes codes.

    The authoritative redecoder resolves ItemTypes index references only for
    the vanilla 1.10 range and emits ``nez_typeNNN`` (NNN = redecoded row
    number) for Nez-added types.  D2R links ``type``/``type2``/``Equiv``/
    ``Shoots``/``Quiver``/``itype*`` cells by code, so an unresolved
    placeholder becomes type index -1.  The item-category pass that runs
    after the Battle.net handshake (MainMenuLoadingPanel) then walks the
    ItemTypes record *before* the table for such items, which crashes or
    halts depending on what happens to precede the table in memory.
    """
    header, rows = read_tsv(sources["itemtypes"])
    code_index = header_map(header).get(norm("Code"))
    if code_index is None:
        raise ValueError("redecoded itemtypes.txt has no Code column")
    result: dict[str, str] = {}
    for number, row in enumerate(rows):
        code = row[code_index].strip() if code_index < len(row) else ""
        if code:
            result[f"nez_type{number}"] = code
    return result


def resolve_itemtype_placeholders(
    table: str, rows: list[list[str]], mapping: dict[str, str], log: list[str],
) -> None:
    replaced = 0
    unresolved: set[str] = set()
    for row in rows:
        for index, cell in enumerate(row):
            if not cell.startswith("nez_type"):
                continue
            match = ITEMTYPE_PLACEHOLDER_RE.match(cell.strip())
            if match is None:
                continue
            code = mapping.get(match.group(0))
            if code is None:
                unresolved.add(cell)
                continue
            row[index] = code
            replaced += 1
    if replaced:
        log.append(f"{table}: resolved {replaced} ItemTypes placeholder references")
    if unresolved:
        raise ValueError(
            f"{table}: ItemTypes placeholders without a code: {sorted(unresolved)}"
        )


def header_map(header: list[str]) -> dict[str, int]:
    result: dict[str, int] = {}
    for index, name in enumerate(header):
        result.setdefault(norm(name), index)
    return result


def source_header_name(table: str, name: str) -> str:
    """Return the D2R-equivalent normalized name for a source column."""
    key = norm(name)
    key = key.replace("drehya", "anya").replace("hralti", "hratli")
    aliases = {
        "skills": {"delay": "localdelay"},
        # 3.3 renamed the mercenary-vs-boss damage column (audit B 5a).
        "difficultylevels": {"hireablebossdamagepercent": "mercenarydamagepercentvsboss"},
        "itemtypes": {
            "maxsock1": "maxsockets1", "maxsock25": "maxsockets2",
            "maxsock40": "maxsockets3",
        },
        "levels": {
            "monlvl1": "monlvl", "monlvl2": "monlvln", "monlvl3": "monlvlh",
            "monlvl1ex": "monlvlex", "monlvl2ex": "monlvlexn",
            "monlvl3ex": "monlvlexh", "entryfile": "levelentry",
        },
        "monstats": {
            "noshldblock": "shieldblockoverride",
            "treasureclass1": "treasureclass",
            "treasureclass2": "treasureclasschamp",
            "treasureclass3": "treasureclassunique",
            "treasureclass4": "treasureclassquest",
            "treasureclass1n": "treasureclassn",
            "treasureclass2n": "treasureclasschampn",
            "treasureclass3n": "treasureclassuniquen",
            "treasureclass4n": "treasureclassquestn",
            "treasureclass1h": "treasureclassh",
            "treasureclass2h": "treasureclasschamph",
            "treasureclass3h": "treasureclassuniqueh",
            "treasureclass4h": "treasureclassquesth",
        },
        "shrines": {
            "shrinename": "name", "viewname": "stringname",
            "niftyphrase": "stringphrase",
        },
    }
    return aliases.get(table, {}).get(key, key)


def source_to_target_map(table: str, source_header: list[str], target_header: list[str]) -> dict[int, int]:
    target = header_map(target_header)
    mapping: dict[int, int] = {}
    for source_index, name in enumerate(source_header):
        key = source_header_name(table, name)
        if key in target:
            mapping[source_index] = target[key]
    return mapping


def project_row(
    table: str,
    source_header: list[str],
    source_row: list[str],
    target_header: list[str],
    baseline: list[str] | None = None,
) -> list[str]:
    row = list(baseline) if baseline is not None else [""] * len(target_header)
    authoritative = AUTHORITATIVE_BLANK_COLUMNS.get(table, ())
    for source_index, target_index in source_to_target_map(table, source_header, target_header).items():
        if source_index >= len(source_row):
            continue
        if source_row[source_index] == CLEAR_SENTINEL:
            row[target_index] = ""  # Nez deliberately emptied this cell
            continue
        if source_row[source_index].strip() != "" or norm(target_header[target_index]) in authoritative:
            row[target_index] = source_row[source_index]
    apply_derived_columns(table, source_header, source_row, target_header, row)
    return row


# Columns where a blank Nez cell is itself the value and must not let the
# official 3.3 cell show through: the level monster lists end at the first
# blank, and 3.3 appended monsters to many nmon lists (audit 2026-09-05:
# 25 monsters D2R placed but Nez never did were spawning in Nightmare).
AUTHORITATIVE_BLANK_COLUMNS = {
    "levels": {norm(f"{prefix}{k}") for prefix in ("mon", "nmon", "umon") for k in range(1, 26)},
}

# Marker strip_legacy_values leaves in a source cell that Nez emptied while
# 1.10 had a value; project_row writes an empty target cell for it.
CLEAR_SENTINEL = "\x00nez-cleared\x00"
_DECODED_COLUMNS: dict[str, set[str]] = {}
_ZERO_INDEX_NAMES: set[str] = set()
# Columns never treated as "Nez emptied it": hireling Share reads 0 for 110
# of 120 rows (a decode/semantics doubt, not a design), so the official value
# stays.
NO_CLEAR_COLUMNS = {"hireling": {norm("Share")}}


def zero_index_names() -> set[str]:
    """Lower-cased identity of row 0 of every 1.10 table (ac, Attack,
    skeleton1, Civerb's Vestments, whit, ...) plus the enum zeros: a BIN 0 in
    a reference column may mean this row rather than "empty"."""
    if not _ZERO_INDEX_NAMES:
        names = {"none", "dt", "ama", "whit", "ac", "attack", "skeleton1", "strength", "gold"}
        for path in legacy_files().values():
            try:
                header, rows = read_tsv(path)
            except (OSError, UnicodeDecodeError, csv.Error):
                continue
            for row in rows:
                if row and row[0].strip() and row[0].strip().lower() != "expansion":
                    names.add(row[0].strip().lower())
                    break
        _ZERO_INDEX_NAMES.update(names)
    return _ZERO_INDEX_NAMES


def decoded_columns(table: str) -> set[str]:
    """Normalized names of the columns the BIN decode actually carries for a
    table (extracted/redecoded/<table>.layout.json); blanks in other columns
    are not evidence of anything."""
    if table not in _DECODED_COLUMNS:
        path = SOURCE / f"{table}.layout.json"
        names: set[str] = set()
        if path.is_file():
            try:
                fields = json.loads(path.read_text(encoding="utf-8")).get("fields", {})
                names = {norm(name) for name in fields}
            except (json.JSONDecodeError, OSError, AttributeError):
                names = set()
        _DECODED_COLUMNS[table] = names
    return _DECODED_COLUMNS[table]


def value_at(header: list[str], row: list[str], name: str) -> str:
    index = header_map(header).get(norm(name))
    return row[index] if index is not None and index < len(row) else ""


def set_value(header: list[str], row: list[str], name: str, value: str, *, only_blank: bool = False) -> None:
    index = header_map(header).get(norm(name))
    if index is not None and (not only_blank or not row[index].strip()):
        row[index] = value


def apply_derived_columns(
    table: str,
    source_header: list[str],
    source_row: list[str],
    target_header: list[str],
    target_row: list[str],
) -> None:
    if table == "uniqueitems":
        enabled = value_at(source_header, source_row, "enabled").strip()
        name = value_at(source_header, source_row, "index").strip()
        if enabled:
            live = enabled != "0" and bool(name)
            set_value(target_header, target_row, "spawnable", "1" if live else "0")
            set_value(target_header, target_row, "disabled", "0" if live else "1")
    elif table == "setitems":
        name = value_at(source_header, source_row, "index").strip()
        level = value_at(source_header, source_row, "lvl").strip()
        if name:
            set_value(target_header, target_row, "spawnable", "1" if level else "0")
    elif table == "itemtypes":
        if value_at(source_header, source_row, "MaxSock25").strip():
            set_value(target_header, target_row, "MaxSocketsLevelThreshold1", "25")
        if value_at(source_header, source_row, "MaxSock40").strip():
            set_value(target_header, target_row, "MaxSocketsLevelThreshold2", "40")
    elif table == "levels":
        level_id = value_at(source_header, source_row, "Id").strip()
        for field, fallback in LEVELS_FIELD_FALLBACKS.get(level_id, {}).items():
            set_value(target_header, target_row, field, fallback)
    elif table == "hireling":
        resist = value_at(source_header, source_row, "Resist")
        resist_level = value_at(source_header, source_row, "Resist/Lvl")
        for element in ("Fire", "Cold", "Lightning", "Poison"):
            if resist.strip():
                set_value(target_header, target_row, f"Resist{element}", resist)
            if resist_level.strip():
                set_value(target_header, target_row, f"Resist{element}/Lvl", resist_level)
    elif table == "charstats":
        for number in range(1, 11):
            item = value_at(source_header, source_row, f"item{number}").strip()
            if item and item != "0":
                set_value(target_header, target_row, f"item{number}quality", "2", only_blank=True)
    elif table == "experience":
        amazon = value_at(target_header, target_row, "Amazon")
        if amazon.strip():
            set_value(target_header, target_row, "Warlock", amazon)


def row_key(table: str, header: list[str], row: list[str]) -> tuple[str, ...] | None:
    columns = KEY_COLUMNS.get(table)
    if not columns:
        return None
    mapping = header_map(header)
    values: list[str] = []
    for column in columns:
        index = mapping.get(norm(column))
        if index is None or index >= len(row):
            return None
        values.append(row[index].strip().lower())
    if not any(values):
        return None
    return tuple(values)


def sanitize_placeholder(header: list[str], row: list[str]) -> list[str]:
    """Copy a mode-only official row as an inert id-preserving placeholder."""
    result = list(row)
    mapping = header_map(header)
    for name in ("spawnable", "enabled", "complete"):
        if name in mapping:
            result[mapping[name]] = "0"
    if "disabled" in mapping:
        result[mapping["disabled"]] = "1"
    for name in ("rarity", "frequency", "picks"):
        if name in mapping:
            result[mapping[name]] = "0"
    for number in range(1, 11):
        item = mapping.get(f"item{number}")
        probability = mapping.get(f"prob{number}")
        if item is not None:
            result[item] = ""
        if probability is not None:
            result[probability] = ""
    return result


def filter_source_rows(table: str, header: list[str], rows: list[list[str]]) -> list[list[str]]:
    if table == "itemstatcost":
        return [row for row in rows if value_at(header, row, "Stat").strip().lower() not in DROP_STATS]
    if table == "properties":
        return [row for row in rows if value_at(header, row, "code").strip().lower() not in DROP_PROPERTIES]
    if table == "skilldesc":
        mapping = header_map(header)
        key_index = mapping[norm("skilldesc")]
        icon_index = mapping[norm("IconCel")]
        for row in rows:
            fallback = SKILLDESC_ICON_FALLBACKS.get(row[key_index].strip().lower())
            if fallback is not None:
                row[icon_index] = fallback
        return rows
    if table == "uniqueitems":
        # BINs can contain disabled blank-name records; no text reference can
        # address them, and D2R rejects useful unique rows without an index.
        return [row for row in rows if value_at(header, row, "index").strip()]
    return rows


def parameter_catalogs(source_tables: dict[str, Path]) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    for table, column in (("skills", "skill"), ("states", "state"), ("montype", "type"),
                          ("itemstatcost", "stat"), ("monstats", "id")):
        header, rows = read_tsv(source_tables[table])
        result[table] = [value_at(header, row, column).strip() for row in rows]
    return result


def property_param_kinds(source_tables: dict[str, Path]) -> dict[str, str]:
    header, rows = read_tsv(source_tables["properties"])
    kinds: dict[str, str] = {}
    for row in rows:
        code = value_at(header, row, "code").strip().lower()
        if not code:
            continue
        functions = {value_at(header, row, f"func{number}").strip() for number in range(1, 8)}
        commentary = " ".join(
            value_at(header, row, column) for column in ("*param", "*desc", "*notes")
        ).lower()
        stats = {value_at(header, row, f"stat{number}").strip().lower() for number in range(1, 8)}
        if "item_reanimate" in stats:
            # reanimate's param is a monstats row number (vanilla writes the
            # number, e.g. Tomb Reaver "1"); Nez rows move by the number of
            # monsters 3.3 added, so the number is re-derived after the merge.
            kinds[code] = "monstats-index"
        elif "12" in functions and stats & {"item_singleskill", "item_nonclassskill"}:
            # Function 12 picks a random skill between min and max (skill row
            # numbers); param is the skill level.  Only the range is a skill
            # reference, and it must be renumbered, not named (skill-rand,
            # Nez's nez_prop267 "random oskill" affixes).
            kinds[code] = "skills-range"
        elif functions & {"11", "19", "22"} or "skill id" in commentary or commentary.strip() == "skill":
            kinds[code] = "skills"
        elif "24" in functions or "state" in commentary:
            kinds[code] = "states"
        elif "monster type" in commentary or "montype" in commentary:
            kinds[code] = "montype"
    return kinds


def related_code_column(param_name: str, source_map: dict[str, int]) -> int | None:
    name = norm(param_name)
    candidates: list[str] = []
    match = re.fullmatch(r"par(\d+)", name)
    if match:
        candidates.append(f"prop{match.group(1)}")
    # monprop par1 (N) / par1 (H) -> prop1 (N) / prop1 (H)  (norm drops the
    # space and parentheses: par1n -> prop1n)
    match = re.fullmatch(r"par(\d+)([nh])", name)
    if match:
        candidates.append(f"prop{match.group(1)}{match.group(2)}")
    # setitems apar1a -> aprop1a; sets pparam2a -> pcode2a, fparam1 -> fcode1
    match = re.fullmatch(r"apar(\d+[ab]?)", name)
    if match:
        candidates.append(f"aprop{match.group(1)}")
    if name.startswith("pparam"):
        candidates.append("pcode" + name[len("pparam"):])
    if name.startswith("fparam"):
        candidates.append("fcode" + name[len("fparam"):])
    if "param" in name:
        candidates.append(name.replace("param", "code"))
        candidates.append(name.replace("param", ""))
    for candidate in candidates:
        if candidate in source_map:
            return source_map[candidate]
    return None


def resolve_numeric_parameters(
    header: list[str],
    rows: list[list[str]],
    kinds: dict[str, str],
    catalogs: dict[str, list[str]],
) -> None:
    mapping = header_map(header)
    for param_index, name in enumerate(header):
        if "param" not in norm(name) and not re.fullmatch(r"a?par\d+[abnh]?", norm(name)):
            continue
        code_index = related_code_column(name, mapping)
        if code_index is None:
            continue
        range_columns = related_range_columns(name, mapping)
        for row in rows:
            value = row[param_index].strip()
            code = row[code_index].strip().lower()
            kind = kinds.get(code)
            if kind == "monstats-index":
                if re.fullmatch(r"\d+", value):
                    old = int(value)
                    if 0 <= old < len(catalogs["monstats"]) and catalogs["monstats"][old]:
                        row[param_index] = f"{MONSTER_INDEX_SENTINEL}{catalogs['monstats'][old]}"
                continue
            if kind == "skills-range":
                # Tag the 1.10 skill row numbers; resolve_skill_index_sentinels
                # rewrites them to the built row numbers once skills.txt is
                # merged (Nez rows 357+ move by the number of skills 3.3 added).
                for column in range_columns:
                    if column < len(row) and re.fullmatch(r"\d+", row[column].strip()):
                        old = int(row[column].strip())
                        if 0 <= old < len(catalogs["skills"]) and catalogs["skills"][old]:
                            row[column] = f"{SKILL_INDEX_SENTINEL}{catalogs['skills'][old]}"
                continue
            if not kind or not re.fullmatch(r"-?\d+", value):
                continue
            index = int(value)
            if 0 <= index < len(catalogs[kind]) and catalogs[kind][index]:
                row[param_index] = catalogs[kind][index]


SKILL_INDEX_SENTINEL = "nezskill:"
STAT_INDEX_SENTINEL = "nezstat:"
MONSTER_INDEX_SENTINEL = "nezmon:"
INDEX_SENTINELS = {
    SKILL_INDEX_SENTINEL: "skills",
    STAT_INDEX_SENTINEL: "itemstatcost",
    MONSTER_INDEX_SENTINEL: "monstats",
}
INDEX_TABLE_KEY_COLUMN = {"skills": "skill", "itemstatcost": "Stat", "monstats": "Id"}


def tag_cube_stat_params(header: list[str], rows: list[list[str]], catalogs: dict[str, list[str]]) -> int:
    """cubemain `param` for op 3..26 is an ItemStatCost row number (audit A-1:
    Mystery Chest's 359 recipes tested `nez_stat400` by its 1.10 number 400,
    which is `nez_stat395` in the built table).  Tag it with the stat name so
    resolve_skill_index_sentinels can renumber it after the merge."""
    hmap = header_map(header)
    op_i, param_i = hmap.get(norm("op")), hmap.get(norm("param"))
    if op_i is None or param_i is None:
        return 0
    tagged = 0
    for row in rows:
        if op_i >= len(row) or param_i >= len(row):
            continue
        op, param = row[op_i].strip(), row[param_i].strip()
        if op.isdigit() and 3 <= int(op) <= 26 and param.isdigit():
            old = int(param)
            if 0 <= old < len(catalogs["itemstatcost"]) and catalogs["itemstatcost"][old]:
                row[param_i] = f"{STAT_INDEX_SENTINEL}{catalogs['itemstatcost'][old]}"
                tagged += 1
    return tagged


def related_range_columns(param_name: str, source_map: dict[str, int]) -> list[int]:
    """Column indexes of the min/max cells that belong to a param column."""
    name = norm(param_name)
    result: list[int] = []
    for kind in ("min", "max"):
        candidates: list[str] = []
        match = re.fullmatch(r"par(\d+)", name)
        if match:
            candidates.append(f"{kind}{match.group(1)}")
        match = re.fullmatch(r"par(\d+)([nh])", name)
        if match:
            candidates.append(f"{kind}{match.group(1)}{match.group(2)}")
        match = re.fullmatch(r"apar(\d+[ab]?)", name)
        if match:
            candidates.append(f"a{kind}{match.group(1)}")
        if name.startswith("pparam"):
            candidates.append(f"p{kind}" + name[len("pparam"):])
        if name.startswith("fparam"):
            candidates.append(f"f{kind}" + name[len("fparam"):])
        if "param" in name:
            candidates.append(name.replace("param", kind))
        for candidate in candidates:
            if candidate in source_map:
                result.append(source_map[candidate])
                break
    return result


# Presets whose Nez definition (size / DS1 file) must stay official because
# D2R reads its own DS1 of the same name (Serpent1, §11.29 mechanism) or the
# Nez file does not exist (Harem1.ds1), plus the levels whose size follows.
LVLPREST_FORCE_OFFICIAL_DEFS = {"480", "353"}
LEVELS_FORCE_OFFICIAL_SIZE = {"50", "61"}
# Official stats whose decoded 1.10 descstr is the filler ModStr3i ("to Fire
# Skills").  descfunc 27/28 print that string instead of "+X to <skill>"
# (GitHub issue #2), so these keep the official D2R strings.
ISC_FORCE_OFFICIAL_DESCSTR = ("damagepercent", "item_nonclassskill", "item_singleskill")
# Nez use-items with spelldesc 2 carry a fixed spelldesccalc 20; D2R formats
# that number into the string's %d (GitHub issue #3).  Show calc1's base
# amount instead: "1000" or "max(1000,1000*stat(...))" -> 1000.
MISC_SPELLDESCCALC_FROM_CALC1 = re.compile(r"^(?:(\d+)|max\((\d+),\2\*stat\('[^']+'\.accr\)\))$")
# D2R needs %d where classic appended the value after the text.
D2R_STRING_TEXT_FIXES = {
    "Grants experience bonus of": "Grants experience bonus of %d",
    "Grants stat points:": "Grants stat points: %d",
}
LEVEL_SIZE_COLUMNS = ("SizeX", "SizeY", "SizeX(N)", "SizeY(N)", "SizeX(H)", "SizeY(H)", "OffsetX", "OffsetY")


def apply_audit_overrides(
    out: Path,
    built: dict[str, tuple[list[str], list[list[str]]]],
    top_files: dict[str, Path],
    base_files: dict[str, Path],
    log: list[str],
) -> None:
    """Data corrections from the 2026-09-06 feature audits (A-2, A-3, B 1d,
    B 4e) that need the merged tables:
    - Nez skills (540 rows) never set `rightskill`; 1.10 ignored the column
      but 3.3 uses it to list a skill for the right mouse button, so most Nez
      active skills could not be assigned.  Every non-passive Nez skill with
      a skilldesc gets rightskill=1 (the official convention).
    - Nez unique/set rows with `enabled` blank (73 headers + 387 templates)
      are marked disabled instead of merely non-spawnable.
    - Three missiles keep 1.10's compiled garbage (64948/64952) in
      pSrvHitFunc/pCltHitFunc; 3.3 blanks them.
    - LvlPrest Def 480 (Serpent1) and 353 (Harem) and Levels 50/61 sizes go
      back to official: D2R reads its own serpent1.ds1 (16x16, Nez says
      19x28 -> Halt like §11.29) and Harem1.ds1 exists nowhere."""
    for mode, files in (("root", top_files), ("base", base_files)):
        touched: set[str] = set()

        header, rows = built[f"{mode}/skills"]
        o_header, o_rows = read_tsv(files["skills"])
        official_names = {value_at(o_header, row, "skill").strip().lower() for row in o_rows}
        right_i = header_map(header).get(norm("rightskill"))
        flagged = 0
        if right_i is not None:
            for row in rows:
                name = value_at(header, row, "skill").strip()
                if not name or name.lower() in official_names:
                    continue
                if value_at(header, row, "passive").strip() == "1" or not value_at(header, row, "skilldesc").strip():
                    continue
                if right_i < len(row) and row[right_i].strip() != "1":
                    row[right_i] = "1"
                    flagged += 1
        if flagged:
            touched.add("skills")
        log.append(f"{mode}/skills: rightskill=1 set on {flagged} Nez active skills")

        for table in ("uniqueitems", "setitems"):
            header, rows = built[f"{mode}/{table}"]
            hmap = header_map(header)
            dis_i, sp_i = hmap.get(norm("disabled")), hmap.get(norm("spawnable"))
            official_count = len(read_tsv(files[table])[1])
            marked = 0
            if dis_i is not None:
                for index, row in enumerate(rows):
                    if index < official_count:
                        continue
                    if dis_i < len(row) and not row[dis_i].strip() and (sp_i is None or not row[sp_i].strip()):
                        row[dis_i] = "1"
                        marked += 1
            if marked:
                touched.add(table)
            log.append(f"{mode}/{table}: {marked} Nez rows without enabled flag marked disabled")

        header, rows = built[f"{mode}/missiles"]
        func_cols = [i for i, name in enumerate(header) if "func" in norm(name)]
        blanked = 0
        for row in rows:
            for i in func_cols:
                if i < len(row) and row[i].strip().isdigit() and int(row[i]) > 1000:
                    row[i] = ""
                    blanked += 1
        if blanked:
            touched.add("missiles")
        log.append(f"{mode}/missiles: {blanked} out-of-range function numbers blanked")

        header, rows = built[f"{mode}/lvlprest"]
        o_header, o_rows = read_tsv(files["lvlprest"])
        if header == o_header:
            official_by_def = {value_at(o_header, row, "Def").strip(): row for row in o_rows}
            def_i = header_map(header).get(norm("Def"))
            restored = 0
            for index, row in enumerate(rows):
                d = row[def_i].strip() if def_i is not None and def_i < len(row) else ""
                if d in LVLPREST_FORCE_OFFICIAL_DEFS and d in official_by_def and row != official_by_def[d]:
                    rows[index] = list(official_by_def[d])
                    restored += 1
            if restored:
                touched.add("lvlprest")
            log.append(f"{mode}/lvlprest: {restored} presets restored to official (Serpent1/Harem)")

        header, rows = built[f"{mode}/levels"]
        o_header, o_rows = read_tsv(files["levels"])
        official_by_id = {value_at(o_header, row, "Id").strip(): row for row in o_rows}
        hmap = header_map(header)
        changed = 0
        for row in rows:
            level_id = value_at(header, row, "Id").strip()
            if level_id not in LEVELS_FORCE_OFFICIAL_SIZE or level_id not in official_by_id:
                continue
            for column in LEVEL_SIZE_COLUMNS:
                i = hmap.get(norm(column))
                if i is None or i >= len(row):
                    continue
                official_value = value_at(o_header, official_by_id[level_id], column)
                if row[i] != official_value:
                    row[i] = official_value
                    changed += 1
        if changed:
            touched.add("levels")
        log.append(f"{mode}/levels: {changed} size cells of levels {sorted(LEVELS_FORCE_OFFICIAL_SIZE)} restored to official")

        header, rows = built[f"{mode}/itemstatcost"]
        o_header, o_rows = read_tsv(files["itemstatcost"])
        official_by_stat = {value_at(o_header, row, "Stat").strip(): row for row in o_rows}
        hmap = header_map(header)
        changed = 0
        for row in rows:
            stat = value_at(header, row, "Stat").strip()
            if stat not in ISC_FORCE_OFFICIAL_DESCSTR or stat not in official_by_stat:
                continue
            for column in ("descstrpos", "descstrneg"):
                i = hmap.get(norm(column))
                official_value = value_at(o_header, official_by_stat[stat], column)
                if i is not None and i < len(row) and row[i] != official_value:
                    row[i] = official_value
                    changed += 1
        if changed:
            touched.add("itemstatcost")
        log.append(f"{mode}/itemstatcost: {changed} descstr cells of {list(ISC_FORCE_OFFICIAL_DESCSTR)} restored to official")

        header, rows = built[f"{mode}/misc"]
        hmap = header_map(header)
        calc_i, desc_i = hmap.get(norm("spelldesccalc")), hmap.get(norm("spelldesc"))
        changed = 0
        for row in rows:
            if value_at(header, row, "spelldesc").strip() != "2" or value_at(header, row, "spelldesccalc").strip() != "20":
                continue
            match = MISC_SPELLDESCCALC_FROM_CALC1.match(value_at(header, row, "calc1").strip())
            if calc_i is not None and match:
                row[calc_i] = match.group(1) or match.group(2)
                changed += 1
        if changed:
            touched.add("misc")
        log.append(f"{mode}/misc: spelldesccalc set from calc1 on {changed} use-items")

        target_dir = out / "data" / "global" / "excel" / ("" if mode == "root" else "base")
        for table in sorted(touched):
            header, rows = built[f"{mode}/{table}"]
            write_tsv(target_dir / files[table].name, header, rows)


SOCKET_SCREW_CODES = {"mg6", "rss", "sss", "uss"}
SOCKET_SCREW_MAX = 1  # D2R: only the first socket (unsocketed item) could be made to work; higher counts abandoned 2026-09-06


def adapt_socket_screw_recipes(
    out: Path,
    built: dict[str, tuple[list[str], list[list[str]]]],
    top_files: dict[str, Path],
    base_files: dict[str, Path],
    log: list[str],
) -> None:
    """Nez's Socket Screwers (`any,<quality> + screw -> useitem` with the
    property `sock 1-1`) add one socket per use in 1.10.  D2R applies that
    property only to plain unsocketed items (its own Tal+Thul+... recipe): on
    a magic armor and a magic ring the transmute succeeded but no socket
    appeared (in-game, 2026-09-06).  D2R's own way of socketing an existing
    item of any quality is the output modifier `useitem,sock=N`, which SETS
    the count, so "one more socket per screw" is rebuilt as one recipe per
    current socket count: an unsocketed item gives 1 (confirmed in game on a
    magic weapon), an item whose item_numsockets equals k (cube op 18 on the
    input item) gives k+1, up to SOCKET_SCREW_MAX; the item's own socket limit
    still caps the result."""
    for mode, files in (("root", top_files), ("base", base_files)):
        isc_header, isc_rows = built[f"{mode}/itemstatcost"]
        numsockets_row = None
        counted = 0
        for row in isc_rows:
            name = value_at(isc_header, row, "Stat").strip()
            if name.lower() == "expansion":
                continue
            if name == "item_numsockets":
                numsockets_row = counted
                break
            counted += 1
        header, rows = built[f"{mode}/cubemain"]
        hmap = header_map(header)
        col = {name: hmap.get(norm(name)) for name in ("description", "numinputs", "output", "op", "param", "value",
                                                        "mod 1", "mod 1 min", "mod 1 max", "mod 1 chance", "mod 1 param")}
        inputs = [hmap.get(norm(f"input {k}")) for k in range(1, 8)]
        if numsockets_row is None or None in (col["description"], col["numinputs"], col["output"], col["mod 1"], col["op"], col["param"], col["value"]) or None in inputs:
            log.append(f"{mode}/cubemain: Socket Screwer recipes left as-is (columns or item_numsockets missing)")
            continue
        new_rows: list[list[str]] = []
        converted = 0
        for row in rows:
            if row[col["output"]].strip() != "useitem" or row[col["mod 1"]].strip() != "sock":
                continue
            screw = row[inputs[1]].strip().split(",")[0]
            if screw not in SOCKET_SCREW_CODES or not row[inputs[0]].strip():
                continue
            base_input = row[inputs[0]].strip().replace(",nos", "")
            original = list(row)
            # In game (2026-09-06 16:xx) a 1-socket tiara + screw re-matched
            # the ",nos" recipe (D2R's nos = no filled sockets) and the op-18
            # rows never applied; the input modifier "sock=#" (item with
            # exactly # sockets, DataGuide input table) is the reliable key.
            for current in range(SOCKET_SCREW_MAX - 1, -1, -1):
                copy = list(original)
                copy[inputs[0]] = base_input + (",nos" if current == 0 else f",sock={current}")
                copy[inputs[1]] = screw
                copy[col["numinputs"]] = "2"
                copy[col["output"]] = f"useitem,sock={current + 1}"
                copy[col["op"]] = ""
                copy[col["param"]] = ""
                copy[col["value"]] = ""
                for name in ("mod 1", "mod 1 min", "mod 1 max", "mod 1 chance", "mod 1 param"):
                    if col[name] is not None:
                        copy[col[name]] = ""
                copy[col["description"]] = f"{original[col['description']].strip()} ({current} -> {current + 1} sockets)"
                if current == SOCKET_SCREW_MAX - 1:
                    row[:] = copy
                else:
                    new_rows.append(copy)
            converted += 1
        rows.extend(new_rows)
        if converted:
            target_dir = out / "data" / "global" / "excel" / ("" if mode == "root" else "base")
            write_tsv(target_dir / files["cubemain"].name, header, rows)
        log.append(f"{mode}/cubemain: {converted} Socket Screwer recipes converted to useitem,sock=k+1 by current socket count (+{len(new_rows)} rows)")


def dedupe_lvlprest_defs(
    out: Path,
    built: dict[str, tuple[list[str], list[list[str]]]],
    top_files: dict[str, Path],
    base_files: dict[str, Path],
    log: list[str],
) -> None:
    """LvlPrest Def is the preset's identity.  Nez's Act 2 Tomb gauntlet
    presets reuse 1090/1091, which 3.3 later gave to Pandemonium Finale and
    Colossal Summit (audit S7); a Def can only resolve to one row, so the Nez
    rows (appended after the official ones) move to unused numbers."""
    for mode, files in (("root", top_files), ("base", base_files)):
        header, rows = built[f"{mode}/lvlprest"]
        def_i = header_map(header).get(norm("Def"))
        if def_i is None:
            continue
        official_count = len(read_tsv(files["lvlprest"])[1])
        used: set[int] = set()
        for row in rows:
            cell = row[def_i].strip() if def_i < len(row) else ""
            if cell.lstrip("-").isdigit():
                used.add(int(cell))
        next_free = max(used, default=0) + 1
        seen: set[int] = set()
        moved = 0
        for index, row in enumerate(rows):
            cell = row[def_i].strip() if def_i < len(row) else ""
            if not cell.lstrip("-").isdigit():
                continue
            number = int(cell)
            if number in seen and index >= official_count:
                row[def_i] = str(next_free)
                log.append(f"{mode}/lvlprest: {row[0]!r} Def {number} -> {next_free} (collided with an official preset)")
                next_free += 1
                moved += 1
            else:
                seen.add(number)
        if moved:
            target_dir = out / "data" / "global" / "excel" / ("" if mode == "root" else "base")
            write_tsv(target_dir / files["lvlprest"].name, header, rows)


def resolve_skill_index_sentinels(
    out: Path,
    built: dict[str, tuple[list[str], list[list[str]]]],
    top_files: dict[str, Path],
    base_files: dict[str, Path],
    log: list[str],
) -> None:
    """Replace "nezskill:<name>" range cells (see resolve_numeric_parameters)
    with the row number of that skill in the built skills.txt of the same
    mode.  Also drop skill-granting properties whose parameter is empty:
    three Nez soul uniques (Dark/Black/Flesh Lancer Soul) carry an oskill with
    no skill and a garbage minimum (-2125641663), which grants nothing and can
    only mis-render."""
    for mode in ("root", "base"):
        # Row numbers of the built tables that numeric references address
        # (the game counts rows, skipping the "Expansion" marker).
        positions: dict[str, dict[str, int]] = {}
        for sentinel, table in INDEX_SENTINELS.items():
            t_header, t_rows = built[f"{mode}/{table}"]
            key_column = INDEX_TABLE_KEY_COLUMN[table]
            table_positions: dict[str, int] = {}
            counted = 0
            for row in t_rows:
                name = value_at(t_header, row, key_column).strip()
                if name.lower() == "expansion":
                    continue
                table_positions.setdefault(name, counted)
                counted += 1
            positions[sentinel] = table_positions
        replaced = unresolved = 0
        touched: set[str] = set()
        for key, (header, rows) in built.items():
            if not key.startswith(f"{mode}/"):
                continue
            table = key.split("/", 1)[1]
            enabled_i = header_map(header).get(norm("enabled")) if table == "cubemain" else None
            for row in rows:
                for index, cell in enumerate(row):
                    sentinel = next((s for s in INDEX_SENTINELS if cell.startswith(s)), None)
                    if sentinel is None:
                        continue
                    name = cell[len(sentinel):]
                    touched.add(table)
                    if name in positions[sentinel]:
                        row[index] = str(positions[sentinel][name])
                        replaced += 1
                    else:
                        # The target row is not in the build (e.g. a stat cut
                        # by the 508 limit): a cube recipe testing it can
                        # never be meant to fire, so switch it off.
                        row[index] = "0"
                        unresolved += 1
                        if enabled_i is not None and enabled_i < len(row):
                            row[enabled_i] = "0"
                        log.append(f"{key}: numeric reference to unknown {INDEX_SENTINELS[sentinel]} row {name!r}"
                                   + (", recipe disabled" if enabled_i is not None else ", set to 0"))
        log.append(f"{mode}: row-number references renumbered: {replaced} cells, {unresolved} unresolved")
        # The merge loop already wrote these tables; write them again.
        for table in sorted(touched):
            header, rows = built[f"{mode}/{table}"]
            files = top_files if mode == "root" else base_files
            target_dir = out / "data" / "global" / "excel" / ("" if mode == "root" else "base")
            write_tsv(target_dir / files[table].name, header, rows)

        cleared = 0
        for table, prop_pattern in (("uniqueitems", r"prop(\d+)"), ("setitems", r"prop(\d+)")):
            header, rows = built[f"{mode}/{table}"]
            hmap = header_map(header)
            groups = []
            for name, index in hmap.items():
                match = re.fullmatch(prop_pattern, name)
                if match:
                    n = match.group(1)
                    groups.append((index, hmap.get(f"par{n}"), hmap.get(f"min{n}"), hmap.get(f"max{n}")))
            for row in rows:
                for prop_i, par_i, min_i, max_i in groups:
                    if par_i is None or prop_i >= len(row) or par_i >= len(row):
                        continue
                    if row[prop_i].strip().lower() in {"oskill", "skill", "charged", "aura"} and not row[par_i].strip():
                        for i in (prop_i, par_i, min_i, max_i):
                            if i is not None and i < len(row):
                                row[i] = ""
                        cleared += 1
        if cleared:
            log.append(f"{mode}: cleared {cleared} skill-granting properties with no skill")


def remap_cube_affix_ids(
    header: list[str], rows: list[list[str]], prefix_delta: int, suffix_delta: int,
) -> None:
    pattern = re.compile(r"\b(pre|suf)=(\d+)\b", re.IGNORECASE)

    def replace(match: re.Match[str]) -> str:
        kind, text = match.group(1), match.group(2)
        number = int(text)
        if kind.lower() == "pre" and number > 669:
            number += prefix_delta
        elif kind.lower() == "suf" and number > 747:
            number += suffix_delta
        return f"{kind}={number}"

    for row in rows:
        for index, value in enumerate(row):
            if "pre=" in value.lower() or "suf=" in value.lower():
                row[index] = pattern.sub(replace, value)


def official_english_strings() -> dict[str, set[str]]:
    result: dict[str, set[str]] = defaultdict(set)
    for path in (OFFICIAL_DATA / "local" / "lng" / "strings").glob("*.json"):
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(data, list):
            continue
        for entry in data:
            key = str(entry.get("Key", "")).strip().lower()
            if key:
                result[key].add(str(entry.get("enUS", "")))
    return result


def base36(number: int, width: int) -> str:
    alphabet = "0123456789abcdefghijklmnopqrstuvwxyz"
    digits: list[str] = []
    while number:
        number, remainder = divmod(number, len(alphabet))
        digits.append(alphabet[remainder])
    value = "".join(reversed(digits or ["0"]))
    if len(value) > width:
        raise ValueError(f"base36 value {value!r} exceeds width {width}")
    return value.rjust(width, "0")


def compact_string_aliases(
    mod_strings: dict[str, str], official_english: dict[str, set[str]],
) -> dict[str, str]:
    """Assign collision-free four-byte keys to case-insensitive Nez keys.

    D2R 3.x reserves only about 460 KiB for localization keys.  Keeping the
    recovered long/sequential names makes this total conversion overflow that
    fixed buffer.  The authoritative source key ordering makes these aliases
    repeatable, while the build report preserves the reverse mapping.
    """
    source_keys = {key.lower() for key in mod_strings}
    forbidden = set(official_english) | source_keys
    aliases: dict[str, str] = {}
    candidate = 0
    for lower in sorted(source_keys):
        while True:
            alias = f"z{base36(candidate, 3)}"
            candidate += 1
            if alias not in forbidden:
                break
        aliases[lower] = alias
    return aliases


def namespace_changed_string_keys(
    table: str,
    header: list[str],
    rows: list[list[str]],
    mod_strings: dict[str, str],
    official_english: dict[str, set[str]],
    compact_aliases: dict[str, str],
    aliases: dict[str, str],
    alias_sources: dict[str, str],
    protected: set[str],
) -> None:
    """Give every Nez-only string a stable, hash-distributed lookup key.

    D2R 3.x can crash while loading a large set of custom strings when many
    keys share the old mod's sequential/name prefixes.  The visible text and
    numeric string id are not the trigger: runtime tests show that changing
    only one key name can move the same data across the crash boundary.

    Keep a current official key only when Nez uses the same English text.
    Everything else gets a stable SHA-prefixed alias.  This also protects
    official keys that Blizzard allocated after the original mod shipped.
    """
    mod_by_lower = {key.lower(): (key, value) for key, value in mod_strings.items()}
    mapping = header_map(header)
    columns = [norm(column) for column in STRING_COLUMNS.get(table, ())]
    if table == "skilldesc":
        columns.extend(
            norm(name) for name in header
            if norm(name).startswith("str")
            or "desctext" in norm(name)
            or re.match(r"dsc\dtext", norm(name))
        )
    indexes = sorted({mapping[column] for column in columns if column in mapping})
    for row in rows:
        for index in indexes:
            original = row[index].strip()
            lower = original.lower()
            if not original or lower not in mod_by_lower:
                continue
            _, mod_value = mod_by_lower[lower]
            official_values = official_english.get(lower)
            if official_values and mod_value in official_values:
                continue
            alias = compact_aliases[lower]
            row[index] = alias
            aliases.setdefault(alias, mod_value)
            alias_sources.setdefault(alias, original)
            if official_values:
                protected.add(lower)


def merge_monpreset(
    table: str,
    source_header: list[str],
    source_rows: list[list[str]],
    target_header: list[str],
    baseline_rows: list[list[str]],
) -> tuple[list[list[str]], int]:
    """DS1 files address monster presets by their position within the act,
    so each act must keep the official rows first (3.3 appended `horse` to
    act 5) and then Nez's additions in Nez's own order.  Overlaying by row
    number and appending the whole Nez suffix left Nez's Act 1-3 presets out
    and doubled Act 5 (audit B 4c: Gauntlet 418 presets, Pit 2's Fiona and
    the Stooges pointed at empty slots)."""
    def act_of(header: list[str], row: list[str]) -> str:
        return value_at(header, row, "Act").strip()

    def place_of(header: list[str], row: list[str]) -> str:
        return value_at(header, row, "Place").strip()

    result: list[list[str]] = []
    acts: list[str] = []
    for row in baseline_rows:
        act = act_of(target_header, row)
        if act not in acts:
            acts.append(act)
    for row in source_rows:
        act = act_of(source_header, row)
        if act not in acts:
            acts.append(act)
    appended = 0
    for act in acts:
        official = [row for row in baseline_rows if act_of(target_header, row) == act]
        result.extend(list(row) for row in official)
        remaining: dict[str, int] = defaultdict(int)
        for row in official:
            remaining[place_of(target_header, row).lower()] += 1
        for row in source_rows:
            if act_of(source_header, row) != act:
                continue
            place = place_of(source_header, row).lower()
            if remaining.get(place, 0) > 0:
                remaining[place] -= 1  # the official row already stands for it
                continue
            result.append(project_row(table, source_header, row, target_header))
            appended += 1
    return result, appended


def merge_table(
    table: str,
    source_header: list[str],
    source_rows: list[list[str]],
    known_rows: int,
    target_header: list[str],
    baseline_rows: list[list[str]],
) -> tuple[list[list[str]], int]:
    """Overlay the known prefix and append the Nez-only suffix."""
    result = [list(row) for row in baseline_rows]
    known = source_rows[:known_rows]
    custom = source_rows[known_rows:]

    if table == "monequip":
        # Nez rewrote the whole table (the official 45 rows become 315, and
        # its boss rows carry staged equipment by level); 3.3 changed nothing
        # here (45 rows = 1.10), so the Nez table replaces it outright.
        # Keyed matching by (monster, oninit, level) lost Nez's 43 boss rows
        # (audit B 3e).
        return [project_row(table, source_header, row, target_header) for row in source_rows], len(source_rows)
    if table == "monpreset":
        return merge_monpreset(table, source_header, source_rows, target_header, baseline_rows)
    if table in POSITIONAL or table not in KEY_COLUMNS:
        for index, source_row in enumerate(known):
            if index < len(result):
                result[index] = project_row(table, source_header, source_row, target_header, result[index])
        for source_row in custom:
            result.append(project_row(table, source_header, source_row, target_header))
        return result, len(custom)

    # Match duplicate identities by occurrence (e.g. Rainbow Facet rows).
    targets: dict[tuple[str, ...], list[int]] = defaultdict(list)
    for index, row in enumerate(result):
        key = row_key(table, target_header, row)
        if key is not None:
            targets[key].append(index)
    used: dict[tuple[str, ...], int] = defaultdict(int)

    # Nez inserts its own rows inside the "known" prefix (e.g. the custom
    # TreasureClasses "Generic Soul Spawner", "Experience Bags", "Gold Maker"
    # sit at low indices).  Those have no official 3.3 key to overlay, so they
    # must be appended as Nez content rather than silently dropped.
    orphan_known: list[list[str]] = []
    for source_row in known:
        key = row_key(table, source_header, source_row)
        if key is None:
            continue
        occurrence = used[key]
        used[key] += 1
        if occurrence < len(targets.get(key, ())):
            index = targets[key][occurrence]
            result[index] = project_row(table, source_header, source_row, target_header, result[index])
        elif table in APPEND_ORPHAN_KNOWN:
            allowed = APPEND_ORPHAN_KNOWN[table]
            if allowed is None or key[0] in allowed:
                orphan_known.append(project_row(table, source_header, source_row, target_header))

    # The suffix is authoritative Nez content, never an update to a later D2R
    # row.  A display-name collision (notably Runeword### keys added by both
    # projects years apart) must not overwrite the official definition.
    appended = 0
    if table == "treasureclassex":
        # Treasure classes are resolved BY NAME at run time (monstats,
        # superuniques and nested Item cells all carry the name), so a name
        # may exist only once.  Nez keeps its edited copies of official
        # classes (Mephisto, Duriel - Base, Cow, Radament, ... 172 names) in
        # its custom suffix; appending them next to the official row left two
        # rows per name and D2R picked whichever it liked (boss souls never
        # dropped, 2026-09-05).  A Nez row replaces the official row of the
        # same name in place.  Nez's own five internal duplicates (Dark Lord
        # Soul, Heirophant Soul (Hell), Gem Test 18) keep the first copy --
        # the one every monstats index points at -- and the later copy is
        # renamed "<name> #2" so it stays in the file without shadowing.
        by_key: dict[tuple[str, ...], int] = {}
        for index, row in enumerate(result):
            key = row_key(table, target_header, row)
            if key is not None:
                by_key.setdefault(key, index)
        nez_seen: set[tuple[str, ...]] = set()
        name_index = header_map(target_header).get(norm("Treasure Class"), 0)
        for source_row in orphan_known + [project_row(table, source_header, row, target_header) for row in custom]:
            key = row_key(table, target_header, source_row)
            if key is not None and key in nez_seen:
                copy = 2
                while row_key(table, target_header, [f"{source_row[name_index]} #{copy}"]) in nez_seen:
                    copy += 1
                source_row = list(source_row)
                source_row[name_index] = f"{source_row[name_index]} #{copy}"
                key = row_key(table, target_header, source_row)
            if key is not None:
                nez_seen.add(key)
            if key is not None and key in by_key:
                result[by_key[key]] = source_row
            else:
                result.append(source_row)
                if key is not None:
                    by_key[key] = len(result) - 1
                appended += 1
        return result, appended
    for source_row in orphan_known:
        result.append(source_row)
        appended += 1
    for source_row in custom:
        result.append(project_row(table, source_header, source_row, target_header))
        appended += 1
    return result, appended


def build_excel(
    out: Path,
) -> tuple[
    dict[str, tuple[list[str], list[list[str]]]],
    list[str],
    dict[str, str],
    set[str],
]:
    top_files = official_files(OFFICIAL_TOP)
    base_files = official_files(OFFICIAL_BASE)
    sources = source_files()
    reports = source_report()
    catalogs = parameter_catalogs(sources)
    kinds = property_param_kinds(sources)
    mod_strings = json.loads((ROOT / "tools" / "mod-strings.json").read_text(encoding="utf-8"))
    official_english = official_english_strings()
    compact_aliases = compact_string_aliases(mod_strings, official_english)
    string_aliases: dict[str, str] = {}
    string_alias_sources: dict[str, str] = {}
    protected_string_keys: set[str] = set()
    built: dict[str, tuple[list[str], list[list[str]]]] = {}
    log: list[str] = []
    itemtype_placeholders = itemtype_placeholder_map(sources)
    legacy_tables = legacy_files()

    available = sorted((set(sources) & set(top_files) & set(base_files)) - SKIP_SOURCE)
    for table in available:
        source_header, source_rows_original = read_tsv(sources[table])
        source_rows_original = filter_source_rows(table, source_header, source_rows_original)
        resolve_itemtype_placeholders(table, source_rows_original, itemtype_placeholders, log)
        resolve_numeric_parameters(source_header, source_rows_original, kinds, catalogs)
        if table == "cubemain":
            tagged = tag_cube_stat_params(source_header, source_rows_original, catalogs)
            log.append(f"cubemain: {tagged} stat-number params tagged for renumbering")

        legacy_path = legacy_tables.get(table)
        if legacy_path is not None:
            legacy_header, legacy_rows = read_tsv(legacy_path)
            known_count = reports.get(table, {}).get("known_rows", len(source_rows_original))
            known_source = source_rows_original[:known_count]
            if legacy_aligned(table, source_header, known_source, legacy_header, legacy_rows):
                stripped, reverted = strip_legacy_values(
                    table, source_header, known_source, legacy_header, legacy_rows,
                )
                custom_rows = source_rows_original[known_count:]
                wrapped = normalize_wrapped_columns(custom_rows, strip_legacy_values.wrapped_columns)
                source_rows_original = stripped + custom_rows
                log.append(f"{table}: {reverted} cells kept at official 3.3 values (Nez == 1.10 vanilla), "
                           f"{getattr(strip_legacy_values, 'cleared', 0)} cells Nez emptied kept empty")
                if wrapped:
                    log.append(f"{table}: {wrapped} unsigned-wrapped cells in Nez rows normalised to -1")
            else:
                log.append(f"{table}: 1.10 vanilla rows not aligned with Nez rows; full Nez overlay kept")

        # String keys are namespaced after the legacy pass so that a key Nez
        # kept from 1.10 (now blank) falls through to the official 3.3 key.
        namespace_changed_string_keys(
            table, source_header, source_rows_original, mod_strings,
            official_english, compact_aliases, string_aliases, string_alias_sources,
            protected_string_keys,
        )

        top_header, top_rows = read_tsv(top_files[table])
        base_header, base_rows = read_tsv(base_files[table])
        if table not in NO_MODE_PADDING:
            if table in KEY_COLUMNS and table not in POSITIONAL:
                # Pad the shorter mode with the rows the other mode has and
                # it lacks, matched by identity.  Padding by row number
                # produced 30 duplicated base skilldesc names because the
                # official base file is ordered differently (audit S7).
                for short_header, short_rows, long_header, long_rows in (
                    (top_header, top_rows, base_header, base_rows),
                    (base_header, base_rows, top_header, top_rows),
                ):
                    have = {row_key(table, short_header, row) for row in short_rows}
                    for row in long_rows:
                        key = row_key(table, long_header, row)
                        if key is not None and key not in have:
                            projected = project_row(table, long_header, row, short_header)
                            short_rows.append(sanitize_placeholder(short_header, projected))
                            have.add(key)
            else:
                width = max(len(top_rows), len(base_rows))
                while len(top_rows) < width:
                    projected = project_row(
                        table, base_header, base_rows[len(top_rows)], top_header,
                    )
                    top_rows.append(sanitize_placeholder(top_header, projected))
                while len(base_rows) < width:
                    projected = project_row(
                        table, top_header, top_rows[len(base_rows)], base_header,
                    )
                    base_rows.append(sanitize_placeholder(base_header, projected))

        known_rows = reports.get(table, {}).get("known_rows", len(source_rows_original))
        # Filtering only removes custom rows, so the source prefix boundary is stable.
        if table == "cubemain":
            prefix_header, prefix_rows = read_tsv(top_files["magicprefix"])
            suffix_header, suffix_rows = read_tsv(top_files["magicsuffix"])
            del prefix_header, suffix_header
            remap_cube_affix_ids(
                source_header, source_rows_original,
                len(prefix_rows) - reports["magicprefix"]["known_rows"],
                len(suffix_rows) - reports["magicsuffix"]["known_rows"],
            )

        top_merged, top_added = merge_table(
            table, source_header, source_rows_original, known_rows,
            top_header, top_rows,
        )
        base_merged, base_added = merge_table(
            table, source_header, source_rows_original, known_rows,
            base_header, base_rows,
        )

        # inventory.txt is pure UI geometry.  Nez expands the main grid
        # (10x4 -> 10x6) and the Horadric Cube box (3x4 -> 10x8), but D2R's
        # HD panels are authored for the official 3.3 sizes, so the expanded
        # coordinates place belt potions and cube output off the rendered
        # panel.  Keep the official layout until the matching HD panel
        # definitions are provided (reintroduction TODO); the file carries no
        # gameplay values, only coordinates.
        if table in FORCE_OFFICIAL_LAYOUT:
            top_merged, base_merged = top_rows, base_rows
            top_added = base_added = 0
            log.append(f"{table}: kept official 3.3 UI layout (expanded grid deferred to HD panel work)")

        # Sounds are the documented exception: only the top file is shared by
        # all modes.  Do not create a misleading base override.
        write_tsv(out / "data" / "global" / "excel" / top_files[table].name, top_header, top_merged)
        if table not in {"sounds", "soundenviron"}:
            write_tsv(
                out / "data" / "global" / "excel" / "base" / base_files[table].name,
                base_header, base_merged,
            )
        built[f"root/{table}"] = (top_header, top_merged)
        built[f"base/{table}"] = (base_header, base_merged)
        log.append(
            f"{table}: official root/base {len(top_rows)}/{len(base_rows)}, "
            f"Nez appended {top_added}/{base_added}, output {len(top_merged)}/{len(base_merged)}"
        )

    align_monster_animation_flags(out, built, top_files, base_files, log)
    apply_visual_substitutions(out, built, top_files, base_files, log)
    apply_renamed_skill_names(out, built, top_files, base_files, log)
    fix_npc_ai_on_enemies(out, built, top_files, base_files, log)
    extend_new_class_start_items(out, built, top_files, base_files, log)
    rewrite_cube_item_names(out, built, top_files, base_files, string_alias_sources, log)
    resolve_skill_index_sentinels(out, built, top_files, base_files, log)
    dedupe_lvlprest_defs(out, built, top_files, base_files, log)
    apply_audit_overrides(out, built, top_files, base_files, log)
    adapt_socket_screw_recipes(out, built, top_files, base_files, log)
    implement_soul_killcount_split(out, built, top_files, base_files, log)
    implement_soul_drop(out, built, top_files, base_files, log)
    apply_soul_drop_test_override(out, built, top_files, base_files, log)
    boost_monster_souls_for_test(built, log)
    add_item_test_recipes(out, built, top_files, base_files, log)
    make_golem_gear_armor_class(out, built, top_files, base_files, log)
    move_items_to_armor_table(out, built, top_files, base_files, log)
    apply_nez_panel_sizes(out, built, top_files, base_files, log)
    compact_generic_skill_icons(out, built, top_files, base_files, log)
    apply_icon_probe_items(out, built, top_files, base_files, log)
    # Last: every other pass may introduce item references, and the HD stage
    # reads the renamed codes straight out of `built`.
    rename_long_item_codes(out, built, top_files, base_files, log)

    return (
        built, log, string_aliases, string_alias_sources,
        protected_string_keys,
    )


def apply_visual_substitutions(
    out: Path,
    built: dict[str, tuple[list[str], list[list[str]]]],
    top_files: dict[str, Path],
    base_files: dict[str, Path],
    log: list[str],
) -> None:
    """Reintroduction plan A5/A6: D2R only renders art it ships.

    A6 -- overlays: D2R resolves an overlay's HD effect by *name*
    (data/hd/overlays/<name>), so a Nez overlay row can never show in HD
    however its DCC is set.  Every reference to a Nez overlay (states,
    skills, missiles) is rewritten to the nearest official overlay name
    from tools/decisions/overlays.json; the Nez rows stay (IDs untouched)
    and also point at that official DCC for the legacy layer.

    A5 -- missiles: the legacy CelFile of the 12 Nez-drawn missile
    graphics is pointed at the nearest official missile art
    (tools/decisions/missile_cels.json).  The HD lookup is by missile name
    through data/hd/missiles/missiles.json and is handled once that
    manifest is available (see CURRENT_STATUS 11.27).
    """
    overlays_path = DECISIONS_DIR / "overlays.json"
    cels_path = DECISIONS_DIR / "missile_cels.json"
    overlay_map = load_json(overlays_path).get("map", {}) if overlays_path.is_file() else {}
    cel_map = load_json(cels_path).get("map", {}) if cels_path.is_file() else {}
    if not overlay_map and not cel_map:
        return
    cel_lower = {k.lower(): v for k, v in cel_map.items()}
    for mode, files in (("root", top_files), ("base", base_files)):
        target = out / "data" / "global" / "excel"
        if mode == "base":
            target = target / "base"
        # Official overlay name -> official DCC, for the Nez rows' Filename.
        ov_header, ov_rows = built[f"{mode}/overlay"]
        ov_map = header_map(ov_header)
        name_col, file_col = ov_map[norm("overlay")], ov_map[norm("Filename")]
        official_file = {row[name_col].strip(): row[file_col].strip() for row in ov_rows
                         if name_col < len(row) and row[name_col].strip() and row[name_col].strip() not in overlay_map}
        unknown = sorted(v for v in overlay_map.values() if v not in official_file)
        if unknown:
            raise ValueError(f"decisions/overlays.json maps to overlays that do not exist: {unknown}")
        repointed = 0
        for row in ov_rows:
            name = row[name_col].strip() if name_col < len(row) else ""
            if name in overlay_map:
                row[file_col] = official_file[overlay_map[name]]
                repointed += 1
        write_tsv(target / files["overlay"].name, ov_header, ov_rows)

        rewritten = 0
        for table in ("states", "skills", "missiles", "monstats", "monprop", "properties"):
            key = f"{mode}/{table}"
            if key not in built:
                continue
            header, rows = built[key]
            columns = [i for i, name in enumerate(header) if "overlay" in norm(name)]
            changed = False
            for row in rows:
                for i in columns:
                    if i < len(row) and row[i].strip() in overlay_map:
                        row[i] = overlay_map[row[i].strip()]
                        rewritten += 1
                        changed = True
            if table == "missiles":
                cel_col = header_map(header).get(norm("CelFile"))
                for row in rows:
                    if cel_col is not None and cel_col < len(row) and row[cel_col].strip().lower() in cel_lower:
                        row[cel_col] = cel_lower[row[cel_col].strip().lower()]
                        rewritten += 1
                        changed = True
            if changed:
                write_tsv(target / files[table].name, header, rows)
        log.append(f"visual substitutions ({mode}): {repointed} Nez overlay rows repointed, "
                   f"{rewritten} overlay/CelFile references rewritten to official art")


# Skill row names 1.10 used that D2R renamed; Nez data (and the Nez-touched
# copies of official rows) still reference the old names, which resolve to
# nothing in 3.3 -- an item's "+N to Sword Mastery" / oskill would be silently
# lost.  Found by diffing 1.10 skills.txt names against 3.3 (only one).
RENAMED_SKILLS = {"Sword Mastery": "Blade Mastery"}


def apply_renamed_skill_names(
    out: Path,
    built: dict[str, tuple[list[str], list[list[str]]]],
    top_files: dict[str, Path],
    base_files: dict[str, Path],
    log: list[str],
) -> None:
    """Rewrite every cell that names a skill by its 1.10 name to the 3.3 name."""
    for mode, files in (("root", top_files), ("base", base_files)):
        target = out / "data" / "global" / "excel"
        if mode == "base":
            target = target / "base"
        rewritten: dict[str, int] = {}
        for key, (header, rows) in built.items():
            if not key.startswith(f"{mode}/") or key.endswith("/skills"):
                continue
            table = key.split("/", 1)[1]
            changed = 0
            for row in rows:
                for i, cell in enumerate(row):
                    if cell.strip() in RENAMED_SKILLS:
                        row[i] = RENAMED_SKILLS[cell.strip()]
                        changed += 1
            if changed and table in files:
                write_tsv(target / files[table].name, header, rows)
                rewritten[table] = changed
        if rewritten:
            log.append(f"renamed skills ({mode}): {rewritten}")


# Enemy rows Nez built by copying an allied NPC and keeping its AI.  In 3.3
# `GoodNpcRanged` is used only by Flavie (align 1, in town); on a hostile,
# field-spawned unit it does nothing and the monster just stands (Stony Field
# "Rogue" report, 2026-09-05).  Give such rows the hostile AI of the official
# archer their HD model comes from, parameters included.
ENEMY_AI_FALLBACKS = {"GoodNpcRanged": "cr_archer1"}  # bad AI -> official row to copy AI/params from


def fix_npc_ai_on_enemies(
    out: Path,
    built: dict[str, tuple[list[str], list[list[str]]]],
    top_files: dict[str, Path],
    base_files: dict[str, Path],
    log: list[str],
) -> None:
    for mode, files in (("root", top_files), ("base", base_files)):
        header, rows = built[f"{mode}/monstats"]
        hm = header_map(header)
        ai_col = hm[norm("AI")]
        param_cols = [i for name, i in hm.items() if name.startswith("aip") or name.startswith("aidel") or name.startswith("aidist")]
        official_header, official_rows = read_tsv(files["monstats"])
        donors = {value_at(official_header, r, "Id").strip(): r for r in official_rows}
        changed = []
        for row in rows:
            ai = row[ai_col].strip() if ai_col < len(row) else ""
            if ai not in ENEMY_AI_FALLBACKS or value_at(header, row, "align").strip() == "1":
                continue
            donor = donors[ENEMY_AI_FALLBACKS[ai]]
            row[ai_col] = value_at(official_header, donor, "AI").strip()
            for i in param_cols:
                if i < len(row):
                    row[i] = value_at(official_header, donor, header[i])
            changed.append(value_at(header, row, "Id").strip())
        if changed:
            target = out / "data" / "global" / "excel"
            if mode == "base":
                target = target / "base"
            write_tsv(target / files["monstats"].name, header, rows)
            log.append(f"monstats ({mode}): hostile rows with an allied-NPC AI given the archer AI: {changed}")


# Modes whose COF D2R opens when a game is created (its preload loop; SQ is
# skipped).  KB has no animation of its own: the engine remaps it to the GH
# file (D2R.exe .data 0x1d16d04 = 13 -> "gh").
ANIMATION_MODES = ("DD", "DT", "NU", "WL", "RN", "A1", "GH", "A2", "SC", "BL", "KB", "S1", "S2", "S3", "S4")
ANIMATION_FILE_MODE = {"KB": "GH"}


def animation_available(
    available: set[str], token: str, anim_mode: str, base_class: str,
    composite_death: bool = False,
) -> bool:
    """Mirror D2R's COF path rule (D2R.exe 0xe0c00): weapon class = MonStats2
    BaseW for every mode except the death modes DT/DD, which use HTH unless
    the row's compositeDeath flag is set."""
    code = ANIMATION_FILE_MODE.get(anim_mode, anim_mode)
    if anim_mode in ("DT", "DD") and not composite_death:
        return f"{token}{code}HTH" in available
    return f"{token}{code}{base_class}" in available


def animdata_record_names(path: Path) -> set[str]:
    data = path.read_bytes()
    pos = 0
    names: set[str] = set()
    for _bucket in range(256):
        count = int.from_bytes(data[pos:pos + 4], "little")
        pos += 4
        for _ in range(count):
            names.add(data[pos:pos + 8].split(b"\0")[0].decode("ascii", "replace").upper())
            pos += 160
    return names


def align_monster_animation_flags(
    out: Path,
    built: dict[str, tuple[list[str], list[list[str]]]],
    top_files: dict[str, Path],
    base_files: dict[str, Path],
    log: list[str],
) -> None:
    """Clear MonStats2 mode flags that have no animation behind them.

    When a game is created, D2R preloads every monster placed in the act's
    levels and opens the legacy COF for each mode flagged in MonStats2
    (weapon class BaseW, HTH for death modes).  A missing COF is a fatal
    "Unrecoverable internal error".  Nez flags modes it never shipped (1.10
    only loaded them lazily), so drop those flags.  Availability = official
    animation records + the COF files Nez ships; official rows keep their
    official values.
    """
    if not OFFICIAL_ANIMDATA.is_file():
        return
    available = animdata_record_names(OFFICIAL_ANIMDATA)
    for path in (EXTRACTED_DATA / "global" / "monsters").rglob("*"):
        if path.suffix.lower() == ".cof":
            available.add(path.stem.upper())
    official_rows: dict[str, dict[str, list[str]]] = {}
    for mode, files in (("root", top_files), ("base", base_files)):
        header, rows = read_tsv(files["monstats2"])
        index = header_map(header).get("id")
        official_rows[mode] = {row[index].strip().lower(): row for row in rows}
    total = 0
    for mode, files in (("root", top_files), ("base", base_files)):
        stats_header, stats_rows = built[f"{mode}/monstats"]
        ex_header, ex_rows = built[f"{mode}/monstats2"]
        smap = header_map(stats_header)
        xmap = header_map(ex_header)
        ex_index = smap[norm("MonStatsEx")]
        ex_by_id = {row[xmap["id"]].strip().lower(): row for row in ex_rows}
        official_count = len(read_tsv(files["monstats"])[1])
        official = official_rows[mode]
        # Which monsters (and tokens) share each MonStats2 row.
        users: dict[str, list[list[str]]] = {}
        for stats_row in stats_rows:
            users.setdefault(stats_row[ex_index].strip().lower(), []).append(stats_row)
        cleared: list[str] = []
        cloned: list[str] = []
        for index, stats_row in enumerate(stats_rows):
            token = value_at(stats_header, stats_row, "Code").strip().upper()
            ex_id = stats_row[ex_index].strip().lower()
            ex_row = ex_by_id.get(ex_id)
            if not token or ex_row is None:
                continue
            base_class = value_at(ex_header, ex_row, "BaseW").strip().upper() or "HTH"
            composite_death = value_at(ex_header, ex_row, "compositeDeath").strip() == "1"
            official_row = official.get(ex_id) if index < official_count else None
            missing = []
            for anim_mode in ANIMATION_MODES:
                column = xmap.get(norm(f"m{anim_mode}"))
                if column is None or ex_row[column].strip() != "1":
                    continue
                if animation_available(available, token, anim_mode, base_class, composite_death):
                    continue
                if official_row is not None and official_row[column].strip() == "1":
                    continue  # official monster with official data: engine behaviour
                missing.append(column)
            if not missing:
                continue
            other_tokens = {
                value_at(stats_header, other, "Code").strip().upper()
                for other in users.get(ex_id, []) if other is not stats_row
            }
            if other_tokens - {token}:
                # The row is shared with a monster of another token: give this
                # monster its own copy so the official one keeps its animations.
                clone = list(ex_row)
                clone_id = stats_row[smap["id"]].strip()
                if clone_id.lower() in ex_by_id:
                    clone_id = f"{clone_id}_ex"
                clone[xmap["id"]] = clone_id
                for column in missing:
                    clone[column] = "0"
                ex_rows.append(clone)
                ex_by_id[clone_id.lower()] = clone
                stats_row[ex_index] = clone_id
                users.setdefault(clone_id.lower(), []).append(stats_row)
                cloned.append(f"{stats_row[smap['id']]}->{clone_id}")
            else:
                for column in missing:
                    ex_row[column] = "0"
            cleared.append(f"{stats_row[smap['id']]}:{'/'.join(ex_header[c] for c in missing)}")
        if cleared:
            total += len(cleared)
            target = out / "data" / "global" / "excel"
            if mode == "base":
                target = target / "base"
            write_tsv(target / files["monstats2"].name, ex_header, ex_rows)
            write_tsv(target / files["monstats"].name, stats_header, stats_rows)
            log.append(
                f"monstats2 ({mode}): {len(cleared)} monsters had flagged modes without animations "
                f"({len(cloned)} given their own MonStats2 row): {', '.join(cleared[:10])}{' ...' if len(cleared) > 10 else ''}"
            )
    print(f"monstats2 animation flags aligned for {total} monster rows")


OFFICIAL_ANIMDATA = ROOT / "vanilla" / "D2R-3.3.93787" / "animdata.d2"


def prune_official_tiles(
    out: Path, built: dict[str, tuple[list[str], list[list[str]]]], log: list[str],
) -> None:
    """Do not override D2R's own map presets with Nez's copies.

    Nez bundles 59 DS1 and 7 DT1 files that are byte-identical to classic
    1.10.  D2R re-authored some legacy DS1s (e.g. Act 2 Tomb Serpent1 is
    16x16 in 3.3's lvlprest but 19x28 in 1.10) and its HD terrain data is
    built against *its* versions: loading a preset whose legacy DS1 has a
    different size than D2R expects trips a Halt in the room builder
    (Crash 2026-09-05 13:00, Cold Plains: `cmp [r10+0x14], eax` width check
    at D2R.exe+0x2e3e8a).  So a tile file is kept only when Nez actually
    needs it: its LvlPrest/LvlTypes row differs from the official one, or no
    official row references it at all (D2R may not ship such leftovers).
    """
    tiles = out / "data" / "global" / "tiles"
    if not tiles.is_dir():
        return
    official = official_files(OFFICIAL_TOP)

    def preset_rows(header, rows):
        hm = header_map(header)
        cols = [hm[norm(f"File{i}")] for i in range(1, 7) if norm(f"File{i}") in hm]
        out_rows = {}
        for row in rows:
            key = row[hm[norm("Def")]].strip() if hm[norm("Def")] < len(row) else ""
            if not key:
                continue
            files = tuple(row[c].strip().lower().replace("\\", "/") for c in cols if c < len(row) and row[c].strip() not in ("", "0"))
            size = (value_at(header, row, "SizeX").strip(), value_at(header, row, "SizeY").strip())
            out_rows[key] = (files, size)
        return out_rows

    o_presets = preset_rows(*read_tsv(official["lvlprest"]))
    n_presets = preset_rows(*built["root/lvlprest"])
    needed: set[str] = set()
    referenced: set[str] = set()
    for key, (files, size) in n_presets.items():
        changed = o_presets.get(key) != (files, size)
        for f in files:
            (needed if changed else referenced).add(f)
    for key, (files, _size) in o_presets.items():
        referenced.update(files)

    def type_files(header, rows):
        hm = header_map(header)
        cols = [hm[norm(f"File{i}")] for i in range(1, 33) if norm(f"File{i}") in hm]
        out_set = set()
        for row in rows:
            for c in cols:
                if c < len(row) and row[c].strip() not in ("", "0"):
                    out_set.add(row[c].strip().lower().replace("\\", "/"))
        return out_set

    o_types = type_files(*read_tsv(official["lvltypes"]))
    removed, kept = [], []
    for path in sorted(tiles.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in (".ds1", ".dt1"):
            continue
        rel = path.relative_to(tiles).as_posix().lower()
        if path.suffix.lower() == ".ds1":
            drop = rel in referenced and rel not in needed
        else:
            drop = rel in o_types
        if drop:
            path.unlink()
            removed.append(rel)
        else:
            kept.append(rel)
    log.append(f"tiles: {len(removed)} classic DS1/DT1 copies dropped so D2R's own presets load "
               f"({len(kept)} kept because Nez rows need them or no official row references them: {kept})")
    print(f"tiles: dropped {len(removed)} official-overriding map files, kept {len(kept)}")


def fill_missing_level_strings(built: dict[str, tuple[list[str], list[list[str]]]], string_aliases: dict[str, str]) -> None:
    """Nez's Kagero levels name their entry banner with keys (A1L41-46, A2L42,
    A2L43 ...) that neither Nez's own string table nor 3.3 define, so D2R
    shows "string not found" on entering them (2026-09-05).  Synthesize the
    missing Levels strings from the level's own name: LevelEntry ->
    "Entering <LevelName>", anything else -> the key text itself."""
    mod = {k.lower() for k in json.loads((ROOT / "tools" / "mod-strings.json").read_text(encoding="utf-8"))}
    mod |= {k.lower() for k in string_aliases}
    official = set(official_english_strings())
    texts = {k.lower(): v for k, v in string_aliases.items()}
    texts.update({k.lower(): v for k, v in json.loads((ROOT / "tools" / "mod-strings.json").read_text(encoding="utf-8")).items()})
    header, rows = built["root/levels"]
    added = {}
    for row in rows:
        name_key = value_at(header, row, "LevelName").strip()
        level_name = texts.get(name_key.lower(), name_key).replace("Ã¿", "ÿ").split("\n")[0]
        for column in ("LevelName", "LevelWarp", "LevelEntry"):
            key = value_at(header, row, column).strip()
            if not key or key.lower() in mod or key.lower() in official or key in EXTRA_MOD_STRINGS:
                continue
            added[key] = f"Entering {level_name}" if column == "LevelEntry" else key
    EXTRA_MOD_STRINGS.update(added)
    if added:
        print(f"strings: {len(added)} missing Levels keys synthesized: {sorted(added)[:8]}{' ...' if len(added) > 8 else ''}")


HD_OVERRIDES = ROOT / "hd_overrides"

# Weapon-class records tried, in order, when cloning a donor's animation
# record for a class it never shipped.
ANIM_CLASS_ORDER = ("HTH", "1HS", "1HT", "2HS", "2HT", "BOW", "STF", "XBW", "HT1", "HT2")


def synthesize_donor_animdata(out: Path, built: dict[str, tuple[list[str], list[list[str]]]]) -> dict[str, int]:
    """Give every HD alias the legacy animation records D2R looks up for it.

    D2R drives a monster's HD animation from the legacy animdata record of
    the *HD model's token* + mode + the *unit's* weapon class (MonStats2
    BaseW; HTH for the death modes unless compositeDeath).  When that record
    does not exist the unit never animates: the Nez "Rogue" (token RG, HTH)
    aliased to the Dark Ranger (CR, which ships CRNUBOW/CRNU1HS/CRNU2HT but
    no CRNUHTH) stood frozen, corpse included (2026-09-05).  Only 29 of the
    49 decided aliases were clean under that rule.

    The legacy layer keeps using the unit's own token, so extra records under
    the donor token are inert there.  For each missing <donor><mode><class>
    a copy of the donor's record for the same mode in another class is
    appended (frame count/speed of the HD clip's own family), falling back to
    the unit token's own record for that mode.
    """
    animdata_path = out / "data" / "global" / "animdata.d2"
    if not animdata_path.is_file():
        return {"animdata_synthesized": 0, "animdata_unresolved": 0}
    import importlib.util
    spec = importlib.util.spec_from_file_location("merge_animdata", ROOT / "tools" / "merge_animdata.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    records = module.load(animdata_path)
    by_name: dict[bytes, bytes] = {module.name_of(rec): rec for _, rec in records}

    aliases = load_json(out / "data" / "hd" / "character" / "monsters.json")
    lower_alias = {k.lower(): v for k, v in aliases.items()}
    model_to_token = load_json(ROOT / "build" / "donor_tokens.json")["model_to_token"]
    header, rows = built["root/monstats"]
    ex_header, ex_rows = built["root/monstats2"]
    xmap = header_map(ex_header)
    ex_by_id = {row[xmap["id"]].strip().lower(): row for row in ex_rows}
    needed: dict[bytes, tuple[str, str, str]] = {}   # new name -> (donor, mode, unit token)
    for row in rows:
        monster_id = value_at(header, row, "Id").strip()
        token = value_at(header, row, "Code").strip().upper()
        model = lower_alias.get(monster_id.lower())
        donor = model_to_token.get(model or "", "").upper()
        ex_row = ex_by_id.get(value_at(header, row, "MonStatsEx").strip().lower())
        if not token or not donor or donor == token or ex_row is None:
            continue
        base_class = (value_at(ex_header, ex_row, "BaseW").strip().upper() or "HTH")
        composite_death = value_at(ex_header, ex_row, "compositeDeath").strip() == "1"
        for anim_mode in ANIMATION_MODES:
            column = xmap.get(norm(f"m{anim_mode}"))
            if column is None or column >= len(ex_row) or ex_row[column].strip() != "1":
                continue
            mode = ANIMATION_FILE_MODE.get(anim_mode, anim_mode)
            cls = "HTH" if mode in ("DT", "DD") and not composite_death else base_class
            name = f"{donor}{mode}{cls}".encode("ascii")
            if name not in by_name:
                needed.setdefault(name, (donor, mode, token))
    added = 0
    unresolved: list[str] = []
    for name, (donor, mode, token) in sorted(needed.items()):
        source = None
        for cls in ANIM_CLASS_ORDER:
            source = by_name.get(f"{donor}{mode}{cls}".encode("ascii"))
            if source:
                break
        if source is None:
            unit_cls = name[4:].decode("ascii")
            source = by_name.get(f"{token}{mode}{unit_cls}".encode("ascii"))
        if source is None:
            unresolved.append(name.decode("ascii"))
            continue
        rec = bytearray(source)
        rec[:8] = name.ljust(8, b"\0")
        by_name[name] = bytes(rec)
        records.append((sum(name.upper()) % 256, bytes(rec)))
        added += 1
    if added:
        buckets: list[list[bytes]] = [[] for _ in range(256)]
        for bucket, rec in records:
            buckets[bucket].append(rec)
        blob = bytearray()
        for recs in buckets:
            blob += struct.pack("<I", len(recs))
            for rec in recs:
                blob += rec
        animdata_path.write_bytes(bytes(blob))
    print(f"animdata: {added} donor records synthesized for HD aliases, {len(unresolved)} unresolved {unresolved[:6]}")
    return {"animdata_synthesized": added, "animdata_unresolved": len(unresolved)}


def copy_hd_overrides(out: Path) -> int:
    """Ship HD binaries the mod must provide itself (hd_overrides/README.md):
    copied last so they win over anything generated.  First use: the
    quillbear1 PoC -- quillrat1's mesh/skeleton/animations/textures placed
    at the paths the official quillbear1.json references but D2R never
    shipped, to prove D2R loads mod-supplied HD assets at new paths."""
    source = HD_OVERRIDES / "data"
    if not source.is_dir():
        return 0
    count = 0
    for path in source.rglob("*"):
        if path.is_file():
            target = out / path.relative_to(HD_OVERRIDES)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
            count += 1
    print(f"hd overrides: {count} files copied")
    return count


def copy_legacy_assets(out: Path) -> None:
    source_global = EXTRACTED_DATA / "global"
    target_global = out / "data" / "global"
    for path in source_global.iterdir():
        if path.name.lower() == "excel":
            continue
        target = target_global / path.name
        if path.is_dir():
            shutil.copytree(path, target, dirs_exist_ok=True)
        elif path.suffix.lower() not in {".bin", ".bak", ".gif", ".txt"}:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
    # Nez ships a complete 1.10 animdata.d2.  Deploying it verbatim removes
    # every animation record D2R added since (the Warlock token WK has only
    # the 1.10 object records), so the Warlock freezes as soon as it enters a
    # mode without frame data.  Merge: official records win, Nez-only tokens
    # (its monsters/objects) are appended.  The official table is recovered
    # from a live process (tools/crashlab/extract_animdata.py).
    nez_animdata = source_global / "animdata.d2"
    if OFFICIAL_ANIMDATA.is_file() and nez_animdata.is_file():
        import importlib.util
        spec = importlib.util.spec_from_file_location("merge_animdata", ROOT / "tools" / "merge_animdata.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        stats = module.merge(OFFICIAL_ANIMDATA, nez_animdata, target_global / "animdata.d2")
        print(f"animdata.d2 merged: {stats}")
    elif nez_animdata.is_file():
        raise FileNotFoundError(
            f"{OFFICIAL_ANIMDATA} missing: refusing to ship the bare 1.10 animdata.d2"
        )


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def flatten_item_map(data: list[dict]) -> tuple[list[str], dict[str, object]]:
    order: list[str] = []
    mapping: dict[str, object] = {}
    for entry in data:
        for code, value in entry.items():
            lower = code.lower()
            if lower not in mapping:
                order.append(code)
                mapping[lower] = value
    return order, mapping


def missile_key(name: str) -> str:
    """D2R's missiles.json key for a missiles.txt name: lower case, runs of
    non-alphanumerics folded to '_', and an underscore between a letter and
    a following digit ('bighead1' -> 'bighead_1', 'sand pile' -> 'sand_pile').
    Derived from the official manifest: 729 of 742 official names match this
    way and the rest are Blizzard's own typos (nihlathak/nehlithak)."""
    key = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    return re.sub(r"([a-z])(\d)", r"\1_\2", key)


def build_missile_manifest(out: Path, built: dict[str, tuple[list[str], list[list[str]]]]) -> dict[str, int]:
    """Reintroduction plan A5, HD side: D2R draws a missile's HD effect by
    looking its *name* up in data/hd/missiles/missiles.json (name -> asset),
    the same shape as items.json/monsters.json.  Nez's 261 missiles are new
    names, so without entries none of them render in HD whatever CelFile
    they use.  Each Nez missile borrows the asset of the first official
    missile that shares its (already official, see apply_visual_substitutions)
    CelFile -- the HD assets were authored from that same legacy art.  Both
    the raw and the normalised key are written so either lookup form hits.
    """
    source = OFFICIAL_DATA / "hd" / "missiles" / "missiles.json"
    if not source.is_file():
        return {"missile_mappings": 0, "missile_mappings_nez": 0, "missile_mappings_unresolved": -1}
    manifest = load_json(source)
    official_keys = {k for k in manifest if k != "dependencies"}
    o_header, o_rows = read_tsv(official_files(OFFICIAL_TOP)["missiles"])
    asset_by_cel: dict[str, str] = {}
    official_names: set[str] = set()
    for row in o_rows:
        name = value_at(o_header, row, "Missile").strip()
        cel = value_at(o_header, row, "CelFile").strip().lower()
        if not name:
            continue
        official_names.add(name.lower())
        key = missile_key(name)
        if cel and key in official_keys:
            asset_by_cel.setdefault(cel, manifest[key])
    header, rows = built["root/missiles"]
    added = 0
    unresolved: list[str] = []
    for row in rows:
        name = value_at(header, row, "Missile").strip()
        if not name or name.lower() in official_names:
            continue
        cel = value_at(header, row, "CelFile").strip().lower()
        asset = asset_by_cel.get(cel)
        if asset is None:
            unresolved.append(f"{name}({cel})")
            continue
        manifest[missile_key(name)] = asset
        if name.lower() != missile_key(name):
            manifest[name.lower()] = asset
        added += 1
    if unresolved:
        raise ValueError(f"missiles without an HD donor (CelFile has no official missile in missiles.json): {unresolved[:10]}")
    target = out / "data" / "hd" / "missiles" / "missiles.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return {"missile_mappings": len(official_keys), "missile_mappings_nez": added, "missile_mappings_unresolved": 0}


def manifest_key(name: str) -> str:
    """uniques.json / sets.json key for an index name: lower case, apostrophes
    dropped, other runs of non-alphanumerics folded to '_' ("Civerb's Ward" ->
    civerbs_ward; 407 of 3.3's 438 unique indexes match, the rest are unused
    placeholder rows)."""
    return re.sub(r"[^a-z0-9]+", "_", name.lower().replace("'", "")).strip("_")


def build_unique_set_manifests(
    out: Path, built: dict[str, tuple[list[str], list[list[str]]]], item_map: dict[str, dict],
) -> dict[str, int]:
    """A unique or set item with its own inventory picture (uniqueitems /
    setitems `invfile`) is drawn in HD through data/hd/items/uniques.json or
    sets.json (index key -> asset per quality tier); an index missing there
    with a non-base picture shows an empty icon (Stony Field amulet,
    2026-09-05).  Nez has 215 such uniques and 56 set items; the 258 whose
    art Nez ships are converted by upscale_nez_item_sprites and mapped to
    that sprite, the few using an official picture map to the official
    asset that picture belongs to."""
    report = {}
    items_dir = EXTRACTED_DATA / "global" / "items"
    available = {p.stem.lower() for p in items_dir.glob("*.dc6")} if items_dir.is_dir() else set()
    official_by_inv: dict[str, str] = {}
    # Base pictures first, then the unique/set pictures of base items (the
    # base item's own asset is the closest HD picture), then the pictures of
    # official uniques/sets (their own uniques.json / sets.json asset): a Nez
    # unique reusing e.g. invhlmu is drawn as Coif of Glory.  12 Nez uniques
    # were left without an entry -- an empty icon -- before this (2026-09-05).
    for column in ("invfile", "uniqueinvfile", "setinvfile"):
        for table in ("weapons", "armor", "misc"):
            header, rows = read_tsv(official_files(OFFICIAL_TOP)[table])
            for row in rows:
                code = value_at(header, row, "code").strip().lower()
                inv = value_at(header, row, "invfile" if column == "invfile" else column).strip().lower()
                if code in item_map and inv:
                    official_by_inv.setdefault(inv, item_map[code]["asset"])
    manifests: dict[str, list] = {}
    for table, manifest_name in (("uniqueitems", "uniques.json"), ("setitems", "sets.json")):
        manifest = load_json(OFFICIAL_DATA / "hd" / "items" / manifest_name) if (OFFICIAL_DATA / "hd" / "items" / manifest_name).is_file() \
            else load_json(EXPANDED_HD_ITEMS / manifest_name)
        manifests[table] = manifest
        by_key = {k: v for entry in manifest for k, v in entry.items()}
        official_table = official_files(OFFICIAL_TOP).get(table)
        if official_table is None:
            continue
        header, rows = read_tsv(official_table)
        for row in rows:
            index = value_at(header, row, "index").strip()
            inv = value_at(header, row, "invfile").strip().lower()
            entry = by_key.get(manifest_key(index)) if index else None
            if inv and isinstance(entry, dict) and entry.get("normal"):
                official_by_inv.setdefault(inv, entry["normal"])
    for table, code_col, manifest_name in (("uniqueitems", "code", "uniques.json"), ("setitems", "item", "sets.json")):
        manifest = manifests[table]
        known = {k for entry in manifest for k in entry}
        header, rows = built[f"root/{table}"]
        added = unresolved = base_fallback = 0
        for row in rows:
            index = value_at(header, row, "index").strip()
            inv = value_at(header, row, "invfile").strip().lower()
            if not index or not inv:
                continue
            key = manifest_key(index)
            if key in known:
                continue
            base_code = value_at(header, row, code_col).strip().lower()
            if inv in official_by_inv:
                asset = official_by_inv[inv]
            elif inv in available:
                asset = "nez/" + re.sub(r"[^a-z0-9_]+", "_", inv)
            elif base_code in item_map:
                # Unknown picture: draw the base item rather than nothing.
                asset = item_map[base_code]["asset"]
                base_fallback += 1
            else:
                unresolved += 1
                continue
            manifest.append({key: {"normal": asset, "uber": asset, "ultra": asset}})
            known.add(key)
            added += 1
        target = out / "data" / "hd" / "items" / manifest_name
        target.write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        report[f"{manifest_name}_nez_entries"] = added
        report[f"{manifest_name}_base_fallback"] = base_fallback
        report[f"{manifest_name}_unresolved"] = unresolved
    return report


def build_hd(out: Path, built: dict[str, tuple[list[str], list[list[str]]]]) -> dict[str, int]:
    official_items = load_json(OFFICIAL_DATA / "hd" / "items" / "items.json")
    official_order, item_map = flatten_item_map(official_items)
    official_keys = set(item_map)
    old_items_path = OLD_BUILD / "data" / "hd" / "items" / "items.json"
    if old_items_path.exists():
        old_order, old_map = flatten_item_map(load_json(old_items_path))
        for code in old_order:
            # The previous build keyed Nez art by the old 4-character codes;
            # follow the rename so those items keep their own sprite.
            lower = _ITEM_CODE_RENAMES.get(code.lower(), code.lower())
            if lower not in item_map:
                item_map[lower] = old_map[code.lower()]
                official_order.append(lower)

    # Current official rows provide a representative HD asset per item type.
    type_representative: dict[str, object] = {}
    final_items: dict[str, str] = {}
    for mode in ("root", "base"):
        for table in ("weapons", "armor", "misc"):
            header, rows = built[f"{mode}/{table}"]
            for row in rows:
                code = value_at(header, row, "code").strip().lower()
                item_type = value_at(header, row, "type").strip().lower()
                if not code:
                    continue
                final_items[code] = item_type
                if code in official_keys and item_type:
                    type_representative.setdefault(item_type, item_map[code])

    # An item whose invfile we convert to a sprite must point at that sprite,
    # whatever the previous build recorded: the mapping inherited above is
    # keyed by the old codes and predates several art changes.
    for code, asset in nez_item_assets(built).items():
        if code in final_items:
            item_map[code] = {"asset": f"nez/{asset}"}
            if code not in official_keys and code not in official_order:
                official_order.append(code)

    # Items whose type rolls a random inventory picture (VarInvGfx) need
    # their own asset when any of those pictures is Nez art.
    variant_units = repoint_variant_assets(built, item_map, official_order)

    fallback = item_map.get("amu") or next(iter(item_map.values()))
    missing = 0
    for code, item_type in sorted(final_items.items()):
        if code not in item_map:
            item_map[code] = type_representative.get(item_type, fallback)
            official_order.append(code)
            missing += 1

    output_items = [{code: item_map[code.lower()]} for code in official_order]
    item_output = out / "data" / "hd" / "items" / "items.json"
    item_output.parent.mkdir(parents=True, exist_ok=True)
    item_output.write_text(json.dumps(output_items, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    unique_set_report = build_unique_set_manifests(out, built, item_map)
    missile_report = build_missile_manifest(out, built)

    official_monsters = load_json(OFFICIAL_DATA / "hd" / "character" / "monsters.json")
    monsters = dict(official_monsters)
    lower_monsters = {key.lower(): value for key, value in monsters.items()}
    old_monsters_path = OLD_BUILD / "data" / "hd" / "character" / "monsters.json"
    if old_monsters_path.exists():
        for key, value in load_json(old_monsters_path).items():
            if key.lower() not in lower_monsters:
                monsters[key] = value
                lower_monsters[key.lower()] = value

    header, rows = built["root/monstats"]
    token_owner: dict[str, str] = {}
    for row in rows:
        monster_id = value_at(header, row, "Id").strip()
        token = value_at(header, row, "Code").strip().lower()
        if monster_id.lower() in lower_monsters and token:
            token_owner.setdefault(token, lower_monsters[monster_id.lower()])
    monster_fallback = lower_monsters.get("skeleton1", next(iter(monsters.values())))
    monster_missing = 0
    for row in rows:
        monster_id = value_at(header, row, "Id").strip()
        if not monster_id or monster_id.lower() in lower_monsters:
            continue
        base_id = value_at(header, row, "BaseId").strip().lower()
        token = value_at(header, row, "Code").strip().lower()
        alias = lower_monsters.get(base_id) or token_owner.get(token) or monster_fallback
        monsters[monster_id] = alias
        lower_monsters[monster_id.lower()] = alias
        monster_missing += 1

    # Decided look-alikes (tools/decisions/monsters.json, chosen by eye on the
    # decision page, 2026-09-05) override the automatic alias for every
    # monster row that uses the token.  The legacy layer keeps playing Nez's
    # own token art; only the HD model changes, and every chosen model's
    # state machine declares all fifteen animation states, so a legacy mode
    # the donor never used still has an HD animation to play.
    decided = load_json(DECISIONS_DIR / "monsters.json").get("models", {}) if (DECISIONS_DIR / "monsters.json").is_file() else {}
    official_model_names = {key.lower() for key in official_monsters}
    unknown = sorted(m for m in decided.values() if m.lower() not in official_model_names)
    if unknown:
        raise ValueError(f"decisions/monsters.json names models D2R does not ship: {unknown}")
    overridden = 0
    for row in rows:
        monster_id = value_at(header, row, "Id").strip()
        token = value_at(header, row, "Code").strip().upper()
        if monster_id and token in decided:
            monsters[monster_id] = decided[token]
            lower_monsters[monster_id.lower()] = decided[token]
            overridden += 1
    print(f"monsters.json: {overridden} monster rows on {len(decided)} decided tokens use the chosen HD models")

    # Some official HD models have a unit definition but no mesh (or no
    # definition at all): vanilla never places those classes, so Blizzard
    # never shipped one.  A monster aliased to such a model is an invisible
    # unit with a name plate (Cold Plains Quill Bear, 2026-09-05).  Redirect
    # every such alias -- Nez rows and Nez-placed official rows alike -- to
    # the substitute enemy model of the same family.
    subs_path = DECISIONS_DIR / "model_substitutes.json"
    subs = load_json(subs_path).get("substitutes", {}) if subs_path.is_file() else {}
    substituted: dict[str, int] = {}
    for monster_id, model in list(monsters.items()):
        if model in subs:
            monsters[monster_id] = subs[model]
            lower_monsters[monster_id.lower()] = subs[model]
            substituted[model] = substituted.get(model, 0) + 1
    if substituted:
        print(f"monsters.json: meshless models redirected: {substituted}")

    monster_output = out / "data" / "hd" / "character" / "monsters.json"
    monster_output.parent.mkdir(parents=True, exist_ok=True)
    monster_output.write_text(json.dumps(monsters, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    # Reuse previously converted custom sprites and unit definitions.  Their
    # ground models already borrow official geometry, matching the placeholder
    # strategy until bespoke models are authored.
    for relative in (
        Path("data/hd/global/ui/items"),
        Path("data/hd/items/weapon/nez"),
        Path("data/hd/items/armor/nez"),
        Path("data/hd/items/misc/nez"),
    ):
        source = OLD_BUILD / relative
        if source.exists():
            shutil.copytree(source, out / relative, dirs_exist_ok=True)
    item_sprites = upscale_nez_item_sprites(out)
    moved_assets = mirror_moved_item_assets(out, item_map)
    variant_report = write_variant_item_sprites(out, built, item_map, variant_units)
    variant_report["moved_item_assets_mirrored"] = moved_assets
    sprite_fixes = fix_sprite_headers(out / "data" / "hd" / "global" / "ui")
    skill_sheets = build_skill_icon_sheets(out)
    unit_report = rebuild_nez_item_units(out)
    # After the rebuild, which would otherwise overwrite their glow.
    soul_units = add_soul_item_units(out)

    return {
        **unit_report,
        **variant_report,
        "soul_item_units": soul_units,
        "nez_item_sprites_upscaled": item_sprites,
        "sprite_headers_fixed": sprite_fixes,
        "skill_icon_sheets": skill_sheets,
        "official_item_mappings": len(official_keys),
        "item_mappings": len(item_map),
        "fallback_items_added": missing,
        **missile_report,
        **unique_set_report,
        "official_monster_mappings": len(official_monsters),
        "monster_mappings": len(monsters),
        "fallback_monsters_added": monster_missing,
    }


def category_cells(built: dict[str, tuple[list[str], list[list[str]]]]) -> dict[str, set[str]]:
    result: dict[str, set[str]] = {}
    for filename, tables in STRING_GROUPS.items():
        cells: set[str] = set()
        for table in tables:
            key = f"root/{table}"
            if key not in built:
                continue
            _, rows = built[key]
            for row in rows:
                cells.update(value.strip().lower() for value in row if value.strip())
        result[filename] = cells
    return result


def referenced_localization_keys(
    built: dict[str, tuple[list[str], list[list[str]]]],
) -> set[str]:
    """Return localization keys that the final Excel tables can actually use."""
    result: set[str] = set()
    for built_key, (header, rows) in built.items():
        _, table = built_key.split("/", 1)
        mapping = header_map(header)
        columns = [norm(column) for column in STRING_COLUMNS.get(table, ())]
        if table == "skilldesc":
            columns.extend(
                norm(name) for name in header
                if norm(name).startswith("str")
                or "desctext" in norm(name)
                or re.match(r"dsc\dtext", norm(name))
                or norm(name) == "itemproctext"
            )
        indexes = {mapping[column] for column in columns if column in mapping}
        for row in rows:
            for index in indexes:
                value = row[index].strip().lower()
                if value:
                    result.add(value)
    return result


def build_string_directory(
    source_dir: Path,
    target_dir: Path,
    mod_strings: dict[str, str],
    categories: dict[str, set[str]],
    protected: set[str],
    allocated_ids: dict[str, int],
) -> dict[str, int]:
    files: dict[str, list[dict]] = {}
    locations: dict[str, tuple[str, dict]] = {}
    maximum_id = 0
    for path in sorted(source_dir.glob("*.json")):
        data = load_json(path)
        if not isinstance(data, list):
            # NEXT_STRING_ID and other metadata-like JSON files are preserved.
            target_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target_dir / path.name)
            continue
        files[path.name] = data
        for entry in data:
            key = str(entry.get("Key", "")).lower()
            if key:
                locations.setdefault(key, (path.name, entry))
            if isinstance(entry.get("id"), int):
                maximum_id = max(maximum_id, entry["id"])

    overrides = 0
    preserved_official_collisions = 0
    pending: list[tuple[str, str]] = []
    for key, value in mod_strings.items():
        lower = key.lower()
        if lower in protected:
            continue
        if lower in locations:
            # A legacy Nez key can collide with a later D2R UI, VO, Battle.net,
            # Warlock, or gameplay key.  Replacing the modern value is unsafe
            # even when the id survives: format tokens and UI contracts changed
            # over two decades.  Gameplay cells that truly need the Nez text
            # have already been redirected to a namespaced alias.
            preserved_official_collisions += 1
        else:
            pending.append((key, value))

    default_file = "item-names.json" if "item-names.json" in files else next(iter(files))
    for key, value in sorted(pending, key=lambda pair: pair[0].lower()):
        lower = key.lower()
        target = default_file
        for filename, cells in categories.items():
            if filename in files and lower in cells:
                target = filename
                break
        entry = {"id": allocated_ids[key], "Key": key}
        for locale in LOCALES:
            entry[locale] = value
        files[target].append(entry)

    target_dir.mkdir(parents=True, exist_ok=True)
    for filename, data in files.items():
        (target_dir / filename).write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8-sig",
        )
    return {
        "official_max_id": maximum_id,
        "overrides": overrides,
        "preserved_official_collisions": preserved_official_collisions,
        "new": len(pending),
    }


def build_strings(
    out: Path,
    built: dict[str, tuple[list[str], list[list[str]]]],
    aliases: dict[str, str],
    protected: set[str],
) -> dict[str, dict[str, int]]:
    all_mod_strings = json.loads(
        (ROOT / "tools" / "mod-strings.json").read_text(encoding="utf-8")
    )
    all_mod_strings.update(aliases)
    all_mod_strings.update(EXTRA_MOD_STRINGS)
    for key, value in all_mod_strings.items():
        if value in D2R_STRING_TEXT_FIXES:
            all_mod_strings[key] = D2R_STRING_TEXT_FIXES[value]
    references = referenced_localization_keys(built)
    alias_keys = {key.lower() for key in aliases}
    mod_strings = {
        key: value
        for key, value in all_mod_strings.items()
        if key.lower() in references or key.lower() in alias_keys
    }
    categories = category_cells(built)
    source_directories = {
        directory: OFFICIAL_DATA / "local" / "lng" / directory
        for directory in ("strings", "strings-legacy")
    }
    existing_by_directory: dict[str, set[str]] = {}
    official_ids: set[int] = set()
    global_maximum = 0
    for directory, source_dir in source_directories.items():
        keys: set[str] = set()
        for path in source_dir.glob("*.json"):
            data = load_json(path)
            if not isinstance(data, list):
                continue
            for entry in data:
                key = str(entry.get("Key", "")).lower()
                if key:
                    keys.add(key)
                if isinstance(entry.get("id"), int):
                    global_maximum = max(global_maximum, entry["id"])
                    official_ids.add(entry["id"])
        existing_by_directory[directory] = keys

    # Allocate once across both renderer sets.  This avoids a legacy new id
    # colliding with a current-renderer official id and gives keys absent from
    # both sets one stable id.
    needs_id = {
        key
        for key in mod_strings
        if key.lower() not in protected
        and any(key.lower() not in existing_by_directory[d] for d in source_directories)
    }
    # D2R's shipped ids are sparse: ordinary ids occupy 0..27454 and one
    # special UI id is 251780.  Allocating after that outlier produced ids up
    # to 256533 and is the leading cause of the runtime string-table crash.
    # Working large mods allocate inside the unused custom range instead.  Use
    # ids free in both renderer sets, beginning at 30000, with one assignment.
    # Community engine testing reports that custom ids above 65535 wrap to the
    # low 16-bit slot.  Current 3.3 ships special higher ids, so also avoid
    # their modulo-65536 slots instead of treating only exact ids as occupied.
    allocated_ids: dict[str, int] = {}
    official_slots = {identifier % STRING_ID_MODULUS for identifier in official_ids}
    candidate = CUSTOM_STRING_ID_MIN
    for key in sorted(needs_id, key=lambda value: (value.lower(), value)):
        while candidate in official_ids or candidate in official_slots:
            candidate += 1
        if candidate > CUSTOM_STRING_ID_MAX:
            raise ValueError(
                "custom string id space 30000..65535 exhausted after avoiding "
                "official modulo-65536 slots"
            )
        allocated_ids[key] = candidate
        candidate += 1
    results: dict[str, dict[str, int]] = {}
    for directory in ("strings", "strings-legacy"):
        results[directory] = build_string_directory(
            source_directories[directory],
            out / "data" / "local" / "lng" / directory,
            mod_strings,
            categories,
            protected,
            allocated_ids,
        )
    results["allocation"] = {
        "official_global_max_id": global_maximum,
        "allocated_keys": len(allocated_ids),
        "first_new_id": min(allocated_ids.values(), default=CUSTOM_STRING_ID_MIN),
        "last_new_id": max(allocated_ids.values(), default=CUSTOM_STRING_ID_MIN - 1),
    }
    results["selection"] = {
        "source_keys": len(all_mod_strings),
        "referenced_excel_keys": len(references),
        "selected_mod_keys": len(mod_strings),
        "omitted_unreferenced_keys": len(all_mod_strings) - len(mod_strings),
    }
    return results


def build(out: Path) -> None:
    if out.exists():
        resolved = out.resolve()
        expected_parent = (ROOT / "build" / "d2r33").resolve()
        if expected_parent not in resolved.parents:
            raise ValueError(f"refusing to replace unexpected output: {resolved}")
        shutil.rmtree(out)
    out.mkdir(parents=True)

    (
        built, excel_log, string_aliases, string_alias_sources,
        protected_string_keys,
    ) = build_excel(out)
    copy_legacy_assets(out)
    prune_official_tiles(out, built, excel_log)
    hd_report = build_hd(out, built)
    hd_report["hd_override_files"] = copy_hd_overrides(out)
    hd_report.update(synthesize_donor_animdata(out, built))
    fill_missing_level_strings(built, string_aliases)
    string_report = build_strings(
        out, built, string_aliases, protected_string_keys,
    )

    global_dir = out / "data" / "global"
    global_dir.mkdir(parents=True, exist_ok=True)
    # Match the shipped 3.3 file byte-for-byte.  Text-mode CRLF translation on
    # Windows would turn an explicit CRLF into CR-CR-LF and display as 93787*.
    (global_dir / "DataVersionBuild.txt").write_bytes(b"93787")
    (out / "modinfo.json").write_text(
        json.dumps({"name": "nez", "savepath": "nez/"}, indent=2) + "\n",
        encoding="utf-8",
    )
    report = {
        "baseline": "D2R 3.3.93787",
        "source": "extracted/redecoded (authoritative 1.10 BIN decode)",
        "excel": excel_log,
        "hd": hd_report,
        "strings": string_report,
        "namespaced_string_keys": sorted(string_aliases),
        "namespaced_string_aliases": dict(sorted(string_alias_sources.items())),
        "protected_official_string_keys": sorted(protected_string_keys),
        "dropped_unused_stats": sorted(DROP_STATS),
        "dropped_unused_properties": sorted(DROP_PROPERTIES),
        "levels_field_fallbacks": LEVELS_FIELD_FALLBACKS,
    }
    (out.parent / "build-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
    )
    print(f"Built {out}")
    print(f"Excel tables: {len(excel_log)}")
    print(f"HD: {hd_report}")
    print(f"Strings: {string_report}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    build(args.out)



def extend_new_class_start_items(
    out: Path,
    built: dict[str, tuple[list[str], list[list[str]]]],
    top_files: dict[str, Path],
    base_files: dict[str, Path],
    log: list[str],
) -> None:
    """Give classes Nez never had (the 3.x Warlock) the starting items every
    Nez class shares (Horadric Cube, Medallion Shards): copy the item slots
    that are identical across all Nez-overlaid class rows into the free
    slots of official-only class rows."""
    source_header, source_rows = read_tsv(source_files()["charstats"])
    nez_classes = {value_at(source_header, row, "class").strip().lower() for row in source_rows}
    fields = ("item{}", "item{}loc", "item{}count", "item{}quality")
    for mode, files in (("root", top_files), ("base", base_files)):
        header, rows = built[f"{mode}/charstats"]
        hmap = header_map(header)
        slots = [i for i in range(1, 11) if norm(f"item{i}") in hmap]

        def slot(row: list[str], i: int) -> tuple[str, ...]:
            return tuple(value_at(header, row, f.format(i)).strip() for f in fields)

        nez_rows = [row for row in rows if value_at(header, row, "class").strip().lower() in nez_classes]
        if not nez_rows:
            continue
        common = None
        for row in nez_rows:
            items = {slot(row, i) for i in slots if slot(row, i)[0] not in ("", "0")}
            common = items if common is None else common & items
        official_items = set()
        for row in rows:
            if value_at(header, row, "class").strip().lower() not in nez_classes:
                official_items |= {slot(row, i)[0] for i in slots}
        common = sorted(item for item in (common or set()) if item[0] not in official_items)
        added: list[str] = []
        for row in rows:
            cls = value_at(header, row, "class").strip()
            if cls.lower() in nez_classes:
                continue
            free = [i for i in slots if slot(row, i)[0] in ("", "0")]
            for item in common:
                if not free:
                    break
                i = free.pop(0)
                for f, v in zip(fields, item):
                    set_value(header, row, f.format(i), v)
                added.append(f"{cls}:{item[0]}x{item[2]}")
        if added:
            target = out / "data" / "global" / "excel"
            if mode == "base":
                target = target / "base"
            write_tsv(target / files["charstats"].name, header, rows)
            log.append(f"charstats ({mode}): Nez common starting items added to new classes: {', '.join(added)}")



def rewrite_cube_item_names(
    out: Path,
    built: dict[str, tuple[list[str], list[list[str]]]],
    top_files: dict[str, Path],
    base_files: dict[str, Path],
    string_alias_sources: dict[str, str],
    log: list[str],
) -> None:
    """CubeMain inputs/outputs may name a unique or set item by its index.
    Those indexes are localization keys that the string namespacing shortens
    (e.g. "Soul Hunter Medallion" -> "z872"), so rewrite the recipe tokens to
    the same alias or the recipe silently produces nothing."""
    original_to_alias = {str(original).lower(): alias for alias, original in string_alias_sources.items()}
    if not original_to_alias:
        return
    for mode, files in (("root", top_files), ("base", base_files)):
        header, rows = built[f"{mode}/cubemain"]
        hmap = header_map(header)
        columns = [i for name, i in hmap.items() if name.startswith("input") or name.startswith("output")]
        # tokens that are item/type codes must stay as they are
        codes: set[str] = set()
        for table in ("weapons", "armor", "misc", "itemtypes"):
            t_header, t_rows = built[f"{mode}/{table}"]
            key = "Code" if table == "itemtypes" else "code"
            codes |= {value_at(t_header, row, key).strip().lower() for row in t_rows}
        rewritten = 0
        for row in rows:
            for i in columns:
                if i >= len(row) or not row[i].strip():
                    continue
                cell = row[i]
                quoted = cell.strip().startswith('"')
                body = cell.strip().strip('"')
                parts = body.split(",")
                first = parts[0].strip()
                if not first or first.lower() in codes:
                    continue
                alias = original_to_alias.get(first.lower())
                if alias is None:
                    continue
                parts[0] = alias
                body = ",".join(parts)
                row[i] = f'"{body}"' if quoted else body
                rewritten += 1
        if rewritten:
            target = out / "data" / "global" / "excel"
            if mode == "base":
                target = target / "base"
            write_tsv(target / files["cubemain"].name, header, rows)
            log.append(f"cubemain ({mode}): {rewritten} unique/set item names rewritten to their string aliases")



# TEST BUILDS ONLY (NEZ_ITEM_TEST=1): cube recipes that turn cheap vendor
# goods into the items the 2026-09-06 feature audit needs checked in game.
# Inputs are a Town Portal / Identify scroll plus a minor/light/regular
# healing or mana potion; every output is an existing Nez or official item.
ITEM_TEST_RECIPES = [
    # still open: Portable Shrine, Golem Gear (Iron Golem), Socket Screwer
    # (2nd socket), rare charm, ring socket, Mystery Chest key
    ("tsc + mp3 -> Portable Skill Shrine (TEST)", "tsc", "mp3", "c14"),
    ("isc + hp1 -> Golem Gear magic (TEST)", "isc", "hp1", "ggr,mag"),
    ("isc + hp2 -> Socket Screwer (TEST)", "isc", "hp2", "mg6"),
    ("isc + hp3 -> rare Small Charm (TEST)", "isc", "hp3", "cm1,rar"),
    ("isc + mp1 -> Ring magic (TEST)", "isc", "mp1", "rin,mag"),
    ("isc + mp3 -> Chest Key (TEST)", "isc", "mp3", "0y9"),
    # high-level Nez uniques (output = uniqueitems index; DataGuide: output
    # may name an ItemTypes/item code/UniqueItems index/Sets index)
    ("tsc + hp1 -> Ultima Weapon, Colossus Blade lvl138 (TEST)", "tsc", "hp1", "z9ej"),
    ("tsc + hp2 -> Impact Splatter, Rail Gun lvl135 (TEST)", "tsc", "hp2", "z3mz"),
    ("tsc + hp3 -> Million Staff, Shillelagh lvl198 (TEST)", "tsc", "hp3", "z4kc"),
    ("tsc + hp4 -> The Killer's Climb, Great Poleaxe lvl145 (TEST)", "tsc", "hp4", "z90t"),
    ("tsc + hp5 -> The Wall, Archon Plate lvl151 (TEST)", "tsc", "hp5", "z93i"),
    ("tsc + mp1 -> Don't Break the Oath, Vortex Shield lvl156 (TEST)", "tsc", "mp1", "z25d"),
    ("tsc + mp2 -> Army of Me, Tiara lvl165 (TEST)", "tsc", "mp2", "z0te"),
    ("tsc + mp4 -> Back That Ass Up, boots lvl200 (TEST)", "tsc", "mp4", "z0xz"),
    # full Nez set "Savior" (nez_set40, lvl 135, req 170-205) for set bonuses
    ("isc + hp4 -> Face of the Savior (TEST)", "isc", "hp4", "z2oa"),
    ("isc + hp5 -> Soul of the Savior (TEST)", "isc", "hp5", "z87a"),
    ("isc + mp2 -> Touch of the Savior (TEST)", "isc", "mp2", "z9aa"),
    ("isc + mp4 -> Shield of the Savior (TEST)", "isc", "mp4", "z6jf"),
    ("isc + mp5 -> Savior's Footsteps (TEST)", "isc", "mp5", "z6eh"),
    ("tsc + mp5 -> Discipline, Savior belt (TEST)", "tsc", "mp5", "z24l"),
    # full Nez set "Terren (Hell)" (nez_set59, lvl 90) for a level-100 character
    ("tsc + rvs -> Terren's Blade (Hell) (TEST)", "tsc", "rvs", "z8xr"),
    ("tsc + rvl -> Terren's Defense (Hell) (TEST)", "tsc", "rvl", "z8xu"),
    ("isc + rvs -> Terren's Armor (Hell) (TEST)", "isc", "rvs", "z8xo"),
    ("isc + rvl -> Terren's Face Guard (Hell) (TEST)", "isc", "rvl", "z8xx"),
]


ITEM_TEST_RECIPES_SINGLE = [
    ("mp1 -> random unique weapon at player level (TEST)", "mp1", "weap,uni"),
    ("hp1 -> random unique armor at player level (TEST)", "hp1", "armo,uni"),
    ("mp2 -> random set weapon at player level (TEST)", "mp2", "weap,set"),
    ("hp2 -> random set armor at player level (TEST)", "hp2", "armo,set"),
]


def add_item_test_recipes(
    out: Path,
    built: dict[str, tuple[list[str], list[list[str]]]],
    top_files: dict[str, Path],
    base_files: dict[str, Path],
    log: list[str],
) -> None:
    """See ITEM_TEST_RECIPES.  Never for a distributed build."""
    if os.environ.get("NEZ_ITEM_TEST") != "1":
        return
    for mode, files in (("root", top_files), ("base", base_files)):
        header, rows = built[f"{mode}/cubemain"]
        hmap = header_map(header)
        template = next((r for r in rows if value_at(header, r, "description").strip() == "shd + gsol -> useitem"), None)
        if template is None:
            log.append(f"{mode}/cubemain: item test recipes skipped (template row missing)")
            continue
        blank = [""] * len(header)
        for description, first, second, output in ITEM_TEST_RECIPES:
            row = list(blank)
            for column, cell in (("description", description), ("enabled", "1"), ("version", "100"),
                                 ("numinputs", "2"), ("input 1", first), ("input 2", second), ("output", output)):
                index = hmap.get(norm(column))
                if index is not None:
                    row[index] = cell
            rows.append(row)
        # Single-potion recipes: a random unique of the whole weapon / armor
        # type at the player's level (plvl 100 -> ilvl = character level), so
        # a high-level tester can gear up quickly.
        for description, first, output in ITEM_TEST_RECIPES_SINGLE:
            row = list(blank)
            for column, cell in (("description", description), ("enabled", "1"), ("version", "100"),
                                 ("numinputs", "1"), ("input 1", first), ("output", output), ("plvl", "100")):
                index = hmap.get(norm(column))
                if index is not None:
                    row[index] = cell
            rows.append(row)
        target_dir = out / "data" / "global" / "excel" / ("" if mode == "root" else "base")
        write_tsv(target_dir / files["cubemain"].name, header, rows)
        log.append(f"ITEM TEST BUILD: {len(ITEM_TEST_RECIPES) + len(ITEM_TEST_RECIPES_SINGLE)} cube recipes added ({mode})")
    print("*** ITEM TEST BUILD - do not distribute ***")


GOLEM_GEAR_TYPE = "golg"


def make_golem_gear_armor_class(
    out: Path,
    built: dict[str, tuple[list[str], list[list[str]]]],
    top_files: dict[str, Path],
    base_files: dict[str, Path],
    log: list[str],
) -> None:
    """Golem Gear (misc item, type golg -> misc) is Nez's Iron Golem material,
    but D2R's Iron Golem accepts only weapons/armor (in game 2026-09-06: shop
    weapons and armor work, identified Golem Gear on the ground does not).
    First attempt: make the type an armor descendant (Equiv1 armo) so the
    engine's type check passes; the item stays in misc.txt.  Deviation:
    generic armor affixes become eligible on Golem Gear next to its own."""
    for mode, files in (("root", top_files), ("base", base_files)):
        header, rows = built[f"{mode}/itemtypes"]
        changed = 0
        for row in rows:
            if value_at(header, row, "Code").strip() == GOLEM_GEAR_TYPE:
                hmap = header_map(header)
                index = hmap.get(norm("Equiv1"))
                if index is not None and row[index].strip() != "armo":
                    row[index] = "armo"
                    changed += 1
                # Confirmed in game (2026-09-06 17:0x): D2R's Iron Golem
                # accepts only EQUIPPABLE items (armor table + durability
                # were not enough; Body=1 with a body location made the
                # golem appear).  The type is wearable on the torso; the item
                # row gets an unreachable strength requirement so nobody
                # actually wears Golem Gear (see move_items_to_armor_table).
                for column, cell in (("Body", "1"), ("BodyLoc1", "tors"), ("BodyLoc2", "tors")):
                    i = hmap.get(norm(column))
                    if i is not None:
                        row[i] = cell
        if changed:
            target_dir = out / "data" / "global" / "excel" / ("" if mode == "root" else "base")
            write_tsv(target_dir / files["itemtypes"].name, header, rows)
        log.append(f"{mode}/itemtypes: golg Equiv1 -> armo ({changed} rows)")


# misc.txt rows that must live in armor.txt for D2R: Iron Golem accepts only
# items of the weapon/armor tables (in game 2026-09-06: shop armor works,
# Golem Gear with an armor-descended type does not).  code -> auto prefix
# group (Nez's own automagic for the item, which misc.txt could never apply).
MOVED_TO_ARMOR = {"ggr": "499"}


def move_items_to_armor_table(
    out: Path,
    built: dict[str, tuple[list[str], list[list[str]]]],
    top_files: dict[str, Path],
    base_files: dict[str, Path],
    log: list[str],
) -> None:
    for mode, files in (("root", top_files), ("base", base_files)):
        m_header, m_rows = built[f"{mode}/misc"]
        a_header, a_rows = built[f"{mode}/armor"]
        m_map, a_map = header_map(m_header), header_map(a_header)
        moved = 0
        for code, auto_prefix in MOVED_TO_ARMOR.items():
            source = next((r for r in m_rows if value_at(m_header, r, "code").strip() == code), None)
            if source is None:
                continue
            if any(value_at(a_header, r, "code").strip() == code for r in a_rows):
                m_rows.remove(source)
                continue
            row = [""] * len(a_header)
            for name, index in a_map.items():
                if name in m_map and m_map[name] < len(source):
                    row[index] = source[m_map[name]]
            # Experiment 3 (2026-09-06 14:30): D2R's Iron Golem still refused
            # the armor-table Golem Gear.  Give it durability like every
            # vendor armor that works (Nez: nodurability=1, durability 0);
            # the golem reads the item's durability/defense for its stats.
            # reqstr 9999 > the 13-bit attribute maximum (8,191): the item can
            # never be worn, it only feeds Iron Golem.
            for name, cell in (("minac", "1"), ("maxac", "1"), ("block", "0"), ("durability", "30"),
                               ("nodurability", "0"), ("normcode", code), ("auto prefix", auto_prefix), ("component", "0"),
                               ("reqstr", "9999")):
                index = a_map.get(norm(name))
                if index is not None:
                    row[index] = cell
            a_rows.append(row)
            m_rows.remove(source)
            moved += 1
        if moved:
            target_dir = out / "data" / "global" / "excel" / ("" if mode == "root" else "base")
            write_tsv(target_dir / files["misc"].name, m_header, m_rows)
            write_tsv(target_dir / files["armor"].name, a_header, a_rows)
        log.append(f"{mode}: {moved} misc rows moved to armor.txt ({', '.join(MOVED_TO_ARMOR)})")


def mirror_moved_item_assets(out: Path, item_map: dict[str, dict]) -> int:
    """A code moved from misc.txt to armor.txt is drawn from the armor class
    folders: copy its unit definition and sprites from misc/nez there."""
    copied = 0
    for code in MOVED_TO_ARMOR:
        asset = (item_map.get(code) or {}).get("asset", "")
        if not asset.startswith("nez/"):
            continue
        name = asset[4:]
        unit_src = out / "data" / "hd" / "items" / "misc" / "nez" / f"{name}.json"
        unit_dst = out / "data" / "hd" / "items" / "armor" / "nez" / f"{name}.json"
        if unit_src.is_file() and not unit_dst.is_file():
            unit_dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(unit_src, unit_dst)
            copied += 1
        ui = out / "data" / "hd" / "global" / "ui" / "items"
        for sprite in (ui / "misc" / "nez").glob(f"{name}*.sprite"):
            dst = ui / "armor" / "nez" / sprite.name
            if not dst.is_file():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(sprite, dst)
                copied += 1
    return copied


def _edit_layout(text: str, edits: list[tuple[str, str]], name: str, log: list[str]) -> str:
    for old, new in edits:
        if text.count(old) != 1:
            raise ValueError(f"{name}: expected exactly one occurrence of {old!r}, found {text.count(old)}")
        text = text.replace(old, new)
    log.append(f"hd layout {name}: {len(edits)} edits")
    return text


def apply_nez_panel_sizes(
    out: Path,
    built: dict[str, tuple[list[str], list[list[str]]]],
    top_files: dict[str, Path],
    base_files: dict[str, Path],
    log: list[str],
) -> None:
    """Nez's inventory (10x6) and Horadric Cube (10x8).  inventory.txt now
    carries the Nez rows (merged by class); 3.3's Warlock rows copy the
    Amazon geometry, rows 3.3 dropped (Guild Vault, Trophy Case) are not
    kept.  The HD panels are JSON layouts (d2r_data ui/Layouts): the cube
    grid becomes 10x8 at the top of the panel; the inventory grid gains two
    rows by moving the gold row down 105 px and every equipment slot up 25 px
    (cell = 98 px, panel 1162x1507).  Classic-mode panels are untouched."""
    for mode, files in (("root", top_files), ("base", base_files)):
        header, rows = built[f"{mode}/inventory"]
        o_header, o_rows = read_tsv(files["inventory"])
        official = {value_at(o_header, r, "class").strip() for r in o_rows}
        by_name = {value_at(header, r, "class").strip(): r for r in rows}
        dropped = [r for r in rows if value_at(header, r, "class").strip() not in official]
        for r in dropped:
            rows.remove(r)
        class_i = header_map(header).get(norm("class"))
        copied = 0
        for target, source in (("Warlock", "Amazon"), ("Warlock2", "Amazon2")):
            if target in by_name and source in by_name and class_i is not None:
                src = by_name[source]
                dst = by_name[target]
                for i in range(min(len(src), len(dst))):
                    if i != class_i:
                        dst[i] = src[i]
                copied += 1
        target_dir = out / "data" / "global" / "excel" / ("" if mode == "root" else "base")
        write_tsv(target_dir / files["inventory"].name, header, rows)
        log.append(f"{mode}/inventory: Nez panel sizes kept, {len(dropped)} 1.10-only rows dropped, Warlock rows copied from Amazon ({copied})")

    layouts_out = out / "data" / "global" / "ui" / "Layouts"
    layouts_out.mkdir(parents=True, exist_ok=True)
    cube = HD_LAYOUTS_SRC / "HoradricCubeLayoutHD.json"
    inv = HD_LAYOUTS_SRC / "PlayerInventoryOriginalLayoutHD.json"
    inv_exp = HD_LAYOUTS_SRC / "PlayerInventoryExpansionLayoutHD.json"
    if not (cube.is_file() and inv.is_file() and inv_exp.is_file()):
        log.append("hd layouts: d2r_data ui/Layouts missing, panels left official")
        return
    text = _edit_layout(cube.read_text(encoding="utf-8-sig"), [
        ('"rect": { "x": 431, "y": 534 },\n                "cellCount": { "x": 3, "y": 4 },',
         '"rect": { "x": 91, "y": 170 },\n                "cellCount": { "x": 10, "y": 8 },'),
        # transmute button below the enlarged frame (frame bottom = 980)
        ('"rect": { "x": 520, "y": 969 },', '"rect": { "x": 520, "y": 1010 },'),
    ], "HoradricCubeLayoutHD.json", log)
    (layouts_out / "HoradricCubeLayoutHD.json").write_text(text, encoding="utf-8")
    shift = 25
    slot_edits = [
        ('"rect": { "x": 93, "y": 897 },\n                "cellCount": { "x": 10, "y": 4 },',
         '"rect": { "x": 93, "y": 853 },\n                "cellCount": { "x": 10, "y": 6 },'),
        ('"rect": { "x": 487, "y": 1346, "width": 249, "height": 48 },', '"rect": { "x": 487, "y": 1451, "width": 249, "height": 48 },'),
        ('"rect": { "x": 429, "y": 1347 },', '"rect": { "x": 429, "y": 1452 },'),
    ]
    for x, y, w, h in ((482, 185, 196, 196), (718, 353, 98, 98), (482, 428, 196, 294), (108, 232, 196, 392),
                       (860, 232, 196, 392), (344, 770, 98, 98), (718, 770, 98, 98), (483, 769, 196, 98),
                       (859, 672, 196, 196), (107, 672, 196, 196)):
        slot_edits.append((f'"rect": {{ "x": {x}, "y": {y}, "width": {w}, "height": {h} }},',
                           f'"rect": {{ "x": {x}, "y": {y - shift}, "width": {w}, "height": {h} }},'))
    text = _edit_layout(inv.read_text(encoding="utf-8-sig"), slot_edits, "PlayerInventoryOriginalLayoutHD.json", log)
    (layouts_out / "PlayerInventoryOriginalLayoutHD.json").write_text(text, encoding="utf-8")
    exp_text = inv_exp.read_text(encoding="utf-8-sig")
    tab_old = '"rect": { "x": 99, "y": 179 },'
    tab_old2 = '"rect": { "x": 850, "y": 179 },'
    exp_text = exp_text.replace(tab_old, f'"rect": {{ "x": 99, "y": {179 - shift} }},').replace(tab_old2, f'"rect": {{ "x": 850, "y": {179 - shift} }},')
    exp_text = exp_text.replace('"y": 180, "width": 107, "height": 48', f'"y": {180 - shift}, "width": 107, "height": 48')
    exp_text = exp_text.replace('"y": 179, "width": 215, "height": 48', f'"y": {179 - shift}, "width": 215, "height": 48')
    (layouts_out / "PlayerInventoryExpansionLayoutHD.json").write_text(exp_text, encoding="utf-8")
    log.append("hd layout PlayerInventoryExpansionLayoutHD.json: weapon-swap tabs shifted")


SOUL_TEST_MONSTERS = ("fallen1", "zombie1", "quillrat1", "corruptrogue1", "brute1", "fallenshaman1", "cr_lancer1", "quillbear1", "skeleton1", "foulcrow1")


def boost_monster_souls_for_test(
    built: dict[str, tuple[list[str], list[list[str]]]], log: list[str],
) -> None:
    """TEST BUILDS ONLY (environment variable NEZ_SOUL_TEST=1): raise the
    monster-soul weight in the Normal-difficulty class of a few Act 1 monsters
    to about one kill in four, so the drop mechanism can be confirmed in a
    short session.  Never set for a build that is deployed or distributed as
    the real mod; the packaged zip name must carry "soultest"."""
    mode_flag = os.environ.get("NEZ_SOUL_TEST", "")
    if mode_flag not in ("1", "shard"):
        return
    misc_header, misc_rows = built["root/misc"]
    # "1": the monster's own soul at ~1 in 4.  "shard": the plain soul (Soul
    # Shard, NEW_GENERIC_SOUL_ITEMTYPE) at ~99 in 100, i.e. practically every
    # kill, to exercise the kill-counter path (confirmed 2026-09-05 that the
    # monster souls drop and feed the medallion; the shard is the next test).
    wanted_type = "soul" if mode_flag == "1" else NEW_GENERIC_SOUL_ITEMTYPE
    factor = 3 if mode_flag == "1" else None
    souls = {value_at(misc_header, row, "code").strip() for row in misc_rows
             if value_at(misc_header, row, "type").strip() == wanted_type}
    m_header, m_rows = built["root/monstats"]
    targets = {value_at(m_header, row, "TreasureClass").strip() for row in m_rows
               if value_at(m_header, row, "Id").strip() in SOUL_TEST_MONSTERS}
    boosted = 0
    for mode in ("root", "base"):
        tc_header, tc_rows = built[f"{mode}/treasureclassex"]
        hmap = header_map(tc_header)
        for row in tc_rows:
            if value_at(tc_header, row, "Treasure Class").strip() not in targets:
                continue
            entries = []
            for k in range(1, 11):
                item = row[hmap[norm(f"Item{k}")]].strip().split(",")[0].strip('"')
                prob = row[hmap[norm(f"Prob{k}")]].strip()
                if item and prob.lstrip("-").isdigit():
                    entries.append((k, item, int(prob)))
            soul_slots = [k for k, item, _ in entries if item in souls]
            if not soul_slots:
                continue
            others = sum(p for k, _, p in entries if k not in soul_slots)
            nodrop = value_at(tc_header, row, "NoDrop").strip()
            others += int(nodrop) if nodrop.isdigit() else 0
            for k in soul_slots:
                row[hmap[norm(f"Prob{k}")]] = str(max(1, others // factor) if factor else max(1, others * 99))
            boosted += 1
    log.append(f"SOUL TEST BUILD ({mode_flag}): {wanted_type} weight raised in {boosted} classes "
               f"({', '.join(sorted(targets))})")
    print(f"*** SOUL TEST BUILD ({mode_flag}) - do not deploy ***")


def implement_soul_drop(
    out: Path,
    built: dict[str, tuple[list[str], list[list[str]]]],
    top_files: dict[str, Path],
    base_files: dict[str, Path],
    log: list[str],
) -> None:
    """Make plain souls drop from every monster, one per SOUL_DROP_ONE_IN kills.

    Nez's own data never gave the plain soul a drop -- the counter it feeds was
    meant to be driven by an on-kill aura that D2R does not run -- so the drop
    is designed here.  A treasure class picks one entry by weight out of
    NoDrop plus every item weight, so adding weight `s` to a class whose
    weights total `T` gives s/(T+s); s = T/(N-1) makes that exactly 1/N.

    Treasure classes nest, though, and a monster's class often contains another
    class that monsters also use.  Reaching the soul twice would double the
    rate, so the weight of any sub-class that carries the soul is taken out
    first, and a class that rolls k picks per kill gets 1/(kN) per pick:
    s = (T - k*sum(w_i * c_i))/(kN-1), where c_i is N times the chance that
    one resolution of child i yields the soul (1 for a class solved here, 0
    for an item, in between for a pass-through class).  With every class
    solved that way the whole graph settles at exactly 1/N per kill.

    Weights are integers and T/(N-1) lands well below 1 at these rates, so each
    class is first scaled by a power of two.  Scaling every weight in a class
    by the same factor leaves its drop distribution untouched.

    Champions, uniques and bosses use classes with a negative Picks, where
    every entry is a guaranteed *quantity* rather than a weight, so a soul
    cannot be placed in them directly.  Their first class-referencing entry
    (Citem/Uitem/Herald Item/the boss's own class) is the kill's real loot
    roll, so that weighted class becomes a target instead; the potion, gold,
    shrine and "extra" entries after it are left alone so a champion or
    unique stays at one kill's odds.  (Supers and heralds hand that first
    class out twice, so they sit at about 2/N -- accepted, they are rare.)

    A weight sitting on an empty Item cell is dead data: the game only builds
    entries for named items (official Cpot rows carry such leftovers, and
    nine Nez "<monster> Soul" rows lost their Item1 name), so it is neither
    counted in T nor treated as an occupied slot.  It is still scaled with
    the rest so the row's ratios survive if that reading is ever wrong.

    A class with all ten slots in use (Nez's own copies of the boss classes)
    gets its last entry wrapped in a new two-entry class holding that item
    and the soul, tuned so the class as a whole still lands on 1/N.
    """
    plain_soul = None
    header, rows = built["root/misc"]
    for row in rows:
        if value_at(header, row, "type").strip() == NEW_GENERIC_SOUL_ITEMTYPE:
            plain_soul = value_at(header, row, "code").strip()
            break
    if not plain_soul:
        log.append("soul drop: no plain soul item found, skipped")
        return

    monster_classes: set[str] = set()
    m_header, m_rows = built["root/monstats"]
    for name, index in header_map(m_header).items():
        if not name.startswith(norm("TreasureClass")):
            continue
        for row in m_rows:
            if index < len(row) and row[index].strip():
                monster_classes.add(row[index].strip())

    for mode, files in (("root", top_files), ("base", base_files)):
        tc_header, tc_rows = built[f"{mode}/treasureclassex"]
        tc_map = header_map(tc_header)
        name_col = tc_map[norm("Treasure Class")]
        picks_col = tc_map[norm("Picks")]
        nodrop_col = tc_map[norm("NoDrop")]
        item_cols = [(tc_map[norm(f"Item{i}")], tc_map[norm(f"Prob{i}")]) for i in range(1, 11)]

        def row_name(row: list[str]) -> str:
            return row[name_col].strip() if name_col < len(row) else ""

        def picks_of(row: list[str]) -> int:
            picks = row[picks_col].strip() if picks_col < len(row) else ""
            return int(picks) if picks.lstrip("-").isdigit() else 1

        # Every row of a name, not just the first: Nez reuses official class
        # names and the copies differ, and which copy the game keeps is not
        # ours to decide, so every copy gets the same odds.
        by_name: dict[str, list[list[str]]] = {}
        for row in tc_rows:
            if row_name(row):
                by_name.setdefault(row_name(row), []).append(row)

        def weights(row: list[str]) -> tuple[int, list[tuple[int, int, str, int]]]:
            """(total weight incl. NoDrop, [(item col, prob col, item, weight)])"""
            nodrop = row[nodrop_col].strip() if nodrop_col < len(row) else ""
            total = int(nodrop) if nodrop.isdigit() else 0
            entries = []
            for item_col, prob_col in item_cols:
                item = row[item_col].strip() if item_col < len(row) else ""
                prob = row[prob_col].strip() if prob_col < len(row) else ""
                weight = int(prob) if prob.isdigit() else 0
                entries.append((item_col, prob_col, item, weight))
                if item:
                    total += weight
            return total, entries

        def class_of(item: str) -> str:
            """The class an entry references, or '' for a real item."""
            name = item.split(",")[0].strip()
            return name if name in by_name else ""

        # Targets: every weighted (Picks >= 1) class a monster references, plus
        # every weighted class reached through the quantity-style (Picks < 0)
        # classes of champions/uniques/bosses, plus the classes where Nez
        # already lists the plain soul (18 unreachable ones; a name can be
        # shared with a class monsters do use).
        targets: set[str] = set()
        pending = list(monster_classes)
        seen: set[str] = set()
        while pending:
            name = pending.pop()
            if name in seen or name not in by_name:
                continue
            seen.add(name)
            for row in by_name[name]:
                if picks_of(row) >= 1:
                    targets.add(name)
                    continue
                # A quantity class hands out its first class-referencing
                # entry as the kill's real loot (Citem/Uitem/Herald Item/the
                # boss's own class); the rest are potions, gold, shrines and
                # "extra" rolls.  Following only the first keeps a champion
                # or unique at one kill's odds instead of six or seven.
                for item_col, _ in item_cols:
                    child = class_of(row[item_col]) if item_col < len(row) else ""
                    if child:
                        pending.append(child)
                        break
        for row in tc_rows:
            if picks_of(row) >= 1 and any(
                item_col < len(row)
                and not class_of(row[item_col])
                and row[item_col].strip().split(",")[0] == plain_soul
                for item_col, _ in item_cols
            ):
                targets.add(row_name(row))

        carry_cache: dict[str, float] = {}

        def carry(name: str, depth: int = 0) -> float:
            """N * P(soul) for one resolution of a class: 1 for a target
            (solved to exactly 1/N per resolution below), 0 for a class that never reaches
            the soul, and in between for a non-target that hands most of its
            weight to targets (e.g. 'Act 1 (H) Equip A', which Baal uses,
            gives 1785/1827 of its rolls to the monster class
            'Act 5 (N) Equip C').  Copies of a name take the largest value."""
            if name in carry_cache:
                return carry_cache[name]
            if depth > 40:
                return 0.0
            best = 0.0
            for row in by_name[name]:
                total, entries = weights(row)
                picks = picks_of(row)
                value = 0.0
                for _, _, item, weight in entries:
                    if not item or not weight:
                        continue
                    child = class_of(item)
                    if child:
                        share = carry(child, depth + 1)
                    elif item.split(",")[0] == plain_soul and name not in targets:
                        share = float(SOUL_DROP_ONE_IN)
                    else:
                        continue
                    if picks < 0:
                        value += weight * share
                    elif total > 0:
                        value += picks * weight / total * share
                best = max(best, value)
            if name in targets:
                # Solved below to exactly 1/N per resolution (per kill),
                # however many picks it makes -- unless what it nests already
                # delivers more than that, in which case it is left alone and
                # delivers whatever they do (e.g. Diablo's class, seven picks
                # mostly into a monster-used equipment class).
                best = max(1.0, best)
            carry_cache[name] = best
            return best

        added = scaled = skipped = reused = wrapped = 0
        wrappers: list[list[str]] = []
        for row in tc_rows:
            name = row_name(row)
            if name not in targets or picks_of(row) < 1:
                continue
            total, entries = weights(row)
            picks = picks_of(row)
            # One kill resolves the class once, rolling `picks` times, so the
            # per-pick odds are 1/(picks*N): s = (T - picks*sum(w*c))/(picks*N - 1).
            denominator = picks * SOUL_DROP_ONE_IN - 1
            sub = picks * sum(w * carry(class_of(item)) for _, _, item, w in entries if class_of(item))
            # Nez's own "<monster> Soul" classes already list the plain soul,
            # at odds far shorter than this design wants; take that slot over
            # rather than stacking a second entry on top of it.
            existing = next((cols for cols in entries if cols[2] == plain_soul), None)
            if existing is not None:
                reused += 1
                total -= existing[3]
                entries = [c for c in entries if c is not existing]
            own = total - sub
            if total <= 0 and existing is None and not any(item for _, _, item, _ in entries):
                # An empty class (Nez ships 21 of them on live monsters, e.g.
                # "Andariel Soul (Normal)"): nothing to keep in proportion,
                # so NoDrop simply carries the whole remainder.
                free = next(c for c in entries if not c[2] and not c[3])
                row[nodrop_col] = str(denominator)
                row[free[0]] = plain_soul
                row[free[1]] = "1"
                added += 1
                continue
            if total <= 0 or own <= 0:
                # own <= 0 means the class hands everything to sub-classes that
                # already carry the soul, so its own share is zero; an entry
                # Nez left here would be pure surplus.
                if existing is not None and own <= 0:
                    row[existing[0]] = ""
                    row[existing[1]] = ""
                skipped += 1
                continue
            free = existing
            if free is None:
                free = next((c for c in entries if not c[2] and not c[3]), None)
            if free is None:
                free = next((c for c in entries if not c[2]), None)
            factor = 1
            while own * factor < 4 * denominator and total * factor < 60000:
                factor *= 2
            if factor > 1:
                nodrop = row[nodrop_col].strip() if nodrop_col < len(row) else ""
                if nodrop.isdigit():
                    row[nodrop_col] = str(int(nodrop) * factor)
                for _, prob_col, _, weight in entries:
                    if weight:
                        row[prob_col] = str(weight * factor)
                scaled += 1
            if free is not None:
                item_col, prob_col, _, _ = free
                row[item_col] = plain_soul
                row[prob_col] = str(max(1, round(own * factor / denominator)))
                added += 1
                continue
            # All ten slots taken: wrap the last entry.  The class picks that
            # entry with P/T; inside the wrapper the soul must then take share
            # q so that (P/T)*q equals the s/(T+s) a direct entry would give.
            last = entries[-1]
            weight = last[3] * factor
            total_scaled = total * factor
            direct = own * factor / denominator
            q = (direct / (total_scaled + direct)) * total_scaled / weight
            if not 0 < q < 1:
                skipped += 1
                continue
            wrapper_name = f"{name} +Soul"
            if len(wrapper_name) > 47:
                raise ValueError(f"treasure class name too long: {wrapper_name!r}")
            wrapper_weight = 1
            while wrapper_weight * q / (1 - q) < 32 and wrapper_weight < 32768:
                wrapper_weight *= 2
            soul_weight = max(1, round(wrapper_weight * q / (1 - q)))
            wrapper = [""] * len(tc_header)
            wrapper[name_col] = wrapper_name
            wrapper[picks_col] = "1"
            wrapper[nodrop_col] = "0"
            wrapper[item_cols[0][0]] = last[2]
            wrapper[item_cols[0][1]] = str(wrapper_weight)
            wrapper[item_cols[1][0]] = plain_soul
            wrapper[item_cols[1][1]] = str(soul_weight)
            row[last[0]] = wrapper_name
            wrappers.append(wrapper)
            wrapped += 1
        tc_rows.extend(wrappers)

        target = out / "data" / "global" / "excel"
        if mode == "base":
            target = target / "base"
        write_tsv(target / files["treasureclassex"].name, tc_header, tc_rows)
        log.append(
            f"soul drop ({mode}): {plain_soul!r} set in {added} weighted treasure classes "
            f"({len(targets)} targets incl. those reached through champion/unique/boss "
            f"quantity classes) for 1 per {SOUL_DROP_ONE_IN} kills; {reused} already "
            f"listed it and were renormalised, {scaled} rescaled to keep integer weights, "
            f"{wrapped} full rows wrapped their last entry in a new '<name> +Soul' class, "
            f"{skipped} skipped (no weight of their own)"
        )


TEST_SOUL_DROP_MONSTERS = {"zombie1", "fallen1", "quillrat1"}


# Columns whose cells name an item by its code.  Curated deliberately: 1,105
# of Nez's 4-character codes are plain numbers ("1000"...), so anything wider
# would rewrite numeric columns like Missiles animrate or MonLvl AC.  cubemain
# inputs and TreasureClassEx items may instead name an item *type* or another
# treasure class, which stay untouched because only known codes are replaced.
ITEM_CODE_COLUMNS: dict[str, tuple[str, ...]] = {
    "misc": ("code", "alternategfx", "TMogType"),
    "weapons": ("code", "alternategfx", "normcode", "ubercode", "ultracode", "TMogType"),
    "armor": ("code", "alternategfx", "normcode", "ubercode", "ultracode", "TMogType"),
    "uniqueitems": ("code",),
    "setitems": ("item",),
    "gamble": ("code",),
    "gems": ("code",),
    "belts": ("defaultItemCodeCol4",),
    "books": ("ScrollSpellCode", "BookSpellCode"),
    "monequip": ("item1", "item2", "item3"),
    "runes": tuple(f"Rune{i}" for i in range(1, 7)),
    "charstats": tuple(f"item{i}" for i in range(1, 11)),
    "treasureclassex": tuple(f"Item{i}" for i in range(1, 11)),
    "cubemain": tuple(f"input {i}" for i in range(1, 8)) + ("output", "output b", "output c"),
}

# Old 4-character item code -> its new 3-character code, so the HD item
# manifest inherited from the previous build can follow the rename.
_ITEM_CODE_RENAMES: dict[str, str] = {}


def rename_long_item_codes(
    out: Path,
    built: dict[str, tuple[list[str], list[list[str]]]],
    top_files: dict[str, Path],
    base_files: dict[str, Path],
    log: list[str],
) -> None:
    """Give every 4-character item a 3-character code.

    D2R's HD item manifest only resolves 3-character codes: a 4-character item
    exists, is named and occupies its cells, but draws no inventory icon --
    blz-log shows the lookup falling back to
    "data/hd/global/ui/items/misc/[default_unit]".  Confirmed in game with two
    Nez items of each kind (the 3-character ones drew their art, including the
    very last entry in the manifest, so it is the code width and not the
    manifest size).  Official D2R uses 3-character codes for all 692 items;
    Nez, being a 1.10 mod, uses 1,365 four-character ones.
    """
    global _ITEM_CODE_RENAMES
    header, rows = built["root/misc"]
    long_codes: set[str] = set()
    used: set[str] = set()
    for table in ("weapons", "armor", "misc"):
        for mode in ("root", "base"):
            t_header, t_rows = built[f"{mode}/{table}"]
            for row in t_rows:
                code = value_at(t_header, row, "code").strip()
                if not code:
                    continue
                used.add(code.lower())
                if len(code) > 3:
                    long_codes.add(code)
    if not long_codes:
        return
    # cubemain and TreasureClassEx name item types too; keep the new codes out
    # of that namespace so a recipe cannot become ambiguous.
    type_header, type_rows = built["root/itemtypes"]
    used |= {value_at(type_header, row, "Code").strip().lower() for row in type_rows}

    alphabet = "0123456789abcdefghijklmnopqrstuvwxyz"
    pool = (a + b + c for a in alphabet for b in alphabet for c in alphabet)
    renames: dict[str, str] = {}
    for code in sorted(long_codes):
        for candidate in pool:
            if candidate not in used:
                used.add(candidate)
                renames[code] = candidate
                break
        else:
            raise ValueError("ran out of free 3-character item codes")
    _ITEM_CODE_RENAMES = {old.lower(): new for old, new in renames.items()}

    def rewrite(cell: str) -> tuple[str, bool]:
        """Replace the item code in a cell, keeping any ",qty=2" style tail."""
        stripped = cell.strip()
        quoted = stripped.startswith('"') and stripped.endswith('"')
        body = stripped.strip('"')
        parts = body.split(",")
        new = renames.get(parts[0].strip())
        if new is None:
            return cell, False
        parts[0] = new
        body = ",".join(parts)
        return (f'"{body}"' if quoted else body), True

    replaced: defaultdict[str, int] = defaultdict(int)
    for mode, files in (("root", top_files), ("base", base_files)):
        for table, columns in ITEM_CODE_COLUMNS.items():
            entry = built.get(f"{mode}/{table}")
            if entry is None:
                continue
            t_header, t_rows = entry
            hmap = header_map(t_header)
            indexes = [hmap[norm(c)] for c in columns if norm(c) in hmap]
            if not indexes:
                continue
            changed = 0
            for row in t_rows:
                for index in indexes:
                    if index >= len(row) or not row[index].strip():
                        continue
                    cell, hit = rewrite(row[index])
                    if hit:
                        row[index] = cell
                        changed += 1
            if changed:
                replaced[table] += changed
                target = out / "data" / "global" / "excel"
                if mode == "base":
                    target = target / "base"
                write_tsv(target / files[table].name, t_header, t_rows)
    log.append(
        f"item codes: {len(renames)} four-character codes renamed to three characters, "
        f"{sum(replaced.values())} references rewritten ("
        + ", ".join(
            f"{t} {n}" for t, n in sorted(replaced.items(), key=lambda kv: -kv[1])[:8]
        ) + ")"
    )


# Diagnostic hook, currently unused.  It answered why Nez item icons fell back
# to "[default_unit]": handing out 3-character and 4-character items side by
# side showed the 3-character ones drawing their art (including the very last
# entry in the manifest, ruling out a size limit) while the 4-character ones
# stayed blank -- see rename_long_item_codes.  Fill it in again to put probe
# items into every starting kit.
TEST_ICON_PROBE_ITEMS: tuple[str, ...] = ()


def apply_icon_probe_items(
    out: Path,
    built: dict[str, tuple[list[str], list[list[str]]]],
    top_files: dict[str, Path],
    base_files: dict[str, Path],
    log: list[str],
) -> None:
    """TEMPORARY TEST-ONLY, see TEST_ICON_PROBE_ITEMS: hand every new character
    the probe items so one look at the inventory says which mapping works."""
    if not TEST_ICON_PROBE_ITEMS:
        return
    for mode, files in (("root", top_files), ("base", base_files)):
        header, rows = built[f"{mode}/charstats"]
        hmap = header_map(header)
        slots = [i for i in range(1, 11) if norm(f"item{i}") in hmap]
        added = 0
        for row in rows:
            if not row or not row[0].strip() or row[0].strip().lower().startswith("expansion"):
                continue
            free = [
                i for i in slots
                if value_at(header, row, f"item{i}").strip() in ("", "0")
            ]
            for code in TEST_ICON_PROBE_ITEMS:
                if not free:
                    break
                slot = free.pop(0)
                # Quality is 2 on every slot, used or not; blanking it breaks
                # the row and the character loses its whole starting kit.
                for column, cell in (
                    (f"item{slot}", code), (f"item{slot}loc", ""),
                    (f"item{slot}count", "1"), (f"item{slot}quality", "2"),
                ):
                    index = hmap.get(norm(column))
                    if index is not None and index < len(row):
                        row[index] = cell
                added += 1
        target = out / "data" / "global" / "excel"
        if mode == "base":
            target = target / "base"
        write_tsv(target / files["charstats"].name, header, rows)
        log.append(f"TEST-ONLY ({mode}): {added} icon probe items added to starting kits")


def apply_soul_drop_test_override(
    out: Path,
    built: dict[str, tuple[list[str], list[list[str]]]],
    top_files: dict[str, Path],
    base_files: dict[str, Path],
    log: list[str],
) -> None:
    """TEMPORARY TEST-ONLY, see TEST_GUARANTEE_SOUL_DROP above.  Zero the
    'Generic Soul Spawner 1' NoDrop weight (currently 100 vs. 1 item, i.e. a
    ~1% drop), point every Blood Moor monster's Normal TreasureClass at it,
    and clear sulg's misc.txt 'unique' flag (1 = at most one instance may
    exist at a time, like a quest item; that alone can block normal TC
    rolls from ever producing it) so a single Act 1 kill reliably yields a
    plain soul (sulg) for cube-stacking tests."""
    if not TEST_GUARANTEE_SOUL_DROP:
        return
    for mode, files in (("root", top_files), ("base", base_files)):
        tc_header, tc_rows = built[f"{mode}/treasureclassex"]
        tc_map = header_map(tc_header)
        mon_header, mon_rows = built[f"{mode}/monstats"]
        mon_map = header_map(mon_header)
        misc_header, misc_rows = built[f"{mode}/misc"]
        misc_map = header_map(misc_header)
        changed = False
        for row in tc_rows:
            if value_at(tc_header, row, "treasureclass").strip() == "Generic Soul Spawner 1":
                row[tc_map[norm("nodrop")]] = "0"
                changed = True
                break
        touched_monsters = []
        for row in mon_rows:
            if value_at(mon_header, row, "id").strip() in TEST_SOUL_DROP_MONSTERS:
                row[mon_map[norm("treasureclass")]] = "Generic Soul Spawner 1"
                touched_monsters.append(value_at(mon_header, row, "id").strip())
                changed = True
        for row in misc_rows:
            if value_at(misc_header, row, "code").strip() == "sulg":
                row[misc_map[norm("unique")]] = "0"
                changed = True
                break
        if changed:
            target = out / "data" / "global" / "excel"
            if mode == "base":
                target = target / "base"
            write_tsv(target / files["treasureclassex"].name, tc_header, tc_rows)
            write_tsv(target / files["monstats"].name, mon_header, mon_rows)
            write_tsv(target / files["misc"].name, misc_header, misc_rows)
            log.append(
                f"TEST-ONLY ({mode}): {sorted(touched_monsters)} -> "
                f"'Generic Soul Spawner 1' (NoDrop=0), sulg.unique cleared "
                f"-> guarantees a plain soul (sulg) drop"
            )


# New index -> source DC6 frame for the shared (classless) skill icon sheet,
# filled in by compact_generic_skill_icons() and consumed when the HD sheet is
# packed.  Empty means "keep every frame in its original order".
_GENERIC_ICON_FRAMES: list[int] = []


def _skill_icon_tables(built, mode: str):
    header, rows = built[f"{mode}/skills"]
    hmap = header_map(header)
    d_header, d_rows = built[f"{mode}/skilldesc"]
    d_map = header_map(d_header)
    return (header, rows, hmap), (d_header, d_rows, d_map)


def compact_generic_skill_icons(
    out: Path,
    built: dict[str, tuple[list[str], list[list[str]]]],
    top_files: dict[str, Path],
    base_files: dict[str, Path],
    log: list[str],
) -> None:
    """Shrink the shared (classless) skill icon sheet to the icons that are
    actually reachable, so the survivors can be drawn at a usable size.

    D2R picks the icon sheet from the skill's class and puts every classless
    skill on the single shared `Spells/SubMenu/Skillicon` sheet.  Vanilla needs
    20 icons there; Nez adds ~440 classless (item-granted) skills and needs 189.
    A sheet is one horizontal strip -- the engine derives the frame purely from
    u = index / frameCount with no row wrapping (D2R.exe 0x5e08b8) -- so 189
    frames only fit at 84px inside the 16384px texture limit, which is why the
    shared icons, the default Attack icon among them, came out far smaller than
    the 144px per-class ones.

    Icons whose skill is referenced nowhere else in the tables cannot be
    obtained, so their frames are dropped and the remaining IconCel values are
    renumbered.  Rows shared with a class skill (an item granting Fire Bolt
    reuses the Sorceress row) must keep their index, because the same IconCel
    also addresses that class's own sheet.
    """
    global _GENERIC_ICON_FRAMES
    (s_header, s_rows, s_map), (d_header, d_rows, d_map) = _skill_icon_tables(built, "root")
    icon_i = d_map.get(norm("IconCel"))
    desc_i, class_i = s_map.get(norm("skilldesc")), s_map.get(norm("charclass"))
    id_i = s_map.get(norm("*Id"))
    if icon_i is None or desc_i is None or class_i is None:
        return

    desc_icon: dict[str, int] = {}
    for row in d_rows:
        if not row or not row[0].strip():
            continue
        try:
            desc_icon[row[0].strip().lower()] = int((row[icon_i] if icon_i < len(row) else "").strip() or -1)
        except ValueError:
            continue

    # skilldesc row -> which classes use it, plus the classless skills' names/ids
    desc_classes: dict[str, set[str]] = {}
    classless: dict[str, tuple[str, int]] = {}
    for row in s_rows:
        if not row or not row[0].strip():
            continue
        desc = (row[desc_i].strip().lower() if desc_i < len(row) else "")
        if not desc or desc not in desc_icon or desc_icon[desc] < 0:
            continue
        cls = (row[class_i].strip().lower() if class_i < len(row) else "")
        desc_classes.setdefault(desc, set()).add(cls or "")
        if not cls:
            skill_id = (row[id_i].strip() if id_i is not None and id_i < len(row) else "")
            classless[row[0].strip()] = (skill_id, desc_icon[desc])

    # A classless skill is reachable when something outside skills/skilldesc
    # names it, or an item property grants it by numeric id.
    skipped = {"skills", "skilldesc", "skillcalc", "misscalc"}
    haystack: list[str] = []
    for key, (_, rows) in built.items():
        if not key.startswith("root/") or key.split("/", 1)[1] in skipped:
            continue
        for row in rows:
            haystack.extend(cell.lower() for cell in row if cell)
    corpus = "\t".join(haystack)
    reachable = {name for name in classless if name.lower() in corpus}
    by_id = {sid: name for name, (sid, _) in classless.items() if sid}
    reachable |= _skills_granted_by_items(built, "root", by_id)

    pinned = {desc_icon[desc] for desc, classes in desc_classes.items() if len(classes) > 1}
    keep = {classless[name][1] for name in reachable} | pinned
    total = len(keep)
    if not keep or max(pinned, default=-1) >= total:
        log.append("skilldesc: generic icon sheet left uncompacted (pinned index out of range)")
        return

    remap = {icon: icon for icon in pinned}
    free = [i for i in range(total) if i not in pinned]
    for icon in sorted(keep - pinned):
        remap[icon] = free.pop(0)
    placeholder = remap[min(keep)]

    inverse = {new: old for old, new in remap.items()}
    _GENERIC_ICON_FRAMES = [inverse.get(i, placeholder) for i in range(total)]

    # Only rows used exclusively by classless skills may be renumbered.
    renumber = {
        desc for desc, classes in desc_classes.items()
        if classes == {""} and desc_icon[desc] not in pinned
    }
    dropped = len({classless[n][1] for n in classless}) - total
    for mode, files in (("root", top_files), ("base", base_files)):
        header, rows = built[f"{mode}/skilldesc"]
        hmap = header_map(header)
        i = hmap.get(norm("IconCel"))
        if i is None:
            continue
        changed = 0
        for row in rows:
            if not row or row[0].strip().lower() not in renumber or i >= len(row):
                continue
            try:
                old = int(row[i].strip() or -1)
            except ValueError:
                continue
            new = remap.get(old, placeholder)
            if new != old:
                row[i] = str(new)
                changed += 1
        target = out / "data" / "global" / "excel"
        if mode == "base":
            target = target / "base"
        write_tsv(target / files["skilldesc"].name, header, rows)
        log.append(
            f"skilldesc ({mode}): generic icon sheet compacted to {total} frames "
            f"({dropped} unreachable icons dropped, {len(pinned)} shared with a class kept in place, "
            f"{changed} IconCel renumbered)"
        )


def _skills_granted_by_items(
    built: dict[str, tuple[list[str], list[list[str]]]],
    mode: str,
    by_id: dict[str, str],
) -> set[str]:
    """Classless skills an item property grants by numeric skill id."""
    granting = {"skill", "oskill", "charged", "aura", "skill-rand"}
    found: set[str] = set()
    patterns = (
        ("uniqueitems", r"prop(\d+)", "par{}"), ("setitems", r"prop(\d+)", "par{}"),
        ("sets", r"[af]prop(\d+[ab]?)", "apar{}"), ("runes", r"t1code(\d+)", "t1param{}"),
        ("magicprefix", r"mod(\d+)code", "mod{}param"), ("magicsuffix", r"mod(\d+)code", "mod{}param"),
        ("automagic", r"mod(\d+)code", "mod{}param"), ("cubemain", r"mod (\d+)", "mod {} param"),
        ("monprop", r"prop(\d+\w*)", "par{}"),
    )
    for table, prop_pattern, par_pattern in patterns:
        entry = built.get(f"{mode}/{table}")
        if entry is None:
            continue
        header, rows = entry
        hmap = header_map(header)
        pairs = []
        for name, index in hmap.items():
            match = re.fullmatch(prop_pattern, name)
            if not match:
                continue
            par_index = hmap.get(norm(par_pattern.format(match.group(1))))
            if par_index is not None:
                pairs.append((index, par_index))
        for row in rows:
            for prop_index, par_index in pairs:
                if prop_index >= len(row) or par_index >= len(row):
                    continue
                if row[prop_index].strip().lower() in granting:
                    name = by_id.get(row[par_index].strip())
                    if name:
                        found.add(name)
    return found


OFFICIAL_ITEM_UNITS = ROOT / "vanilla" / "D2R-3.3.93787" / "hd-item-units"
# The user's full CASC expansion of data\hd\items (911 unit definitions); any
# donor definition needed but not yet in OFFICIAL_ITEM_UNITS is copied from
# here so the repository stays self-sufficient.
EXPANDED_HD_ITEMS = ROOT / "d2r_data" / "data" / "data" / "hd" / "items"
DECISIONS_DIR = ROOT / "tools" / "decisions"


def rebuild_nez_item_units(out: Path) -> dict[str, int]:
    """Rebuild the dropped-item unit definitions for Nez items from the
    official file of whichever item they borrow their model from.

    The definitions inherited from the old build were hand-written and bound
    every borrowed mesh to the generic `dropped_items.skeleton`; each official
    item actually ships its own skeleton (herb.skeleton and friends) plus its
    own flip state machine, a separate entity for the model, and a transform.
    Bound to the wrong skeleton the mesh renders as exploding polygons, which
    only became visible once the item codes were shortened and these
    definitions started being loaded at all.  A Nez item reuses the donor's
    model wholesale, so the donor's own definition is exactly right -- copy it
    and change the name.
    """
    decisions_path = DECISIONS_DIR / "items.json"
    decided = load_json(decisions_path).get("items", {}) if decisions_path.is_file() else {}
    units = sorted(out.glob("data/hd/items/*/nez/*.json"))
    rebuilt = skipped = decided_used = 0
    for path in units:
        donor = None
        if path.stem in decided:
            # tools/decisions/items.json: the official unit definition whose
            # model this piece of Nez art should drop as (decided 2026-09-05).
            donor = OFFICIAL_ITEM_UNITS / (decided[path.stem]["unit"] + ".json")
            if not donor.is_file():
                source = EXPANDED_HD_ITEMS / (decided[path.stem]["unit"] + ".json")
                if source.is_file():
                    donor.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, donor)
            decided_used += 1
        if donor is None:
            try:
                current = json.loads(path.read_text(encoding="utf-8-sig"))
                model = current["dependencies"]["models"][0]["path"]
            except (json.JSONDecodeError, KeyError, IndexError, OSError):
                skipped += 1
                continue
            # data/hd/items/<class>/<category>/<item>/<file>.model -> <class>/<category>/<item>.json
            relative = model.split("data/hd/items/", 1)[-1]
            donor = OFFICIAL_ITEM_UNITS / (str(PurePosixPath(relative).parent) + ".json")
        if not donor.is_file():
            skipped += 1
            continue
        definition = json.loads(donor.read_text(encoding="utf-8-sig"))
        definition["name"] = path.stem
        path.write_text(json.dumps(definition, ensure_ascii=False, indent=1), encoding="utf-8")
        rebuilt += 1
    return {"nez_item_units_rebuilt": rebuilt, "nez_item_units_skipped": skipped,
            "nez_item_units_decided": decided_used}


def add_soul_item_units(out: Path) -> int:
    """Give the soul items their own dropped-item unit: the small charm's
    geometry plus the glow D2R puts on dropped gold.  D2R has no loot beam
    (no such string exists in the binary), but a unit definition may carry a
    VfxDefinitionComponent -- that is exactly how gold piles shine."""
    donor = OFFICIAL_ITEM_UNITS / SOUL_ITEM_DONOR
    if not donor.is_file():
        return 0
    written = 0
    for invfile in (PLAIN_SOUL_INVFILE, MONSTER_SOUL_INVFILE):
        asset = re.sub(r"[^a-z0-9_]+", "_", invfile.lower())
        definition = json.loads(donor.read_text(encoding="utf-8-sig"))
        definition["name"] = asset
        definition["dependencies"]["particles"] = [{"path": SOUL_ITEM_VFX}]
        for entity in definition.get("entities", []):
            if entity.get("name") != "entity_root":
                continue
            entity["components"].append({
                "type": "VfxDefinitionComponent",
                "name": "entity_root_VfxDefinition",
                "filename": SOUL_ITEM_VFX,
                "hardKillOnDestroy": False,
            })
        path = out / "data" / "hd" / "items" / "misc" / "nez" / f"{asset}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(definition, ensure_ascii=False, indent=1), encoding="utf-8")
        written += 1
    return written


def fix_sprite_headers(root: Path) -> int:
    """Converted SpA1 sprites carried zeros where official files store the
    RGBA payload size (0x20) and bytes-per-pixel (0x24); fill them in."""
    import struct
    fixed = 0
    for path in root.rglob("*.sprite"):
        data = bytearray(path.read_bytes())
        if data[:4] != b"SpA1" or len(data) < 0x28:
            continue
        width, height = struct.unpack_from("<ii", data, 8)
        size, bpp = struct.unpack_from("<II", data, 0x20)
        if size == width * height * 4 and bpp == 4:
            continue
        struct.pack_into("<II", data, 0x20, width * height * 4, 4)
        path.write_bytes(bytes(data))
        fixed += 1
    return fixed


SKILL_ICON_SHEETS = {
    "AmSkillicon": "Spells/amazon/AmSkillicon",
    "AsSkillicon": "Spells/Assassin/AsSkillicon",
    "BaSkillicon": "Spells/Barbarian/BaSkillicon",
    "DrSkillicon": "Spells/Druid/DrSkillicon",
    "NeSkillicon": "Spells/Necromancer/NeSkillicon",
    "PaSkillicon": "Spells/paladin/PaSkillicon",
    "SoSkillicon": "Spells/Sorceress/SoSkillicon",
    "Skillicon": "Spells/SubMenu/Skillicon",
}

# The sheet D2R uses for every skill that has no class -- in Nez that is ~440
# item-granted skills, against 42 in vanilla (see compact_generic_skill_icons).
GENERIC_ICON_SHEET_STEM = "Skillicon"


ITEM_ART_SCALE = 3.5  # D2R HD item icons ~3.5x classic pixel density (matches official 98px/cell).
SKILL_ICON_SCALE = 3  # D2R HD skill icons ~3x classic pixel density (official frames are 130px).
MAX_SPRITE_WIDTH = 16384  # D3D12 max 2D texture dimension; a sheet is one strip.
SPRITE_FRAME_BLEED = 2  # official sheets pad each cell (132px cell, 130px frame) against filtering.
OFFICIAL_SKILL_ICON_PX = 130  # the frame size D2R's own skill sheets ship, i.e. what the UI expects.
CENTER_SKILL_ICONS = True  # centre frames that differ from the official size (see write_sprite offset).


def _load_dc6_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location("dc6sprite", ROOT / "tools" / "dc6sprite.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _upscale_nearest(rgba: bytes, width: int, height: int, factor: float) -> tuple[bytes, int, int]:
    """Nearest-neighbour upscale supporting fractional factors (e.g. 3.5x) so
    pixel-art source art can be calibrated against D2R's real HD icon density
    without being restricted to whole-number multiples."""
    if factor <= 1:
        return rgba, width, height
    new_w, new_h = max(1, round(width * factor)), max(1, round(height * factor))
    # Precompute the source column/row for each destination pixel once so the
    # inner loop is a plain lookup rather than a per-pixel division.
    col_src = [min(width - 1, (x * width) // new_w) for x in range(new_w)]
    row_src = [min(height - 1, (y * height) // new_h) for y in range(new_h)]
    out = bytearray(new_w * new_h * 4)
    for y in range(new_h):
        src_row = row_src[y] * width * 4
        dst_row = y * new_w * 4
        for x in range(new_w):
            src = src_row + col_src[x] * 4
            dst = dst_row + x * 4
            out[dst: dst + 4] = rgba[src: src + 4]
    return bytes(out), new_w, new_h


def nez_item_assets(built: dict[str, tuple[list[str], list[list[str]]]]) -> dict[str, str]:
    """Item code -> HD asset name, for every item whose inventory picture comes
    from Nez's own art rather than an official file.  Shared by the sprite
    conversion and the items.json mapping so the two cannot drift apart."""
    items_dir = EXTRACTED_DATA / "global" / "items"
    if not items_dir.is_dir():
        return {}
    available = {path.stem.lower() for path in items_dir.glob("*.dc6")}
    official: set[str] = set()
    for table in ("weapons", "armor", "misc"):
        header, rows = read_tsv(official_files(OFFICIAL_TOP)[table])
        for column in ("invfile", "uniqueinvfile", "setinvfile", "flippyfile"):
            index = header_map(header).get(norm(column))
            if index is None:
                continue
            official |= {row[index].strip().lower() for row in rows
                         if index < len(row) and row[index].strip()}
    assets: dict[str, str] = {}
    for table in ("weapons", "armor", "misc"):
        header, rows = built[f"root/{table}"]
        for row in rows:
            code = value_at(header, row, "code").strip().lower()
            inv = value_at(header, row, "invfile").strip().lower()
            if code and inv and inv not in official and inv in available:
                assets[code] = re.sub(r"[^a-z0-9_]+", "_", inv)
    return assets


def upscale_nez_item_sprites(out: Path) -> int:
    """Regenerate the HD inventory icons for Nez items from their original DC6
    art, upscaled ``ITEM_ART_SCALE`` x with nearest-neighbour sampling so the
    low-resolution legacy pictures fill the HD cell at the right size instead
    of appearing tiny.  The main sprite is the upscaled image; the .lowend
    variant keeps the original 1x pixels."""
    dc6 = _load_dc6_module()
    palette = dc6.load_palette(str(ROOT / "vanilla" / "act1-pal.dat"))
    items_dir = EXTRACTED_DATA / "global" / "items"
    if not items_dir.is_dir():
        return 0
    dc6_files = {path.stem.lower(): path for path in items_dir.glob("*.dc6")}

    vanilla_inv: set[str] = set()
    for table in ("weapons", "armor", "misc"):
        header, rows = read_tsv(official_files(OFFICIAL_TOP)[table])
        for column in ("invfile", "uniqueinvfile", "setinvfile", "flippyfile"):
            index = header_map(header).get(norm(column))
            if index is None:
                continue
            for row in rows:
                if index < len(row) and row[index].strip():
                    vanilla_inv.add(row[index].strip().lower())

    written = 0
    done: set[tuple[str, str]] = set()

    def convert(inv: str, prefix: str) -> None:
        nonlocal written
        if not inv or inv in vanilla_inv or inv not in dc6_files or (prefix, inv) in done:
            return
        done.add((prefix, inv))
        asset = re.sub(r"[^a-z0-9_]+", "_", inv)
        try:
            frames = dc6.parse_dc6(dc6_files[inv].read_bytes())
            rgba, width, height = dc6.atlas_rgba(frames[:1], palette)
        except Exception:
            return
        dest = out / "data" / "hd" / "global" / "ui" / "items" / prefix / "nez" / asset
        big, big_w, big_h = _upscale_nearest(rgba, width, height, ITEM_ART_SCALE)
        dc6.write_sprite(str(dest) + ".sprite", big, big_w, big_h, 1)
        dc6.write_sprite(str(dest) + ".lowend.sprite", rgba, width, height, 1)
        written += 1

    code_prefix: dict[str, str] = {}
    for table, prefix in (("weapons", "weapon"), ("armor", "armor"), ("misc", "misc")):
        header, rows = read_tsv(source_files()[table])
        hmap = header_map(header)
        code_i, inv_i = hmap.get("code"), hmap.get("invfile")
        if code_i is None or inv_i is None:
            continue
        for row in rows:
            if code_i < len(row) and row[code_i].strip():
                code_prefix[row[code_i].strip().lower()] = prefix
            if inv_i < len(row):
                convert(row[inv_i].strip().lower(), prefix)
    # Unique and set items may carry their own picture (uniqueitems/setitems
    # invfile).  D2R looks those up through uniques.json/sets.json under the
    # base item's class folder, so convert them to the same place.
    for table, code_col in (("uniqueitems", "code"), ("setitems", "item")):
        header, rows = read_tsv(source_files()[table])
        hmap = header_map(header)
        code_i, inv_i = hmap.get(code_col), hmap.get("invfile")
        if code_i is None or inv_i is None:
            continue
        for row in rows:
            if code_i < len(row) and inv_i < len(row):
                prefix = code_prefix.get(row[code_i].strip().lower())
                if prefix:
                    convert(row[inv_i].strip().lower(), prefix)
    return written


# D2R draws an item whose type rolls a random inventory picture (itemtypes
# VarInvGfx = n, InvGfx1..n) from "<asset><k>.sprite", k = 1..n, next to the
# base "<asset>.sprite" -- official rings are ring/ring + ring1..ring5,
# amulets amulet1..3, charms charm_small1..3 (d2r_data ui/Items listing,
# 2026-09-05).  Nez types with such pictures (souls, its ring/amulet/charm
# families, gold bars, holy water, crosses, golem gear) therefore showed an
# empty cell (Burn Bolt Ring report) because only the base picture was
# converted.  Legacy InvGfx names that are official art map to the official
# variant sprite, which is copied under the Nez asset name.
EXPANDED_HD_UI = ROOT / "d2r_data" / "data" / "data" / "hd" / "global" / "ui" / "Items"
OFFICIAL_VARIANT_SPRITES = {
    **{f"invrin{k}": f"misc/ring/ring{k}" for k in range(1, 6)},
    **{f"invamu{k}": f"misc/amulet/amulet{k}" for k in range(1, 4)},
    "invch1": "misc/charm/charm_small1", "invch4": "misc/charm/charm_small2", "invch7": "misc/charm/charm_small3",
    "invch2": "misc/charm/charm_medium1", "invch5": "misc/charm/charm_medium2", "invch8": "misc/charm/charm_medium3",
    "invch3": "misc/charm/charm_large1", "invch6": "misc/charm/charm_large2", "invch9": "misc/charm/charm_large3",
}
# Dropped-item model for a re-pointed type, chosen from what its pictures are.
VARIANT_TYPE_UNITS = (("rin", "misc/ring/ring"), ("ring", "misc/ring/ring"),
                      ("amu", "misc/amulet/amulet"), ("ch", "misc/charm/charm_small"))


def variant_items(built: dict[str, tuple[list[str], list[list[str]]]]) -> dict[str, tuple[str, str, list[str]]]:
    """Item code -> (class folder, type code, InvGfx list) for every item whose
    type rolls a random inventory picture."""
    header, rows = built["root/itemtypes"]
    types: dict[str, list[str]] = {}
    for row in rows:
        code = value_at(header, row, "Code").strip()
        count = value_at(header, row, "VarInvGfx").strip()
        if code and count.isdigit() and int(count) > 0:
            types[code] = [value_at(header, row, f"InvGfx{k}").strip() for k in range(1, int(count) + 1)]
    result: dict[str, tuple[str, str, list[str]]] = {}
    for table, prefix in (("weapons", "weapon"), ("armor", "armor"), ("misc", "misc")):
        header, rows = built[f"root/{table}"]
        for row in rows:
            code = value_at(header, row, "code").strip().lower()
            item_type = value_at(header, row, "type").strip()
            if code and item_type in types:
                result[code] = (prefix, item_type, types[item_type])
    return result


def official_variant_pictures() -> set[str]:
    """Legacy InvGfx names official 3.3 item types use (lower case)."""
    names = set(OFFICIAL_VARIANT_SPRITES)
    path = official_files(OFFICIAL_TOP).get("itemtypes")
    if path is not None:
        header, rows = read_tsv(path)
        for row in rows:
            for k in range(1, 7):
                name = value_at(header, row, f"InvGfx{k}").strip().lower()
                if name:
                    names.add(name)
    return names


def repoint_variant_assets(
    built: dict[str, tuple[list[str], list[list[str]]]],
    item_map: dict[str, dict],
    official_order: list[str],
) -> dict[str, tuple[str, str]]:
    """Give every random-picture item whose pictures include Nez art (or whose
    asset is a placeholder) a Nez asset of its own, one per item type, so the
    variant sprites can be shipped next to it.  Returns new asset -> (class
    folder, official unit the dropped model is copied from)."""
    official_gfx = official_variant_pictures()
    units: dict[str, tuple[str, str]] = {}
    for code, (prefix, item_type, gfx) in variant_items(built).items():
        current = (item_map.get(code) or {}).get("asset", "")
        if current.startswith("nez/"):
            continue
        if all(g.lower() in official_gfx for g in gfx if g):
            continue  # official pictures on an official asset: D2R's own variants apply
        asset = f"nez/vg_{re.sub(r'[^a-z0-9_]+', '_', item_type.lower())}"
        unit = next((u for key, u in VARIANT_TYPE_UNITS
                     if any(key in g.lower() for g in gfx) or key in item_type.lower()), None)
        if unit is None:
            unit = f"{prefix}/{current}" if current else "misc/charm/charm_small"
        item_map[code] = {"asset": asset}
        if code not in official_order:
            official_order.append(code)
        units.setdefault(asset, (prefix, unit))
    return units


def write_variant_item_sprites(
    out: Path,
    built: dict[str, tuple[list[str], list[list[str]]]],
    item_map: dict[str, dict],
    variant_units: dict[str, tuple[str, str]],
) -> dict[str, int]:
    """Write "<asset><k>.sprite" for k = 1..n beside every Nez asset whose item
    type rolls a random picture, plus the base "<asset>.sprite" when missing,
    and the dropped-item unit definition for assets created by
    repoint_variant_assets (rebuild_nez_item_units then normalises it)."""
    dc6 = _load_dc6_module()
    palette = dc6.load_palette(str(ROOT / "vanilla" / "act1-pal.dat"))
    items_dir = EXTRACTED_DATA / "global" / "items"
    dc6_files = {path.stem.lower(): path for path in items_dir.glob("*.dc6")} if items_dir.is_dir() else {}
    ui_root = out / "data" / "hd" / "global" / "ui" / "items"
    written = copied = fallback = missing = 0
    done: set[Path] = set()

    def write_from_dc6(inv: str, dest: Path) -> bool:
        path = dc6_files.get(inv)
        if path is None:
            return False
        try:
            frames = dc6.parse_dc6(path.read_bytes())
            rgba, width, height = dc6.atlas_rgba(frames[:1], palette)
        except Exception:
            return False
        dest.parent.mkdir(parents=True, exist_ok=True)
        big, big_w, big_h = _upscale_nearest(rgba, width, height, ITEM_ART_SCALE)
        dc6.write_sprite(str(dest) + ".sprite", big, big_w, big_h, 1)
        dc6.write_sprite(str(dest) + ".lowend.sprite", rgba, width, height, 1)
        return True

    def copy_sprite(source: Path, dest: Path) -> bool:
        if not (source.parent / (source.name + ".sprite")).is_file():
            return False
        dest.parent.mkdir(parents=True, exist_ok=True)
        for suffix in (".sprite", ".lowend.sprite"):
            src = source.parent / (source.name + suffix)
            if src.is_file():
                shutil.copy2(src, dest.parent / (dest.name + suffix))
        return True

    for code, (prefix, _item_type, gfx) in sorted(variant_items(built).items()):
        asset = (item_map.get(code) or {}).get("asset", "")
        if not asset.startswith("nez/"):
            continue
        base = ui_root / prefix / "nez" / asset[4:]
        for k, name in enumerate(gfx, 1):
            dest = base.parent / f"{base.name}{k}"
            if dest in done:
                continue
            done.add(dest)
            lowered = name.lower()
            if lowered in OFFICIAL_VARIANT_SPRITES and copy_sprite(EXPANDED_HD_UI / OFFICIAL_VARIANT_SPRITES[lowered], dest):
                copied += 1
            elif write_from_dc6(lowered, dest):
                written += 1
            elif copy_sprite(base, dest):
                fallback += 1
            else:
                missing += 1
        if not (base.parent / (base.name + ".sprite")).is_file():
            first = base.parent / f"{base.name}1"
            if copy_sprite(first, base):
                copied += 1
            else:
                missing += 1

    units = 0
    for asset, (prefix, unit) in variant_units.items():
        donor = OFFICIAL_ITEM_UNITS / (unit + ".json")
        if not donor.is_file():
            source = EXPANDED_HD_ITEMS / (unit + ".json")
            if source.is_file():
                donor.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, donor)
        if not donor.is_file():
            missing += 1
            continue
        definition = json.loads(donor.read_text(encoding="utf-8-sig"))
        definition["name"] = asset[4:]
        target = out / "data" / "hd" / "items" / prefix / "nez" / f"{asset[4:]}.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(definition, ensure_ascii=False, indent=1), encoding="utf-8")
        units += 1
    return {"variant_sprites_converted": written, "variant_sprites_copied": copied,
            "variant_sprites_fallback": fallback, "variant_sprites_missing": missing,
            "variant_assets_repointed": len(variant_units), "variant_units_written": units}


def build_skill_icon_sheets(out: Path) -> int:
    """Placeholder HD skill icons: convert the legacy DC6 icon sheets Nez
    ships (data/global/ui/SPELLS) into multi-frame SpA1 strips at the paths
    D2R loads (data/hd/global/ui/Spells/<class>/<Xx>Skillicon).  Frame order
    is preserved so skilldesc IconCel indexes keep working."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("dc6sprite", ROOT / "tools" / "dc6sprite.py")
    dc6 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(dc6)
    palette = dc6.load_palette(str(ROOT / "vanilla" / "act1-pal.dat"))
    spells = EXTRACTED_DATA / "global" / "ui" / "SPELLS"
    if not spells.is_dir():
        return 0
    sheets = []
    for path in sorted(spells.iterdir()):
        target = SKILL_ICON_SHEETS.get(path.stem)
        if target is None or path.suffix.lower() != ".dc6":
            continue
        frames = dc6.parse_dc6(path.read_bytes())
        # The shared sheet is packed from the compacted frame list so the
        # classless icons survive at a usable size; class sheets keep every
        # frame, since IconCel indexes them directly.
        selection = list(range(len(frames)))
        if path.stem == GENERIC_ICON_SHEET_STEM and _GENERIC_ICON_FRAMES:
            selection = [i for i in _GENERIC_ICON_FRAMES if i < len(frames)]
        sheets.append((target, frames, selection))
    if not sheets:
        return 0

    # Every sheet gets the same frame size.  Icons from different sheets are
    # drawn side by side -- the HUD's left/right skill buttons and the skill
    # select popup mix a class skill with a classless one -- and D2R draws a
    # frame at its own pixel size, so sheets of different sizes look mismatched
    # there.  The widest sheet (the shared classless one, which needs the most
    # frames) therefore sets the size for all of them.
    frame_w = min(
        _max_frame_width(max(f.width for f in frames), len(selection), SKILL_ICON_SCALE)
        for _, frames, selection in sheets
    )
    written = 0
    for target, frames, selection in sheets:
        dest = out / "data" / "hd" / "global" / "ui" / target
        for suffix, width in ((".sprite", frame_w), (".lowend.sprite", None)):
            sheet, sheet_w, sheet_h, packed_w = _pack_sprite_sheet(
                dc6, frames, palette, selection, width,
            )
            dc6.write_sprite(
                str(dest) + suffix, sheet, sheet_w, sheet_h, len(selection),
                frame_w=packed_w, offset=_sprite_centre_offset(packed_w),
            )
        written += 1
    return written


def _max_frame_width(cell_w: int, count: int, scale_cap: float) -> int:
    """Largest frame a sheet of `count` frames can use: one strip of
    (frame + bleed) cells has to stay inside the texture width limit."""
    budget = max(1, (MAX_SPRITE_WIDTH // max(count, 1)) - SPRITE_FRAME_BLEED)
    scale = max(1.0, min(float(scale_cap), budget / max(cell_w, 1)))
    return max(1, round(cell_w * scale))


def _sprite_centre_offset(frame_w: int) -> tuple[int, int]:
    """D2R draws a sprite from the position it is given (official sheets all
    ship a zero offset) and its own UI slots are built around 130px skill
    icons, so a frame of another size sits off-centre in the slot unless the
    header offset compensates.  The engine subtracts this value, hence the
    sign."""
    if not CENTER_SKILL_ICONS or frame_w == OFFICIAL_SKILL_ICON_PX:
        return (0, 0)
    shift = -((OFFICIAL_SKILL_ICON_PX - frame_w) // 2)
    return (shift, shift)


def _pack_sprite_sheet(dc6, frames, palette, selection, frame_w=None):
    """Pack `selection` into one horizontal strip at `frame_w` pixels per frame
    (the source size when None), with each cell padded by SPRITE_FRAME_BLEED
    columns of edge pixels -- the layout D2R's own sheets use."""
    cell_w = max(f.width for f in frames)
    cell_h = max(f.height for f in frames)
    count = max(len(selection), 1)
    scale = max(1.0, (frame_w or cell_w) / max(cell_w, 1))
    frame_w = max(1, round(cell_w * scale))
    frame_h = max(1, round(cell_h * scale))
    if (frame_w + SPRITE_FRAME_BLEED) * count > MAX_SPRITE_WIDTH:
        raise ValueError(
            f"{count} frames of {frame_w}px exceed the {MAX_SPRITE_WIDTH}px texture limit"
        )
    stride = frame_w + SPRITE_FRAME_BLEED
    total_w = stride * count
    sheet = bytearray(total_w * frame_h * 4)
    for slot, source in enumerate(selection):
        one, w, h = dc6.atlas_rgba([frames[source]], palette, cell_w, cell_h)
        big, big_w, big_h = _upscale_nearest(one, w, h, scale)
        left = slot * stride
        for y in range(min(big_h, frame_h)):
            src = y * big_w * 4
            dst = (y * total_w + left) * 4
            row = min(big_w, frame_w) * 4
            sheet[dst: dst + row] = big[src: src + row]
            # extend the last column into the padding so filtering at the
            # frame edge never samples the neighbouring icon
            edge = sheet[dst + row - 4: dst + row]
            for pad in range(SPRITE_FRAME_BLEED):
                at = dst + row + pad * 4
                sheet[at: at + 4] = edge
    return bytes(sheet), total_w, frame_h, frame_w


if __name__ == "__main__":
    main()
