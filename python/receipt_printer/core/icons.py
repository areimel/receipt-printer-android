"""Weather Icons (SIL OFL 1.1) as tightly cropped 1-bit bitmaps.

Thermal printer convention as everywhere: ink is 0 (black), paper is 1 (white).
"""

from __future__ import annotations

import functools
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

MIN_ICON_SIZE = 16
MAX_ICON_SIZE = 160
DEFAULT_ICON_SIZE = 40
# The widest glyph in the pack is about 1.53 times its font size; the cell is a bit narrower,
# so only a handful of glyphs (the fog and wind ones) are shrunk to fit it.
CELL_RATIO = 1.45
# Rows reserve this much height, so a list of different icons keeps an even rhythm.
ROW_RATIO = 1.2

_ICON_DIR = Path(__file__).resolve().parent.parent / "assets" / "icons"
_FONT_FILE = "weathericons-regular.ttf"
_NAMES_FILE = "weathericons.json"


@functools.lru_cache(maxsize=1)
def _codepoints() -> dict[str, int]:
    with (_ICON_DIR / _NAMES_FILE).open(encoding="utf-8") as file:
        return json.load(file)


def icon_names() -> tuple[str, ...]:
    """Every icon name, sorted, without the ``wi-`` prefix."""
    return tuple(sorted(_codepoints()))


def cell_width(size: int) -> int:
    """Width of the column an icon of this font size is centered in."""
    return round(CELL_RATIO * size)


def row_height(size: int) -> int:
    """Least height of a row holding an icon of this font size."""
    return round(ROW_RATIO * size)


@functools.lru_cache(maxsize=64)
def _load_font(size: int) -> ImageFont.FreeTypeFont:
    path = _ICON_DIR / _FONT_FILE
    if not path.is_file():
        raise RuntimeError(f"bundled icon font is missing: {path}")
    return ImageFont.truetype(path, size)


def _draw_glyph(character: str, size: int) -> Image.Image:
    font = _load_font(size)
    canvas = Image.new("1", (size * 3, size * 3), 1)
    ImageDraw.Draw(canvas).text((size, size), character, font=font, fill=0)
    box = ImageOps.invert(canvas.convert("L")).getbbox()
    if box is None:
        raise RuntimeError("icon glyph rendered empty")
    return canvas.crop(box)


def render_icon(name: str, size: int = DEFAULT_ICON_SIZE, max_width: int | None = None) -> Image.Image:
    """Render one icon as a cropped 1-bit image.

    ``size`` is the icon font size in pixels. A glyph wider than ``max_width`` is drawn at a
    smaller font size until it fits, so it stays crisp instead of being scaled.
    """
    codepoint = _codepoints().get(name)
    if codepoint is None:
        raise ValueError(f"unknown icon {name!r}; run icon_names() for the list")
    if not MIN_ICON_SIZE <= size <= MAX_ICON_SIZE:
        raise ValueError(f"icon size must be between {MIN_ICON_SIZE} and {MAX_ICON_SIZE}, got {size}")
    image = _draw_glyph(chr(codepoint), size)
    while max_width is not None and image.width > max_width and size > 1:
        size -= 1
        image = _draw_glyph(chr(codepoint), size)
    return image
