"""Turn photos and pictures into 1-bit bitmaps the X6h can print.

Thermal printer convention: black is heated (visible), white is bare paper.
Every bitmap returned by :func:`render_photo` and :func:`dither` is Pillow
mode "1"; :func:`load_image` returns an upright mode "L" picture.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import BinaryIO

from PIL import Image, ImageChops, ImageEnhance, ImageOps

PRINT_WIDTH = 384
MIN_WIDTH = 16
DITHER_MODES = ("atkinson", "floyd-steinberg", "ordered", "threshold")
DEFAULT_DITHER = "atkinson"
ROTATIONS = (0, 90, 180, 270)
ALLOWED_FORMATS = ("PNG", "JPEG", "GIF", "WEBP", "BMP")
# Big enough for full-resolution 48-64 MP phone photos, below Pillow's ~89 MP bomb warning.
MAX_SOURCE_PIXELS = 80_000_000
# Tones this light print as bare paper. Pillow's autocontrast can round white down to 254,
# and LANCZOS rings near edges; without the snap, white areas pick up a faint dot tint.
PAPER_WHITE = 250

# Tallest picture render_photo will produce: 32,000 px is about 4 m of paper at 8 dots/mm.
# Checked before resizing, so a sliver-shaped source can't balloon into a huge image.
MAX_OUTPUT_HEIGHT = 32_000

# Rotations are clockwise, the way phone photo editors turn pictures.
_CLOCKWISE = {
    90: Image.Transpose.ROTATE_270,
    180: Image.Transpose.ROTATE_180,
    270: Image.Transpose.ROTATE_90,
}

_BAYER_8 = (
    (0, 32, 8, 40, 2, 34, 10, 42),
    (48, 16, 56, 24, 50, 18, 58, 26),
    (12, 44, 4, 36, 14, 46, 6, 38),
    (60, 28, 52, 20, 62, 30, 54, 22),
    (3, 35, 11, 43, 1, 33, 9, 41),
    (51, 19, 59, 27, 49, 17, 57, 25),
    (15, 47, 7, 39, 13, 45, 5, 37),
    (63, 31, 55, 23, 61, 29, 53, 21),
)


class ImageLoadError(ValueError):
    """Raised when a file can't be used as a printable picture."""


@dataclass(frozen=True)
class PhotoOptions:
    """How to turn a picture into a print: clockwise turn, tone tweaks, width, and dither style."""

    rotate: int = 0
    brightness: float = 0.0
    contrast: float = 0.0
    autocontrast: bool = True
    dither: str = DEFAULT_DITHER
    width: int = PRINT_WIDTH

    def __post_init__(self) -> None:
        if self.rotate not in ROTATIONS:
            raise ValueError(f"rotate must be one of 0, 90, 180, or 270, got {self.rotate!r}")
        for name in ("brightness", "contrast"):
            value = getattr(self, name)
            if not -1.0 <= value <= 1.0:
                raise ValueError(f"{name} must be between -1 and 1, got {value!r}")
        if self.dither not in DITHER_MODES:
            raise ValueError(f"unknown dither style {self.dither!r}; choose from: {', '.join(DITHER_MODES)}")
        if not MIN_WIDTH <= self.width <= PRINT_WIDTH:
            raise ValueError(f"width must be between {MIN_WIDTH} and {PRINT_WIDTH} pixels, got {self.width!r}")


def load_image(source: str | os.PathLike | BinaryIO) -> Image.Image:
    """Open a picture safely and return it upright, flattened onto white, in mode "L".

    Only the formats in ALLOWED_FORMATS are decoded (EPS would run
    Ghostscript), and the pixel count is checked before any pixels load.
    """
    try:
        image = Image.open(source, formats=ALLOWED_FORMATS)
    except Image.UnidentifiedImageError as exc:
        raise ImageLoadError("unsupported image; use PNG, JPEG, GIF, WebP, or BMP") from exc
    except Image.DecompressionBombError as exc:
        raise ImageLoadError(f"image is too large: {exc}") from exc
    width, height = image.size
    if width * height > MAX_SOURCE_PIXELS:
        raise ImageLoadError(
            f"image is too large ({width}x{height}); the limit is {MAX_SOURCE_PIXELS // 1_000_000} megapixels"
        )
    try:
        image.load()
    except OSError as exc:
        raise ImageLoadError(f"could not read image: {exc}") from exc
    image = ImageOps.exif_transpose(image)
    if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
        rgba = image.convert("RGBA")
        image = Image.alpha_composite(Image.new("RGBA", rgba.size, (255, 255, 255, 255)), rgba)
    return image.convert("L")


