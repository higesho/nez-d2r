# -*- coding: utf-8 -*-
"""Integrity checks for ``authoritative_bindec.py`` outputs.

These checks are deliberately independent of the old heuristic layout files.
They prove that every original BIN record was emitted at its exact fixed size,
that every field-table entry has a decoder, and that no unresolved reference or
calculation placeholder leaked into the recovered TXT files.
"""

from __future__ import annotations

import csv
import json
import re
import struct
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EXCEL = ROOT / "extracted" / "data" / "global" / "excel"
OUT = ROOT / "extracted" / "redecoded"

EXPECTED = {
    "uniqueitems": (3459, 332, {"lvl": 2443, "lvl req": 2410}),
    "skills": (897, 572, {"anim": 838, "maxlvl": 739}),
    "monstats": (1404, 424, {"Level": 1095, "Exp": 1003}),
    "runes": (188, 288, {"Rune1": 90, "Rune2": 90}),
    "monequip": (315, 28, {"monster": 314, "item1": 300}),
    "missiles": (945, 420, {"EType": 194, "CelFile": 945}),
    "skilldesc": (661, 288, {"str name": 661, "str long": 661}),
    "itemstatcost": (511, 324, {"Add": 319, "Multiply": 321}),
    "properties": (484, 46, {"stat5": 8, "stat6": 2, "stat7": 2}),
    "states": (255, 60, {"stat": 66, "offsound": 13}),
}

UNRESOLVED = re.compile(r"__(?:calc|tblid|[A-Za-z@]+)_\d+")


def load_txt(name: str) -> list[dict[str, str]]:
    with (OUT / f"{name}.txt").open(
        "r", encoding="cp1252", errors="replace", newline=""
    ) as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def main() -> None:
    reports = {
        entry["table"]: entry
        for entry in json.loads((OUT / "report.json").read_text(encoding="utf-8"))
    }
    failures: list[str] = []

    for name, (expected_count, expected_size, expected_nonblank) in EXPECTED.items():
        raw = (EXCEL / f"{name}.bin").read_bytes()
        count = struct.unpack_from("<I", raw, 0)[0]
        size = (len(raw) - 4) // count
        report = reports.get(name)
        rows = load_txt(name)

        if count != expected_count or size != expected_size:
            failures.append(
                f"{name}: BIN is {count}x{size}, expected {expected_count}x{expected_size}"
            )
        if len(rows) != count:
            failures.append(f"{name}: output rows {len(rows)}, BIN records {count}")
        if not report:
            failures.append(f"{name}: missing report entry")
        else:
            if report["errors"]:
                failures.append(f"{name}: decoder errors: {report['errors']}")
            synthetic = 1 if name in {"skills", "monstats"} else 0
            if report["decoded_columns"] != report["source_fields"] + synthetic:
                failures.append(
                    f"{name}: decoded {report['decoded_columns']} columns for "
                    f"{report['source_fields']} source fields (+{synthetic} synthetic)"
                )

        output_text = (OUT / f"{name}.txt").read_text(
            encoding="cp1252", errors="replace"
        )
        match = UNRESOLVED.search(output_text)
        if match:
            failures.append(f"{name}: unresolved placeholder {match.group(0)}")

        for column, expected in expected_nonblank.items():
            actual = sum(bool(row.get(column, "").strip()) for row in rows)
            if actual != expected:
                failures.append(
                    f"{name}.{column}: {actual} nonblank, expected {expected}"
                )

    # Every fixed-record BIN discovered in the MPQ is now represented in the
    # report (cubemain uses its source-defined custom parser; the others use
    # D2BinFieldStrc directly).  Verify the whole recovered corpus, not just
    # the original ten-table milestone above.
    for name, report in reports.items():
        bin_path = EXCEL / f"{name}.bin"
        output_path = ROOT / report["output"]
        if not bin_path.is_file():
            failures.append(f"{name}: reported BIN does not exist")
            continue
        raw = bin_path.read_bytes()
        count = struct.unpack_from("<I", raw, 0)[0]
        size = (len(raw) - 4) // count
        if count != report["record_count"] or size != report["record_size"]:
            failures.append(
                f"{name}: report {report['record_count']}x{report['record_size']}, "
                f"BIN {count}x{size}"
            )
        if report["errors"]:
            failures.append(f"{name}: decoder errors: {report['errors']}")
        if report["decoded_columns"] <= 0:
            failures.append(f"{name}: no decoded columns")
        if not output_path.is_file():
            failures.append(f"{name}: missing output {output_path}")
            continue
        with output_path.open(
            "r", encoding="cp1252", errors="replace", newline=""
        ) as stream:
            output_rows = list(csv.reader(stream, delimiter="\t"))
        if len(output_rows) - 1 != count:
            failures.append(
                f"{name}: output rows {len(output_rows) - 1}, BIN records {count}"
            )
        output_text = output_path.read_text(encoding="cp1252", errors="replace")
        match = UNRESOLVED.search(output_text)
        if match:
            failures.append(f"{name}: unresolved placeholder {match.group(0)}")

    level_rows = load_txt("levels_merged")
    for column, expected in {"mon11": 45, "nmon11": 45, "umon11": 8}.items():
        actual = sum(bool(row.get(column, "").strip()) for row in level_rows)
        if actual != expected:
            failures.append(
                f"levels_merged.{column}: {actual} nonblank, expected {expected}"
            )

    monpreset_text = (OUT / "monpreset.txt").read_text(
        encoding="cp1252", errors="replace"
    )
    if "nez_monpreset_" in monpreset_text:
        failures.append("monpreset: unresolved place discriminator/id")

    # These two tables are uint32_t arrays in 1.10.  Values above INT32_MAX
    # must remain positive, and their source-only Level labels are implied by
    # array position rather than stored inside each BIN record.
    experience_rows = load_txt("experience")
    if len(experience_rows) != 752:
        failures.append(f"experience: {len(experience_rows)} rows, expected 752")
    else:
        expected_levels = ["MaxLvl"] + [str(level) for level in range(751)]
        actual_levels = [row.get("Level", "") for row in experience_rows]
        if actual_levels != expected_levels:
            failures.append("experience.Level: expected MaxLvl, then 0..750")
        for row in experience_rows[1:]:
            for column, value in row.items():
                if column != "Level" and value.strip() and int(value) < 0:
                    failures.append(f"experience.{column}: negative uint32 value {value}")
                    break

    monlvl_rows = load_txt("monlvl")
    expected_monlvl = [str(level) for level in range(451)]
    if [row.get("Level", "") for row in monlvl_rows] != expected_monlvl:
        failures.append("monlvl.Level: expected 0..450")

    if failures:
        print("FAIL")
        for failure in failures:
            print(" -", failure)
        raise SystemExit(1)

    print(
        f"PASS: {len(reports)} tables, all BIN row counts/sizes match; "
        "no unresolved fields or calc expressions"
    )


if __name__ == "__main__":
    main()
