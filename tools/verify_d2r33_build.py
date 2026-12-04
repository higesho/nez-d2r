# -*- coding: utf-8 -*-
"""Static acceptance checks for the D2R 3.3 Nezeramontias build."""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

import build_d2r33 as builder


ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build" / "d2r33" / "nez" / "nez.mpq"
EXCEL = BUILD / "data" / "global" / "excel"


def read_raw(path: Path) -> tuple[list[str], list[list[str]]]:
    with path.open("r", encoding="cp1252", errors="replace", newline="") as stream:
        rows = list(csv.reader(stream, delimiter="\t"))
    return rows[0], rows[1:]


def rows_by(path: Path, column: str) -> dict[str, list[str]]:
    header, rows = read_raw(path)
    mapping = builder.header_map(header)
    index = mapping[builder.norm(column)]
    return {row[index].strip().lower(): row for row in rows if row[index].strip()}


def table_path(directory: Path, name: str) -> Path:
    matches = {path.stem.lower(): path for path in directory.glob("*.txt")}
    return matches[name.lower()]


def value(header: list[str], row: list[str], column: str) -> str:
    return builder.value_at(header, row, column).strip()


def flatten_items(path: Path) -> dict[str, object]:
    result: dict[str, object] = {}
    for entry in json.loads(path.read_text(encoding="utf-8-sig")):
        for code, mapping in entry.items():
            result[code.lower()] = mapping
    return result


def string_entries(directory: Path) -> dict[tuple[str, str], dict]:
    result: dict[tuple[str, str], dict] = {}
    for path in directory.glob("*.json"):
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(data, list):
            continue
        for entry in data:
            key = str(entry.get("Key", ""))
            if key:
                result[(path.name.lower(), key.lower())] = entry
    return result


