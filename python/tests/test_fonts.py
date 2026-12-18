import pytest
from PIL import ImageChops
from PIL import ImageFont

from receipt_printer.core import fonts


@pytest.mark.parametrize("family", fonts.FONT_FAMILIES)
@pytest.mark.parametrize("bold,italic", [(False, False), (True, False), (False, True), (True, True)])
def test_all_bundled_font_variants_load(family, bold, italic):
    path = fonts.get_font_path(family, bold=bold, italic=italic)
    loaded = fonts.load_font(24, bold=bold, italic=italic, family=family)

    assert path.is_file()
    assert isinstance(loaded, ImageFont.FreeTypeFont)
    assert loaded.size == 24


def test_font_family_and_size_validation():
    with pytest.raises(ValueError, match="unknown font family"):
        fonts.load_font(family="comic-sans")

    with pytest.raises(ValueError, match="between 8 and 72"):
        fonts.load_font(7)


def _ink(image):
    return ImageChops.invert(image.convert("L")).getbbox()


def test_indentation_survives_so_slanted_art_keeps_its_slope():
    font = fonts.load_font(11, family="mono")

    assert fonts.word_wrap("    /\n  /\n/", font, 384) == ["    /", "  /", "/"]


def test_indented_line_that_wraps_does_not_add_a_blank_line():
    font = fonts.load_font(24, family="mono")

    lines = fonts.word_wrap("  " + "x" * 40, font, 384)

    assert all(line.strip() for line in lines)
    assert "".join(lines).strip() == "x" * 40


@pytest.mark.parametrize("text", ["_   _", "___ ", "  __"])
def test_lines_of_only_underscores_and_spaces_are_drawn(text):
    font = fonts.load_font(11, family="mono")

    ink = _ink(fonts.render_text(text + "\n|", font).crop((0, 0, 384, 15)))

    start = len(text) - len(text.lstrip())
    assert ink is not None
    assert abs(ink[0] - (fonts.LEFT_MARGIN + font.getlength(" " * start))) <= 1
    assert abs(ink[2] - (fonts.LEFT_MARGIN + font.getlength(text.rstrip()))) <= 1


@pytest.mark.parametrize("render", [fonts.render_text, fonts.render_text_inverse])
def test_last_line_keeps_its_descenders(render):
    font = fonts.load_font(24, family="mono")
    text = "gjpqy|_"
    tall = render(text + "\n ", font)
    last = render(text, font)

    assert last.height >= font.getbbox(text)[3]
    assert ImageChops.difference(last, tall.crop((0, 0, 384, last.height))).getbbox() is None
