from pathlib import Path

from PIL import Image, ImageOps

from receipt_printer.core.markdown_parser import (
    AsciiArt,
    BlockQuote,
    CodeBlock,
    Divider,
    FigletBanner,
    Heading,
    IconRow,
    ImageBlock,
    ListBlock,
    MachineCode,
    Paragraph,
    parse_design,
)
from receipt_printer.core.renderer import image_to_packets, render_design


STYLEGUIDE = Path(__file__).resolve().parents[2] / "samples" / "styleguide.md"


def test_styleguide_exercises_every_document_feature():
    settings, elements = parse_design(str(STYLEGUIDE))
    types = {type(element) for element in elements}
    paragraphs = [element for element in elements if isinstance(element, Paragraph)]
    lists = [element for element in elements if isinstance(element, ListBlock)]

    assert settings["font_family"] == "mono"
    assert {
        FigletBanner, Heading, Paragraph, Divider, ListBlock, CodeBlock,
        BlockQuote, AsciiArt, MachineCode, ImageBlock, IconRow,
    } <= types
    assert {element.style for element in elements if isinstance(element, Divider)} == {
        "single", "double", "dashed", "dotted", "stars",
    }
    assert {(element.ordered, element.task) for element in lists} == {
        (False, False), (True, False), (False, True),
    }
    assert {element.kind for element in elements if isinstance(element, MachineCode)} == {
        "qr", "code128", "datamatrix", "pdf417",
    }
    assert {paragraph.font_family for paragraph in paragraphs if paragraph.font_family} == {
        "sans", "serif", "mono", "pixel",
    }
    assert {paragraph.align for paragraph in paragraphs} == {"left", "center", "right"}
    styles = {style for paragraph in paragraphs for run in paragraph.runs for style in run.styles}
    assert {"bold", "italic", "underline", "strikethrough", "code", "inverse"} <= styles


def test_styleguide_renders_to_target_receipt_length():
    settings, elements = parse_design(str(STYLEGUIDE))
    image = render_design(settings, elements)

    assert image.mode == "1"
    assert image.width == 384
    assert 4872 <= image.height <= 7308
    assert ImageOps.invert(image.convert("L")).getbbox() is not None


def test_styleguide_converts_to_packets():
    settings, elements = parse_design(str(STYLEGUIDE))
    image = render_design(settings, elements)
    packets = image_to_packets(image, settings)

    assert packets and all(packet[:2] == b"\x51\x78" for packet in packets)
    # one raster row packet per image line (the packer may pad one row)
    assert sum(1 for packet in packets if packet[2] == 0xA2) - image.height in (0, 1)