def main() -> None:
    failures: list[str] = []
    build_report = json.loads(
        (BUILD.parent / "build-report.json").read_text(encoding="utf-8")
    )
    allocation = build_report["strings"]["allocation"]
    if allocation["allocated_keys"]:
        if (
            allocation["first_new_id"] < builder.CUSTOM_STRING_ID_MIN
            or allocation["last_new_id"] > builder.CUSTOM_STRING_ID_MAX
        ):
            failures.append(
                "new string ids must stay in the non-wrapping custom range 30000..65535"
            )

    version_path = BUILD / "data" / "global" / "DataVersionBuild.txt"
    if not version_path.is_file() or version_path.read_bytes() != b"93787":
        failures.append("DataVersionBuild.txt must exactly match the official 5 bytes: 93787")
    if not (BUILD / "modinfo.json").is_file():
        failures.append("modinfo.json is missing")
    if (EXCEL / "base" / "sounds.txt").exists() or (EXCEL / "base" / "SoundEnviron.txt").exists():
        failures.append("shared sound tables must only be emitted at the top Excel root")

    # Every emitted table must retain the exact current official header and a
    # rectangular row shape.  New 1.10 columns may not leak into D2R TXT.
    for mode, official_dir, output_dir in (
        ("root", builder.OFFICIAL_TOP, EXCEL),
        ("base", builder.OFFICIAL_BASE, EXCEL / "base"),
    ):
        official = {path.stem.lower(): path for path in official_dir.glob("*.txt")}
        for output_path in output_dir.glob("*.txt"):
            name = output_path.stem.lower()
            if name not in official:
                failures.append(f"{mode}/{output_path.name}: no official 3.3 table")
                continue
            expected_header, _ = read_raw(official[name])
            header, rows = read_raw(output_path)
            if header != expected_header:
                failures.append(f"{mode}/{output_path.name}: header differs from official 3.3")
            bad = next((index for index, row in enumerate(rows) if len(row) != len(header)), None)
            if bad is not None:
                failures.append(f"{mode}/{output_path.name}: row {bad} has wrong width")

    # Stat IDs save in 9 bits (theoretical limit 512, indices 0-511), but
    # D2R 3.3.93787 was empirically found to hang at the Battle.net
    # connection screen as soon as ItemStatCost reaches 509 rows -- 508 is
    # the real, confirmed hard limit for this build.
    STAT_LIMIT = 508
    for mode_dir in (EXCEL, EXCEL / "base"):
        stat_path = table_path(mode_dir, "itemstatcost")
        stat_header, stat_rows = read_raw(stat_path)
        if len(stat_rows) > STAT_LIMIT:
            failures.append(f"{stat_path}: {len(stat_rows)} stats, exceeds the {STAT_LIMIT} limit")
        stats = {value(stat_header, row, "Stat").lower() for row in stat_rows}
        if builder.DROP_STATS & stats:
            failures.append(f"{stat_path}: unused removed Nez stats remain")
        prop_path = table_path(mode_dir, "properties")
        prop_header, prop_rows = read_raw(prop_path)
        properties = {value(prop_header, row, "code").lower() for row in prop_rows}
        if builder.DROP_PROPERTIES & properties:
            failures.append(f"{prop_path}: unused removed Nez properties remain")
        for row_number, row in enumerate(prop_rows):
            for number in range(1, 8):
                stat = value(prop_header, row, f"stat{number}").lower()
                # Some newer property functions (for example func7 used by
                # extra-skill-dmg%-rand) deliberately chain another property
                # code through a statN-shaped field.
                if stat and stat not in stats and stat not in properties:
                    failures.append(
                        f"{prop_path.name} row {row_number} stat{number}: undefined {stat}"
                    )

    # Removed definitions were selected only after proving they had no callers.
    # Recheck the generated corpus instead of trusting that earlier audit.
    forbidden = builder.DROP_STATS | builder.DROP_PROPERTIES
    for path in list(EXCEL.glob("*.txt")) + list((EXCEL / "base").glob("*.txt")):
        _, rows = read_raw(path)
        for row_number, row in enumerate(rows):
            hit = forbidden & {cell.strip().lower() for cell in row}
            if hit:
                failures.append(f"{path.name} row {row_number}: removed reference {sorted(hit)}")
                break

    # Reign of the Warlock must retain the current class item definitions.
    itemtypes_path = table_path(EXCEL, "itemtypes")
    itemtypes_header, itemtypes_rows = read_raw(itemtypes_path)
    itemtypes = {
        value(itemtypes_header, row, "Code").lower(): row for row in itemtypes_rows
        if value(itemtypes_header, row, "Code")
    }
    for code in ("warl", "grim"):
        row = itemtypes.get(code)
        if row is None or value(itemtypes_header, row, "Class") != "war" or value(itemtypes_header, row, "StaffMods") != "war":
            failures.append(f"root ItemTypes {code}: official Warlock class/staffmods lost")
    knife = itemtypes.get("knif")
    if knife is None or value(itemtypes_header, knife, "StaffMods") != "war":
        failures.append("root ItemTypes knif: Warlock staffmods lost")

    root_armor_path = table_path(EXCEL, "armor")
    base_armor_path = table_path(EXCEL / "base", "armor")
    root_armor_header, root_armor_rows = read_raw(root_armor_path)
    base_armor_header, base_armor_rows = read_raw(base_armor_path)
    root_armor = {value(root_armor_header, row, "code").lower(): row for row in root_armor_rows}
    base_armor = {value(base_armor_header, row, "code").lower(): row for row in base_armor_rows}
    for number in range(1, 16):
        code = f"wa{number:x}"
        root_row = root_armor.get(code)
        base_row = base_armor.get(code)
        if root_row is None or value(root_armor_header, root_row, "type") != "grim" or value(root_armor_header, root_row, "spawnable") != "1":
            failures.append(f"root armor {code}: active Grimoire definition lost")
        if base_row is None or value(base_armor_header, base_row, "spawnable") not in ("", "0"):
            failures.append(f"base armor {code}: Warlock-only Grimoire became active")

    # Official Warlock uniques occupy ids 408..419.  Their identities and live
    # state must survive; the Expansion placeholders at the same ids stay inert.
    root_unique_path = table_path(EXCEL, "uniqueitems")
    base_unique_path = table_path(EXCEL / "base", "uniqueitems")
    root_unique_header, root_unique_rows = read_raw(root_unique_path)
    base_unique_header, base_unique_rows = read_raw(base_unique_path)
    official_unique_header, official_unique_rows = builder.read_tsv(
        table_path(builder.OFFICIAL_TOP, "uniqueitems")
    )
    for row_id in range(408, 420):
        expected = value(official_unique_header, official_unique_rows[row_id], "index")
        actual = value(root_unique_header, root_unique_rows[row_id], "index")
        if actual != expected or value(root_unique_header, root_unique_rows[row_id], "spawnable") != "1":
            failures.append(f"root UniqueItems id {row_id}: official Warlock unique lost")
        if value(base_unique_header, base_unique_rows[row_id], "spawnable") not in ("", "0"):
            failures.append(f"base UniqueItems id {row_id}: Warlock unique became active")

    # Save/index-sensitive identities must match between modes after the common
    # official prefix and Nez suffix are assembled.
    alignment = {
        "armor": "code", "weapons": "code", "misc": "code",
        "itemtypes": "code", "itemstatcost": "stat", "properties": "code",
        "states": "state", "skills": "skill",
        "missiles": "missile", "monstats": "id", "monstats2": "id",
        "overlay": "overlay", "uniqueitems": "index", "setitems": "index",
        "sets": "index", "runes": "name", "gems": "code", "montype": "type",
        "superuniques": "superunique",
    }
    for table, identity in alignment.items():
        root_header, root_rows = read_raw(table_path(EXCEL, table))
        base_header, base_rows = read_raw(table_path(EXCEL / "base", table))
        if len(root_rows) != len(base_rows):
            failures.append(f"{table}: root/base row counts differ {len(root_rows)}/{len(base_rows)}")
            continue
        for row_id, (root_row, base_row) in enumerate(zip(root_rows, base_rows)):
            root_identity = value(root_header, root_row, identity).lower()
            base_identity = value(base_header, base_row, identity).lower()
            if root_identity != base_identity:
                failures.append(
                    f"{table} id {row_id}: root/base identity {root_identity!r}/{base_identity!r}"
                )
                break

    # Gameplay identities must remain unique.  Display-only tables such as
    # UniqueItems intentionally allow repeated localized names and are omitted.
    unique_identities = {
        "armor": "code", "weapons": "code", "misc": "code",
        "itemtypes": "code", "itemstatcost": "stat", "properties": "code",
        "states": "state", "skills": "skill", "skilldesc": "skilldesc",
        "missiles": "missile", "monstats": "id", "monstats2": "id",
        "overlay": "overlay", "sets": "index", "setitems": "index",
        "superuniques": "superunique", "montype": "type", "runes": "name",
        "lvlprest": "def", "levels": "id", "monprop": "id", "monsounds": "id",
        "npc": "npc", "hireling": None, "treasureclassex": "treasure class",
    }
    for mode_dir in (EXCEL, EXCEL / "base"):
        for table, identity in unique_identities.items():
            if identity is None:
                continue
            path = table_path(mode_dir, table)
            if path is None or not path.is_file():
                continue
            header, rows = read_raw(path)
            seen: set[str] = set()
            for row_number, row in enumerate(rows):
                key = value(header, row, identity).lower()
                if not key or (table == "levels" and key == "0"):
                    continue
                if key in seen:
                    failures.append(f"{mode_dir.name}/{table}: duplicate {identity} {key!r} at row {row_number}")
                    break
                seen.add(key)

    # Cube pre=/suf= are one-based affix row references after the official tail
    # was inserted before Nez custom affixes.
    for mode_dir in (EXCEL, EXCEL / "base"):
        _, prefix_rows = read_raw(table_path(mode_dir, "magicprefix"))
        _, suffix_rows = read_raw(table_path(mode_dir, "magicsuffix"))
        _, cube_rows = read_raw(table_path(mode_dir, "cubemain"))
        for row_number, row in enumerate(cube_rows):
            for cell in row:
                for kind, number_text in re.findall(r"\b(pre|suf)=(\d+)\b", cell, re.IGNORECASE):
                    number = int(number_text)
                    limit = len(prefix_rows) if kind.lower() == "pre" else len(suffix_rows)
                    if number < 1 or number > limit:
                        failures.append(
                            f"{mode_dir}/cubemain row {row_number}: {kind}={number} exceeds {limit}"
                        )

    # Level caps and uint32 experience values recovered from BIN.
    for mode_dir in (EXCEL, EXCEL / "base"):
        exp_header, exp_rows = read_raw(table_path(mode_dir, "experience"))
        levels = [value(exp_header, row, "Level") for row in exp_rows]
        if levels != ["MaxLvl"] + [str(level) for level in range(751)]:
            failures.append(f"{mode_dir}/experience: expected MaxLvl then 0..750")
        for row_number, row in enumerate(exp_rows[1:]):
            for column, cell in zip(exp_header, row):
                if builder.norm(column) != "level" and cell.strip() and int(cell) < 0:
                    failures.append(f"{mode_dir}/experience row {row_number}: negative {column}")
        if mode_dir == EXCEL:
            for row_number, row in enumerate(exp_rows):
                if value(exp_header, row, "Warlock") != value(exp_header, row, "Amazon"):
                    failures.append(f"root experience row {row_number}: Warlock progression missing")
                    break
        monlvl_header, monlvl_rows = read_raw(table_path(mode_dir, "monlvl"))
        if [value(monlvl_header, row, "Level") for row in monlvl_rows] != [str(level) for level in range(451)]:
            failures.append(f"{mode_dir}/MonLvl: expected levels 0..450")

        levels_header, levels_rows = read_raw(table_path(mode_dir, "levels"))
        levels_by_id = {value(levels_header, row, "Id"): row for row in levels_rows}
        for level_id, fields in builder.LEVELS_FIELD_FALLBACKS.items():
            row = levels_by_id.get(level_id)
            if row is None:
                failures.append(f"{mode_dir}/Levels: missing compatibility row {level_id}")
                continue
            for field, expected in fields.items():
                actual = value(levels_header, row, field)
                if actual != expected:
                    failures.append(
                        f"{mode_dir}/Levels id {level_id}: {field}={actual!r}, "
                        f"expected fallback {expected!r}"
                    )

    # Same-name JSON replaces the whole official mapping, so every current
    # official mapping must remain byte-for-byte equivalent as a JSON value.
    official_items = flatten_items(builder.OFFICIAL_DATA / "hd" / "items" / "items.json")
    built_items = flatten_items(BUILD / "data" / "hd" / "items" / "items.json")
    # An official item whose Nez item type rolls Nez inventory pictures
    # (itemtypes VarInvGfx/InvGfx, e.g. amulets with three added pictures) is
    # re-pointed to "nez/vg_<type>" so the variant sprites can ship beside it
    # (builder.repoint_variant_assets); that is the one permitted change.
    official_gfx = builder.official_variant_pictures()
    type_header, type_rows = read_raw(table_path(EXCEL, "itemtypes"))
    nez_picture_types = set()
    for row in type_rows:
        count = value(type_header, row, "VarInvGfx").strip()
        if count.isdigit() and int(count) > 0:
            pictures = [value(type_header, row, f"InvGfx{k}").strip().lower() for k in range(1, int(count) + 1)]
            if any(p and p not in official_gfx for p in pictures):
                nez_picture_types.add(value(type_header, row, "Code").strip())
    allowed_repoint: dict[str, dict] = {}
    for table in ("weapons", "armor", "misc"):
        item_header, item_rows = read_raw(table_path(EXCEL, table))
        for row in item_rows:
            item_type = value(item_header, row, "type").strip()
            if item_type in nez_picture_types:
                code = value(item_header, row, "code").strip().lower()
                allowed_repoint[code] = {"asset": f"nez/vg_{re.sub(r'[^a-z0-9_]+', '_', item_type.lower())}"}
    for key, mapping in official_items.items():
        actual = built_items.get(key)
        if actual != mapping and actual != allowed_repoint.get(key.lower()):
            failures.append(f"HD items.json: official mapping {key} changed or vanished")
            break
    official_monsters = json.loads(
        (builder.OFFICIAL_DATA / "hd" / "character" / "monsters.json").read_text(encoding="utf-8-sig")
    )
    built_monsters = json.loads(
        (BUILD / "data" / "hd" / "character" / "monsters.json").read_text(encoding="utf-8-sig")
    )
    # Official rows aliased to a meshless model may be redirected to the
    # documented substitute (tools/decisions/model_substitutes.json); every
    # other official mapping must survive unchanged.
    subs_file = ROOT / "tools" / "decisions" / "model_substitutes.json"
    substitutes = json.loads(subs_file.read_text(encoding="utf-8")).get("substitutes", {}) if subs_file.is_file() else {}
    for key, mapping in official_monsters.items():
        actual = built_monsters.get(key)
        if actual != mapping and actual != substitutes.get(mapping):
            failures.append(f"HD monsters.json: official mapping {key} changed or vanished")
            break

    # Every item code emitted in either mode has an HD representation.  This
    # is the explicit base-game-model fallback policy for not-yet-modeled items.
    final_item_codes: set[str] = set()
    for mode_dir in (EXCEL, EXCEL / "base"):
        for table in ("weapons", "armor", "misc"):
            header, rows = read_raw(table_path(mode_dir, table))
            final_item_codes.update(value(header, row, "code").lower() for row in rows if value(header, row, "code"))
    missing_items = sorted(final_item_codes - set(built_items))
    if missing_items:
        failures.append(f"HD items.json: {len(missing_items)} item codes unmapped, first {missing_items[:5]}")

    # All current 3.3 string keys and ids must survive both renderer sets.
    output_string_sets: dict[str, dict[tuple[str, str], dict]] = {}
    all_official_string_ids: set[int] = set()
    new_output_entries: list[tuple[str, tuple[str, str], dict]] = []
    for directory in ("strings", "strings-legacy"):
        official = string_entries(builder.OFFICIAL_DATA / "local" / "lng" / directory)
        output = string_entries(BUILD / "data" / "local" / "lng" / directory)
        output_string_sets[directory] = output
        for key, entry in official.items():
            if key not in output or output[key].get("id") != entry.get("id"):
                failures.append(f"{directory}/{key}: official string key/id changed or vanished")
                break
            for locale in builder.LOCALES:
                if output[key].get(locale) != entry.get(locale):
                    failures.append(f"{directory}/{key}: official {locale} text changed")
                    break
        official_ids: dict[int, set[str]] = {}
        output_ids: dict[int, set[str]] = {}
        for collection, destination in ((official, official_ids), (output, output_ids)):
            for key, entry in collection.items():
                identifier = entry.get("id")
                if isinstance(identifier, int):
                    destination.setdefault(identifier, set()).add(key[1])
        all_official_string_ids.update(official_ids)
        new_output_entries.extend(
            (directory, key, entry)
            for key, entry in output.items()
            if key not in official
        )
        # The shipped 3.3 files themselves contain a few duplicate ids, even
        # for different keys.  Preserve those exactly, but never introduce a
        # new key into an official id or duplicate a newly allocated id.
        for identifier, keys in output_ids.items():
            if identifier in official_ids:
                if not keys.issubset(official_ids[identifier]):
                    failures.append(f"{directory}: new key collides with official id {identifier}")
                    break
            elif len(keys) > 1:
                failures.append(f"{directory}: duplicate new string id {identifier}")
                break

    official_slots = {
        identifier % builder.STRING_ID_MODULUS
        for identifier in all_official_string_ids
    }
    for directory, key, entry in new_output_entries:
        identifier = entry.get("id")
        if not isinstance(identifier, int):
            failures.append(f"{directory}/{key}: new string id is not an integer")
            break
        if identifier > builder.CUSTOM_STRING_ID_MAX:
            failures.append(f"{directory}/{key}: new string id exceeds 65535")
            break
        if identifier % builder.STRING_ID_MODULUS in official_slots:
            failures.append(
                f"{directory}/{key}: new string id {identifier} collides with an "
                "official modulo-65536 slot"
            )
            break

    # Every namespaced Excel key has its Nez text in both renderer sets.
    original_mod_strings = json.loads(
        (ROOT / "tools" / "mod-strings.json").read_text(encoding="utf-8")
    )
    mod_by_lower = {key.lower(): value for key, value in original_mod_strings.items()}
    alias_sources = build_report.get("namespaced_string_aliases", {})
    compact_keys = build_report["namespaced_string_keys"]
    if len({alias.lower() for alias in compact_keys}) != len(compact_keys):
        failures.append("compact string aliases are not case-insensitively unique")
    invalid_alias = next(
        (alias for alias in compact_keys if not re.fullmatch(r"z[0-9a-z]{3}", alias)),
        None,
    )
    if invalid_alias:
        failures.append(f"string alias is not a four-byte compact key: {invalid_alias}")
    for alias in compact_keys:
        original = alias_sources.get(alias)
        expected = mod_by_lower.get(str(original).lower()) if original else None
        expected = builder.D2R_STRING_TEXT_FIXES.get(expected, expected)
        for directory in ("strings", "strings-legacy"):
            entries = output_string_sets[directory]
            matches = [entry for (_, key), entry in entries.items() if key == alias.lower()]
            if not matches or expected is None or matches[0].get("enUS") != expected:
                failures.append(f"{directory}: namespaced key {alias} missing or wrong")
                break

    # ItemTypes references are linked by code at runtime.  An unresolvable
    # code becomes type index -1; the item-category pass after the Battle.net
    # handshake then reads the record before the ItemTypes table, which is a
    # heap-layout-dependent crash (2026-09-03 analysis of D2R.exe+0x6d063f).
    item_type_columns = {
        "itemtypes": ("Equiv1", "Equiv2", "Shoots", "Quiver"),
        "weapons": ("type", "type2"),
        "armor": ("type", "type2"),
        "misc": ("type", "type2"),
        "skills": (
            "itypea1", "itypea2", "itypea3", "etypea1", "etypea2",
            "itypeb1", "itypeb2", "itypeb3", "etypeb1", "etypeb2",
        ),
        "magicprefix": tuple(f"itype{i}" for i in range(1, 8)) + tuple(f"etype{i}" for i in range(1, 6)),
        "magicsuffix": tuple(f"itype{i}" for i in range(1, 8)) + tuple(f"etype{i}" for i in range(1, 6)),
        "automagic": tuple(f"itype{i}" for i in range(1, 8)) + tuple(f"etype{i}" for i in range(1, 6)),
    }
    for mode, output_dir in (("root", EXCEL), ("base", EXCEL / "base")):
        types_header, types_rows = read_raw(table_path(output_dir, "itemtypes"))
        codes = {
            value(types_header, row, "Code").strip().lower()
            for row in types_rows if value(types_header, row, "Code").strip()
        }
        for table, columns in item_type_columns.items():
            header, rows = read_raw(table_path(output_dir, table))
            present = [column for column in columns if column in header]
            bad = 0
            example = ""
            for row in rows:
                for column in present:
                    cell = value(header, row, column).strip()
                    if cell and cell.lower() not in codes:
                        bad += 1
                        example = example or f"{column}={cell!r}"
                    if cell.startswith("nez_type"):
                        failures.append(f"{mode} {table}: unresolved ItemTypes placeholder {cell}")
                        break
            if bad:
                failures.append(
                    f"{mode} {table}: {bad} ItemTypes references do not match any Code ({example})"
                )

    # Every MonStats2 mode flag on a Nez-touched row must have an animation
    # (official animdata record or shipped COF) for BaseW or HTH; D2R opens
    # them all when a game is created and halts on a missing file.
    if builder.OFFICIAL_ANIMDATA.is_file():
        available = builder.animdata_record_names(builder.OFFICIAL_ANIMDATA)
        for path in (BUILD / "data" / "global" / "monsters").rglob("*"):
            if path.suffix.lower() == ".cof":
                available.add(path.stem.upper())
        for mode, output_dir, official_dir in (("root", EXCEL, builder.OFFICIAL_TOP), ("base", EXCEL / "base", builder.OFFICIAL_BASE)):
            stats_header, stats_rows = read_raw(table_path(output_dir, "monstats"))
            ex_header, ex_rows = read_raw(table_path(output_dir, "monstats2"))
            off_header, off_rows = read_raw(table_path(official_dir, "monstats2"))
            ex_by_id = {value(ex_header, row, "Id").strip().lower(): row for row in ex_rows}
            off_by_id = {value(off_header, row, "Id").strip().lower(): row for row in off_rows}
            official_count = len(read_raw(table_path(official_dir, "monstats"))[1])
            problems = []
            for index, stats_row in enumerate(stats_rows):
                token = value(stats_header, stats_row, "Code").strip().upper()
                ex_row = ex_by_id.get(value(stats_header, stats_row, "MonStatsEx").strip().lower())
                if not token or ex_row is None:
                    continue
                base_class = value(ex_header, ex_row, "BaseW").strip().upper() or "HTH"
                composite_death = value(ex_header, ex_row, "compositeDeath").strip() == "1"
                off_row = off_by_id.get(value(ex_header, ex_row, "Id").strip().lower()) if index < official_count else None
                for anim_mode in builder.ANIMATION_MODES:
                    if value(ex_header, ex_row, f"m{anim_mode}").strip() != "1":
                        continue
                    if builder.animation_available(available, token, anim_mode, base_class, composite_death):
                        continue
                    if off_row is not None and value(off_header, off_row, f"m{anim_mode}").strip() == "1":
                        continue
                    problems.append(f"{value(stats_header, stats_row, 'Id')}:{anim_mode}")
            if problems:
                failures.append(f"{mode} monstats2: {len(problems)} mode flags without animations ({', '.join(problems[:6])})")

    # animdata.d2 must carry the D2R player animation records (the Warlock
    # token WK in particular); the bare Nez 1.10 table freezes the Warlock.
    animdata = BUILD / "data" / "global" / "animdata.d2"
    if animdata.is_file():
        blob = animdata.read_bytes()
        for record in (b"WKWL1HS\0", b"WKGH1HS\0", b"WKA11HS\0", b"WKSCHTH\0", b"WKTNHTH\0", b"WKRNHTH\0", b"AMWL1HS\0"):
            if record not in blob:
                failures.append(f"animdata.d2 lacks record {record[:-1].decode()}")
    else:
        failures.append("animdata.d2 missing from data/global")

    # Every IconCel must address a frame that exists in the sheet D2R picks for
    # that skill's class, and each sheet is one strip within the 16384px
    # texture limit (the engine derives the frame from index/frameCount only,
    # with no row wrapping -- D2R.exe 0x5e08b8).
    failures.extend(check_skill_icon_sheets())
    failures.extend(check_starting_items())
    failures.extend(check_item_codes())
    failures.extend(check_item_unit_definitions())
    failures.extend(check_soul_drop_rate())
    failures.extend(check_treasure_class_names())
    failures.extend(check_numeric_skill_references())
    failures.extend(check_audit_fixes())
    failures.extend(check_visual_art_is_official())

    if failures:
        print("FAIL")
        for failure in failures:
            print(" -", failure)
        raise SystemExit(1)

    print(
        "PASS: D2R 3.3 headers/modes, Warlock content, 508 stats, references, "
        "HD fallbacks, strings, skill icon sheets, and level 750 progression verified"
    )


