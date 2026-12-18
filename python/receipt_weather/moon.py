"""Moon phase from the mean synodic cycle; no network needed.

The cycle is cut into 28 steps. One step index picks the icon and the name, so
they always agree. Accurate to within about a day, which is enough for an icon.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timezone

SYNODIC_DAYS = 29.530588853
NEW_MOON_EPOCH = datetime(2000, 1, 6, 18, 14, tzinfo=timezone.utc)
STEPS = 28


@dataclass(frozen=True)
class MoonPhase:
    name: str
    percent: int  # percent of the disc lit, 0-100
    icon: str  # Weather Icons name, without "wi-"


def _step_tables() -> tuple[list[str], list[str]]:
    names, icons = ["New moon"], ["moon-alt-new"]
    for group, label in (
        ("waxing-crescent", "Waxing crescent"),
        ("first-quarter", "First quarter"),
        ("waxing-gibbous", "Waxing gibbous"),
        ("full", "Full moon"),
        ("waning-gibbous", "Waning gibbous"),
        ("third-quarter", "Last quarter"),
        ("waning-crescent", "Waning crescent"),
    ):
        if group in ("first-quarter", "full", "third-quarter"):
            names.append(label)
            icons.append(f"moon-alt-{group}")
        else:
            names += [label] * 6
            icons += [f"moon-alt-{group}-{n}" for n in range(1, 7)]
    return names, icons


NAMES, ICONS = _step_tables()
assert len(NAMES) == len(ICONS) == STEPS


def _fraction(moment: datetime) -> float:
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    days = (moment - NEW_MOON_EPOCH).total_seconds() / 86400
    return (days / SYNODIC_DAYS) % 1.0


def phase_index(moment: datetime) -> int:
    """0..27: 0 new, 7 first quarter, 14 full, 21 last quarter. Wraps at the cycle end."""
    return round(_fraction(moment) * STEPS) % STEPS


def moon_phase(moment_utc: datetime) -> MoonPhase:
    index = phase_index(moment_utc)
    lit = (1 - math.cos(2 * math.pi * _fraction(moment_utc))) / 2 * 100
    percent = round(lit)
    if index not in (0, STEPS // 2):
        percent = min(max(percent, 1), 99)  # a crescent or gibbous is never 0% or 100%
    return MoonPhase(NAMES[index], percent, ICONS[index])
