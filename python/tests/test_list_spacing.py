import pytest
from PIL import Image, ImageDraw

from receipt_printer.core import fonts
from receipt_printer.core.markdown_parser import parse_body
from receipt_printer.core.renderer import MIN_MARKER_WIDTH, PRINT_WIDTH, TEXT_MARGIN, _render_list

FAMILIES = ["mono", "sans", "serif"]
SIZES = [16, 24, 32]


def _list(source, size=24, family="mono"):
    (element,) = parse_body(source)
    return element, _render_list(element, {"font_size": size, "font_family": family})


def _marker_image(marker, size, family, bold):
    image = Image.new("1", (PRINT_WIDTH, size * 3), 1)
    ImageDraw.Draw(image).text((TEXT_MARGIN, 0), marker, font=fonts.load_font(size, bold=bold, family=family), fill=0)
    return image


def _ink(image, x, top, bottom):
    return any(image.getpixel((x, y)) == 0 for y in range(top, min(bottom, image.height)))


def _text_clearance(image, marker, size, family, bold, top, height):
    """Blank columns between the marker's right ink edge and the first ink that is not marker."""
    reference = _marker_image(marker, size, family, bold)
    bottom = top + height
    marker_cols = [x for x in range(PRINT_WIDTH) if _ink(reference, x, 0, height)]
    text_cols = [x for x in range(PRINT_WIDTH) if any(
        image.getpixel((x, y)) == 0 and reference.getpixel((x, y - top)) != 0
        for y in range(top, min(bottom, image.height)))]
    return min(text_cols) - max(marker_cols) - 1, min(text_cols)


@pytest.mark.parametrize("family", FAMILIES)
@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("checked, marker", [(False, "[ ]"), (True, "[x]")])
def test_task_text_clears_the_checkbox(checked, marker, size, family):
    _, image = _list(f"- [{'x' if checked else ' '}] H\n- [{'x' if checked else ' '}] H", size, family)
    row = (image.height - 5) // 2
    gap, start = _text_clearance(image, marker, size, family, True, 0, row)
    assert gap >= 8
    assert _text_clearance(image, marker, size, family, True, row + 5, row)[1] == start


@pytest.mark.parametrize("family", FAMILIES)
@pytest.mark.parametrize("size", SIZES)
def test_tenth_numbered_item_clears_its_marker_and_items_align(size, family):
    _, image = _list("\n".join(f"{n}. H" for n in range(1, 11)), size, family)
    row = (image.height - 9 * 5) // 10
    starts = set()
    for index in (1, 9, 10):
        gap, start = _text_clearance(image, f"{index}.", size, family, False, (index - 1) * (row + 5), row)
        assert gap >= 8
        starts.add(start)
    assert len(starts) == 1


def test_bullet_text_still_starts_at_the_old_position():
    _, image = _list("- H")
    reference = _marker_image("•", 24, "mono", False)
    start = min(x for x in range(PRINT_WIDTH) if any(
        image.getpixel((x, y)) == 0 and reference.getpixel((x, y)) != 0 for y in range(image.height)))
    assert 46 <= start < 46 + 8
    assert MIN_MARKER_WIDTH == 46


def test_long_task_wraps_inside_the_paper():
    _, image = _list("- [ ] " + "word " * 40)
    assert image.width == PRINT_WIDTH
    assert image.height > 60
    assert max(x for x in range(PRINT_WIDTH) if _ink(image, x, 0, image.height)) < PRINT_WIDTH - 1