SOUL_DROP_ONE_IN = 1024


def check_soul_drop_rate() -> list[str]:
    """Walk the treasure class graph and confirm a kill really yields a plain
    soul about once every SOUL_DROP_ONE_IN times per item it rolls.

    Classes nest, so a naive entry in each one would stack; this recomputes
    the odds the way the game resolves them: a positive Picks rolls the
    weighted list (NoDrop + every *named* item) that many times, a negative
    Picks hands out each entry as a guaranteed quantity.  A name can have
    several rows (Nez reuses official names); every copy is checked."""
    failures: list[str] = []
    header, rows = read_raw(table_path(EXCEL, "misc"))
    soul = next(
        (value(header, row, "code").strip() for row in rows
         if value(header, row, "type").strip() == "gsol"),
        None,
    )
    if not soul:
        return ["misc: no plain soul item (ItemType gsol) to drop"]

    tc_header, tc_rows = read_raw(table_path(EXCEL, "treasureclassex"))
    by_name: dict[str, list[list[str]]] = {}
    for row in tc_rows:
        name = value(tc_header, row, "Treasure Class").strip()
        if name:
            by_name.setdefault(name, []).append(row)

    def picks_of(row) -> int:
        picks = value(tc_header, row, "Picks").strip()
        return int(picks) if picks.lstrip("-").isdigit() else 1

    def entries(row):
        nodrop = value(tc_header, row, "NoDrop").strip()
        total = int(nodrop) if nodrop.isdigit() else 0
        out = []
        for i in range(1, 11):
            item = value(tc_header, row, f"Item{i}").strip().split(",")[0]
            prob = value(tc_header, row, f"Prob{i}").strip()
            weight = int(prob) if prob.isdigit() else 0
            if item and weight:
                out.append((item, weight))
                total += weight
        return out, total

    def expected(row, pick_copy, depth: int = 0, seen: frozenset = frozenset()) -> float:
        """Expected plain souls from one resolution of this row."""
        items, total = entries(row)
        picks = picks_of(row)

        def of(item: str) -> float:
            if item == soul:
                return 1.0
            if item in by_name and item not in seen and depth < 40:
                return pick_copy(
                    expected(copy, pick_copy, depth + 1, seen | {item}) for copy in by_name[item]
                )
            return 0.0

        if picks < 0:
            return sum(weight * of(item) for item, weight in items)
        if total <= 0:
            return 0.0
        return picks * sum(weight / total * of(item) for item, weight in items)

    def rolls(row, pick_copy, depth: int = 0, seen: frozenset = frozenset()) -> float:
        """Expected 1-in-N chances the design gives one resolution of this
        row.  A class that lists the soul itself (or wraps its last entry in
        a "<name> +Soul" class because all ten slots were taken) is solved
        to exactly 1/N per resolution -- one kill -- whatever it nests and
        however many picks it makes; one that does not is worth whatever
        the classes it descends into are worth (a plain item is worth
        nothing).  A quantity class hands out each class the stated number
        of times."""
        items, total = entries(row)
        picks = picks_of(row)
        solved = picks >= 0 and any(item == soul or item.endswith(" +Soul") for item, _ in items)

        def of(item: str) -> float:
            if item in by_name and item not in seen and depth < 40:
                return pick_copy(
                    rolls(copy, pick_copy, depth + 1, seen | {item}) for copy in by_name[item]
                )
            return 0.0

        if picks < 0:
            return sum(weight * of(item) for item, weight in items)
        if total <= 0:
            return 1.0 if solved else 0.0
        nested = picks * sum(weight / total * of(item) for item, weight in items if item in by_name)
        # A solved class is worth one kill, or more if what it nests already
        # delivers more than that (it then carries no entry of its own).
        return max(1.0, nested) if solved else nested

    m_header, m_rows = read_raw(table_path(EXCEL, "monstats"))
    carriers = set()
    for name in (c for c in m_header if c and c.lower().startswith("treasureclass")):
        index = m_header.index(name)
        for row in m_rows:
            if index < len(row) and row[index].strip() in by_name:
                carriers.add(row[index].strip())
    target = 1.0 / SOUL_DROP_ONE_IN
    low: list[str] = []
    high: list[str] = []
    for name in sorted(carriers):
        for row in by_name[name]:
            # A name can have several rows; whichever copy the game keeps,
            # judge the pessimistic and optimistic resolutions each against
            # the rolls that same choice of copies gives.
            lo, lo_rolls = expected(row, min), rolls(row, min)
            hi, hi_rolls = expected(row, max), rolls(row, max)
            if lo_rolls <= 0 or lo <= 0:
                # A quantity class made only of items (Picks < 0, no nested
                # class) is a fixed bundle -- Nez's "Trapped Soul Gnt E" quest
                # drops -- where a soul entry would be a guaranteed soul per
                # kill, so the builder leaves it alone by design.
                row_items, _ = entries(row)
                if picks_of(row) < 0 and not any(item in by_name for item, _ in row_items):
                    continue
                low.append(f"{name} (never)")
                continue
            if lo < 0.5 * target * lo_rolls:
                low.append(f"{name} (1 in {1 / lo:.0f} for {lo_rolls:.1f} rolls)")
            if hi > 1.5 * target * hi_rolls:
                high.append(f"{name} (1 in {1 / hi:.0f} for {hi_rolls:.1f} rolls)")
    if low:
        failures.append(
            f"soul drop too rare in {len(low)} monster treasure classes "
            f"(target 1 in {SOUL_DROP_ONE_IN} per roll): {', '.join(low[:8])}"
        )
    if high:
        failures.append(
            f"soul drop too common in {len(high)} monster treasure classes: {', '.join(high[:8])}"
        )
    return failures


