from datetime import datetime, timedelta, timezone

import pytest

from receipt_weather import moon
from receipt_weather.moon import MoonPhase, moon_phase

UTC = timezone.utc
NEW_MOON = datetime(2026, 12, 9, 0, 52, tzinfo=UTC)
FULL_MOON = datetime(2026, 12, 24, 1, 28, tzinfo=UTC)


def test_known_new_moon():
    phase = moon_phase(NEW_MOON)
    assert isinstance(phase, MoonPhase)
    assert (phase.name, phase.icon) == ("New moon", "moon-alt-new")
    assert phase.percent <= 1


def test_known_full_moon():
    phase = moon_phase(FULL_MOON)
    assert (phase.name, phase.icon) == ("Full moon", "moon-alt-full")
    assert phase.percent >= 99


def test_quarters_and_gibbous_between():
    first = moon_phase(NEW_MOON + timedelta(days=7.4))
    assert (first.name, first.icon) == ("First quarter", "moon-alt-first-quarter")
    assert 45 <= first.percent <= 55
    last = moon_phase(NEW_MOON + timedelta(days=22.1))
    assert (last.name, last.icon) == ("Last quarter", "moon-alt-third-quarter")
    assert moon_phase(NEW_MOON + timedelta(days=11)).name == "Waxing gibbous"
    assert moon_phase(NEW_MOON + timedelta(days=18)).name == "Waning gibbous"
    assert moon_phase(NEW_MOON + timedelta(days=3)).name == "Waxing crescent"
    assert moon_phase(NEW_MOON + timedelta(days=26)).name == "Waning crescent"


def test_index_wraps_around_the_cycle():
    assert moon.phase_index(NEW_MOON) == 0
    just_before = NEW_MOON + timedelta(days=moon.SYNODIC_DAYS * 0.999)
    assert moon.phase_index(just_before) == 0  # 27.97 rounds to 28, which wraps to 0
    after_cycle = NEW_MOON + timedelta(days=moon.SYNODIC_DAYS * 3)
    assert moon.phase_index(after_cycle) == 0
    before_epoch = datetime(1999, 1, 1, tzinfo=UTC)
    assert 0 <= moon.phase_index(before_epoch) < 28


def test_naive_datetime_is_read_as_utc():
    assert moon_phase(NEW_MOON.replace(tzinfo=None)) == moon_phase(NEW_MOON)


def test_icons_and_names_agree_for_every_step():
    seen = {}
    for step in range(28 * 4):
        phase = moon_phase(NEW_MOON + timedelta(days=step * moon.SYNODIC_DAYS / 112))
        seen.setdefault(phase.icon, set()).add(phase.name)
    assert len(seen) == 28
    assert all(len(names) == 1 for names in seen.values())
    assert all(icon.startswith("moon-alt-") for icon in seen)


def test_percent_never_contradicts_the_name():
    for step in range(28 * 20):
        phase = moon_phase(NEW_MOON + timedelta(days=step * moon.SYNODIC_DAYS / 560))
        assert 0 <= phase.percent <= 100
        if phase.name == "New moon":
            assert phase.percent <= 1
        elif phase.name == "Full moon":
            assert phase.percent >= 99
        elif "crescent" in phase.name:
            assert 1 <= phase.percent <= 49
        elif "gibbous" in phase.name:
            assert 51 <= phase.percent <= 99
        else:  # quarters
            assert 45 <= phase.percent <= 55
