"""!icon(name[, size=N, text=N, font=F]): optional text puts a Weather Icons glyph beside one line of text."""

import pytest
from PIL import Image, ImageChops, ImageOps

from receipt_printer.core import fonts, icons
from receipt_printer.core.markdown_parser import DesignError, FigletBanner, IconRow, TextRun, parse_body, parse_document
from receipt_printer.core.renderer import (
    PRINT_WIDTH, TEXT_MARGIN, _render_element, _render_figlet_banner, render_design,
)


def _ink(image):
    return ImageOps.invert(image.convert("L"))


def _columns(image, x0, x1):
    """Ink bounding box of the vertical band x0..x1."""
    return _ink(image.crop((x0, 0, x1, image.height))).getbbox()


def _row(label, name="day-sunny", **options):
    opts = "".join(f", {key}={value}" for key, value in options.items())
    (element,) = parse_body(f"!icon({name}{opts}): {label}")
    return _render_element(element, {"font_family": "mono", "font_size": 24})


def test_names_are_sorted_unprefixed_and_without_api_aliases():
    names = icons.icon_names()

    assert list(names) == sorted(names)
    assert "day-sunny" in names and "moon-alt-full" in names and "moon-new" in names
    assert not any(name.startswith(("wi-", "owm-", "wmo4680-", "yahoo-", "forecast-io-", "wu-")) for name in names)
    assert not any(name.removeprefix("moon-").isdigit() for name in names if name.startswith("moon-"))
    assert len([name for name in names if name.startswith("moon-alt-")]) == 28


def test_render_icon_is_cropped_one_bit_ink():
    image = icons.render_icon("day-sunny", 40)

    assert image.mode == "1"
    assert _ink(image).getbbox() == (0, 0, image.width, image.height)


def test_every_glyph_fits_the_cell_at_every_size():
    for size in (icons.MIN_ICON_SIZE, 40, icons.MAX_ICON_SIZE):
        cell = icons.cell_width(size)
        for name in icons.icon_names():
            assert icons.render_icon(name, size, max_width=cell).width <= cell, (name, size)


def test_a_glyph_wider_than_the_cell_shrinks_crisply():
    cell = icons.cell_width(100)
    wide = icons.render_icon("day-fog", 100)
    fitted = icons.render_icon("day-fog", 100, max_width=cell)

    assert wide.width > cell >= fitted.width
    assert fitted.mode == "1"


@pytest.mark.parametrize("name,size", [("nope", 40), ("day-sunny", 15), ("day-sunny", 161)])
def test_render_icon_rejects_bad_input(name, size):
    with pytest.raises(ValueError):
        icons.render_icon(name, size)


def test_directive_parses_name_options_and_inline_text():
    (row,) = parse_body("!icon(rain, size=64, text=18, font=sans): **High** 53°")

    assert row == IconRow(
        "rain", 64, 18, "sans", [TextRun("High", frozenset({"bold"})), TextRun(" 53°")]
    )
    assert row.line == 1


def test_directive_defaults_and_colon_part_is_optional():
    (bare,) = parse_body("!icon(day-sunny)")
    (empty,) = parse_body("!icon(day-sunny):")

    assert (bare.size, bare.text_size, bare.font_family, bare.runs) == (icons.DEFAULT_ICON_SIZE, None, None, [])
    assert empty.runs == []


def test_spaces_between_columns_are_kept_in_the_runs():
    (row,) = parse_body("!icon(day-sunny): Sun   53/31  Clear")

    assert "".join(run.text for run in row.runs) == "Sun   53/31  Clear"


@pytest.mark.parametrize(
    "directive,expected",
    [
        ("!icon(nope): x", "unknown icon"),
        ("!icon(): x", "name"),
        ("!icon(day-sunny, size=15): x", "icon size"),
        ("!icon(day-sunny, size=161): x", "icon size"),
        ("!icon(day-sunny, size=big): x", "icon size"),
        ("!icon(day-sunny, text=7): x", "font size"),
        ("!icon(day-sunny, font=comic): x", "unknown font family"),
        ("!icon(day-sunny, colour=red): x", "unknown directive option"),
        ("!icon(day-sunny, size): x", "key=value"),
    ],
)
def test_bad_directives_raise_design_errors_with_the_file_line(directive, expected):
    with pytest.raises(DesignError) as caught:
        parse_document(f"---\nquality: 5\n---\n\ntext\n\n{directive}")

    assert caught.value.line == 7
    assert expected in caught.value.message


def test_text_that_cannot_fit_even_at_the_minimum_size_is_a_design_error():
    document = "para\n\n!icon(day-sunny, size=160): " + "W" * 80
    settings, elements = parse_document(document)

    with pytest.raises(DesignError) as caught:
        render_design(settings, elements)

    assert caught.value.line == 3
    assert "one line" in caught.value.message