def check_numeric_skill_references() -> list[str]:
    """Skill row numbers are the skill IDs.  3.3 has 72 more official skills
    than 1.10, so every Nez skill moved; a numeric reference copied from the
    1.10 data (property function 12 min/max = random skill range, or a param
    the builder failed to name) would point at an official skill instead
    (Nez's "Frost Skill Granting" affixes granted Warlock skills, 2026-09-05).
    Recompute the expected row numbers from the Nez source and compare."""
    failures: list[str] = []
    sources = builder.source_files()
    kinds = builder.property_param_kinds(sources)
    catalogs = builder.parameter_catalogs(sources)
    range_codes = {code for code, kind in kinds.items() if kind == "skills-range"}
    name_codes = {code for code, kind in kinds.items() if kind == "skills"}
    for mode_dir in (EXCEL, EXCEL / "base"):
        s_header, s_rows = read_raw(table_path(mode_dir, "skills"))
        positions: dict[str, int] = {}
        for row in s_rows:
            name = value(s_header, row, "skill").strip()
            if name.lower() != "expansion":
                positions.setdefault(name, len(positions))
        for table in ("uniqueitems", "setitems", "sets", "magicprefix", "magicsuffix", "automagic", "runes", "cubemain", "gems", "monprop"):
            path = table_path(mode_dir, table)
            if path is None or not path.is_file():
                continue
            header, rows = read_raw(path)
            hmap = {c.lower(): i for i, c in enumerate(header)}
            leftover = out_of_range = 0
            for row in rows:
                for cell in row:
                    if cell.startswith(builder.SKILL_INDEX_SENTINEL):
                        leftover += 1
                for pname, pindex in hmap.items():
                    code_index = builder.related_code_column(pname, hmap)
                    if code_index is None or pindex >= len(row) or code_index >= len(row):
                        continue
                    if row[code_index].strip().lower() in range_codes:
                        for rel in builder.related_range_columns(pname, hmap):
                            if rel < len(row) and re.fullmatch(r"\d+", row[rel].strip()) and int(row[rel]) >= len(positions):
                                out_of_range += 1
            if leftover:
                failures.append(f"{mode_dir}/{table}: {leftover} unresolved skill row-number sentinels")
            if out_of_range:
                failures.append(f"{mode_dir}/{table}: {out_of_range} random-skill range bounds beyond skills.txt")
        # Exact check for Nez's random-oskill affixes: expected = built row of
        # the skill that the 1.10 row number named.
        for table, name_col in (("magicprefix", "name"), ("magicsuffix", "name"), ("automagic", "name")):
            src_header, src_rows = builder.read_tsv(sources[table])
            dst_header, dst_rows = read_raw(table_path(mode_dir, table))
            src_map = {c.lower(): i for i, c in enumerate(src_header)}
            dst_map = {c.lower(): i for i, c in enumerate(dst_header)}
            expected: dict[tuple[str, str], list[tuple[int, int]]] = {}
            for row in src_rows:
                for k in range(1, 4):
                    code = row[src_map[f"mod{k}code"]].strip().lower() if f"mod{k}code" in src_map else ""
                    if code in range_codes:
                        lo, hi = row[src_map[f"mod{k}min"]].strip(), row[src_map[f"mod{k}max"]].strip()
                        if lo.isdigit() and hi.isdigit():
                            key = (row[src_map[name_col]].strip(), code)
                            expected.setdefault(key, []).append((positions.get(catalogs["skills"][int(lo)], -1), positions.get(catalogs["skills"][int(hi)], -1)))
            mismatched = 0
            seen: dict[tuple[str, str], int] = {}
            for row in dst_rows:
                for k in range(1, 4):
                    code = row[dst_map[f"mod{k}code"]].strip().lower() if f"mod{k}code" in dst_map else ""
                    key = (row[dst_map[name_col]].strip(), code)
                    if code in range_codes and key in expected:
                        n = seen.get(key, 0)
                        seen[key] = n + 1
                        if n < len(expected[key]):
                            got = (int(row[dst_map[f"mod{k}min"]] or -2), int(row[dst_map[f"mod{k}max"]] or -2))
                            if got != expected[key][n]:
                                mismatched += 1
            if mismatched:
                failures.append(f"{mode_dir}/{table}: {mismatched} random-skill ranges differ from the renumbered Nez source")
    return failures


