# -*- coding: utf-8 -*-
"""Flag unresolved and internally contradictory legacy BIN layout guesses."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path


ROOT = Path(r"C:\Project2\nez109")
LAYOUTS = ROOT / "tools" / "layouts"
BUILD_EXCEL = ROOT / "build" / "nez" / "nez.mpq" / "data" / "global" / "excel"
DECOMPILED = ROOT / "extracted" / "decompiled"
DECOY_EXCEL = ROOT / "extracted" / "data" / "global" / "excel"
DECOY_ONLY = {"experience", "monlvl", "monpreset", "inventory", "automap"}
SPECIALIZED = {"treasureclassex", "cubemain"}


def signature(spec: dict[str, object]) -> tuple[object, ...] | None:
    kind = spec.get("type")
    if kind in (None, "MISS", "EMPTY"):
        return None
    return kind, spec.get("off"), spec.get("bit"), spec.get("blobfile")


def data_row_count(path: Path) -> int:
    if not path.is_file():
        return 0
    with path.open("r", encoding="cp1252", errors="replace") as stream:
        return max(sum(1 for _ in stream) - 1, 0)


def main() -> None:
    reports = []
    for path in sorted(LAYOUTS.glob("*.json")):
        layout = json.loads(path.read_text(encoding="utf-8"))
        unresolved = [
            name for name, spec in layout.items() if spec.get("type") in ("MISS", "EMPTY")
        ]
        low_score = [
            name
            for name, spec in layout.items()
            if isinstance(spec.get("score"), (int, float)) and float(spec["score"]) < 0.8
        ]
        by_signature: dict[tuple[object, ...], list[str]] = defaultdict(list)
        for name, spec in layout.items():
            sig = signature(spec)
            if sig is not None:
                by_signature[sig].append(name)
        aliases = [
            (sig, names)
            for sig, names in by_signature.items()
            if len(names) > 1
        ]
        reports.append(
            {
                "file": path.stem,
                "columns": len(layout),
                "unresolved": unresolved,
                "low_score": low_score,
                "aliases": aliases,
                "shipped_from_layout": (
                    (BUILD_EXCEL / (path.stem + ".txt")).is_file()
                    and path.stem not in DECOY_ONLY
                    and path.stem not in SPECIALIZED
                ),
                "decompiled_rows": data_row_count(DECOMPILED / (path.stem + ".txt")),
                "decoy_rows": data_row_count(DECOY_EXCEL / (path.stem + ".txt")),
            }
        )

    shipped = [report for report in reports if report["shipped_from_layout"]]

    print("LEGACY BIN DECOMPILER LAYOUT AUDIT")
    print(f"layout files: {len(reports)}")
    print(
        "tables with unresolved fields: "
        + str(sum(bool(report["unresolved"]) for report in reports))
    )
    print(
        "tables with low-confidence fields: "
        + str(sum(bool(report["low_score"]) for report in reports))
    )
    print(
        "tables with exact storage aliases: "
        + str(sum(bool(report["aliases"]) for report in reports))
    )
    print(f"layout-derived tables shipped in current mod: {len(shipped)}")
    print(
        "shipped tables with unresolved fields: "
        + str(sum(bool(report["unresolved"]) for report in shipped))
    )
    print(
        "shipped tables with low-confidence fields: "
        + str(sum(bool(report["low_score"]) for report in shipped))
    )
    print(
        "shipped tables with exact storage aliases: "
        + str(sum(bool(report["aliases"]) for report in shipped))
    )
    print()

    print("SHIPPED TABLES WITH MOD-ONLY ROWS AND UNRESOLVED FIELDS")
    for report in shipped:
        extra_rows = max(report["decompiled_rows"] - report["decoy_rows"], 0)
        if extra_rows and report["unresolved"]:
            print(
                f"{report['file']}: extra_rows={extra_rows}, "
                f"unresolved={', '.join(report['unresolved'][:16])}"
            )
    print()

    print("UNRESOLVED / LOW-CONFIDENCE")
    for report in shipped:
        if report["unresolved"] or report["low_score"]:
            print(
                f"{report['file']}: unresolved={len(report['unresolved'])}, "
                f"low_score={len(report['low_score'])}"
            )
            if report["unresolved"]:
                print("  unresolved:", ", ".join(report["unresolved"][:20]))
            if report["low_score"]:
                print("  low score:", ", ".join(report["low_score"][:20]))
    print()

    print("EXACT STORAGE ALIASES")
    for report in shipped:
        if not report["aliases"]:
            continue
        print(report["file"] + ":")
        for signature_value, names in report["aliases"][:15]:
            print(f"  {signature_value}: {', '.join(names)}")


if __name__ == "__main__":
    main()
