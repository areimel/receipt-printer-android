"""Pixel font rendering for the thermal printer.

This module provides a small, dependency-light text rendering pipeline
tuned for a 384px-wide, 1-bit (monochrome) thermal printer. The package
ships its own typefaces so a design renders the same way on every host.

Thermal printer convention used throughout this module:
    - Pixel value 0 (black)  = heated element = visible ink
    - Pixel value 1 (white)  = bare paper = not printed

All images returned by this module are Pillow images in mode "1"
(1-bit pixels).
"""

from __future__ import annotations

import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

PRINT_WIDTH = 384
DEFAULT_FONT_SIZE = 24
LEFT_MARGIN = 4
MIN_FONT_SIZE = 8
MAX_FONT_SIZE = 72

FONT_FAMILIES = ("sans", "serif", "mono", "pixel")
_FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"
_FONT_FILES = {
    "sans": {
        (False, False): "DejaVuSans.ttf",
        (True, False): "DejaVuSans-Bold.ttf",
        (False, True): "DejaVuSans-Oblique.ttf",
        (True, True): "DejaVuSans-BoldOblique.ttf",
    },
    "serif": {
        (False, False): "DejaVuSerif.ttf",
        (True, False): "DejaVuSerif-Bold.ttf",
        (False, True): "DejaVuSerif-Italic.ttf",
        (True, True): "DejaVuSerif-BoldItalic.ttf",
    },
    "mono": {
        (False, False): "DejaVuSansMono.ttf",
        (True, False): "DejaVuSansMono-Bold.ttf",
        (False, True): "DejaVuSansMono-Oblique.ttf",
        (True, True): "DejaVuSansMono-BoldOblique.ttf",
    },
    "pixel": {
        (False, False): "Tiny5-Regular.ttf",
        (True, False): "Tiny5-Bold.ttf",
        (False, True): "Tiny5-Italic.ttf",
        (True, True): "Tiny5-BoldItalic.ttf",
    },
}


# ---------------------------------------------------------------------------
# Font loading
# ---------------------------------------------------------------------------


def get_font_path(family: str = "mono", bold: bool = False, italic: bool = False) -> Path:
    """Return the bundled font path for a family and style combination."""
    normalized = family.lower()
    if normalized not in _FONT_FILES:
        choices = ", ".join(FONT_FAMILIES)
        raise ValueError(f"unknown font family {family!r}; choose from: {choices}")
    return _FONT_DIR / _FONT_FILES[normalized][(bold, italic)]


def load_font(
    size: int = DEFAULT_FONT_SIZE,
    bold: bool = False,
    italic: bool = False,
    family: str = "mono",
) -> ImageFont.FreeTypeFont:
    """Load a bundled receipt font with deterministic cross-platform output."""
    if not MIN_FONT_SIZE <= size <= MAX_FONT_SIZE:
        raise ValueError(f"font size must be between {MIN_FONT_SIZE} and {MAX_FONT_SIZE}, got {size}")

    path = get_font_path(family, bold=bold, italic=italic)
    if not path.is_file():
        raise RuntimeError(f"bundled font asset is missing: {path}")
    return ImageFont.truetype(path, size)


# ---------------------------------------------------------------------------
# Measurement helpers
# ---------------------------------------------------------------------------


def _text_width(text: str, font: ImageFont.FreeTypeFont) -> int:
    """Return the pixel width of ``text`` rendered in ``font``."""
    if not text:
        return 0
    bbox = font.getbbox(text)
    return bbox[2] - bbox[0]


def text_width(text: str, font: ImageFont.FreeTypeFont) -> int:
    """Public alias of the ink-width measure that ``word_wrap`` uses to decide what fits."""
    return _text_width(text, font)


def get_char_width(font: ImageFont.FreeTypeFont) -> int:
    """Return the width in pixels of a single character in a monospace font."""
    # Use a wide, common character to measure. Since the font is monospace,
    # any character gives the same advance width.
    return max(1, _text_width("M", font))