def check_audit_fixes() -> list[str]:
    """Guards for the 2026-09-06 feature-audit corrections: no renumbering
    sentinel left anywhere, cubemain stat params inside ItemStatCost, Nez
    monprop parameters named (not 1.10 numbers), Nez active skills listed
    for the right mouse button, monpreset per-act order = official + Nez."""
    failures: list[str] = []
    sentinels = tuple(builder.INDEX_SENTINELS) + (builder.CLEAR_SENTINEL,)
    sources = builder.source_files()
    kinds = builder.property_param_kinds(sources)
    for mode_dir in (EXCEL, EXCEL / "base"):
        leftovers = 0
        for path in sorted(mode_dir.glob("*.txt")):
            header, rows = read_raw(path)
            for row in rows:
                for cell in row:
                    if cell.startswith(sentinels):
                        leftovers += 1
        if leftovers:
            failures.append(f"{mode_dir.name}: {leftovers} renumbering/clear sentinels left in the output")

        isc_header, isc_rows = read_raw(table_path(mode_dir, "itemstatcost"))
        isc_count = sum(1 for row in isc_rows if value(isc_header, row, "Stat").strip().lower() != "expansion")
        c_header, c_rows = read_raw(table_path(mode_dir, "cubemain"))
        bad = 0
        for row in c_rows:
            op, param = value(c_header, row, "op").strip(), value(c_header, row, "param").strip()
            if op.isdigit() and 3 <= int(op) <= 26 and value(c_header, row, "enabled").strip() == "1":
                if not param.isdigit() or int(param) >= isc_count:
                    bad += 1
        if bad:
            failures.append(f"{mode_dir.name}/cubemain: {bad} enabled recipes test a stat row outside ItemStatCost")

        m_path = table_path(mode_dir, "monprop")
        if m_path is not None and m_path.is_file():
            m_header, m_rows = read_raw(m_path)
            hmap = {c.lower(): i for i, c in enumerate(m_header)}
            numeric = 0
            for row in m_rows:
                if not value(m_header, row, "Id").strip().lower().startswith("nez_"):
                    continue
                for pname, pindex in hmap.items():
                    code_index = builder.related_code_column(pname, hmap)
                    if code_index is None or pindex >= len(row) or code_index >= len(row):
                        continue
                    code = row[code_index].strip().lower()
                    if kinds.get(code) in ("skills", "states", "montype") and re.fullmatch(r"\d+", row[pindex].strip()):
                        numeric += 1
            if numeric:
                failures.append(f"{mode_dir.name}/monprop: {numeric} Nez parameters still numeric (skill/state row numbers)")

        s_header, s_rows = read_raw(table_path(mode_dir, "skills"))
        official = {value(h, r, "skill").strip().lower()
                    for h, r in [(builder.read_tsv(builder.official_files(builder.OFFICIAL_TOP)["skills"])[0], row)
                                 for row in builder.read_tsv(builder.official_files(builder.OFFICIAL_TOP)["skills"])[1]]}
        missing_right = 0
        for row in s_rows:
            name = value(s_header, row, "skill").strip()
            if not name or name.lower() in official or name.lower() == "expansion":
                continue
            if value(s_header, row, "passive").strip() == "1" or not value(s_header, row, "skilldesc").strip():
                continue
            if value(s_header, row, "rightskill").strip() != "1":
                missing_right += 1
        if missing_right:
            failures.append(f"{mode_dir.name}/skills: {missing_right} Nez active skills without rightskill=1")

        p_header, p_rows = read_raw(table_path(mode_dir, "monpreset"))
        src_header, src_rows = builder.read_tsv(sources["monpreset"])
        off_header, off_rows = builder.read_tsv(builder.official_files(builder.OFFICIAL_TOP if mode_dir == EXCEL else builder.OFFICIAL_BASE)["monpreset"])
        for act in ("1", "2", "3", "4", "5"):
            built_places = [value(p_header, r, "Place").strip() for r in p_rows if value(p_header, r, "Act").strip() == act]
            official_places = [value(off_header, r, "Place").strip() for r in off_rows if value(off_header, r, "Act").strip() == act]
            nez_places = [value(src_header, r, "Place").strip() for r in src_rows if value(src_header, r, "Act").strip() == act]
            expected = list(official_places)
            remaining: dict[str, int] = {}
            for place in official_places:
                remaining[place.lower()] = remaining.get(place.lower(), 0) + 1
            for place in nez_places:
                if remaining.get(place.lower(), 0) > 0:
                    remaining[place.lower()] -= 1
                else:
                    expected.append(place)
            if [p.lower() for p in built_places] != [p.lower() for p in expected]:
                failures.append(f"{mode_dir.name}/monpreset act {act}: preset order differs from official + Nez additions")
                break
    return failures


