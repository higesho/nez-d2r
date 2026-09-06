# -*- coding: utf-8 -*-
"""Compare the built Nez data tables with the installed D2R 3.3.93787 data.

This is deliberately a structural audit.  It does not assume that an older
D2R table, another mod, or a decompiled Diablo II 1.10 table is authoritative.
"""

from __future__ import annotations

import csv
import json
import argparse
from collections import Counter
from pathlib import Path


ROOT = Path(r"C:\Project2\nez109")
PURE_ROOT = ROOT / "vanilla" / "D2R-3.3.93787" / "data" / "data"
PURE_EXCEL = PURE_ROOT / "global" / "excel"
MOD_ROOT = ROOT / "build" / "nez" / "nez.mpq" / "data"
MOD_EXCEL = MOD_ROOT / "global" / "excel"


def read_text(path: Path) -> str:
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            pass
    return raw.decode("cp1252", errors="replace")


def load_tsv(path: Path) -> tuple[list[str], list[list[str]]]:
    rows = list(csv.reader(read_text(path).splitlines(), delimiter="\t"))
    if not rows:
        return [], []
    return rows[0], [row for row in rows[1:] if any(cell.strip() for cell in row)]


def file_map(directory: Path, suffix: str) -> dict[str, Path]:
    if not directory.is_dir():
        return {}
    return {p.name.lower(): p for p in directory.iterdir() if p.suffix.lower() == suffix}


def normalized_header(header: list[str]) -> list[str]:
    return [cell.strip().lower() for cell in header]


def table_report(reference_dir: Path) -> list[dict[str, object]]:
    reference = file_map(reference_dir, ".txt")
    mod = file_map(MOD_EXCEL, ".txt")
    result: list[dict[str, object]] = []

    for name in sorted(mod):
        mod_header, mod_rows = load_tsv(mod[name])
        ref_path = reference.get(name)
        ref_header: list[str] = []
        ref_rows: list[list[str]] = []
        if ref_path:
            ref_header, ref_rows = load_tsv(ref_path)

        mh = normalized_header(mod_header)
        rh = normalized_header(ref_header)
        missing = [cell for cell in rh if cell and cell not in mh]
        extra = [cell for cell in mh if cell and cell not in rh]
        duplicate_columns = sorted(
            key for key, count in Counter(cell for cell in mh if cell).items() if count > 1
        )
        short_rows = sum(len(row) < len(mod_header) for row in mod_rows)
        long_rows = sum(len(row) > len(mod_header) for row in mod_rows)

        result.append(
            {
                "file": name,
                "mod_columns": len(mod_header),
                "d2r33_columns": len(ref_header),
                "missing_d2r33_columns": len(missing),
                "extra_legacy_columns": len(extra),
                "duplicate_mod_columns": duplicate_columns,
                "mod_rows": len(mod_rows),
                "d2r33_rows": len(ref_rows),
                "short_rows": short_rows,
                "long_rows": long_rows,
                "missing_sample": missing[:12],
                "extra_sample": extra[:12],
            }
        )
    return result


def string_report(directory: Path) -> dict[str, object]:
    entries: list[tuple[str, int, str]] = []
    for path in sorted(directory.glob("*.json")):
        for entry in json.loads(read_text(path)):
            entries.append((path.name, int(entry["id"]), str(entry["Key"])))
    ids = [entry[1] for entry in entries]
    id_counts = Counter(ids)
    return {
        "files": len(list(directory.glob("*.json"))),
        "entries": len(entries),
        "minimum_id": min(ids) if ids else None,
        "maximum_id": max(ids) if ids else None,
        "ids_at_or_above_300000": sum(value >= 300000 for value in ids),
        "duplicate_id_groups": sum(count > 1 for count in id_counts.values()),
    }


