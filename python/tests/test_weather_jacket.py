import random
import re
from dataclasses import replace
from datetime import datetime, timezone

import pytest

from receipt_weather import jacket
from receipt_weather.forecast import Ahead, Current

NOW = datetime(2026, 12, 13, 14, 0, tzinfo=timezone.utc)


def cur(temp=60.0, feels=None, gust=None, code=0, is_day=True):
    return Current(temp, "x", 5.0, code, is_day, feels, gust, NOW)


def ahead(low=None, high=None, rain=None, gust=None, codes=()):
    return Ahead(low, high, rain, gust, tuple(codes))


class First:
    """rng stand-in that always takes the first line."""

    @staticmethod
    def choice(seq):
        return seq[0]


def rule_for(current, ah):
    return jacket.rule_for(current, ah).name


@pytest.mark.parametrize(
    "current, ah, expected",
    [
        (cur(code=95), ahead(), "thunder"),
        (cur(), ahead(codes=[3, 99]), "thunder"),
        (cur(code=96, temp=40), ahead(codes=[71]), "snow"),  # snow beats thunder
        (cur(code=95, temp=10), ahead(), "bitter"),  # so does bitter cold
        (cur(code=71, temp=40), ahead(), "snow"),
        (cur(), ahead(low=45, codes=[67]), "snow"),
        (cur(temp=15, code=73), ahead(), "snow"),  # snow beats bitter
        (cur(temp=19.4), ahead(), "bitter"),
        (cur(temp=40), ahead(low=19, rain=90), "bitter"),
        (cur(temp=40), ahead(low=30, rain=50), "cold_rain"),
        (cur(temp=40), ahead(low=49.4, rain=80), "cold_rain"),
        (cur(temp=40), ahead(low=31, rain=49), "freezing"),
        (cur(temp=31.9), ahead(), "freezing"),
        (cur(temp=44), ahead(), "cold"),
        (cur(temp=44.9), ahead(), "cold"),
        (cur(temp=50, code=61), ahead(rain=50), "mild_rain"),
        (cur(temp=60), ahead(low=57, rain=75), "mild_rain"),
        (cur(temp=55), ahead(gust=25), "windy"),
        (cur(temp=55, gust=26), ahead(), "windy"),
        (cur(temp=61.9), ahead(gust=30), "windy"),
        (cur(temp=57), ahead(gust=24), "cool"),
        (cur(temp=50), ahead(), "cool"),
        (cur(temp=62), ahead(gust=40), "borderline"),
        (cur(temp=57.9), ahead(), "cool"),
        (cur(temp=58), ahead(), "borderline"),
        (cur(temp=65.9), ahead(), "borderline"),
        (cur(temp=66), ahead(), "nice"),
        (cur(temp=75), ahead(rain=49), "nice"),
        (cur(temp=75), ahead(rain=50), "warm_rain"),
        (cur(temp=68), ahead(rain=60), "warm_rain"),
        (cur(temp=70), ahead(high=88), "hot"),
        (cur(temp=87.4), ahead(high=87.4), "nice"),
        (cur(temp=95), ahead(rain=90), "warm_rain"),  # spec order: warm rain is checked before hot
    ],
)
def test_rule_order_and_boundaries(current, ah, expected):
    assert rule_for(current, ah) == expected


def test_boundaries_use_rounded_free_values_exactly():
    assert rule_for(cur(temp=20), ahead()) == "freezing"
    assert rule_for(cur(temp=32), ahead()) == "cold"
    assert rule_for(cur(temp=45), ahead()) == "cool"
    assert rule_for(cur(temp=58), ahead()) == "borderline"


def test_feels_like_beats_temp_and_ahead_low_counts():
    assert rule_for(cur(temp=50, feels=30), ahead()) == "freezing"
    assert rule_for(cur(temp=50, feels=None), ahead()) == "cool"
    assert rule_for(cur(temp=70, feels=70), ahead(low=18)) == "bitter"
    # a warm feels_like does not hide a colder raw temp: feels_like is preferred when present
    assert rule_for(cur(temp=30, feels=44.5), ahead()) == "cold"


def test_ahead_with_no_data_judges_on_current_alone():
    empty = ahead()
    assert rule_for(cur(temp=40), empty) == "cold"
    assert jacket.advice(cur(temp=40), empty, rng=First).startswith("Yes")