def check_treasure_class_names() -> list[str]:
    """Treasure classes are looked up by name (monstats, superuniques, nested
    Item cells), so a name must occur once per file, and every reference must
    resolve.  Two rows per name (official + Nez copy of Mephisto, Cow, ...)
    made boss souls unreachable in the 2040 build."""
    failures: list[str] = []
    for mode_dir in (EXCEL, EXCEL / "base"):
        path = table_path(mode_dir, "treasureclassex")
        if path is None or not path.is_file():
            continue
        header, rows = read_raw(path)
        names = [value(header, row, "Treasure Class").strip() for row in rows]
        counts: dict[str, int] = {}
        for name in names:
            if name:
                counts[name] = counts.get(name, 0) + 1
        dupes = sorted(n for n, c in counts.items() if c > 1)
        if dupes:
            failures.append(f"{mode_dir}/TreasureClassEx: {len(dupes)} duplicated names, e.g. {dupes[:5]}")
        known = set(counts)
        item_cols = [c for c in header if c.lower().startswith("item")]
        m_header, m_rows = read_raw(table_path(mode_dir, "monstats"))
        missing: set[str] = set()
        for row in m_rows:
            for column in m_header:
                if column.lower().startswith("treasureclass"):
                    ref = value(m_header, row, column).strip()
                    if ref and ref not in known:
                        missing.add(ref)
        if missing:
            failures.append(f"{mode_dir}/monstats: treasure classes not in TreasureClassEx: {sorted(missing)[:5]}")
    return failures


