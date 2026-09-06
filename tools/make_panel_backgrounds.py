"""Redraw the HD inventory and Horadric Cube panel backgrounds for Nez's
grid sizes (inventory 10x6, cube 10x8), from the official sprites.

Inputs : d2r_data/data/data/hd/global/UI/PANEL/{Inventory/Background,
         Horadric_Cube/HoradricCube_BG}.sprite (SpA1, 1162x1507 RGBA)
Outputs: hd_overrides/data/hd/global/ui/PANEL/... (same names, + .lowend),
         previews as PNG in build/panel-previews/

Geometry (HD layout coordinates, see apply_nez_panel_sizes in
build_d2r33.py): cell 98 px; inventory grid 10x6 at (93, 853), equipment
slots moved up 25 px, gold box at y 1451; cube grid 10x8 at (91, 170).
"""
from __future__ import annotations

import struct
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "d2r_data" / "data" / "data" / "hd" / "global" / "UI" / "PANEL"
OUT = ROOT / "hd_overrides" / "data" / "hd" / "global" / "ui" / "PANEL"
PREVIEW = ROOT / "build" / "panel-previews"
CELL = 98


def load_sprite(path: Path) -> tuple[Image.Image, bytes]:
    data = path.read_bytes()
    assert data[:4] == b"SpA1", path
    width, height = struct.unpack_from("<ii", data, 8)
    header = data[:40]
    image = Image.frombytes("RGBA", (width, height), data[40:40 + width * height * 4])
    return image, header


def save_sprite(path: Path, image: Image.Image, header: bytes) -> None:
    header = bytearray(header)
    struct.pack_into("<ii", header, 8, image.width, image.height)
    struct.pack_into("<II", header, 0x20, image.width * image.height * 4, 4)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(bytes(header) + image.tobytes())


def write_both(rel: str, image: Image.Image, header: bytes) -> None:
    save_sprite(OUT / f"{rel}.sprite", image, header)
    low_src = SRC / f"{rel}.lowend.sprite"
    if low_src.is_file():
        low_img, low_header = load_sprite(low_src)
        small = image.resize(low_img.size, Image.LANCZOS) if low_img.size != image.size else image
        save_sprite(OUT / f"{rel}.lowend.sprite", small, low_header)
    PREVIEW.mkdir(parents=True, exist_ok=True)
    image.save(PREVIEW / (rel.replace("/", "_") + ".png"))


