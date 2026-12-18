"""Render parsed receipt elements into monochrome printer bitmaps and packets."""

from __future__ import annotations

import math
import re
from pathlib import Path

import pyfiglet
from PIL import Image, ImageDraw, ImageFont
from pystrich.code128 import Code128Encoder
from pystrich.datamatrix import DataMatrixData, DataMatrixEncoder
from pystrich.exceptions import PyStrichError
from pystrich.pdf417 import PDF417Encoder
from pystrich.qrcode import QRCodeEncoder

from receipt_printer.core import fonts, icons, images
from receipt_printer.core.markdown_parser import (
    DEFAULT_SETTINGS, AsciiArt, BlockQuote, CodeBlock, DesignError, Divider, Element, FigletBanner,
    FontSizeTest, Heading, IconRow, ImageBlock, ListBlock, MachineCode, Paragraph, TextRun,
)
from receipt_printer.core.protocol import (
    BYTES_PER_ROW, DEFAULT_ENERGY, DEFAULT_QUALITY, DEFAULT_SPEED, FINAL_FEED_DOTS,
    cmd_apply_energy, cmd_feed_paper, cmd_raw_scanline, cmd_set_energy,
    cmd_set_quality, cmd_set_speed,
)

PRINT_WIDTH = fonts.PRINT_WIDTH
ELEMENT_SPACING = 8
TOP_PADDING = 80
BOTTOM_PADDING = 80
FIGLET_FONT_SIZE = 11
FIGLET_MIN_FONT_SIZE = 8
CODE_BLOCK_FONT_SIZE = 13
ASCII_ART_FONT_SIZE = 11
TEXT_MARGIN = 8
MIN_MARKER_WIDTH = 46
MARKER_GAP = 12
TEXT_LINE_SPACING = 3
CODE_BLOCK_PADDING = 4
BLOCKQUOTE_MAX_WIDTH = 352
BLOCKQUOTE_BAR_X = 8
BLOCKQUOTE_BAR_WIDTH = 3
HEADING_SIZES = {2: 32, 3: 28, 4: 24, 5: 20, 6: 18}
MAX_CODE_WIDTH = PRINT_WIDTH - 16
CODE_VERTICAL_PADDING = 8
ICON_TEXT_GAP = 8


def _blank_image(width: int, height: int, color: int = 1) -> Image.Image:
    return Image.new("1", (width, max(1, height)), color=color)