def check_visual_art_is_official() -> list[str]:
    """A5/A6: every missile CelFile must be art D2R ships, and no table may
    reference a Nez overlay (HD overlays resolve by name, so a Nez overlay
    name can never render)."""
    failures: list[str] = []
    official_excel = ROOT / "vanilla" / "D2R-3.3.93787" / "data" / "data" / "global" / "excel"
    oh, orows = read_raw(official_excel / "missiles.txt")
    official_cels = {value(oh, r, "CelFile").strip().lower() for r in orows}
    header, rows = read_raw(table_path(EXCEL, "missiles"))
    bad = sorted({value(header, r, "CelFile").strip() for r in rows
                  if value(header, r, "CelFile").strip() and value(header, r, "CelFile").strip().lower() not in official_cels})
    if bad:
        failures.append(f"missiles: {len(bad)} CelFile(s) are not official art: {bad[:8]}")
    ov_header, ov_rows = read_raw(table_path(EXCEL, "overlay"))
    nez_overlays = {value(ov_header, r, "overlay").strip() for r in ov_rows
                    if value(ov_header, r, "overlay").strip().startswith("nez_ovl")}
    ooh, oorows = read_raw(official_excel / "overlay.txt")
    official_files = {value(ooh, r, "Filename").strip().lower() for r in oorows}
    stray_files = sorted({value(ov_header, r, "Filename").strip() for r in ov_rows
                          if value(ov_header, r, "Filename").strip() and value(ov_header, r, "Filename").strip().lower() not in official_files})
    if stray_files:
        failures.append(f"overlay: {len(stray_files)} Filename(s) are not official art: {stray_files[:8]}")
    for table in ("states", "skills", "missiles", "monstats", "monprop", "properties"):
        try:
            h, rs = read_raw(table_path(EXCEL, table))
        except FileNotFoundError:
            continue
        cols = [i for i, n in enumerate(h) if "overlay" in n.lower()]
        hits = sorted({r[i] for r in rs for i in cols if i < len(r) and r[i].strip() in nez_overlays})
        if hits:
            failures.append(f"{table}: still references Nez overlays {hits[:6]}")
    # Map presets: a shipped DS1 must not shadow one that an unchanged official
    # LvlPrest row references (D2R's HD terrain expects D2R's own DS1; a size
    # mismatch is a Halt in the room builder, Cold Plains crash 2026-09-05).
    tiles = BUILD / "data" / "global" / "tiles"
    if tiles.is_dir():
        def presets(path):
            h, rs = read_raw(path)
            out = {}
            for r in rs:
                key = value(h, r, "Def").strip()
                if key:
                    files = tuple(value(h, r, f"File{i}").strip().lower().replace("\\", "/") for i in range(1, 7)
                                  if value(h, r, f"File{i}").strip() not in ("", "0"))
                    out[key] = (files, (value(h, r, "SizeX").strip(), value(h, r, "SizeY").strip()))
            return out
        o = presets(ROOT / "vanilla" / "D2R-3.3.93787" / "data" / "data" / "global" / "excel" / "lvlprest.txt")
        n = presets(table_path(EXCEL, "lvlprest"))
        shadowing = set()
        for key, (files, size) in n.items():
            if o.get(key) == (files, size):
                shadowing.update(files)
        shipped = {p.relative_to(tiles).as_posix().lower() for p in tiles.rglob("*.ds1")}
        bad = sorted(shipped & shadowing)
        if bad:
            failures.append(f"tiles: {len(bad)} DS1 file(s) shadow D2R's own presets: {bad[:6]}")
        # A preset level built from a DS1 that D2R ships must keep the official
        # SizeX/SizeY: the room builder halts when they disagree with D2R's file.
        official_ds1 = {f for files, _ in o.values() for f in files}
        preset_files = {}
        for key, (files, _) in n.items():
            preset_files[key] = files
        lh, lrows = read_raw(table_path(EXCEL, "levels"))
        olh, olrows = read_raw(ROOT / "vanilla" / "D2R-3.3.93787" / "data" / "data" / "global" / "excel" / "levels.txt")
        official_levels = {value(olh, r, "Id").strip(): r for r in olrows}
        ph, prs = read_raw(table_path(EXCEL, "lvlprest"))
        level_files = {}
        for r in prs:
            lid = value(ph, r, "LevelId").strip()
            if lid and lid != "0":
                level_files.setdefault(lid, set()).update(
                    value(ph, r, f"File{i}").strip().lower().replace("\\", "/") for i in range(1, 7)
                    if value(ph, r, f"File{i}").strip() not in ("", "0"))
        size_cols = ("SizeX", "SizeY", "SizeX(N)", "SizeY(N)", "SizeX(H)", "SizeY(H)")
        wrong = []
        for r in lrows:
            lid = value(lh, r, "Id").strip()
            o_row = official_levels.get(lid)
            if not o_row or value(lh, r, "DrlgType").strip() != "2":
                continue
            if not (level_files.get(lid, set()) & official_ds1):
                continue
            if any(value(lh, r, c).strip() != value(olh, o_row, c).strip() for c in size_cols):
                wrong.append(f"{lid}:{value(lh, r, 'Name')}")
        if wrong:
            failures.append(f"levels: preset levels on D2R-shipped DS1 files carry non-official sizes: {wrong[:6]}")
    # HD monster aliases: no monster may render through a model D2R ships no
    # mesh for (invisible unit with a name plate), unless it is an effect
    # unit that is invisible by design.
    nr_path = ROOT / "tools" / "decisions" / "non_renderable_models.json"
    subs_path = ROOT / "tools" / "decisions" / "model_substitutes.json"
    if nr_path.is_file() and subs_path.is_file():
        non_renderable = set(json.loads(nr_path.read_text(encoding="utf-8"))["models"])
        by_design = set(json.loads(subs_path.read_text(encoding="utf-8")).get("invisible_by_design", []))
        # A model the mod itself ships a mesh for (hd_overrides, e.g. the
        # quillbear1 PoC) is renderable again.
        enemy_dir = BUILD / "data" / "hd" / "character" / "enemy"
        non_renderable = {m for m in non_renderable
                          if not ((enemy_dir / m).is_dir() and any((enemy_dir / m).glob("*.model")))
                          and not (enemy_dir / f"{m}.json").is_file()}
        aliases = json.loads((BUILD / "data" / "hd" / "character" / "monsters.json").read_text(encoding="utf-8-sig"))
        official_aliases = json.loads((ROOT / "vanilla" / "D2R-3.3.93787" / "data" / "data" / "hd" / "character" / "monsters.json").read_text(encoding="utf-8-sig"))
        mh, mrs = read_raw(table_path(EXCEL, "monstats"))
        # Official rows on their official alias only matter when Nez actually
        # places them (vanilla never spawns bird2/fish/eagle... as monsters).
        lvh, lvrows = read_raw(table_path(EXCEL, "levels"))
        placed = set()
        for lr in lvrows:
            for i, col in enumerate(lvh):
                low = col.lower()
                if (low.startswith("mon") or low.startswith("nmon") or low.startswith("umon")) and low[-1].isdigit() and i < len(lr) and lr[i].strip():
                    placed.add(lr[i].strip().lower())
        invisible = []
        for r in mrs:
            mid = value(mh, r, "Id").strip()
            model = aliases.get(mid) or aliases.get(mid.lower())
            if not model or model not in non_renderable or model in by_design:
                continue
            if official_aliases.get(mid) == model and not mid.startswith("nez_") and mid.lower() not in placed:
                continue
            invisible.append(f"{mid}->{model}")
        if invisible:
            failures.append(f"monsters.json: {len(invisible)} monsters would be invisible (model has no mesh): {invisible[:8]}")
    # HD animation sync: for every aliased unit the donor token must have a
    # legacy animdata record for <donor><mode><unit BaseW> (HTH for DT/DD
    # unless compositeDeath) for each flagged mode, or the unit never animates
    # (frozen "Rogue", 2026-09-05).  The builder synthesizes missing ones.
    animdata = BUILD / "data" / "global" / "animdata.d2"
    donor_tokens_path = ROOT / "build" / "donor_tokens.json"
    if animdata.is_file() and donor_tokens_path.is_file():
        names = builder.animdata_record_names(animdata)
        model_to_token = json.loads(donor_tokens_path.read_text(encoding="utf-8"))["model_to_token"]
        aliases = json.loads((BUILD / "data" / "hd" / "character" / "monsters.json").read_text(encoding="utf-8-sig"))
        lower_alias = {k.lower(): v for k, v in aliases.items()}
        mh, mrs = read_raw(table_path(EXCEL, "monstats"))
        xh, xrs = read_raw(table_path(EXCEL, "monstats2"))
        ex_by_id = {value(xh, r, "Id").strip().lower(): r for r in xrs}
        frozen = []
        for r in mrs:
            mid = value(mh, r, "Id").strip(); token = value(mh, r, "Code").strip().upper()
            donor = model_to_token.get(lower_alias.get(mid.lower(), ""), "").upper()
            ex = ex_by_id.get(value(mh, r, "MonStatsEx").strip().lower())
            if not token or not donor or donor == token or ex is None:
                continue
            base = value(xh, ex, "BaseW").strip().upper() or "HTH"
            composite = value(xh, ex, "compositeDeath").strip() == "1"
            for m in builder.ANIMATION_MODES:
                if value(xh, ex, f"m{m}").strip() != "1":
                    continue
                mode = builder.ANIMATION_FILE_MODE.get(m, m)
                cls = "HTH" if mode in ("DT", "DD") and not composite else base
                if f"{donor}{mode}{cls}" not in names:
                    frozen.append(f"{mid}:{donor}{mode}{cls}")
        if frozen:
            failures.append(f"animdata: {len(frozen)} HD alias animation records missing (units would freeze): {frozen[:8]}")
    # Skill names D2R renamed since 1.10 must not linger anywhere (they would
    # resolve to no skill and an item's +skill/oskill would vanish).
    renamed = {"Sword Mastery"}
    for path in sorted(EXCEL.glob("*.txt")):
        try:
            h, rs = read_raw(path)
        except Exception:
            continue
        n = sum(1 for r in rs for c in r if c.strip() in renamed)
        if n:
            failures.append(f"{path.name}: {n} cell(s) still use a 1.10 skill name {sorted(renamed)}")
    # HD missiles: every missile name must resolve in data/hd/missiles/missiles.json
    # (key = lower case, non-alphanumerics -> '_', '_' between letter and digit)
    # to an asset the official manifest also uses (we ship no new assets).
    manifest_path = ROOT / "build" / "d2r33" / "nez" / "nez.mpq" / "data" / "hd" / "missiles" / "missiles.json"
    official_manifest_path = ROOT / "vanilla" / "D2R-3.3.93787" / "data" / "data" / "hd" / "missiles" / "missiles.json"
    if official_manifest_path.is_file():
        if not manifest_path.is_file():
            failures.append("hd/missiles/missiles.json missing from the build")
        else:
            import re as _re
            manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
            official_assets = {v for k, v in json.loads(official_manifest_path.read_text(encoding="utf-8-sig")).items() if k != "dependencies"}

            def key(n):
                return _re.sub(r"([a-z])(\d)", r"\1_\2", _re.sub(r"[^a-z0-9]+", "_", n.lower()).strip("_"))
            missing = [value(header, r, "Missile") for r in rows
                       if value(header, r, "Missile").strip().startswith("nez_") and key(value(header, r, "Missile").strip()) not in manifest]
            if missing:
                failures.append(f"hd/missiles/missiles.json: {len(missing)} Nez missiles have no HD entry: {missing[:6]}")
            foreign = sorted({v for k, v in manifest.items() if k != "dependencies" and v not in official_assets})
            if foreign:
                failures.append(f"hd/missiles/missiles.json: entries point at assets D2R does not ship: {foreign[:6]}")
    return failures


def check_item_unit_definitions() -> list[str]:
    """A dropped Nez item borrows an official model, so its unit definition has
    to keep that model's own skeleton and state machine.  Binding a borrowed
    mesh to the generic dropped_items skeleton renders it as exploding
    polygons, so check each definition still matches its donor."""
    import json

    def normalise(unit: dict) -> dict:
        """Drop the name and any glow we attach, so what remains has to be the
        donor's own model/skeleton/state machine wiring."""
        body = json.loads(json.dumps(unit))
        body.pop("name", None)
        body.get("dependencies", {}).pop("particles", None)
        for entity in body.get("entities", []):
            entity["components"] = [
                c for c in entity.get("components", []) if c.get("type") != "VfxDefinitionComponent"
            ]
        return body

    donor_dir = ROOT / "vanilla" / "D2R-3.3.93787" / "hd-item-units"
    donors = []
    for donor in sorted(donor_dir.rglob("*.json")):
        donors.append((donor.name, normalise(json.loads(donor.read_text(encoding="utf-8-sig")))))
    failures: list[str] = []
    if not donors:
        return ["no official item unit definitions vendored under vanilla/"]
    for path in sorted(BUILD.glob("data/hd/items/*/nez/*.json")):
        try:
            unit = json.loads(path.read_text(encoding="utf-8-sig"))
        except (json.JSONDecodeError, OSError) as error:
            failures.append(f"{path.name}: unreadable unit definition ({error})")
            continue
        if unit.get("name") != path.stem:
            failures.append(f"{path.name}: unit name {unit.get('name')!r} does not match the file")
        if not any(normalise(unit) == donor for _, donor in donors):
            skeletons = unit.get("dependencies", {}).get("skeletons", [{}])
            failures.append(
                f"{path.name}: does not match any official definition "
                f"(skeleton {skeletons[0].get('path') if skeletons else 'none'!r})"
            )
    return failures