def test_icon_and_text_sit_on_one_row_at_printer_width():
    image = _row("Sunny")
    cell = icons.cell_width(40)

    assert image.width == PRINT_WIDTH and image.mode == "1"
    assert _columns(image, 0, TEXT_MARGIN) is None
    assert _columns(image, TEXT_MARGIN, TEXT_MARGIN + cell) is not None
    assert _columns(image, TEXT_MARGIN + cell + 8, PRINT_WIDTH) is not None


def test_text_column_depends_on_icon_size_not_glyph():
    starts = set()
    for name in ("day-sunny", "day-fog", "degrees", "moon-alt-full", "snowflake-cold"):
        image = _row("Hello", name)
        box = _columns(image, TEXT_MARGIN + icons.cell_width(40), PRINT_WIDTH)
        starts.add(box[0])
    assert len(starts) == 1


def test_icon_is_vertically_centered_against_the_text_row():
    image = _row("Hi", "day-sunny", size=64, text=18)
    box = _columns(image, 0, TEXT_MARGIN + icons.cell_width(64))

    assert abs((box[1] + box[3]) / 2 - image.height / 2) <= 1


def test_spaces_between_columns_survive_rendering():
    spaced = _row("A   B")
    tight = _row("A B")

    assert ImageChops.difference(spaced, tight).getbbox() is not None
    assert _columns(spaced, 0, PRINT_WIDTH)[2] > _columns(tight, 0, PRINT_WIDTH)[2]


def test_columns_line_up_across_rows():
    rows = [_row(text, name, size=32, text=18) for name, text in (("day-sunny", "Sun  53/31"), ("rain", "Mon  62/42"))]
    cell_end = TEXT_MARGIN + icons.cell_width(32) + 8
    starts = {_columns(row, cell_end, PRINT_WIDTH)[0] for row in rows}

    assert len(starts) == 1


def test_long_text_shrinks_to_fit_on_one_line():
    short = _row("Hi")
    long = _row("Mostly cloudy with a chance of light rain")
    box = _columns(long, 0, PRINT_WIDTH)

    assert box[2] <= PRINT_WIDTH - TEXT_MARGIN
    assert long.height <= short.height + 40


def test_no_text_centers_the_icon_alone():
    (element,) = parse_body("!icon(day-sunny, size=72)")
    image = _render_element(element, {})
    box = _ink(image).getbbox()

    assert abs((box[0] + box[2]) / 2 - PRINT_WIDTH / 2) <= 1


def test_font_defaults_to_the_document_font_family():
    (element,) = parse_body("!icon(day-sunny): Hello")
    in_mono = _render_element(element, {"font_family": "mono", "font_size": 24})
    in_serif = _render_element(element, {"font_family": "serif", "font_size": 24})
    (explicit,) = parse_body("!icon(day-sunny, font=serif): Hello")

    assert ImageChops.difference(in_mono, in_serif).getbbox() is not None
    assert ImageChops.difference(_render_element(explicit, {"font_family": "mono"}), in_serif).getbbox() is None


def test_ansi_shadow_weather_banner_fits_on_one_line():
    banner = FigletBanner("WEATHER", "ansi_shadow")
    image = _render_figlet_banner(banner, {})
    import pyfiglet

    rows = len(pyfiglet.figlet_format("WEATHER", font="ansi_shadow").rstrip("\n").split("\n"))
    line_height = fonts._line_height(fonts.load_font(10, family="mono"))

    assert _columns(image, 0, PRINT_WIDTH)[2] <= PRINT_WIDTH
    assert image.height == rows * line_height + (rows - 1) * 2


def test_a_banner_that_already_fits_is_unchanged():
    import pyfiglet

    banner = FigletBanner("HI", "banner")
    text = pyfiglet.figlet_format("HI", font="banner").rstrip("\n")
    expected = fonts.render_text(text, fonts.load_font(11, family="mono"), PRINT_WIDTH)

    assert ImageChops.difference(_render_figlet_banner(banner, {}), expected).getbbox() is None


def test_default_banner_font_is_ansi_shadow():
    from receipt_printer.core.markdown_parser import DEFAULT_SETTINGS

    assert DEFAULT_SETTINGS["figlet_font"] == "ansi_shadow"
    assert ImageChops.difference(
        _render_figlet_banner(FigletBanner("TODO"), {}),
        _render_figlet_banner(FigletBanner("TODO", "ansi_shadow"), {}),
    ).getbbox() is None


def test_rows_with_different_icons_have_equal_height():
    heights = set()
    for name in ("day-sunny", "cloudy", "sprinkle", "snow", "sleet", "thunderstorm", "fog"):
        settings, elements = parse_document(f"!icon({name}, size=26, text=18): Sun")
        heights.add(render_design(settings, elements).height)
    assert len(heights) == 1
