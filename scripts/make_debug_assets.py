"""Generate the 1-bit pictures used by samples/debug.md.

Every picture is mode "1", exactly 384 px wide, and fully deterministic
(seeded ``random.Random``, no clock). Run from the repo root::

    uv run python packages/receipt-printer/scripts/make_debug_assets.py [OUTPUT_DIR]
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

from receipt_printer.core.fonts import load_font
from receipt_printer.core.images import dither

WIDTH = 384
BLACK, WHITE = 0, 255
SAMPLES_DIR = Path(__file__).resolve().parent.parent / "samples"

# Grey strips run from dot 8 (text margin) to dot 375, 32 dots tall.
STRIP_X0, STRIP_X1, STRIP_H = 8, 375, 32
STRIP_W = STRIP_X1 - STRIP_X0 + 1
DARKEST = 0.92  # black fraction at the left end of the ramps


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def _canvas(width: int, height: int, color: int = WHITE) -> Image.Image:
    """Return a blank 1-bit picture."""
    return Image.new("1", (width, height), color)


def _label(img: Image.Image, xy: tuple[float, float], text: str, font, anchor: str = "lt") -> None:
    """Draw 1-bit text in black."""
    ImageDraw.Draw(img).text(xy, text, font=font, fill=BLACK, anchor=anchor)


def _ink_bbox(img: Image.Image) -> tuple[int, int, int, int] | None:
    """Bounding box of the black dots, or None for a blank picture."""
    return ImageChops.invert(img.convert("L")).getbbox()


def _glyph(char: str, font) -> Image.Image:
    """One character cropped to its ink, so alignment uses the dots not the advance."""
    sheet = _canvas(80, 80)
    _label(sheet, (20, 20), char, font)
    return sheet.crop(_ink_bbox(sheet))


def _blank_outside_strip(img: Image.Image) -> None:
    """Whiten every column outside dots 8..375."""
    draw = ImageDraw.Draw(img)
    draw.rectangle((0, 0, STRIP_X0 - 1, img.height), fill=WHITE)
    draw.rectangle((STRIP_X1 + 1, 0, img.width, img.height), fill=WHITE)


def _tone(x: float, end: float = 1.0, peak: float = DARKEST) -> float:
    """Wanted black fraction at column x: ``peak`` at the left, falling linearly to 0 at ``end``."""
    u = (x - STRIP_X0) / (STRIP_W - 1) / end
    return max(0.0, peak * (1 - u))


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    """0 below edge0, 1 above edge1, smooth between."""
    t = min(1.0, max(0.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------------------
# Bounds: frames made of real text glyphs
# ---------------------------------------------------------------------------


def _spread(img: Image.Image, glyph: Image.Image, start: int, stop: int, fixed: int, horizontal: bool) -> None:
    """Place copies of ``glyph`` evenly between start and stop (gaps equal, ends included)."""
    size = glyph.width if horizontal else glyph.height
    count = max(1, (stop - start) // (size + 2))
    gap = (stop - start - count * size) / (count + 1)
    for i in range(count):
        pos = start + round(gap * (i + 1) + size * i)
        img.paste(glyph, (pos, fixed) if horizontal else (fixed, pos))


def _glyph_frame(width: int, height: int, font) -> Image.Image:
    """A box drawn with `+`, `-` and `|` whose outer ink touches all four sides of the picture."""
    plus, dash, bar = (_glyph(c, font) for c in "+-|")
    pw, ph = plus.size
    img = _canvas(width, height)
    for x, y in ((0, 0), (width - pw, 0), (0, height - ph), (width - pw, height - ph)):
        img.paste(plus, (x, y))
    for y in (0, height - ph):
        _spread(img, dash, pw, width - pw, y + (ph - dash.height) // 2, True)
    for x in (0, width - pw):
        _spread(img, bar, ph, height - ph, x + (pw - bar.width) // 2, False)
    return img


def _bounds() -> Image.Image:
    """Three stacked frames at inset 0, 4 and 8 dots (nested 4-dot frames blur together)."""
    mono = load_font(12, family="mono")
    tag = load_font(12, bold=True, family="sans")
    small = load_font(11, family="sans")
    outer = _glyph_frame(WIDTH, 64, mono)
    for xy, text, anchor in (((11, 11), "TL", "lt"), ((372, 11), "TR", "rt"),
                             ((11, 52), "BL", "lb"), ((372, 52), "BR", "rb")):
        _label(outer, xy, text, tag, anchor)
    _label(outer, (WIDTH / 2, 32), "print edge: dots 0-383", small, "mm")
    rows = [(outer, 0, 0)]
    for inset, text in ((4, "art margin: 4 dots"), (8, "text margin: 8 dots")):
        frame = _glyph_frame(WIDTH - 2 * inset, 38, mono)
        _label(frame, (frame.width / 2, 19), text, small, "mm")
        rows.append((frame, inset, 0))
    img = _canvas(WIDTH, sum(f.height for f, _, _ in rows) + 5 * (len(rows) - 1))
    y = 0
    for frame, inset, _ in rows:
        img.paste(frame, (inset, y))
        y += frame.height + 5
    return img


# ---------------------------------------------------------------------------
# Ruler and 20 mm box
# ---------------------------------------------------------------------------


def _ruler_row(img: Image.Image, font) -> None:
    """Tick every 8 dots (1 mm), longer at 5 mm, longest and numbered at 10 mm, 2-dot centre mark."""
    draw = ImageDraw.Draw(img)
    top = 13
    for mm in range(49):
        x = min(mm * 8, WIDTH - 1)
        length = 14 if mm % 10 == 0 else 9 if mm % 5 == 0 else 5
        draw.line((x, top, x, top + length - 1), fill=BLACK)
        if mm % 10 == 0:
            _label(img, (x, 0), str(mm), font, "lt" if mm == 0 else "mt")
    draw.rectangle((191, top, 192, top + 23), fill=BLACK)
    _label(img, (198, top + 15), "center 191|192", font, "lt")
    _label(img, (WIDTH, 0), "mm", font, "rt")


def _checker(size: int, cell: int, font, caption: str) -> Image.Image:
    """A checkerboard patch with an outline and a caption underneath."""
    patch = _canvas(size, size + 14)
    px = patch.load()
    for y in range(size):
        for x in range(size):
            if (x // cell + y // cell) % 2 == 0:
                px[x, y] = BLACK
    ImageDraw.Draw(patch).rectangle((0, 0, size - 1, size - 1), outline=BLACK)
    _label(patch, (size / 2, size + 3), caption, font, "mt")
    return patch


def _square_20mm(font) -> Image.Image:
    """Exactly 160x160 dots: outline, centre crosshair, both diagonals, "20 mm" on both axes."""
    box = _canvas(160, 160)
    draw = ImageDraw.Draw(box)
    draw.rectangle((0, 0, 159, 159), outline=BLACK)
    draw.line((80, 0, 80, 159), fill=BLACK)
    draw.line((0, 80, 159, 80), fill=BLACK)
    draw.line((0, 0, 159, 159), fill=BLACK)
    draw.line((0, 159, 159, 0), fill=BLACK)
    text = _canvas(44, 13)
    _label(text, (22, 6), "20 mm", font, "mm")
    box.paste(text, (58, 4))
    box.paste(text.rotate(90, expand=True), (4, 58))
    return box


def _ruler() -> Image.Image:
    """Dot ruler over the full width, with the 20 mm box and checkerboards below."""
    font = load_font(11, family="sans")
    img = _canvas(WIDTH, 44 + 160)
    _ruler_row(img, font)
    img.paste(_square_20mm(font), (8, 44))
    img.paste(_checker(80, 1, font, "1 dot"), (186, 44))
    img.paste(_checker(80, 2, font, "2 dots"), (284, 44))
    _label(img, (186, 144), "1 mm = 8 dots", font)
    _label(img, (186, 160), "box = 160 x 160 dots", font)
    _label(img, (186, 176), "= 20 x 20 mm", font)
    return img


# ---------------------------------------------------------------------------
# Grey strips
# ---------------------------------------------------------------------------


def _strip() -> Image.Image:
    """A blank full-width picture as tall as a strip."""
    return _canvas(WIDTH, STRIP_H)


def _grey_steps() -> Image.Image:
    """11 flat ordered-dither patches, 100% to 0% black, percentages underneath."""
    font = load_font(10, family="sans")
    img = _canvas(WIDTH, STRIP_H + 14)
    pitch = STRIP_W / 11
    for i in range(11):
        percent = 100 - 10 * i
        x0 = STRIP_X0 + round(i * pitch)
        x1 = STRIP_X0 + round((i + 1) * pitch) - 3
        patch = dither(Image.new("L", (x1 - x0 + 1, STRIP_H), round(255 * (1 - percent / 100))), "ordered")
        img.paste(patch, (x0, 0))
        if percent == 0:
            ImageDraw.Draw(img).rectangle((x0, 0, x1, STRIP_H - 1), outline=BLACK)
        _label(img, ((x0 + x1) / 2 + 0.5, STRIP_H + 3), str(percent), font, "mt")
    return img


def _grey_linear() -> Image.Image:
    """Smooth Floyd-Steinberg ramp."""
    row = Image.new("L", (STRIP_W, 1))
    row.putdata([round(255 * (1 - _tone(STRIP_X0 + i))) for i in range(STRIP_W)])
    ramp = dither(row.resize((STRIP_W, STRIP_H), Image.Resampling.NEAREST), "floyd-steinberg")
    img = _strip()
    img.paste(ramp, (STRIP_X0, 0))
    return img


def _grey_dots() -> Image.Image:
    """Staggered halftone grid (12 x 6 dot cells); each dot's radius follows the local tone."""
    img = _strip()
    px = img.load()
    cell_area = 12 * 6
    for row in range(STRIP_H // 6):
        cy = 4.5 + 6 * row
        for col in range(-1, WIDTH // 12 + 1):
            cx = 6.5 + 12 * col + (6 if row % 2 else 0)
            radius = math.sqrt(_tone(cx) * cell_area / math.pi)
            if radius < 0.5:
                continue
            for y in range(max(0, int(cy - radius)), min(STRIP_H, int(cy + radius) + 2)):
                for x in range(max(0, int(cx - radius)), min(WIDTH, int(cx + radius) + 2)):
                    if (x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2 <= radius**2:
                        px[x, y] = BLACK
    _blank_outside_strip(img)
    return img


def _stroke(draw: ImageDraw.ImageDraw, rng: random.Random, xm: float, slope: float, width: int) -> None:
    """One hand-drawn stroke through (xm, mid-height): wobbly, with uneven ends."""
    top, bottom = rng.uniform(0, 2.5), STRIP_H - 1 - rng.uniform(0, 2.5)
    ys = [top + (bottom - top) * i / 4 for i in range(5)]
    pts = [(xm + slope * (y - STRIP_H / 2) + rng.uniform(-0.9, 0.9), y) for y in ys]
    draw.line(pts, fill=BLACK, width=width)


def _ink_per_row(width: int, slope: float) -> float:
    """Black dots one stroke leaves on each pixel row (fitted to what Pillow draws)."""
    return max(1.0, abs(slope)) if width == 1 else width * math.hypot(1, slope)


def _hatch_layer(draw, rng, density, slope: float, x_from: float, x_to: float, wide: bool) -> None:
    """Parallel wobbly strokes whose spacing follows ``density(x)`` (wanted black fraction)."""
    xm = x_from
    while xm < x_to:
        d = density(xm)
        if d < 0.012:
            break
        width = 2 if wide and rng.random() < _smoothstep(0.1, 0.5, d) else 1
        slant = slope * rng.uniform(0.94, 1.06)
        _stroke(draw, rng, xm, slant, width)
        xm += _ink_per_row(width, slant) / d * rng.uniform(0.8, 1.2)


def _grey_hatch() -> Image.Image:
    """Diagonal hachure with spacing widening to the right."""
    img, rng = _strip(), random.Random(11)
    _hatch_layer(ImageDraw.Draw(img), rng, lambda x: _tone(x, peak=0.97), 1.15, STRIP_X0 - 20, STRIP_X1 + 20, True)
    _blank_outside_strip(img)
    return img


def _row_dashes(draw, rng, y: int, density) -> None:
    """One wobbly horizontal pen row broken into dashes; gaps widen as the density falls."""
    x = STRIP_X0 - rng.uniform(0, 20)
    while x < STRIP_X1:
        d = min(density(x) * 4, 0.95)  # rows are 4 dots apart
        if d < 0.02:
            break
        length = rng.uniform(10, 26)
        draw.line((x, y, x + length, y + rng.choice((-1, 0, 0, 1))), fill=BLACK)
        x += length + length * (1 / d - 1) * rng.uniform(0.6, 1.4)


def _grey_crosshatch() -> Image.Image:
    """Hatch layers dropping away left to right: 4, 3, 2, then 1 direction, then bare paper."""
    img, rng = _strip(), random.Random(23)
    draw = ImageDraw.Draw(img)
    end = 0.88
    drops = [STRIP_X0 + STRIP_W * f for f in (0.22, 0.44, 0.66, end)]  # horizontal, vertical, 135, 45
    fade = 40

    def density(layer: int):
        def at(x: float) -> float:
            weights = [1 - _smoothstep(b - fade, b, x) for b in drops]
            total = sum(weights)
            if total < 1e-6:
                return 0.0
            return 1 - (1 - _tone(x, end, 0.85)) ** (weights[layer] / total)
        return at

    for y in range(1, STRIP_H, 4):
        _row_dashes(draw, rng, y + rng.choice((-1, 0, 0, 1)), density(0))
    _hatch_layer(draw, rng, density(1), 0.0, STRIP_X0 - 4, STRIP_X1 + 4, False)
    _hatch_layer(draw, rng, density(2), -1.1, STRIP_X0 - 20, STRIP_X1 + 20, False)
    _hatch_layer(draw, rng, density(3), 1.1, STRIP_X0 - 20, STRIP_X1 + 20, False)
    _blank_outside_strip(img)
    return img


_SPECKS = (  # dots of each stipple mark, relative to its first dot; mostly single dots
    [[(0, 0)]] * 4
    + [[(0, 0), (1, 0)], [(0, 0), (0, 1)], [(0, 0), (1, 1)], [(0, 0), (1, 0), (0, 1)]]
)


def _poisson(rng: random.Random, mean: float) -> int:
    """Poisson-distributed count (Knuth), so stipple marks land independently."""
    limit, count, product = math.exp(-mean), 0, rng.random()
    while product > limit:
        count += 1
        product *= rng.random()
    return count


def _grey_particles() -> Image.Image:
    """Random stipple (dots, dashes, tiny corners) thinning out to nothing."""
    img, rng = _strip(), random.Random(37)
    px = img.load()
    mean_area = sum(len(s) for s in _SPECKS) / len(_SPECKS)
    for x in range(STRIP_X0, STRIP_X1 + 1):
        tone = _tone(x, peak=0.9)
        chance = -math.log(1 - tone) / mean_area  # marks overlap, so ask for more ink
        for y in range(STRIP_H):
            for _ in range(_poisson(rng, chance)):
                for dx, dy in rng.choice(_SPECKS):
                    if x + dx <= STRIP_X1 and y + dy < STRIP_H:
                        px[x + dx, y + dy] = BLACK
    return img


# ---------------------------------------------------------------------------
# Lines and solid
# ---------------------------------------------------------------------------

LINE_WEIGHTS = (1, 2, 3, 4, 6, 8)


def _lines() -> Image.Image:
    """Horizontal lines on the left half, vertical lines on the right, 1-8 dots thick."""
    font = load_font(11, family="sans")
    pitch = 14
    img = _canvas(WIDTH, pitch * len(LINE_WEIGHTS))
    draw = ImageDraw.Draw(img)
    for i, t in enumerate(LINE_WEIGHTS):
        mid = i * pitch + pitch // 2
        _label(img, (STRIP_X0, mid), str(t), font, "lm")
        top = mid - t // 2
        draw.rectangle((24, top, 186, top + t - 1), fill=BLACK)
        x = 208 + i * 30
        draw.rectangle((x, 0, x + t - 1, 68), fill=BLACK)
        _label(img, (x + t / 2, 71), str(t), font, "mt")
    return img


def _solid() -> Image.Image:
    """Full-width black bar: white streaks mean dead or dirty heating dots."""
    return _canvas(WIDTH, 24, BLACK)


# ---------------------------------------------------------------------------
# Entry points
# ---------------------------------------------------------------------------


def build_assets() -> dict[str, Image.Image]:
    """Return every debug picture keyed by its file name."""
    return {
        "debug-bounds.gif": _bounds(),
        "debug-ruler.gif": _ruler(),
        "debug-grey-steps.gif": _grey_steps(),
        "debug-grey-linear.gif": _grey_linear(),
        "debug-grey-dots.gif": _grey_dots(),
        "debug-grey-hatch.gif": _grey_hatch(),
        "debug-grey-crosshatch.gif": _grey_crosshatch(),
        "debug-grey-particles.gif": _grey_particles(),
        "debug-lines.gif": _lines(),
        "debug-solid.gif": _solid(),
    }


def main(argv: list[str] | None = None) -> None:
    """Write the pictures as 1-bit GIFs into samples/ (or the folder given as the argument)."""
    args = sys.argv[1:] if argv is None else argv
    out = Path(args[0]) if args else SAMPLES_DIR
    out.mkdir(parents=True, exist_ok=True)
    for name, image in build_assets().items():
        image.save(out / name, format="GIF")
        print(f"{name}: {image.width}x{image.height}")


if __name__ == "__main__":
    main()