def render_photo(image: Image.Image, options: PhotoOptions = PhotoOptions()) -> Image.Image:
    """Turn, adjust, scale to ``options.width``, and dither a picture into a mode "1" bitmap."""
    gray = image.convert("L")
    if options.rotate:
        gray = gray.transpose(_CLOCKWISE[options.rotate])
    height = max(1, round(gray.height * options.width / gray.width))
    if height > MAX_OUTPUT_HEIGHT:
        raise ValueError(
            f"picture is too tall to print: {height} px at {options.width} px wide; "
            f"the limit is {MAX_OUTPUT_HEIGHT} px (about 4 m)"
        )
    if options.autocontrast:
        gray = ImageOps.autocontrast(gray, cutoff=1)
    if options.brightness:
        gray = ImageEnhance.Brightness(gray).enhance(1.0 + options.brightness)
    if options.contrast:
        gray = ImageEnhance.Contrast(gray).enhance(1.0 + options.contrast)
    gray = gray.resize((options.width, height), Image.Resampling.LANCZOS)
    gray = gray.point(lambda value: 255 if value >= PAPER_WHITE else value)
    return dither(gray, options.dither)


def dither(gray: Image.Image, mode: str = DEFAULT_DITHER) -> Image.Image:
    """Reduce a grayscale picture to black and white with the named dither style."""
    gray = gray.convert("L")
    if mode == "atkinson":
        return _atkinson(gray)
    if mode == "floyd-steinberg":
        return gray.convert("1", dither=Image.Dither.FLOYDSTEINBERG)
    if mode == "ordered":
        return _ordered(gray)
    if mode == "threshold":
        return gray.point(lambda value: 255 if value >= 128 else 0).convert("1", dither=Image.Dither.NONE)
    raise ValueError(f"unknown dither style {mode!r}; choose from: {', '.join(DITHER_MODES)}")


def _ordered(gray: Image.Image) -> Image.Image:
    """8x8 Bayer dither. Pillow's Dither.ORDERED silently does Floyd-Steinberg for mode "1"."""
    tile = Image.new("L", (8, 8))
    tile.putdata([round((value + 0.5) * 4) for row in _BAYER_8 for value in row])
    strip = Image.new("L", (gray.width, 8))
    for x in range(0, gray.width, 8):
        strip.paste(tile, (x, 0))
    thresholds = Image.new("L", gray.size)
    for y in range(0, gray.height, 8):
        thresholds.paste(strip, (0, y))
    lighter = ImageChops.subtract(gray, thresholds)  # > 0 exactly where the pixel beats its threshold
    return lighter.point(lambda value: 255 if value else 0).convert("1", dither=Image.Dither.NONE)


def _atkinson(gray: Image.Image) -> Image.Image:
    """Atkinson error diffusion: 6/8 of the error spread to six neighbours, for crisp, high-contrast prints."""
    width, height = gray.size
    data = list(gray.tobytes())
    out = bytearray(width * height)
    for y in range(height):
        row = y * width
        has_next_row = y + 1 < height
        for x in range(width):
            i = row + x
            old = data[i]
            if old >= 128:
                out[i] = 255
                diff = old - 255
            else:
                diff = old
            err = diff >> 3 if diff >= 0 else -((-diff) >> 3)
            if err == 0:
                continue
            if x + 1 < width:
                data[i + 1] += err
                if x + 2 < width:
                    data[i + 2] += err
            if has_next_row:
                j = i + width
                if x:
                    data[j - 1] += err
                data[j] += err
                if x + 1 < width:
                    data[j + 1] += err
                if y + 2 < height:
                    data[j + width] += err
    return Image.frombytes("L", (width, height), bytes(out)).convert("1", dither=Image.Dither.NONE)
