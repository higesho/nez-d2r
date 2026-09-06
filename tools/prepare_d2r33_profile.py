# -*- coding: utf-8 -*-
"""Prepare reversible D2R 3.3 runtime-isolation builds.

The full port remains untouched.  A profile copies its non-Excel content and
then includes only the selected Excel overrides, allowing D2R to fall back to
its official 3.3 tables for everything else.
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FULL_BUILD = ROOT / "build" / "d2r33" / "nez" / "nez.mpq"
TEST_ROOT = ROOT / "build" / "d2r33-tests"
OFFICIAL_MODERN_STRINGS = (
    ROOT / "vanilla" / "D2R-3.3.93787" / "data" / "data"
    / "local" / "lng" / "strings"
)
OFFICIAL_EXCEL = (
    ROOT / "vanilla" / "D2R-3.3.93787" / "data" / "data"
    / "global" / "excel"
)

G1 = {
    "itemstatcost", "itemtypes", "properties", "weapons", "armor", "misc",
    "gems", "elemtypes", "events", "compcode", "plrmode", "monmode",
    "misscalc", "skillcalc",
}

G1_CHANGED = {
    "itemstatcost", "itemtypes", "properties", "weapons", "armor", "misc",
    "gems",
}

G1_CONTROL = G1 - G1_CHANGED

G2 = {
    "treasureclassex", "states", "overlay", "missiles", "skilldesc", "skills",
    "pettype", "monstats", "monstats2", "monsounds", "montype", "monprop",
    "monai", "monumod", "monequip", "monlvl", "monseq", "monpreset",
    "monplace", "superuniques",
}

PROFILES = {
    "bare": set(),
    "strings-only": set(),
    "strings-modern": set(),
    "strings-legacy": set(),
    "strings-item-names": set(),
    "strings-skills": set(),
    "strings-monsters": set(),
    "strings-item-nameaffixes": set(),
    "strings-item-runes": set(),
    "strings-levels": set(),
    "strings-modern-large3": set(),
    "strings-item-names-skills": set(),
    "strings-item-names-monsters": set(),
    "strings-skills-monsters": set(),
    "strings-item-names-skills-half1": set(),
    "strings-item-names-skills-half2": set(),
    "strings-item-names-skills-quarter1": set(),
    "strings-item-names-skills-quarter2": set(),
    "strings-item-names-skills-3000": set(),
    "strings-item-names-skills-3001": set(),
    "strings-item-names-skills-prefix92": set(),
    "strings-item-names-skills-prefix": set(),
    "strings-item-names-skills-without-modstr5j": set(),
    "strings-item-names-skills-only-modstr5j": set(),
    "strings-modern-consolidated": set(),
    "strings-item-names-skills-slice64-128": set(),
    "strings-item-names-skills-only-modstr5h5j": set(),
    "strings-item-names-skills-conflict-low32": set(),
    "strings-item-names-skills-conflict-high31": set(),
    "strings-item-names-skills-prefix64-renamed": set(),
    "strings-item-names-skills-prefix64-id50000": set(),
    "strings-item-names-skills-ranges": set(),
    "strings-item-names-skills-prefix64-textunique": set(),
    "strings-item-names-skills-prefix64-keyx": set(),
    "strings-modern-rest": set(),
    "strings-modern-rest4": set(),
    "strings-modern-rest3": set(),
    "hd-only": set(),
    "hd-character": set(),
    "hd-global": set(),
    "hd-items": set(),
    "legacy-only": set(),
    "smoke": set(),
    "g1": G1,
    "g1-control": G1_CONTROL,
    "g1-changed": G1_CHANGED,
    "g1-itemstatcost": {"itemstatcost"},
    "g1-g2": G1 | G2,
    "core": G1 | G2 | {"sets"},
}

CONTENT_PROFILES = {
    "bare": set(),
    "strings-only": {"strings", "strings-legacy"},
    "strings-modern": {"strings"},
    "strings-legacy": {"strings-legacy"},
    "strings-item-names": {"strings"},
    "strings-skills": {"strings"},
    "strings-monsters": {"strings"},
    "strings-item-nameaffixes": {"strings"},
    "strings-item-runes": {"strings"},
    "strings-levels": {"strings"},
    "strings-modern-large3": {"strings"},
    "strings-item-names-skills": {"strings"},
    "strings-item-names-monsters": {"strings"},
    "strings-skills-monsters": {"strings"},
    "strings-item-names-skills-half1": {"strings"},
    "strings-item-names-skills-half2": {"strings"},
    "strings-item-names-skills-quarter1": {"strings"},
    "strings-item-names-skills-quarter2": {"strings"},
    "strings-item-names-skills-3000": {"strings"},
    "strings-item-names-skills-3001": {"strings"},
    "strings-item-names-skills-prefix92": {"strings"},
    "strings-item-names-skills-prefix": {"strings"},
    "strings-item-names-skills-without-modstr5j": {"strings"},
    "strings-item-names-skills-only-modstr5j": {"strings"},
    "strings-modern-consolidated": {"strings"},
    "strings-item-names-skills-slice64-128": {"strings"},
    "strings-item-names-skills-only-modstr5h5j": {"strings"},
    "strings-item-names-skills-conflict-low32": {"strings"},
    "strings-item-names-skills-conflict-high31": {"strings"},
    "strings-item-names-skills-prefix64-renamed": {"strings"},
    "strings-item-names-skills-prefix64-id50000": {"strings"},
    "strings-item-names-skills-ranges": {"strings"},
    "strings-item-names-skills-prefix64-textunique": {"strings"},
    "strings-item-names-skills-prefix64-keyx": {"strings"},
    "strings-modern-rest": {"strings"},
    "strings-modern-rest4": {"strings"},
    "strings-modern-rest3": {"strings"},
    "hd-only": {"hd"},
    "hd-character": {"hd-character"},
    "hd-global": {"hd-global"},
    "hd-items": {"hd-items"},
    "legacy-only": {"global"},
}
ALL_CONTENT = {"global", "hd", "local"}

STRING_FILE_PROFILES = {
    "strings-item-names": {"item-names.json"},
    "strings-skills": {"skills.json"},
    "strings-monsters": {"monsters.json"},
    "strings-item-nameaffixes": {"item-nameaffixes.json"},
    "strings-item-runes": {"item-runes.json"},
    "strings-levels": {"levels.json"},
    "strings-modern-large3": {
        "item-names.json", "skills.json", "monsters.json",
    },
    "strings-item-names-skills": {"item-names.json", "skills.json"},
    "strings-item-names-monsters": {"item-names.json", "monsters.json"},
    "strings-skills-monsters": {"skills.json", "monsters.json"},
    "strings-item-names-skills-half1": {"item-names.json", "skills.json"},
    "strings-item-names-skills-half2": {"item-names.json", "skills.json"},
    "strings-item-names-skills-quarter1": {"item-names.json", "skills.json"},
    "strings-item-names-skills-quarter2": {"item-names.json", "skills.json"},
    "strings-item-names-skills-3000": {"item-names.json", "skills.json"},
    "strings-item-names-skills-3001": {"item-names.json", "skills.json"},
    "strings-item-names-skills-prefix92": {"item-names.json", "skills.json"},
    "strings-item-names-skills-prefix": {"item-names.json", "skills.json"},
    "strings-item-names-skills-without-modstr5j": {"item-names.json", "skills.json"},
    "strings-item-names-skills-only-modstr5j": {"item-names.json", "skills.json"},
    "strings-modern-consolidated": {"item-names.json"},
    "strings-item-names-skills-slice64-128": {"item-names.json", "skills.json"},
    "strings-item-names-skills-only-modstr5h5j": {"item-names.json", "skills.json"},
    "strings-item-names-skills-conflict-low32": {"item-names.json", "skills.json"},
    "strings-item-names-skills-conflict-high31": {"item-names.json", "skills.json"},
    "strings-item-names-skills-prefix64-renamed": {"item-names.json", "skills.json"},
    "strings-item-names-skills-prefix64-id50000": {"item-names.json", "skills.json"},
    "strings-item-names-skills-ranges": {"item-names.json", "skills.json"},
    "strings-item-names-skills-prefix64-textunique": {"item-names.json", "skills.json"},
    "strings-item-names-skills-prefix64-keyx": {"item-names.json", "skills.json"},
    "strings-modern-rest": {
        "skills.json", "monsters.json", "item-nameaffixes.json",
        "item-runes.json", "levels.json",
    },
    "strings-modern-rest4": {
        "monsters.json", "item-nameaffixes.json", "item-runes.json",
        "levels.json",
    },
    "strings-modern-rest3": {
        "item-nameaffixes.json", "item-runes.json", "levels.json",
    },
}

# Keep all official entries but include only the selected slice of newly added
# entries in the named file.  This isolates count thresholds and bad custom
# entries without changing official D2R 3.3 localization.
STRING_NEW_SLICES = {
    "strings-item-names-skills-half1": {"skills.json": (0, 378)},
    "strings-item-names-skills-half2": {"skills.json": (378, None)},
    "strings-item-names-skills-quarter1": {"skills.json": (0, 189)},
    "strings-item-names-skills-quarter2": {"skills.json": (189, 378)},
    # item-names contributes 2,817 custom entries, so 183/184 skill entries
    # make exact 3,000/3,001 custom-entry boundary probes.
    "strings-item-names-skills-3000": {"skills.json": (0, 183)},
    "strings-item-names-skills-3001": {"skills.json": (0, 184)},
    "strings-item-names-skills-prefix92": {"skills.json": (0, 92)},
    "strings-item-names-skills-slice64-128": {"skills.json": (64, 128)},
    "strings-item-names-skills-prefix64-renamed": {"skills.json": (0, 64)},
    "strings-item-names-skills-prefix64-id50000": {"skills.json": (0, 64)},
    "strings-item-names-skills-prefix64-textunique": {"skills.json": (0, 64)},
    "strings-item-names-skills-prefix64-keyx": {"skills.json": (0, 64)},
}

STRING_NEW_EXCLUDE_KEYS = {
    "strings-item-names-skills-without-modstr5j": {
        "skills.json": {"nez_modstr5j"},
    },
}

STRING_NEW_RANGES = {
    "strings-item-names-skills-conflict-low32": {
        "skills.json": [(0, 32), (63, 64)],
    },
    "strings-item-names-skills-conflict-high31": {
        "skills.json": [(32, 63), (63, 64)],
    },
}

STRING_KEY_RENAMES = {
    "strings-item-names-skills-prefix64-renamed": {
        "skills.json": {"nez_modstr5j": "nezL_ModStr5j"},
    },
    "strings-item-names-skills-prefix64-keyx": {
        "skills.json": {"nez_modstr5j": "x_ModStr5j"},
    },
}

STRING_ID_RENAMES = {
    "strings-item-names-skills-prefix64-id50000": {
        "skills.json": {"nez_modstr5j": 50000},
    },
}

STRING_TEXT_RENAMES = {
    "strings-item-names-skills-prefix64-textunique": {
        "skills.json": {"nez_modstr5j": "Lightning Absorb Unique Test"},
    },
}

STRING_NEW_INCLUDE_KEYS = {
    "strings-item-names-skills-only-modstr5j": {
        "skills.json": {"nez_modstr5j"},
    },
    "strings-item-names-skills-only-modstr5h5j": {
        "skills.json": {"nez_modstr5h", "nez_modstr5j"},
    },
}


def copy_filtered_string_file(
    source: Path,
    target: Path,
    official: Path,
    entry_slice: tuple[int, int | None] | None,
    include_custom_keys: set[str] | None = None,
    exclude_custom_keys: set[str] | None = None,
    entry_ranges: list[tuple[int, int | None]] | None = None,
    key_renames: dict[str, str] | None = None,
    id_renames: dict[str, int] | None = None,
    text_renames: dict[str, str] | None = None,
) -> dict[str, int]:
    source_entries = json.loads(source.read_text(encoding="utf-8-sig"))
    official_entries = json.loads(official.read_text(encoding="utf-8-sig"))
    official_keys = {
        str(entry.get("Key", "")).lower()
        for entry in official_entries
        if str(entry.get("Key", ""))
    }
    custom_entries = [
        entry for entry in source_entries
        if str(entry.get("Key", "")).lower() not in official_keys
    ]
    if entry_ranges is not None:
        selected_custom = [
            entry
            for start, end in entry_ranges
            for entry in custom_entries[start:end]
        ]
    else:
        start, end = entry_slice or (0, None)
        selected_custom = custom_entries[start:end]
    if include_custom_keys is not None:
        selected_custom = [
            entry for entry in selected_custom
            if str(entry.get("Key", "")).lower() in include_custom_keys
        ]
    if exclude_custom_keys:
        selected_custom = [
            entry for entry in selected_custom
            if str(entry.get("Key", "")).lower() not in exclude_custom_keys
        ]
    selected_keys = {
        str(entry.get("Key", "")).lower()
        for entry in selected_custom
    }
    filtered = [
        entry for entry in source_entries
        if str(entry.get("Key", "")).lower() in official_keys | selected_keys
    ]
    if key_renames:
        filtered = [
            ({**entry, "Key": key_renames[str(entry.get("Key", "")).lower()]}
             if str(entry.get("Key", "")).lower() in key_renames else entry)
            for entry in filtered
        ]
    if id_renames:
        filtered = [
            ({**entry, "id": id_renames[str(entry.get("Key", "")).lower()]}
             if str(entry.get("Key", "")).lower() in id_renames else entry)
            for entry in filtered
        ]
    if text_renames:
        rewritten: list[dict] = []
        for entry in filtered:
            replacement = text_renames.get(str(entry.get("Key", "")).lower())
            if replacement is None:
                rewritten.append(entry)
                continue
            rewritten.append({
                field: (replacement if field not in {"id", "Key"} else value)
                for field, value in entry.items()
            })
        filtered = rewritten
    target.write_text(
        json.dumps(filtered, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return {
        "official": len(source_entries) - len(custom_entries),
        "custom_total": len(custom_entries),
        "custom_selected": len(selected_keys),
        "output": len(filtered),
    }


def consolidate_modern_custom_strings(source: Path, target: Path) -> dict[str, int]:
    """Place every modern custom entry into one known localization file."""
    item_names = json.loads((source / "item-names.json").read_text(encoding="utf-8-sig"))
    appended: list[dict] = []
    for path in sorted(source.glob("*.json"), key=lambda item: item.name.lower()):
        if path.name.lower() == "item-names.json":
            continue
        official_path = OFFICIAL_MODERN_STRINGS / path.name
        official_entries = json.loads(official_path.read_text(encoding="utf-8-sig"))
        official_keys = {
            str(entry.get("Key", "")).lower()
            for entry in official_entries
            if str(entry.get("Key", ""))
        }
        entries = json.loads(path.read_text(encoding="utf-8-sig"))
        appended.extend(
            entry for entry in entries
            if str(entry.get("Key", "")).lower() not in official_keys
        )
    merged = item_names + appended
    target.write_text(
        json.dumps(merged, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return {
        "base_item_names_entries": len(item_names),
        "custom_entries_moved_from_other_files": len(appended),
        "output_entries": len(merged),
    }


def excel_tables(directory: Path) -> set[str]:
    return {path.stem.lower() for path in directory.glob("*.txt")}


def parse_inclusive_id_ranges(specification: str) -> set[int]:
    """Parse comma-separated IDs or inclusive ranges such as ``2:67,90``."""
    selected: set[int] = set()
    for part in specification.split(","):
        part = part.strip()
        if not part:
            raise ValueError("empty ID range")
        start_text, separator, end_text = part.partition(":")
        if separator:
            start, end = int(start_text), int(end_text)
            if start < 0 or end < start:
                raise ValueError(f"invalid inclusive ID range: {part!r}")
            selected.update(range(start, end + 1))
        else:
            value = int(start_text)
            if value < 0:
                raise ValueError(f"invalid ID: {part!r}")
            selected.add(value)
    return selected


def keep_built_levels_ids(
    output_path: Path,
    official_path: Path,
    built_ids: set[int],
) -> dict[str, int]:
    """Replace every unselected numeric Levels row with its official row."""
    built_lines = output_path.read_text(encoding="cp1252").splitlines()
    official_lines = official_path.read_text(encoding="cp1252").splitlines()
    if not built_lines or not official_lines or built_lines[0] != official_lines[0]:
        raise ValueError(f"Levels headers differ: {output_path} vs {official_path}")

    header = built_lines[0].split("\t")
    id_index = header.index("Id")

    def row_id(line: str) -> int | None:
        fields = line.split("\t")
        if id_index >= len(fields) or not fields[id_index].isdigit():
            return None
        return int(fields[id_index])

    official_by_id = {
        identifier: line
        for line in official_lines[1:]
        if (identifier := row_id(line)) is not None
    }
    output_lines = [built_lines[0]]
    kept = 0
    restored = 0
    for line in built_lines[1:]:
        identifier = row_id(line)
        if identifier is None or identifier in built_ids:
            output_lines.append(line)
            if identifier is not None:
                kept += 1
        elif identifier in official_by_id:
            output_lines.append(official_by_id[identifier])
            restored += 1
        else:
            output_lines.append(line)
            kept += 1
    output_path.write_text("\n".join(output_lines) + "\n", encoding="cp1252")
    return {"built_rows": kept, "official_rows": restored}


NEZ_LEVELS_MERGED = ROOT / "extracted" / "redecoded" / "levels_merged.txt"
# legacy (1.10) column names used by the redecoded table -> D2R 3.3 names
LEVELS_COLUMN_ALIASES = {
    "monlvl1": "monlvl", "monlvl2": "monlvl(n)", "monlvl3": "monlvl(h)",
    "monlvl1ex": "monlvlex", "monlvl2ex": "monlvlex(n)", "monlvl3ex": "monlvlex(h)",
}


def parse_level_field_specs(specs: list[str]) -> dict[int, set[str]]:
    """Parse repeated ``ID:field1,field2`` arguments (fields case-insensitive)."""
    parsed: dict[int, set[str]] = {}
    for spec in specs:
        id_text, separator, field_text = spec.partition(":")
        if not separator or not id_text.strip().isdigit() or not field_text.strip():
            raise ValueError(f"invalid --levels-nez-fields value: {spec!r}")
        fields = {f.strip().lower() for f in field_text.split(",") if f.strip()}
        parsed.setdefault(int(id_text), set()).update(fields)
    return parsed


def apply_nez_level_fields(
    output_path: Path,
    nez_path: Path,
    field_specs: dict[int, set[str]],
) -> dict[str, int]:
    """Overlay selected Nez (redecoded) cell values onto the given Levels rows.

    The row itself stays whatever the profile produced (built or official);
    only the listed columns take the Nez value.  Used to bisect a crashing
    Levels row column-group by column-group."""
    out_lines = output_path.read_text(encoding="cp1252").splitlines()
    nez_lines = nez_path.read_text(encoding="cp1252").splitlines()
    out_header = out_lines[0].split("\t")
    out_lower = [h.strip().lower() for h in out_header]
    nez_header = nez_lines[0].split("\t")
    nez_lower = [LEVELS_COLUMN_ALIASES.get(h.strip().lower(), h.strip().lower())
                 for h in nez_header]
    out_id = out_lower.index("id")
    nez_id = nez_lower.index("id")
    nez_rows = {}
    for line in nez_lines[1:]:
        cells = line.split("\t")
        if nez_id < len(cells) and cells[nez_id].strip().isdigit():
            nez_rows[int(cells[nez_id])] = cells
    applied = 0
    missing: set[str] = set()
    for i, line in enumerate(out_lines[1:], 1):
        cells = line.split("\t")
        if out_id >= len(cells) or not cells[out_id].strip().isdigit():
            continue
        identifier = int(cells[out_id])
        if identifier not in field_specs:
            continue
        nez_cells = nez_rows.get(identifier)
        if nez_cells is None:
            raise ValueError(f"Levels ID {identifier} is not in {nez_path}")
        for field in field_specs[identifier]:
            if field not in out_lower or field not in nez_lower:
                missing.add(field)
                continue
            src = nez_lower.index(field)
            dst = out_lower.index(field)
            value = nez_cells[src].strip() if src < len(nez_cells) else ""
            while len(cells) <= dst:
                cells.append("")
            cells[dst] = value
            applied += 1
        out_lines[i] = "\t".join(cells)
    if missing:
        raise ValueError(f"unknown Levels fields: {', '.join(sorted(missing))}")
    output_path.write_text("\n".join(out_lines) + "\n", encoding="cp1252")
    return {"nez_fields_applied": applied}


def prepare(
    profile: str,
    include: set[str],
    exclude: set[str],
    skill_custom_count: int | None = None,
    skill_custom_ranges: str | None = None,
    itemstatcost_rows: int | None = None,
    itemstatcost_neutralize_last: bool = False,
    skilldesc_rows: int | None = None,
    skilldesc_neutralize_last: bool = False,
    skilldesc_last_original_fields: str | None = None,
    levels_built_id_ranges: str | None = None,
    levels_nez_fields: list[str] | None = None,
) -> Path:
    if not FULL_BUILD.is_dir():
        raise FileNotFoundError(f"full build is missing: {FULL_BUILD}")

    top_source = FULL_BUILD / "data" / "global" / "excel"
    base_source = top_source / "base"
    available = excel_tables(top_source) | excel_tables(base_source)

    if profile == "full":
        selected = set(available)
    else:
        selected = set(PROFILES[profile])
    content = set(CONTENT_PROFILES.get(profile, ALL_CONTENT))
    if "local" in content:
        # "local" means the whole localization layer; the copy loop below
        # keys on the individual string directories.
        content |= {"strings", "strings-legacy"}
    selected |= {name.lower() for name in include}
    selected -= {name.lower() for name in exclude}

    unknown = selected - available
    if unknown:
        raise ValueError(f"unknown Excel tables: {', '.join(sorted(unknown))}")

    out = TEST_ROOT / profile / "nez" / "nez.mpq"
    resolved = out.resolve()
    if TEST_ROOT.resolve() not in resolved.parents:
        raise ValueError(f"refusing to replace unexpected output: {resolved}")
    if out.exists():
        shutil.rmtree(out)

    out.mkdir(parents=True)
    shutil.copy2(FULL_BUILD / "modinfo.json", out / "modinfo.json")
    data_out = out / "data"
    data_out.mkdir()

    profile_slices = dict(STRING_NEW_SLICES.get(profile, {}))
    profile_ranges = dict(STRING_NEW_RANGES.get(profile, {}))
    if profile == "strings-item-names-skills-prefix":
        if skill_custom_count is None or skill_custom_count < 0:
            raise ValueError("--skill-custom-count must be a non-negative integer")
        profile_slices["skills.json"] = (0, skill_custom_count)
    elif skill_custom_count is not None:
        raise ValueError("--skill-custom-count is only valid with the prefix profile")
    if profile == "strings-item-names-skills-ranges":
        if not skill_custom_ranges:
            raise ValueError("--skill-custom-ranges is required")
        ranges: list[tuple[int, int | None]] = []
        for part in skill_custom_ranges.split(","):
            start_text, separator, end_text = part.strip().partition(":")
            if not separator or not start_text or not end_text:
                raise ValueError(f"invalid custom range: {part!r}")
            start, end = int(start_text), int(end_text)
            if start < 0 or end <= start:
                raise ValueError(f"invalid custom range: {part!r}")
            ranges.append((start, end))
        profile_ranges["skills.json"] = ranges
    elif skill_custom_ranges is not None:
        raise ValueError("--skill-custom-ranges is only valid with the ranges profile")
    if itemstatcost_rows is not None:
        if profile != "g1-itemstatcost":
            raise ValueError("--itemstatcost-rows is only valid with g1-itemstatcost")
        if itemstatcost_rows < 1 or itemstatcost_rows > 511:
            raise ValueError("--itemstatcost-rows must be between 1 and 511")
    if itemstatcost_neutralize_last and itemstatcost_rows is None:
        raise ValueError("--itemstatcost-neutralize-last requires --itemstatcost-rows")
    if skilldesc_rows is not None:
        if "skilldesc" not in selected:
            raise ValueError("--skilldesc-rows requires SkillDesc in the selected tables")
        if skilldesc_rows < 1:
            raise ValueError("--skilldesc-rows must be positive")
    if skilldesc_neutralize_last and skilldesc_rows is None:
        raise ValueError("--skilldesc-neutralize-last requires --skilldesc-rows")
    if skilldesc_last_original_fields is not None and not skilldesc_neutralize_last:
        raise ValueError(
            "--skilldesc-last-original-fields requires --skilldesc-neutralize-last"
        )
    levels_built_ids: set[int] | None = None
    if levels_built_id_ranges is not None:
        if "levels" not in selected:
            raise ValueError("--levels-built-id-ranges requires Levels in selected tables")
        levels_built_ids = parse_inclusive_id_ranges(levels_built_id_ranges)

    string_filters: dict[str, dict[str, int]] = {}
    string_consolidation: dict[str, int] = {}
    for string_directory in ("strings", "strings-legacy"):
        if string_directory not in content:
            continue
        source = FULL_BUILD / "data" / "local" / "lng" / string_directory
        target = data_out / "local" / "lng" / string_directory
        target.parent.mkdir(parents=True, exist_ok=True)
        selected_string_files = STRING_FILE_PROFILES.get(profile)
        if selected_string_files is None:
            shutil.copytree(source, target)
        else:
            target.mkdir()
            for filename in sorted(selected_string_files):
                entry_slice = profile_slices.get(filename)
                include_custom_keys = STRING_NEW_INCLUDE_KEYS.get(profile, {}).get(filename)
                exclude_custom_keys = STRING_NEW_EXCLUDE_KEYS.get(profile, {}).get(filename)
                entry_ranges = profile_ranges.get(filename)
                key_renames = STRING_KEY_RENAMES.get(profile, {}).get(filename)
                id_renames = STRING_ID_RENAMES.get(profile, {}).get(filename)
                text_renames = STRING_TEXT_RENAMES.get(profile, {}).get(filename)
                if (
                    entry_slice is None
                    and include_custom_keys is None
                    and exclude_custom_keys is None
                    and entry_ranges is None
                    and key_renames is None
                    and id_renames is None
                    and text_renames is None
                ):
                    shutil.copy2(source / filename, target / filename)
                else:
                    string_filters[filename] = copy_filtered_string_file(
                        source / filename,
                        target / filename,
                        OFFICIAL_MODERN_STRINGS / filename,
                        entry_slice,
                        include_custom_keys,
                        exclude_custom_keys,
                        entry_ranges,
                        key_renames,
                        id_renames,
                        text_renames,
                    )
            if profile == "strings-modern-consolidated" and string_directory == "strings":
                string_consolidation = consolidate_modern_custom_strings(
                    source,
                    target / "item-names.json",
                )
    if "hd" in content:
        shutil.copytree(FULL_BUILD / "data" / "hd", data_out / "hd")
    else:
        hd_source = FULL_BUILD / "data" / "hd"
        hd_out = data_out / "hd"
        for component in ("character", "global", "items"):
            if f"hd-{component}" not in content:
                continue
            hd_out.mkdir(exist_ok=True)
            shutil.copytree(hd_source / component, hd_out / component)
    if "global" in content:
        global_source = FULL_BUILD / "data" / "global"
        global_out = data_out / "global"
        global_out.mkdir()
        for path in global_source.iterdir():
            if path.name.lower() in {"excel", "dataversionbuild.txt"}:
                continue
            target = global_out / path.name
            if path.is_dir():
                shutil.copytree(path, target)
            else:
                shutil.copy2(path, target)

    global_out = data_out / "global"
    global_out.mkdir(exist_ok=True)
    shutil.copy2(
        FULL_BUILD / "data" / "global" / "DataVersionBuild.txt",
        global_out / "DataVersionBuild.txt",
    )

    excel_out = out / "data" / "global" / "excel"
    (excel_out / "base").mkdir(parents=True)

    copied: dict[str, list[str]] = {"root": [], "base": []}
    levels_filters: dict[str, dict[str, int]] = {}
    for mode, source, target in (
        ("root", top_source, excel_out),
        ("base", base_source, excel_out / "base"),
    ):
        for path in sorted(source.glob("*.txt"), key=lambda item: item.name.lower()):
            if path.stem.lower() not in selected:
                continue
            shutil.copy2(path, target / path.name)
            if path.stem.lower() == "itemstatcost" and itemstatcost_rows is not None:
                output_path = target / path.name
                lines = output_path.read_text(encoding="cp1252").splitlines()
                output_path.write_text(
                    "\n".join(lines[:itemstatcost_rows + 1]) + "\n",
                    encoding="cp1252",
                )
                if itemstatcost_neutralize_last:
                    lines = output_path.read_text(encoding="cp1252").splitlines()
                    header = lines[0].split("\t")
                    previous = lines[-2].split("\t")
                    original = lines[-1].split("\t")
                    stat_index = header.index("Stat")
                    id_index = header.index("*ID") if "*ID" in header else None
                    previous[stat_index] = original[stat_index]
                    if id_index is not None:
                        previous[id_index] = original[id_index]
                    lines[-1] = "\t".join(previous)
                    output_path.write_text("\n".join(lines) + "\n", encoding="cp1252")
            if path.stem.lower() == "skilldesc" and skilldesc_rows is not None:
                output_path = target / path.name
                lines = output_path.read_text(encoding="cp1252").splitlines()
                if skilldesc_rows >= len(lines):
                    raise ValueError(
                        f"--skilldesc-rows {skilldesc_rows} exceeds "
                        f"{len(lines) - 1} rows in {path}"
                    )
                output_path.write_text(
                    "\n".join(lines[:skilldesc_rows + 1]) + "\n",
                    encoding="cp1252",
                )
                if skilldesc_neutralize_last:
                    lines = output_path.read_text(encoding="cp1252").splitlines()
                    header = lines[0].split("\t")
                    previous = lines[-2].split("\t")
                    original = lines[-1].split("\t")
                    key_index = header.index("skilldesc")
                    previous[key_index] = original[key_index]
                    if skilldesc_last_original_fields:
                        for field in skilldesc_last_original_fields.split(","):
                            field = field.strip()
                            if field not in header:
                                raise ValueError(f"unknown SkillDesc field: {field}")
                            field_index = header.index(field)
                            previous[field_index] = original[field_index]
                    lines[-1] = "\t".join(previous)
                    output_path.write_text("\n".join(lines) + "\n", encoding="cp1252")
            if path.stem.lower() == "levels" and levels_built_ids is not None:
                output_path = target / path.name
                official_directory = OFFICIAL_EXCEL
                if mode == "base":
                    official_directory /= "base"
                levels_filters[mode] = keep_built_levels_ids(
                    output_path,
                    official_directory / path.name,
                    levels_built_ids,
                )
            if path.stem.lower() == "levels" and levels_nez_fields:
                output_path = target / path.name
                stats = apply_nez_level_fields(
                    output_path,
                    NEZ_LEVELS_MERGED,
                    parse_level_field_specs(levels_nez_fields),
                )
                levels_filters.setdefault(mode, {}).update(stats)
            copied[mode].append(path.name)

    manifest = {
        "purpose": "D2R 3.3 crash isolation",
        "profile": profile,
        "source": str(FULL_BUILD),
        "included_content": sorted(content),
        "included_string_files": sorted(STRING_FILE_PROFILES.get(profile, ())),
        "string_filters": string_filters,
        "string_consolidation": string_consolidation,
        "skill_custom_count": skill_custom_count,
        "skill_custom_ranges": skill_custom_ranges,
        "itemstatcost_rows": itemstatcost_rows,
        "itemstatcost_neutralize_last": itemstatcost_neutralize_last,
        "skilldesc_rows": skilldesc_rows,
        "skilldesc_neutralize_last": skilldesc_neutralize_last,
        "skilldesc_last_original_fields": skilldesc_last_original_fields,
        "levels_built_id_ranges": levels_built_id_ranges,
        "levels_nez_fields": levels_nez_fields or [],
        "levels_filters": levels_filters,
        "selected_tables": sorted(selected),
        "excluded_tables": sorted(available - selected),
        "copied": copied,
    }
    (out / "diagnostic-profile.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Prepared {profile}: {out}")
    print(f"Excel overrides: root={len(copied['root'])}, base={len(copied['base'])}")
    print("Tables: " + ", ".join(sorted(selected)))
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", choices=(*PROFILES, "full"), default="core")
    parser.add_argument("--include", action="append", default=[])
    parser.add_argument("--exclude", action="append", default=[])
    parser.add_argument("--skill-custom-count", type=int)
    parser.add_argument("--skill-custom-ranges")
    parser.add_argument("--itemstatcost-rows", type=int)
    parser.add_argument("--itemstatcost-neutralize-last", action="store_true")
    parser.add_argument("--skilldesc-rows", type=int)
    parser.add_argument("--skilldesc-neutralize-last", action="store_true")
    parser.add_argument("--skilldesc-last-original-fields")
    parser.add_argument(
        "--levels-built-id-ranges",
        help="keep built Levels rows only for inclusive IDs/ranges (example: 2:67,90)",
    )
    parser.add_argument(
        "--levels-nez-fields",
        action="append",
        default=[],
        help='overlay Nez values for listed columns of one Levels row, e.g. "8:monden,nummon,mon4" (repeatable)',
    )
    args = parser.parse_args()
    prepare(
        args.profile,
        set(args.include),
        set(args.exclude),
        args.skill_custom_count,
        args.skill_custom_ranges,
        args.itemstatcost_rows,
        args.itemstatcost_neutralize_last,
        args.skilldesc_rows,
        args.skilldesc_neutralize_last,
        args.skilldesc_last_original_fields,
        args.levels_built_id_ranges,
        args.levels_nez_fields,
    )


if __name__ == "__main__":
    main()