def string_file_differences(reference_dir: Path, mod_dir: Path) -> list[dict[str, object]]:
    result = []
    for mod_path in sorted(mod_dir.glob("*.json")):
        reference_path = reference_dir / mod_path.name
        if not reference_path.is_file():
            result.append({"file": mod_path.name, "reference_missing": True})
            continue
        reference_entries = json.loads(read_text(reference_path))
        mod_entries = json.loads(read_text(mod_path))
        reference = {str(entry["Key"]).lower(): entry for entry in reference_entries}
        mod = {str(entry["Key"]).lower(): entry for entry in mod_entries}
        missing = sorted(reference.keys() - mod.keys())
        added = sorted(mod.keys() - reference.keys())
        id_mismatch = sorted(
            key
            for key in reference.keys() & mod.keys()
            if int(reference[key]["id"]) != int(mod[key]["id"])
        )
        result.append(
            {
                "file": mod_path.name,
                "reference_entries": len(reference_entries),
                "mod_entries": len(mod_entries),
                "missing_reference_keys": len(missing),
                "new_mod_keys": len(added),
                "id_mismatches": len(id_mismatch),
                "missing_sample": missing[:10],
                "id_mismatch_sample": id_mismatch[:10],
            }
        )
    return result


INDEX_TABLES = {
    "itemstatcost.txt": "stat",
    "states.txt": "state",
    "skills.txt": "skill",
    "missiles.txt": "missile",
    "monstats.txt": "id",
    "monstats2.txt": "id",
    "levels.txt": "id",
    "overlay.txt": "overlay",
    "events.txt": "event",
    "monai.txt": "ai",
    "monsounds.txt": "id",
    "skillcalc.txt": "code",
    "lvlprest.txt": "def",
}


def column_values(path: Path, column: str) -> list[str]:
    header, rows = load_tsv(path)
    columns = {name.strip().lower(): index for index, name in enumerate(header)}
    index = columns[column]
    # The legacy "Expansion" divider is not a data record and does not consume
    # an engine index.  Some decompilers preserve it while others omit it.
    rows = [row for row in rows if not row or row[0].strip().lower() != "expansion"]
    return [row[index].strip().lower() if index < len(row) else "" for row in rows]


def alignment_report(reference_dir: Path) -> list[dict[str, object]]:
    reference = file_map(reference_dir, ".txt")
    mod = file_map(MOD_EXCEL, ".txt")
    result = []
    for name, column in INDEX_TABLES.items():
        if name not in reference or name not in mod:
            continue
        expected = column_values(reference[name], column)
        actual = column_values(mod[name], column)
        overlap = min(len(expected), len(actual))
        mismatches = [
            (index, expected[index], actual[index])
            for index in range(overlap)
            if expected[index] != actual[index]
        ]
        prefix = mismatches[0][0] if mismatches else overlap
        result.append(
            {
                "file": name,
                "key": column,
                "reference_rows": len(expected),
                "mod_rows": len(actual),
                "matching_prefix": prefix,
                "mismatches_in_overlap": len(mismatches),
                "sample": mismatches[:8],
            }
        )
    return result


def lower_mapping(mapping: dict[str, object]) -> dict[str, object]:
    return {str(key).lower(): value for key, value in mapping.items()}


def item_mapping(path: Path) -> dict[str, object]:
    result: dict[str, object] = {}
    for record in json.loads(read_text(path)):
        for key, value in record.items():
            result[str(key).lower()] = value
    return result