ITEM_CODE_COLUMNS = {
    "misc": ("code", "alternategfx", "TMogType"),
    "weapons": ("code", "alternategfx", "normcode", "ubercode", "ultracode", "TMogType"),
    "armor": ("code", "alternategfx", "normcode", "ubercode", "ultracode", "TMogType"),
    "uniqueitems": ("code",), "setitems": ("item",), "gamble": ("code",),
    "gems": ("code",), "belts": ("defaultItemCodeCol4",),
    "books": ("ScrollSpellCode", "BookSpellCode"),
    "monequip": ("item1", "item2", "item3"),
    "runes": tuple(f"Rune{i}" for i in range(1, 7)),
    "charstats": tuple(f"item{i}" for i in range(1, 11)),
}


def check_item_codes() -> list[str]:
    """D2R's HD item manifest only resolves 3-character item codes -- a wider
    code leaves the item without an inventory icon (it falls back to
    "[default_unit]").  Every code must therefore be at most 3 characters, and
    every reference to one must name an item that exists."""
    import json

    failures: list[str] = []
    for mode, directory in (("root", EXCEL), ("base", EXCEL / "base")):
        codes: set[str] = set()
        for table in ("weapons", "armor", "misc"):
            path = table_path(directory, table)
            if not path.is_file():
                continue
            header, rows = read_raw(path)
            for row in rows:
                code = value(header, row, "code").strip()
                if not code:
                    continue
                codes.add(code.lower())
                if len(code) > 3:
                    failures.append(
                        f"{mode} {table}: item code {code!r} is {len(code)} characters, "
                        "so the item would draw no inventory icon"
                    )
        for table, columns in ITEM_CODE_COLUMNS.items():
            path = table_path(directory, table)
            if not path.is_file():
                continue
            header, rows = read_raw(path)
            for row in rows:
                for column in columns:
                    cell = value(header, row, column).strip().strip('"')
                    token = cell.split(",")[0].strip()
                    if not token or token == "0" or token.lower() in codes:
                        continue
                    # Flag only what a missed rename would leave behind: every
                    # new code is 3 characters, so an unresolved 4-character
                    # token is a stale reference.  Shorter unresolved tokens are
                    # item types, treasure class names, or official oddities
                    # (misc alternategfx 'ypl', TMogType 'xxx') that ship in
                    # D2R's own tables.
                    if len(token) > 3:
                        failures.append(
                            f"{mode} {table} {column}: {token!r} is a stale 4-character item reference"
                        )
    manifest = BUILD / "data" / "hd" / "items" / "items.json"
    if manifest.is_file():
        entries = json.loads(manifest.read_text(encoding="utf-8-sig"))
        wide = [k for entry in entries for k in entry if len(k) > 3]
        if wide:
            failures.append(
                f"items.json: {len(wide)} entries keyed by a >3 character code "
                f"({', '.join(wide[:5])}) - the game cannot look those up"
            )
    return failures


def check_starting_items() -> list[str]:
    """charstats starting kits: every slot carries a quality and a count, used
    or not, and every code must be a real item.  A blank cell breaks the row
    and the character silently loses its whole kit (and the game froze at the
    Battle.net screen when this shipped)."""
    failures: list[str] = []
    for mode, directory in (("root", EXCEL), ("base", EXCEL / "base")):
        path = table_path(directory, "charstats")
        if not path.is_file():
            continue
        codes: set[str] = set()
        for table in ("weapons", "armor", "misc"):
            item_path = table_path(directory, table)
            if not item_path.is_file():
                continue
            header, rows = read_raw(item_path)
            codes |= {value(header, row, "code").strip() for row in rows if row}
        header, rows = read_raw(path)
        for row in rows:
            if not row or not row[0].strip() or row[0].strip().lower().startswith("expansion"):
                continue
            cls = row[0].strip()
            for slot in range(1, 11):
                code = value(header, row, f"item{slot}").strip()
                count = value(header, row, f"item{slot}count").strip()
                quality = value(header, row, f"item{slot}quality").strip()
                if not quality or not count:
                    failures.append(
                        f"{mode} charstats {cls} item{slot}: blank "
                        f"{'quality' if not quality else 'count'} breaks the starting kit"
                    )
                if code and code != "0" and code not in codes:
                    failures.append(f"{mode} charstats {cls} item{slot}: unknown item code {code!r}")
    return failures


SKILL_ICON_SHEET_BY_CLASS = {
    "ama": "amazon/AmSkillicon", "sor": "Sorceress/SoSkillicon",
    "nec": "Necromancer/NeSkillicon", "pal": "paladin/PaSkillicon",
    "bar": "Barbarian/BaSkillicon", "dru": "Druid/DrSkillicon",
    "ass": "Assassin/AsSkillicon", "war": "Warlock/WaSkillicon",
    "": "SubMenu/Skillicon",
}


def check_skill_icon_sheets() -> list[str]:
    import struct

    spells = BUILD / "data" / "hd" / "global" / "ui" / "Spells"
    failures: list[str] = []
    geometry: dict[str, tuple[int, int, int]] = {}
    for path in spells.rglob("*.sprite"):
        if path.name.endswith(".lowend.sprite"):
            continue
        head = path.read_bytes()[:0x28]
        if len(head) < 0x28 or head[:4] != b"SpA1":
            failures.append(f"{path.name}: not a SpA1 sprite")
            continue
        frame_w = struct.unpack_from("<H", head, 6)[0]
        width, height = struct.unpack_from("<ii", head, 8)
        frames = struct.unpack_from("<I", head, 0x14)[0]
        relative = path.relative_to(spells).as_posix()[: -len(".sprite")]
        geometry[relative] = (frames, frame_w, width)
        if width > 16384:
            failures.append(f"{relative}: {width}px wide exceeds the 16384px texture limit")
        if frames and frame_w > width // frames:
            failures.append(
                f"{relative}: frame_w {frame_w} exceeds the {width // frames}px cell, frames would overlap"
            )

    for mode, directory in (("root", EXCEL), ("base", EXCEL / "base")):
        skills_path, desc_path = table_path(directory, "skills"), table_path(directory, "skilldesc")
        if not skills_path.is_file() or not desc_path.is_file():
            continue
        desc_header, desc_rows = read_raw(desc_path)
        icons: dict[str, int] = {}
        for row in desc_rows:
            if row and row[0].strip():
                try:
                    icons[row[0].strip().lower()] = int(value(desc_header, row, "IconCel").strip() or -1)
                except ValueError:
                    continue
        skills_header, skills_rows = read_raw(skills_path)
        for row in skills_rows:
            if not row or not row[0].strip():
                continue
            desc = value(skills_header, row, "skilldesc").strip().lower()
            icon = icons.get(desc, -1)
            if icon < 0:
                continue
            sheet = SKILL_ICON_SHEET_BY_CLASS.get(value(skills_header, row, "charclass").strip().lower())
            # Sheets Nez does not ship fall back to the official file.
            if sheet is None or sheet not in geometry:
                continue
            frames = geometry[sheet][0]
            if icon >= frames:
                failures.append(
                    f"{mode} {row[0].strip()}: IconCel {icon} past the {frames} frames of {sheet}"
                )
    return failures


if __name__ == "__main__":
    main()
