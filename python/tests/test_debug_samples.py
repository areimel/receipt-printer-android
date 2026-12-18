"""The debug, font, and FIGlet test prints that ship as studio samples."""

import importlib.util
import re
from pathlib import Path

import pytest
from PIL import Image, ImageChops

from receipt_printer.core import fonts
from receipt_printer.core.markdown_parser import Divider, FigletBanner, ImageBlock, Paragraph, parse_design
from receipt_printer.core.renderer import TEXT_MARGIN, TOP_PADDING, _line_width, _render_element, render_design

PACKAGE = Path(__file__).resolve().parents[2]
SAMPLES = PACKAGE / "samples"
DESIGNS = ("debug.md", "debug-fonts.md", "debug-figlet.md")


@pytest.fixture(scope="module")
def built_assets():
    spec = importlib.util.spec_from_file_location("make_debug_assets", PACKAGE / "scripts" / "make_debug_assets.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.build_assets()


def _parse(name):
    return parse_design(str(SAMPLES / name))


def _sections(elements):
    """Split what follows the title rule at the dotted dividers."""
    start = next(i for i, element in enumerate(elements) if isinstance(element, Divider)) + 1
    sections = [[]]
    for element in elements[start:]:
        if isinstance(element, Divider):
            sections.append([])
        else:
            sections[-1].append(element)
    return sections


@pytest.mark.parametrize("name", DESIGNS)
def test_no_text_line_wraps(name):
    settings, elements = _parse(name)
    for element in elements:
        if isinstance(element, Paragraph):
            family = element.font_family or settings["font_family"]
            size = element.font_size or settings["font_size"]
            assert _line_width(element.runs, family, size) <= fonts.PRINT_WIDTH - 2 * TEXT_MARGIN, element.text


def test_debug_print_stays_short_and_finds_its_pictures():
    settings, elements = _parse("debug.md")
    pictures = [Path(element.filepath) for element in elements if isinstance(element, ImageBlock)]

    assert all(path.is_file() for path in pictures)
    assert {path.name for path in pictures} == {path.name for path in SAMPLES.glob("debug-*.gif")}
    assert render_design(settings, elements).height <= 1600


def test_debug_print_states_the_settings_it_uses():
    settings, elements = _parse("debug.md")
    footer = elements[-1].text

    assert [int(number) for number in re.findall(r"\d+", footer)] == [
        settings["quality"], settings["energy"], settings["speed"],
    ]


def test_page_frame_reaches_both_print_edges():
    settings, elements = _parse("debug.md")
    frame = render_design(settings, elements[:1]).crop((0, TOP_PADDING, fonts.PRINT_WIDTH, TOP_PADDING + 40))
    ink = ImageChops.invert(frame.convert("L")).getbbox()

    assert (ink[0], ink[1], ink[2]) == (0, 0, fonts.PRINT_WIDTH)


def test_committed_pictures_match_the_generator_and_print_dot_for_dot(built_assets):
    settings, elements = _parse("debug.md")
    blocks = {Path(element.filepath).name: element for element in elements if isinstance(element, ImageBlock)}

    assert set(built_assets) == set(blocks)
    for name, built in built_assets.items():
        assert built.mode == "1" and built.width == fonts.PRINT_WIDTH, name
        with Image.open(SAMPLES / name) as saved:
            assert ImageChops.logical_xor(saved.convert("1", dither=Image.Dither.NONE), built).getbbox() is None, name
        assert ImageChops.logical_xor(_render_element(blocks[name], settings), built).getbbox() is None, name


def test_grey_strips_fade_from_dark_to_paper(built_assets):
    strips = {name: image for name, image in built_assets.items() if name.startswith("debug-grey-")}

    assert len(strips) == 6
    for name, image in strips.items():
        coverage = []
        for left in range(8, 376, 92):
            part = image.crop((left, 0, left + 92, 32)).convert("L")
            coverage.append(part.histogram()[0] / (92 * 32))
        assert coverage == sorted(coverage, reverse=True), (name, coverage)
        assert coverage[0] > 0.6 and coverage[-1] < 0.25, (name, coverage)


def test_font_print_shows_every_family_in_three_sizes():
    _, elements = _parse("debug-fonts.md")
    families = []
    for label, *lines, styles in _sections(elements):
        family = lines[0].font_family
        families.append(family)
        assert label.text.startswith(family) and (label.font_family, label.font_size) == ("sans", 12)
        assert [(line.font_family, line.font_size) for line in lines] == [(family, 16), (family, 24), (family, 36)]
        assert styles.font_family == family
        assert {frozenset({"bold"}), frozenset({"italic"}), frozenset({"bold", "italic"})} <= {
            run.styles for run in styles.runs
        }

    assert tuple(families) == fonts.FONT_FAMILIES


def test_figlet_print_labels_twenty_fonts():
    _, elements = _parse("debug-figlet.md")
    names = []
    for label, banner in _sections(elements):
        assert isinstance(banner, FigletBanner)
        assert label.text == banner.font and (label.font_family, label.font_size) == ("sans", 12)
        names.append(banner.font)

    assert len(names) == len(set(names)) == 20