def inventory() -> None:
    img, header = load_sprite(SRC / "Inventory" / "Background.sprite")
    out = img.copy()
    shift = 25
    # 1. equipment slots: move the band between the inner top border and the
    #    grid (y 160..885) up by 25 px; refill the freed strip with the stone
    #    texture from just above the grid.
    band = img.crop((60, 160, 1102, 885))
    out.paste(band, (60, 160 - shift))
    filler = img.crop((60, 880, 1102, 885)).resize((1042, shift), Image.NEAREST)
    out.paste(filler, (60, 885 - shift))
    # 2. grid: 6 rows built from the 4 official rows (rows 5-6 repeat 1-2),
    #    with the frame strips above and below, cells starting at y 853.
    top_strip = img.crop((60, 889, 1102, 897))          # frame line above row 1
    rows = [img.crop((60, 897 + CELL * k, 1102, 897 + CELL * (k + 1))) for k in range(4)]
    bottom_strip = img.crop((60, 1289, 1102, 1300))     # frame line below row 4
    y = 853 - top_strip.height
    out.paste(top_strip, (60, y)); y += top_strip.height
    for k in range(6):
        out.paste(rows[k % 4], (60, y)); y += CELL
    out.paste(bottom_strip, (60, y)); y += bottom_strip.height
    # 3. below the grid: plain lower texture, then a squat gold box (the
    #    official box is ~110 px tall; keep its top and bottom 24 px around
    #    a 14 px middle) framing the gold text at y 1451..1499.
    lower = img.crop((60, 1300, 1102, 1310)).resize((1042, 1507 - 40 - y), Image.NEAREST)
    out.paste(lower, (60, y))
    box = img.crop((380, 1305, 785, 1430))
    box_h = box.height
    squat = Image.new("RGBA", (box.width, 62))
    squat.paste(box.crop((0, 0, box.width, 24)), (0, 0))
    squat.paste(box.crop((0, box_h // 2 - 7, box.width, box_h // 2 + 7)), (0, 24))
    squat.paste(box.crop((0, box_h - 24, box.width, box_h)), (0, 38))
    out.paste(squat, (380, 1443), squat)
    write_both("Inventory/Background", out, header)


def nine_slice(src: Image.Image, box: tuple[int, int, int, int], corner: int, size: tuple[int, int]) -> Image.Image:
    """Scale a framed region to `size` keeping its corners crisp."""
    x0, y0, x1, y1 = box
    w, h = size
    piece = src.crop(box)
    pw, ph = piece.size
    out = Image.new("RGBA", size)
    c = corner
    # corners
    out.paste(piece.crop((0, 0, c, c)), (0, 0))
    out.paste(piece.crop((pw - c, 0, pw, c)), (w - c, 0))
    out.paste(piece.crop((0, ph - c, c, ph)), (0, h - c))
    out.paste(piece.crop((pw - c, ph - c, pw, ph)), (w - c, h - c))
    # edges
    out.paste(piece.crop((c, 0, pw - c, c)).resize((w - 2 * c, c)), (c, 0))
    out.paste(piece.crop((c, ph - c, pw - c, ph)).resize((w - 2 * c, c)), (c, h - c))
    out.paste(piece.crop((0, c, c, ph - c)).resize((c, h - 2 * c)), (0, c))
    out.paste(piece.crop((pw - c, c, pw, ph - c)).resize((c, h - 2 * c)), (w - c, c))
    # centre (replaced by tiled cells afterwards)
    out.paste(piece.crop((c, c, pw - c, ph - c)).resize((w - 2 * c, h - 2 * c)), (c, c))
    return out


def cube() -> None:
    img, header = load_sprite(SRC / "Horadric_Cube" / "HoradricCube_BG.sprite")
    out = img.copy()
    # Official framed box: gold frame around the 3x4 cells at (431, 534).
    frame_pad = 26                       # frame width outside the cells
    grid_x, grid_y = 91, 170
    cols, rows = 10, 8
    inner_w, inner_h = cols * CELL, rows * CELL
    box = (431 - frame_pad, 534 - frame_pad, 431 + 3 * CELL + frame_pad, 534 + 4 * CELL + frame_pad)
    framed = nine_slice(img, box, frame_pad + 6, (inner_w + 2 * frame_pad, inner_h + 2 * frame_pad))
    # Tile the official cells (each 98x98 including its gold divider) inside.
    cell_src = [[img.crop((431 + CELL * i, 534 + CELL * j, 431 + CELL * (i + 1), 534 + CELL * (j + 1))) for i in range(3)] for j in range(4)]
    for j in range(rows):
        for i in range(cols):
            framed.paste(cell_src[j % 4][i % 3], (frame_pad + CELL * i, frame_pad + CELL * j))
    # Stone plaque behind the frame: stretch the official plaque texture.
    plaque = img.crop((340, 445, 830, 1145))
    plaque_box = (grid_x - frame_pad - 22, grid_y - frame_pad - 22, grid_x + inner_w + frame_pad + 22, grid_y + inner_h + frame_pad + 22)
    plaque_img = nine_slice(img, (340, 445, 830, 1145), 40, (plaque_box[2] - plaque_box[0], plaque_box[3] - plaque_box[1]))
    out.paste(plaque_img, (plaque_box[0], plaque_box[1]))
    out.paste(framed, (grid_x - frame_pad, grid_y - frame_pad))
    write_both("Horadric_Cube/HoradricCube_BG", out, header)


if __name__ == "__main__":
    inventory()
    cube()
    print("written to", OUT, "previews in", PREVIEW)
