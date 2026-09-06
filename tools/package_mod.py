"""Zip the built mod for testing on another machine.

RDP is too slow to play through, so the mod travels as a zip and runs locally
on the test box.  The archive holds `nez/nez.mpq/...` so it extracts straight
into D2R's `mods` folder, plus install notes.
"""
import argparse
import json
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build" / "d2r33" / "nez" / "nez.mpq"
DIST = ROOT / "dist"
SEVEN_ZIP = Path(r"C:/Program Files/7-Zip/7z.exe")
DIST_DOCS = ROOT / "dist_docs"

# Bundled read-me text, one per language.  Kept as files rather than string
# literals so the wording can be edited without touching this script.
DOC_FILES = ("README_JA.txt", "README_EN.txt")
# Copied verbatim from docs/ into the zip root (the READMEs refer to them).
EXTRA_DOCS = ("PORTING_NOTES.md", "PORTING_NOTES.en.md", "nez-spoiler.html")


def write_bundled_docs(staging: Path, stamp: str) -> list[str]:
    """Render dist_docs/*.txt into the staging dir, stamped with the build time.

    Written as UTF-8 with BOM and CRLF so Windows Notepad shows the Japanese
    text correctly when the user just double-clicks it out of the zip.
    """
    written = []
    for name in DOC_FILES:
        source = DIST_DOCS / name
        if not source.is_file():
            raise SystemExit(f"missing bundled doc: {source}")
        text = source.read_text(encoding="utf-8").format(stamp=stamp)
        (staging / name).write_text(text, encoding="utf-8-sig", newline="\r\n")
        written.append(name)
    for name in EXTRA_DOCS:
        source = ROOT / "docs" / name
        if not source.is_file():
            raise SystemExit(f"missing bundled doc: {source}")
        shutil.copyfile(source, staging / name)
        written.append(name)
    return written


def find_rclone() -> Path | None:
    found = shutil.which("rclone")
    if found:
        return Path(found)
    packages = Path.home() / "AppData/Local/Microsoft/WinGet/Packages"
    for candidate in sorted(packages.glob("Rclone.Rclone*/rclone*/rclone.exe")):
        return candidate
    return None


def upload(archive: Path, remote: str, make_link: bool) -> None:
    rclone = find_rclone()
    if rclone is None:
        raise SystemExit("rclone not found - install it, then run 'rclone config create gdrive drive'")
    print(f"uploading to {remote} ...")
    subprocess.run([str(rclone), "copy", str(archive), remote, "--progress"], check=True)
    if make_link:
        # Anyone holding this URL can download the archive.
        result = subprocess.run(
            [str(rclone), "link", f"{remote.rstrip('/')}/{archive.name}"],
            check=True, capture_output=True, text=True,
        )
        print("share link:", result.stdout.strip())


def build_stamp() -> str:
    report = BUILD.parent / "build-report.json"
    if report.is_file():
        try:
            data = json.loads(report.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("generated"):
                return str(data["generated"])
        except (json.JSONDecodeError, OSError):
            pass
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(BUILD.stat().st_mtime))


def pack_with_7zip(archive: Path, staging: Path, docs: list[str]) -> bool:
    if not SEVEN_ZIP.is_file():
        return False
    # -mx=5 keeps this near a minute; the payload is mostly already-compressed
    # sprite data, so a higher level buys very little.
    result = subprocess.run(
        [str(SEVEN_ZIP), "a", "-tzip", "-mx=5", "-bso0", "-bsp0", str(archive), "nez", *docs],
        cwd=staging,
    )
    return result.returncode == 0


def pack_with_zipfile(archive: Path, staging: Path) -> None:
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=5) as zf:
        for path in sorted(staging.rglob("*")):
            if path.is_file():
                zf.write(path, path.relative_to(staging).as_posix())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--out", type=Path, default=DIST,
        help="directory for the zip (point it at a synced cloud folder to upload)",
    )
    parser.add_argument("--name", default=None, help="archive name (default nez-mod-<timestamp>.zip)")
    parser.add_argument(
        "--upload", nargs="?", const="gdrive:D2R", default=None, metavar="REMOTE",
        help="upload the zip with rclone (default remote gdrive:D2R)",
    )
    parser.add_argument(
        "--link", action="store_true",
        help="with --upload, also print a share link (anyone with the URL can download)",
    )
    args = parser.parse_args()

    if not BUILD.is_dir():
        raise SystemExit(f"no build at {BUILD} - run tools/build_d2r33.py first")

    stamp = time.strftime("%Y%m%d-%H%M")
    args.out.mkdir(parents=True, exist_ok=True)
    archive = args.out / (args.name or f"nez-mod-{stamp}.zip")
    if archive.exists():
        archive.unlink()

    staging = ROOT / "build" / "package"
    if staging.exists():
        shutil.rmtree(staging)
    (staging / "nez").mkdir(parents=True)
    print(f"staging {BUILD} ...")
    shutil.copytree(BUILD, staging / "nez" / "nez.mpq")
    docs = write_bundled_docs(staging, build_stamp())

    print(f"packing {archive.name} ...")
    started = time.time()
    if not pack_with_7zip(archive, staging, docs):
        pack_with_zipfile(archive, staging)
    shutil.rmtree(staging, ignore_errors=True)

    size = archive.stat().st_size
    print(f"{archive}  ({size / 1e6:.0f} MB, {time.time() - started:.0f}s)")

    if args.upload:
        upload(archive, args.upload, args.link)


if __name__ == "__main__":
    main()