def test_gust_uses_larger_of_current_and_ahead():
    assert rule_for(cur(temp=55, gust=10), ahead(gust=30)) == "windy"
    assert rule_for(cur(temp=55, gust=30), ahead(gust=10)) == "windy"


def test_every_pool_is_well_formed():
    rules = {r.name: r for r in jacket.RULES}
    assert len(rules) == len(jacket.RULES) == 13
    assert [r.name for r in jacket.RULES][-1] == "nice"
    for rule in jacket.RULES:
        assert 4 <= len(rule.lines) <= 5, rule.name
        for line in rule.lines:
            assert not re.search(r"[\U0001F000-\U0001FFFF☀-➿]", line)
            assert "!!" not in line and line.count("!") <= 1
            assert not re.search(r"\b(morning|later|this afternoon|tonight|sunny|sun|clear)\b", line, re.I), line
        # at least one line needs no optional value, so a pool is never empty
        assert any(not (jacket.fields_in(line) - {"low"}) for line in rule.lines), rule.name


FULL = {"low": -100, "high": 140, "gust": 100, "rain": 100}


def test_every_line_formats_cleanly_and_fits_the_paper():
    for rule in jacket.RULES:
        for line in rule.lines:
            text = jacket.render(line, FULL)
            assert "{" not in text and "}" not in text
            assert len(text) <= 90, text
            assert re.match(r"(Yes|No|Maybe|Just a light one)\b", text), text


def test_numbers_are_rounded_and_formatted():
    assert jacket.render("{low} {gust} {rain} {high}", {"low": 33.5, "gust": 29.6, "rain": 59.6, "high": -4.4}) == (
        "34° 30 mph 60% -4°"
    )


@pytest.mark.parametrize(
    "current, ah",
    [
        (cur(temp=40), ahead(low=33.6, rain=70, gust=30)),
        (cur(temp=40, feels=35), ahead()),
        (cur(temp=55), ahead(gust=31.2)),
        (cur(temp=55, code=61), ahead(rain=61, low=50.2)),
        (cur(temp=95), ahead(high=99)),
        (cur(temp=10, code=71), ahead(low=5)),
        (cur(temp=5), ahead(low=-3)),
        (cur(temp=70), ahead()),
    ],
)
def test_advice_never_leaves_placeholders_and_is_short(current, ah):
    for seed in range(40):
        text = jacket.advice(current, ah, rng=random.Random(seed))
        assert "{" not in text and "None" not in text and len(text) <= 90


def test_none_values_are_never_offered():
    # cold rule whose lines may mention gust/rain: with none available no such line is chosen
    for seed in range(60):
        text = jacket.advice(cur(temp=40), ahead(), rng=random.Random(seed))
        assert "mph" not in text and "%" not in text
    # with values, the same pool can use them
    texts = {jacket.advice(cur(temp=40), ahead(rain=20, gust=20), rng=random.Random(s)) for s in range(200)}
    assert texts  # smoke
    for rule in jacket.RULES:
        offered = jacket.usable_lines(rule, {"low": 10.0})
        assert offered and all(jacket.fields_in(l) <= {"low"} for l in offered)


def test_rng_picks_from_the_pool():
    assert jacket.advice(cur(temp=40), ahead(), rng=First) == jacket.render(
        jacket.usable_lines(jacket.rule_for(cur(temp=40), ahead()), {"low": 40.0})[0], {"low": 40.0}
    )
    seen = {jacket.advice(cur(temp=40), ahead(), rng=random.Random(s)) for s in range(100)}
    assert len(seen) > 1


def test_cold_copy_is_true_when_cold_is_right_now():
    # current feels 20 and nothing ahead: copy must not promise "later"
    for seed in range(60):
        text = jacket.advice(cur(temp=25, feels=20), ahead(), rng=random.Random(seed)).lower()
        assert "later" not in text and "morning" not in text


def test_snow_and_thunder_ignore_missing_current_code():
    assert jacket.advice(cur(code=None, temp=70), ahead(codes=[95]), rng=First).startswith("Yes")
    assert jacket.advice(cur(code=None, temp=70), ahead(codes=[75]), rng=First).startswith("Yes")