def get_chars_per_line(font: ImageFont.FreeTypeFont, max_width: int = PRINT_WIDTH) -> int:
    """Return how many characters fit on one line within ``max_width`` pixels."""
    usable_width = max(1, max_width - LEFT_MARGIN)
    char_width = get_char_width(font)
    return max(1, usable_width // char_width)


def _line_height(font: ImageFont.FreeTypeFont) -> int:
    """Return the pixel height of a single line of text for this font."""
    bbox = font.getbbox("Mgjpqy|")
    height = bbox[3] - bbox[1]
    return max(1, height)


# ---------------------------------------------------------------------------
# Word wrapping
# ---------------------------------------------------------------------------


def word_wrap(text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    """Wrap ``text`` into a list of lines that fit within ``max_width`` pixels.

    Wraps on word (space) boundaries. A single word wider than the
    available width is force-broken character by character so it never
    overflows the print width. Existing newlines in the input are treated
    as hard line breaks, and each line keeps its indentation, which ASCII
    art and FIGlet banners depend on.
    """
    usable_width = max(1, max_width - LEFT_MARGIN)
    lines: list[str] = []

    for paragraph in text.split("\n"):
        if paragraph == "":
            lines.append("")
            continue

        words = paragraph.lstrip(" ").split(" ")
        indent = " " * (len(paragraph) - len(paragraph.lstrip(" ")))
        current = ""

        for word in words:
            candidate = indent + word if current == "" else f"{current} {word}"

            if _text_width(candidate, font) <= usable_width:
                current = candidate
                indent = ""
                continue
            indent = ""

            # candidate doesn't fit. Flush what we have so far (if any).
            if current:
                lines.append(current)
                current = ""

            # Now try to fit `word` on its own line. If it's still too
            # wide, force-break it character by character.
            if _text_width(word, font) <= usable_width:
                current = word
            else:
                chunk = ""
                for ch in word:
                    if _text_width(chunk + ch, font) <= usable_width:
                        chunk += ch
                    else:
                        if chunk:
                            lines.append(chunk)
                        chunk = ch
                current = chunk

        lines.append(current)

    return lines


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------


def _draw_line(draw: ImageDraw.ImageDraw, y: int, line: str, font: ImageFont.FreeTypeFont, fill: int) -> None:
    """Draw one line at the left margin.

    Pillow 13 draws nothing in 1-bit mode for a small line made only of
    underscores and spaces (the top row of many FIGlet fonts), so those
    lines are drawn one stroke at a time.
    """
    if set(line) != {"_", " "}:
        draw.text((LEFT_MARGIN, y), line, font=font, fill=fill)
        return
    for stroke in re.finditer("_+", line):
        x = LEFT_MARGIN + round(font.getlength(line[:stroke.start()]))
        draw.text((x, y), stroke.group(), font=font, fill=fill)


def _render_lines(
    lines: list[str],
    font: ImageFont.FreeTypeFont,
    max_width: int,
    line_spacing: int,
    background: int,
    fill: int,
) -> Image.Image:
    """Shared rendering routine for normal and inverse text rendering."""
    line_height = _line_height(font)
    # A last line with descenders reaches below one line height; give it that room and no more.
    last_line_height = max(line_height, round(font.getbbox(lines[-1].rstrip())[3])) if lines else 1
    total_height = max(0, len(lines) - 1) * (line_height + line_spacing) + last_line_height

    image = Image.new("1", (max_width, total_height), color=background)
    draw = ImageDraw.Draw(image)

    y = 0
    for line in lines:
        _draw_line(draw, y, line, font, fill)
        y += line_height + line_spacing

    return image


def render_text(
    text: str,
    font: ImageFont.FreeTypeFont,
    max_width: int = PRINT_WIDTH,
    line_spacing: int = 2,
) -> Image.Image:
    """Render ``text`` to a 1-bit image: black text on a white background.

    This is the normal rendering mode: white paper (1) with black ink (0)
    for the glyphs, matching thermal printer convention.
    """
    lines = word_wrap(text, font, max_width)
    return _render_lines(
        lines,
        font,
        max_width,
        line_spacing,
        background=1,  # white background
        fill=0,  # black text
    )


def render_text_inverse(
    text: str,
    font: ImageFont.FreeTypeFont,
    max_width: int = PRINT_WIDTH,
    line_spacing: int = 2,
) -> Image.Image:
    """Render ``text`` to a 1-bit image: white text on a black background.

    Used for bold/emphasis (inverse video) rendering, e.g. headers or
    highlighted sections of a receipt.
    """
    lines = word_wrap(text, font, max_width)
    return _render_lines(
        lines,
        font,
        max_width,
        line_spacing,
        background=0,  # black background
        fill=1,  # white text
    )