def mapping_difference(reference: dict[str, object], mod: dict[str, object]) -> dict[str, object]:
    missing = sorted(reference.keys() - mod.keys())
    added = sorted(mod.keys() - reference.keys())
    changed = sorted(key for key in reference.keys() & mod.keys() if reference[key] != mod[key])
    return {
        "reference_entries": len(reference),
        "mod_entries": len(mod),
        "missing_reference_entries": len(missing),
        "new_mod_entries": len(added),
        "changed_shared_entries": len(changed),
        "missing_sample": missing[:15],
        "new_sample": added[:15],
        "changed_sample": changed[:15],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--reference",
        choices=("top", "base"),
        default="base",
        help="3.3 table set to compare against (default: Classic/Expansion base)",
    )
    args = parser.parse_args()
    pure_top = file_map(PURE_EXCEL, ".txt")
    pure_base = file_map(PURE_EXCEL / "base", ".txt")
    mod_top = file_map(MOD_EXCEL, ".txt")
    mod_base = file_map(MOD_EXCEL / "base", ".txt")

    print("D2R 3.3.93787 STRUCTURAL AUDIT")
    print(f"pure top TXT:  {len(pure_top)}")
    print(f"pure base TXT: {len(pure_base)}")
    print(f"mod top TXT:   {len(mod_top)}")
    print(f"mod base TXT:  {len(mod_base)}")
    print(f"DataVersionBuild.txt in mod: {(MOD_ROOT / 'global' / 'DataVersionBuild.txt').is_file()}")
    print()

    reference_dir = PURE_EXCEL if args.reference == "top" else PURE_EXCEL / "base"
    reports = table_report(reference_dir)
    print(f"TABLES WITH STRUCTURAL DIFFERENCES (reference: {args.reference})")
    structurally_different = [
        row
        for row in reports
        if row["missing_d2r33_columns"]
        or row["extra_legacy_columns"]
        or row["duplicate_mod_columns"]
        or row["short_rows"]
        or row["long_rows"]
    ]
    print(f"different tables: {len(structurally_different)}/{len(reports)}")
    print("file\tcols mod/3.3\tmissing\textra\trows mod/3.3\trow width errors")
    for row in reports:
        if (
            row["missing_d2r33_columns"]
            or row["extra_legacy_columns"]
            or row["duplicate_mod_columns"]
            or row["short_rows"]
            or row["long_rows"]
        ):
            print(
                f"{row['file']}\t{row['mod_columns']}/{row['d2r33_columns']}\t"
                f"{row['missing_d2r33_columns']}\t{row['extra_legacy_columns']}\t"
                f"{row['mod_rows']}/{row['d2r33_rows']}\t"
                f"{row['short_rows']} short, {row['long_rows']} long"
            )
            if row["missing_sample"]:
                print("  missing:", ", ".join(row["missing_sample"]))
            if row["extra_sample"]:
                print("  extra:  ", ", ".join(row["extra_sample"]))
            if row["duplicate_mod_columns"]:
                print("  duplicate:", ", ".join(row["duplicate_mod_columns"]))
    print()

    print("POSITIONAL ALIGNMENT FOR INDEX-SENSITIVE TABLES")
    print("file\tkey\tprefix\tmismatches/overlap\trows mod/3.3")
    for row in alignment_report(reference_dir):
        overlap = min(row["reference_rows"], row["mod_rows"])
        print(
            f"{row['file']}\t{row['key']}\t{row['matching_prefix']}\t"
            f"{row['mismatches_in_overlap']}/{overlap}\t"
            f"{row['mod_rows']}/{row['reference_rows']}"
        )
        for index, expected, actual in row["sample"]:
            print(f"  row {index}: 3.3={expected!r}, mod={actual!r}")
    print()

    for label, directory in (
        ("pure strings", PURE_ROOT / "local" / "lng" / "strings"),
        ("pure legacy", PURE_ROOT / "local" / "lng" / "strings-legacy"),
        ("mod strings", MOD_ROOT / "local" / "lng" / "strings"),
        ("mod legacy", MOD_ROOT / "local" / "lng" / "strings-legacy"),
    ):
        print(label + ": " + json.dumps(string_report(directory), ensure_ascii=False))
    print()

    print("STRING FILE REPLACEMENT DIFFERENCES")
    for label, reference_dir, mod_dir in (
        (
            "strings",
            PURE_ROOT / "local" / "lng" / "strings",
            MOD_ROOT / "local" / "lng" / "strings",
        ),
        (
            "strings-legacy",
            PURE_ROOT / "local" / "lng" / "strings-legacy",
            MOD_ROOT / "local" / "lng" / "strings-legacy",
        ),
    ):
        print(label)
        for row in string_file_differences(reference_dir, mod_dir):
            print("  " + json.dumps(row, ensure_ascii=False))
    print()

    pure_monsters = lower_mapping(
        json.loads(read_text(PURE_ROOT / "hd" / "character" / "monsters.json"))
    )
    mod_monsters = lower_mapping(
        json.loads(read_text(MOD_ROOT / "hd" / "character" / "monsters.json"))
    )
    pure_items = item_mapping(PURE_ROOT / "hd" / "items" / "items.json")
    mod_items = item_mapping(MOD_ROOT / "hd" / "items" / "items.json")
    print(
        "HD monsters: "
        + json.dumps(mapping_difference(pure_monsters, mod_monsters), ensure_ascii=False)
    )
    print(
        "HD items: "
        + json.dumps(mapping_difference(pure_items, mod_items), ensure_ascii=False)
    )


if __name__ == "__main__":
    main()