def _stack_images(parts: list[Image.Image], spacing: int, top_pad: int, bottom_pad: int) -> Image.Image:
    if not parts:
        return _blank_image(PRINT_WIDTH, top_pad + bottom_pad)
    total_height = top_pad + bottom_pad + sum(image.height for image in parts)
    total_height += spacing * (len(parts) - 1)
    canvas = _blank_image(PRINT_WIDTH, total_height)
    y = top_pad
    for image in parts:
        image = image.convert("1", dither=Image.Dither.NONE)
        if image.width != PRINT_WIDTH:
            fixed = _blank_image(PRINT_WIDTH, image.height)
            fixed.paste(image, ((PRINT_WIDTH - image.width) // 2, 0))
            image = fixed
        canvas.paste(image, (0, y))
        y += image.height + spacing
    return canvas


def _font_for(run: TextRun, family: str, size: int) -> ImageFont.FreeTypeFont:
    styles = run.styles
    return fonts.load_font(
        size,
        bold="bold" in styles,
        italic="italic" in styles,
        family="mono" if "code" in styles else family,
    )


def _run_width(run: TextRun, family: str, size: int) -> int:
    font = _font_for(run, family, size)
    width = round(font.getlength(run.text))
    return width + (4 if "code" in run.styles else 0)


def _line_width(line: list[TextRun], family: str, size: int) -> int:
    return sum(_run_width(run, family, size) for run in line)


def _append_run(line: list[TextRun], run: TextRun) -> None:
    if not run.text:
        return
    if line and line[-1].styles == run.styles:
        line[-1] = TextRun(line[-1].text + run.text, run.styles)
    else:
        line.append(run)


def _trim_line(line: list[TextRun]) -> list[TextRun]:
    while line and line[-1].text.isspace():
        line.pop()
    if line:
        line[-1] = TextRun(line[-1].text.rstrip(), line[-1].styles)
        if not line[-1].text:
            line.pop()
    return line


def _wrap_runs(runs: list[TextRun], family: str, size: int, max_width: int) -> list[list[TextRun]]:
    lines: list[list[TextRun]] = []
    line: list[TextRun] = []

    def flush() -> None:
        nonlocal line
        lines.append(_trim_line(line))
        line = []

    for run in runs:
        for token in re.findall(r"\n|[^\S\n]+|[^\s]+", run.text):
            if token == "\n":
                flush()
                continue
            if token.isspace():
                if line and not line[-1].text.endswith(" "):
                    _append_run(line, TextRun(" ", run.styles))
                continue

            word = TextRun(token, run.styles)
            if _line_width(line, family, size) + _run_width(word, family, size) <= max_width:
                _append_run(line, word)
                continue
            if line:
                flush()
            if _run_width(word, family, size) <= max_width:
                _append_run(line, word)
                continue
            chunk = ""
            for character in token:
                candidate = TextRun(chunk + character, run.styles)
                if chunk and _run_width(candidate, family, size) > max_width:
                    _append_run(line, TextRun(chunk, run.styles))
                    flush()
                    chunk = character
                else:
                    chunk += character
            _append_run(line, TextRun(chunk, run.styles))
    if line or not lines:
        flush()
    return lines


def _draw_run(
    draw: ImageDraw.ImageDraw, run: TextRun, x: int, y: int, line_height: int,
    *, family: str, size: int, inverse: bool = False,
) -> int:
    """Draw one styled run with its top-left at (x, y); return its width."""
    font = _font_for(run, family, size)
    run_width = _run_width(run, family, size)
    code = "code" in run.styles
    effective_inverse = inverse ^ ("inverse" in run.styles)
    run_background = 0 if effective_inverse else 1
    fill = 1 - run_background
    text_x = x + (2 if code else 0)
    if effective_inverse != inverse:
        draw.rectangle((x, y, x + run_width - 1, y + line_height - 1), fill=run_background)
    if code:
        draw.rectangle((x, y, x + run_width - 1, y + line_height - 1), outline=fill, width=1)
    draw.text((text_x, y), run.text, font=font, fill=fill)
    if "underline" in run.styles:
        draw.line((text_x, y + line_height - 2, x + run_width - 1, y + line_height - 2), fill=fill)
    if "strikethrough" in run.styles:
        draw.line((text_x, y + line_height // 2, x + run_width - 1, y + line_height // 2), fill=fill)
    return run_width


def _render_rich_text(
    runs: list[TextRun], *, family: str, size: int, align: str = "left",
    inverse: bool = False, canvas_width: int = PRINT_WIDTH, margin: int = TEXT_MARGIN,
) -> Image.Image:
    content_width = max(1, canvas_width - 2 * margin)
    lines = _wrap_runs(runs or [TextRun("")], family, size, content_width)
    line_heights: list[int] = []
    for line in lines:
        line_heights.append(max((sum(_font_for(run, family, size).getmetrics()) for run in line), default=size) + 2)
    height = sum(line_heights) + TEXT_LINE_SPACING * max(0, len(lines) - 1)
    background = 0 if inverse else 1
    canvas = _blank_image(canvas_width, height, background)
    draw = ImageDraw.Draw(canvas)
    y = 0
    for line, line_height in zip(lines, line_heights):
        width = _line_width(line, family, size)
        if align == "center":
            x = margin + max(0, (content_width - width) // 2)
        elif align == "right":
            x = margin + max(0, content_width - width)
        else:
            x = margin
        for run in line:
            x += _draw_run(draw, run, x, y, line_height, family=family, size=size, inverse=inverse)
        y += line_height + TEXT_LINE_SPACING
    return canvas


def _render_figlet_banner(element: FigletBanner, settings: dict) -> Image.Image:
    font_name = element.font or settings.get("figlet_font", DEFAULT_SETTINGS["figlet_font"])
    try:
        ascii_text = pyfiglet.figlet_format(element.text, font=font_name).rstrip("\n")
    except Exception as exc:
        raise ValueError(f"unknown or unusable FIGlet font {font_name!r}") from exc
    if not ascii_text:
        raise ValueError("FIGlet text rendered empty")
    # Step down until the widest line fits, so wide banners stay on one line; banners that fit keep size 11.
    usable = PRINT_WIDTH - fonts.LEFT_MARGIN
    for size in range(FIGLET_FONT_SIZE, FIGLET_MIN_FONT_SIZE - 1, -1):
        font = fonts.load_font(size, family="mono")
        if all(fonts.text_width(row, font) <= usable for row in ascii_text.split("\n")):
            break
    return fonts.render_text(ascii_text, font, PRINT_WIDTH)


def _render_paragraph(element: Paragraph, settings: dict, canvas_width: int = PRINT_WIDTH) -> Image.Image:
    return _render_rich_text(
        element.runs, family=element.font_family or settings.get("font_family", "mono"),
        size=element.font_size or settings.get("font_size", fonts.DEFAULT_FONT_SIZE),
        align=element.align, inverse=element.inverse, canvas_width=canvas_width,
    )


def _render_heading(element: Heading, settings: dict) -> Image.Image:
    run = TextRun(element.text, frozenset({"bold"}))
    return _render_rich_text(
        [run], family=settings.get("font_family", "mono"),
        size=HEADING_SIZES[element.level], canvas_width=PRINT_WIDTH,
    )


def _render_divider(element: Divider, settings: dict) -> Image.Image:
    height = 18
    image = _blank_image(PRINT_WIDTH, height)
    draw = ImageDraw.Draw(image)
    left, right, middle = 8, PRINT_WIDTH - 9, height // 2
    if element.style == "single":
        draw.line((left, middle, right, middle), fill=0, width=1)
    elif element.style == "double":
        draw.line((left, middle - 2, right, middle - 2), fill=0, width=1)
        draw.line((left, middle + 2, right, middle + 2), fill=0, width=1)
    elif element.style == "dashed":
        for x in range(left, right, 14):
            draw.line((x, middle, min(x + 8, right), middle), fill=0, width=2)
    elif element.style == "dotted":
        for x in range(left, right, 8):
            draw.ellipse((x, middle - 1, x + 2, middle + 1), fill=0)
    elif element.style == "stars":
        star_font = fonts.load_font(16, bold=True, family=settings.get("font_family", "mono"))
        text = "*   *   *"
        width = round(star_font.getlength(text))
        draw.text(((PRINT_WIDTH - width) // 2, 0), text, font=star_font, fill=0)
    return image


def _render_code_block(element: CodeBlock, settings: dict) -> Image.Image:
    font = fonts.load_font(CODE_BLOCK_FONT_SIZE, family="mono")
    text = fonts.render_text(element.text, font, PRINT_WIDTH - 2 * CODE_BLOCK_PADDING - 2)
    canvas = _blank_image(PRINT_WIDTH, text.height + 2 * CODE_BLOCK_PADDING + 2)
    canvas.paste(text, (CODE_BLOCK_PADDING + 1, CODE_BLOCK_PADDING + 1))
    ImageDraw.Draw(canvas).rectangle((0, 0, canvas.width - 1, canvas.height - 1), outline=0)
    return canvas


def _render_blockquote(element: BlockQuote, settings: dict) -> Image.Image:
    font = fonts.load_font(settings.get("font_size", 24), italic=True, family=settings.get("font_family", "mono"))
    text = fonts.render_text(element.text, font, BLOCKQUOTE_MAX_WIDTH)
    canvas = _blank_image(PRINT_WIDTH, text.height)
    canvas.paste(text, (PRINT_WIDTH - BLOCKQUOTE_MAX_WIDTH, 0))
    ImageDraw.Draw(canvas).rectangle(
        (BLOCKQUOTE_BAR_X, 0, BLOCKQUOTE_BAR_X + BLOCKQUOTE_BAR_WIDTH - 1, text.height - 1), fill=0
    )
    return canvas


def _missing_asset_text(kind: str, filepath: str) -> str:
    """Placeholder for a missing file: the file name only, never the server's folders."""
    return f"[missing {kind}: {Path(filepath).name}]"


def _render_ascii_art(element: AsciiArt, settings: dict) -> Image.Image:
    try:
        with open(element.filepath, "r", encoding="utf-8") as file:
            content = file.read().rstrip("\n")
    except OSError:
        content = _missing_asset_text("ascii art", element.filepath)
    return fonts.render_text(content, fonts.load_font(ASCII_ART_FONT_SIZE, family="mono"), PRINT_WIDTH)


def _render_image(element: ImageBlock, settings: dict) -> Image.Image:
    path = Path(element.filepath)
    if not path.is_file():
        placeholder = _missing_asset_text("image", element.filepath)
        return fonts.render_text(placeholder, fonts.load_font(ASCII_ART_FONT_SIZE, family="mono"), PRINT_WIDTH)
    with path.open("rb") as file:
        picture = images.load_image(file)
    options = images.PhotoOptions(width=element.width or PRINT_WIDTH, dither=element.dither or images.DEFAULT_DITHER)
    return images.render_photo(picture, options)


def _render_icon_row(element: IconRow, settings: dict) -> Image.Image:
    cell = icons.cell_width(element.size)
    glyph = icons.render_icon(element.name, element.size, max_width=cell)
    if not any(run.text for run in element.runs):
        canvas = _blank_image(PRINT_WIDTH, glyph.height)
        canvas.paste(glyph, ((PRINT_WIDTH - glyph.width) // 2, 0))
        return canvas
    family = element.font_family or settings.get("font_family", "mono")
    size = element.text_size or settings.get("font_size", fonts.DEFAULT_FONT_SIZE)
    # The text column depends on the icon size only, never on the glyph, so rows line up.
    text_x = TEXT_MARGIN + cell + ICON_TEXT_GAP
    available = PRINT_WIDTH - TEXT_MARGIN - text_x
    # Not _wrap_runs: it collapses the runs of spaces that separate columns.
    while _line_width(element.runs, family, size) > available:
        size -= 1
        if size < fonts.MIN_FONT_SIZE:
            raise ValueError(f"icon text does not fit on one line, even at {fonts.MIN_FONT_SIZE}px")
    text_height = max(sum(_font_for(run, family, size).getmetrics()) for run in element.runs) + 2
    height = max(glyph.height, text_height, icons.row_height(element.size))
    canvas = _blank_image(PRINT_WIDTH, height)
    canvas.paste(glyph, (TEXT_MARGIN + (cell - glyph.width) // 2, (height - glyph.height) // 2))
    draw = ImageDraw.Draw(canvas)
    x, y = text_x, (height - text_height) // 2
    for run in element.runs:
        x += _draw_run(draw, run, x, y, text_height, family=family, size=size)
    return canvas


def _render_font_size_test(element: FontSizeTest, settings: dict) -> Image.Image:
    samples = [
        fonts.render_text(
            f"{size}px: The quick brown fox", fonts.load_font(size, family=settings.get("font_family", "mono")), PRINT_WIDTH
        )
        for size in element.sizes
    ]
    return _stack_images(samples, 6, 0, 0)


def _render_list(element: ListBlock, settings: dict) -> Image.Image:
    item_images: list[Image.Image] = []
    family = settings.get("font_family", "mono")
    size = settings.get("font_size", 24)
    marker_font = fonts.load_font(size, bold=element.task, family=family)
    markers = [
        ("[x]" if item.checked else "[ ]") if element.task else (f"{index}." if element.ordered else "•")
        for index, item in enumerate(element.items, 1)
    ]
    widest = max(marker_font.getlength(marker) for marker in markers)
    marker_width = max(MIN_MARKER_WIDTH, math.ceil(TEXT_MARGIN + widest + MARKER_GAP))
    for item, marker in zip(element.items, markers):
        content = _render_rich_text(item.runs, family=family, size=size, canvas_width=PRINT_WIDTH - marker_width, margin=0)
        row = _blank_image(PRINT_WIDTH, content.height)
        row.paste(content, (marker_width, 0))
        ImageDraw.Draw(row).text((TEXT_MARGIN, 0), marker, font=marker_font, fill=0)
        item_images.append(row)
    return _stack_images(item_images, 5, 0, 0)


def _fit_code_image(base_image: Image.Image, *, maximum_scale: int, minimum_scale: int, label: str) -> int:
    scale = min(maximum_scale, MAX_CODE_WIDTH // base_image.width)
    if scale < minimum_scale:
        raise ValueError(
            f"{label} payload cannot fit the {PRINT_WIDTH}px print width at the minimum scannable module size"
        )
    return scale


def _center_code(image: Image.Image) -> Image.Image:
    image = image.convert("1", dither=Image.Dither.NONE)
    if image.width > MAX_CODE_WIDTH:
        raise ValueError(f"machine-readable code is {image.width}px wide; maximum is {MAX_CODE_WIDTH}px")
    canvas = _blank_image(PRINT_WIDTH, image.height + 2 * CODE_VERTICAL_PADDING)
    canvas.paste(image, ((PRINT_WIDTH - image.width) // 2, CODE_VERTICAL_PADDING))
    return canvas


def _render_machine_code(element: MachineCode, settings: dict) -> Image.Image:
    try:
        if element.kind == "qr":
            encoder = QRCodeEncoder(element.payload, ecl="M")
            scale = _fit_code_image(encoder.get_pilimage(1), maximum_scale=8, minimum_scale=3, label="QR")
            image = encoder.get_pilimage(scale)
        elif element.kind == "code128":
            encoder = Code128Encoder(
                element.payload,
                options={
                    "show_label": False,
                    "height": 96,
                    "quiet_width_multiplier": 10,
                    "bottom_border": 0,
                },
            )
            scale = _fit_code_image(
                encoder.get_pilimage(1), maximum_scale=3, minimum_scale=2, label="Code 128"
            )
            image = encoder.get_pilimage(scale)
        elif element.kind == "datamatrix":
            data = DataMatrixData(element.payload, auto_encoding=True)
            encoder = DataMatrixEncoder(data, quiet_zone=4, symbol_shape="square")
            scale = _fit_code_image(
                encoder.get_pilimage(1), maximum_scale=8, minimum_scale=3, label="Data Matrix"
            )
            image = encoder.get_pilimage(scale)
        elif element.kind == "pdf417":
            encoder = PDF417Encoder(element.payload, ecl=2, quiet_zone=4, row_height=3, columns=3)
            scale = _fit_code_image(
                encoder.get_pilimage(1), maximum_scale=3, minimum_scale=2, label="PDF417"
            )
            image = encoder.get_pilimage(scale)
        else:
            raise ValueError(f"unsupported machine-readable code kind: {element.kind}")
    except (PyStrichError, TypeError, KeyError) as exc:
        raise ValueError(f"failed to encode {element.kind}: {exc}") from exc
    return _center_code(image)


def _render_element(element: Element, settings: dict) -> Image.Image:
    """Render one element; a failure becomes a DesignError on the element's source line."""
    try:
        return _render_by_type(element, settings)
    except DesignError:
        raise
    except (ValueError, OSError) as exc:
        raise DesignError(str(exc), getattr(element, "line", None)) from exc


def _render_by_type(element: Element, settings: dict) -> Image.Image:
    if isinstance(element, FigletBanner): return _render_figlet_banner(element, settings)
    if isinstance(element, Heading): return _render_heading(element, settings)
    if isinstance(element, Paragraph): return _render_paragraph(element, settings)
    if isinstance(element, Divider): return _render_divider(element, settings)
    if isinstance(element, CodeBlock): return _render_code_block(element, settings)
    if isinstance(element, BlockQuote): return _render_blockquote(element, settings)
    if isinstance(element, AsciiArt): return _render_ascii_art(element, settings)
    if isinstance(element, FontSizeTest): return _render_font_size_test(element, settings)
    if isinstance(element, ListBlock): return _render_list(element, settings)
    if isinstance(element, MachineCode): return _render_machine_code(element, settings)
    if isinstance(element, ImageBlock): return _render_image(element, settings)
    if isinstance(element, IconRow): return _render_icon_row(element, settings)
    raise TypeError(f"no renderer for element type {type(element).__name__}")


def render_design(settings: dict, elements: list[Element]) -> Image.Image:
    """Render parsed elements into one 384-pixel-wide 1-bit image."""
    blocks = [_render_element(element, settings) for element in elements]
    return _stack_images(blocks, ELEMENT_SPACING, TOP_PADDING, BOTTOM_PADDING).convert("1")


def pad_for_print(image: Image.Image) -> Image.Image:
    """Give a standalone bitmap, such as a photo, the same top and bottom margins as a design."""
    return _stack_images([image], ELEMENT_SPACING, TOP_PADDING, BOTTOM_PADDING).convert("1")


def image_to_scanlines(image: Image.Image) -> list[bytes]:
    """Convert a bitmap to 48-byte, LSB-first X6h scanlines."""
    if image.mode != "1":
        image = image.convert("1")
    width, height = image.size
    if width != PRINT_WIDTH:
        raise ValueError(f"image width must be {PRINT_WIDTH} pixels, got {width}")
    pixels = image.load()
    scanlines: list[bytes] = []
    for y in range(height):
        row = bytearray(BYTES_PER_ROW)
        for x in range(width):
            if pixels[x, y] == 0:
                row[x // 8] |= 1 << (x % 8)
        scanlines.append(bytes(row))
    return scanlines


def image_to_packets(image: Image.Image, settings: dict) -> list[bytes]:
    """Produce the complete X6h packet sequence for an image."""
    packets = [
        cmd_set_quality(settings.get("quality", DEFAULT_QUALITY)),
        cmd_set_speed(settings.get("speed", DEFAULT_SPEED)),
        cmd_set_energy(settings.get("energy", DEFAULT_ENERGY)),
        cmd_apply_energy(),
        cmd_raw_scanline(bytes(BYTES_PER_ROW)),
    ]
    packets.extend(cmd_raw_scanline(row) for row in image_to_scanlines(image))
    packets.append(cmd_feed_paper(FINAL_FEED_DOTS))
    return packets


def render_to_packets(settings: dict, elements: list[Element]) -> list[bytes]:
    return image_to_packets(render_design(settings, elements), settings)
