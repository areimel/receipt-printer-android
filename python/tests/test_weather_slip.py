import copy
import json
import random
import re
from pathlib import Path

import pytest
from receipt_printer.core.markdown_parser import parse_document
from receipt_printer.core import icons, renderer
from receipt_printer.core.markdown_parser import IconRow
from receipt_printer.core.renderer import render_design

from receipt_weather import slip as slip_module
from receipt_weather.forecast import ForecastError, parse
from receipt_weather.slip import build_slip, outlook_row

FORECAST = parse(json.loads((Path(__file__).parent / "weather_fixture.json").read_text()))


RAW = json.loads((Path(__file__).parent / "weather_fixture.json").read_text())


def fixture(**changes):
    """Parse a copy of the fixture; ``changes`` maps "section.key" to a value."""
    data = copy.deepcopy(RAW)
    for path, value in changes.items():
        section, key = path.split(".")
        data[section][key] = value
    return parse(data)


def slip(forecast=FORECAST, place="Philadelphia, PA"):
    return build_slip(forecast, place, rng=random.Random(1))


def render(markdown, asset_roots=None):
    settings, elements = parse_document(markdown, asset_roots=asset_roots)
    return elements, render_design(settings, elements)


def test_slip_content():
    md = slip()
    for text in ("figlet_font: ansi_shadow", "# WEATHER", "Sat Dec 12", "Philadelphia, PA",
                 "**41°F**", "size=72, text=56", "## Partly cloudy", "High 44°, low 31°",
                 "Wind chill 36°", "Rain 20%, wind 9 mph", "Gusts up to 17 mph",
                 "Sunrise 7:12, sunset 4:35", "### Do I need a jacket?"):
        assert text in md
    assert "Feels like" not in md
    assert re.search(r"!icon\(moon-alt-[a-z0-9-]+, size=32, text=20\): [A-Z][a-z ]+, \d+% lit", md)
    rows = [line for line in md.splitlines() if "size=24" in line]
    assert len(rows) == 7 and rows[0].startswith("!icon(day-cloudy,") and "Sat" in rows[0]
    assert md.count("\n---\n") == 4  # frontmatter close + three dividers


def test_night_uses_night_icon():
    md = slip(fixture(**{"current.is_day": 0, "current.weather_code": 0}))
    assert "!icon(night-clear, size=72" in md
    assert "!icon(day-sunny, size=72" not in slip(fixture(**{"current.is_day": 0}))


def test_feels_like_fallback_when_wind_chill_does_not_apply():
    md = slip(fixture(**{"current.temperature_2m": 70.0, "current.apparent_temperature": 74.0}))
    assert "Feels like 74°" in md and "Wind chill" not in md


def test_missing_optional_values_drop_their_lines():
    md = slip(fixture(**{"current.temperature_2m": 70.0, "current.apparent_temperature": None,
                         "current.wind_gusts_10m": None}))
    assert "Feels like" not in md and "Wind chill" not in md and "Gusts" not in md
    assert "High " in md and "Rain " in md


def test_missing_moment_falls_back_to_now():
    data = copy.deepcopy(RAW)
    data["current"].pop("time")
    assert "lit" in build_slip(parse(data), "X", rng=random.Random(1))


def test_outlook_rows_have_equal_text_width_with_extremes():
    from dataclasses import replace
    day = FORECAST.days[0]
    extremes = [
        replace(day, high=104, low=-10, condition="Thunderstorm", rain_pct=100),
        replace(day, high=-12, low=-22, condition="Snow", rain_pct=None),
        replace(day, high=9, low=0, condition="Heavy showers", rain_pct=5),
    ]
    texts = [outlook_row(d).split("): ", 1)[1] for d in [*FORECAST.days, *extremes]]
    assert len({len(t) for t in texts}) == 1
    assert "104/-10" in texts[7] and texts[7].endswith("100%")


def test_outlook_rows_never_shrink():
    from dataclasses import replace
    day = replace(FORECAST.days[0], high=104, low=-10, condition="Thunderstorm", rain_pct=100)
    elements, _ = render("---\nfont_size: 22\n---\n" + outlook_row(day) + "\n")
    row = elements[0]
    assert row.text_size == 18
    cell = icons.cell_width(row.size)
    available = 384 - renderer.TEXT_MARGIN - (renderer.TEXT_MARGIN + cell + renderer.ICON_TEXT_GAP)
    assert renderer._line_width(row.runs, "mono", 18) <= available


def test_slip_renders_384_wide():
    elements, image = render(slip())
    assert image.width == 384 and image.height > 600
    assert sum(isinstance(e, IconRow) for e in elements) == 9  # current, moon, 7 days


def test_current_icon_rows_do_not_shrink_text():
    elements, _ = render(slip(fixture(**{"current.temperature_2m": 104.0})))
    current = next(e for e in elements if isinstance(e, IconRow) and e.size == 72)
    cell = icons.cell_width(72)
    available = 384 - renderer.TEXT_MARGIN - (renderer.TEXT_MARGIN + cell + renderer.ICON_TEXT_GAP)
    assert renderer._line_width(current.runs, "mono", 56) <= available




def test_missing_rain_and_sun_times_print_as_dashes():
    data = copy.deepcopy(RAW)
    data["daily"]["precipitation_probability_max"][0] = None
    data["daily"]["sunrise"][0] = None
    data["daily"]["precipitation_probability_max"][1] = None
    md = build_slip(parse(data), "Tromso", rng=random.Random(1))
    assert "Rain --, wind" in md and "Sunrise --, sunset 4:35" in md






def test_every_condition_fits_the_outlook_row_and_moon_text_never_shrinks():
    from receipt_weather.forecast import WEATHER_CODES
    from receipt_weather.moon import NAMES

    assert max(len(words) for words, _, _ in WEATHER_CODES.values()) <= 13
    available = 384 - 2 * renderer.TEXT_MARGIN - icons.cell_width(slip_module.MOON_ICON_SIZE) - renderer.ICON_TEXT_GAP
    for name in NAMES:
        _, elements = parse_document(f"!icon(moon-alt-full, size=32): {name}, 99% lit")
        assert renderer._line_width(elements[0].runs, "mono", slip_module.MOON_TEXT_SIZE) <= available
