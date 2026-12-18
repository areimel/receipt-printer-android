""""Do I need a jacket?": ordered rules, each with a pool of short lines.

The first matching rule wins. Lines may use {low}, {high}, {gust} and {rain};
a line is only offered when every value it names exists. Copy must hold for any
input that reaches its rule, so it never says "later", "morning" or mentions sun.
"""

from __future__ import annotations

import random
import string
from dataclasses import dataclass
from typing import Callable

from receipt_weather.forecast import Ahead, Current

SNOW_CODES = frozenset({56, 57, 66, 67, 71, 73, 75, 77, 85, 86})
THUNDER_CODES = frozenset({95, 96, 99})
RAIN_LIKELY = 50  # percent
WINDY = 25  # mph


@dataclass(frozen=True)
class Situation:
    low: float  # coldest feels-like: now through the next 12 hours
    high: float  # warmest feels-like in the same span
    rain: int | None
    gust: float | None
    snow: bool
    thunder: bool

    @property
    def rainy(self) -> bool:
        return self.rain is not None and self.rain >= RAIN_LIKELY

    @property
    def values(self) -> dict:
        return {"low": self.low, "high": self.high, "gust": self.gust, "rain": self.rain}


@dataclass(frozen=True)
class Rule:
    name: str
    applies: Callable[[Situation], bool]
    lines: tuple[str, ...]


RULES: tuple[Rule, ...] = (
    Rule("snow", lambda s: s.snow, (
        "Yes, a warm, waterproof one. Expect snow or ice.",
        "Yes, and wear boots too. Snow or ice is in the forecast.",
        "Yes, bundle up and stay dry. Snow or ice is possible.",
        "Yes, a warm, waterproof coat. Watch for slippery spots.",
    )),
    Rule("bitter", lambda s: s.low < 20, (
        "Yes, your warmest coat, plus a hat and gloves. It will feel like {low}.",
        "Yes, bundle up. It will feel as cold as {low}.",
        "Yes, the big coat. Expect it to feel like {low}.",
        "Yes, a heavy coat, hat and gloves. Cover your ears too.",
    )),
    Rule("thunder", lambda s: s.thunder, (
        "Yes, a rain jacket. Storms are around, so stay in if you can.",
        "Yes, a rain jacket, and keep trips short. Thunder is possible.",
        "Yes, wear a rain jacket if you head out. Storms are possible.",
        "Yes, a rain jacket. Keep an eye on the sky for storms.",
    )),
    Rule("cold_rain", lambda s: s.low < 50 and s.rainy, (
        "Yes, a warm, waterproof one. There is a {rain} chance of rain.",
        "Yes, a rain jacket with a warm layer under it. It will feel like {low}.",
        "Yes, something warm that keeps the rain out.",
        "Yes, a warm coat, and bring an umbrella. Rain chance is {rain}.",
    )),
    Rule("freezing", lambda s: s.low < 32, (
        "Yes, a winter coat. It will feel like {low}.",
        "Yes, a winter coat, and gloves are a good idea.",
        "Yes, a heavy one. It will feel as cold as {low}.",
        "Yes, a winter coat and a hat. Expect it to feel like {low}.",
    )),
    Rule("cold", lambda s: s.low < 45, (
        "Yes, a warm one. It will feel like {low}.",
        "Yes, a proper coat. It will feel as cold as {low}.",
        "Yes, a warm one. A scarf would not hurt either.",
        "Yes, dress warmly. Expect it to feel like {low}.",
    )),
    Rule("mild_rain", lambda s: s.low < 68 and s.rainy, (
        "Yes, a rain jacket. There is a {rain} chance of rain.",
        "Yes, a light rain jacket. Rain is likely.",
        "Yes, a rain jacket. It is not too cold, but it may be wet.",
        "Yes, a rain jacket or an umbrella. Rain chance is {rain}.",
    )),
    Rule("windy", lambda s: s.low < 62 and s.gust is not None and s.gust >= WINDY, (
        "Yes, a windbreaker. Gusts could reach {gust}.",
        "Yes, something that blocks the wind. Gusts could hit {gust}.",
        "Yes, a windbreaker. The wind will make it feel like {low}.",
        "Yes, a light jacket that cuts the wind.",
    )),
    Rule("cool", lambda s: s.low < 58, (
        "Just a light one. It will feel like {low}.",
        "Just a light one. A sweater might be enough.",
        "Just a light one. It is a little cool out.",
        "Just a light one. Expect it to feel like {low}.",
    )),
    Rule("borderline", lambda s: s.low < 66, (
        "Maybe a light layer. It could feel like {low}.",
        "Maybe. Bring a layer you can take off.",
        "Maybe a sweater, if you get cold easily.",
        "Maybe a thin one. It could feel as cool as {low}.",
    )),
    Rule("warm_rain", lambda s: s.rainy, (
        "No, but take an umbrella. Rain chance is {rain}.",
        "No, just an umbrella. There is a {rain} chance of rain.",
        "No, it is warm enough. Bring an umbrella though.",
        "No jacket, but you will want an umbrella.",
    )),
    Rule("hot", lambda s: s.high >= 88, (
        "No. It could feel like {high}, so drink plenty of water.",
        "No, dress light. It could feel as hot as {high}.",
        "No, it is hot. Bring water instead.",
        "No jacket. Wear something light and stay hydrated.",
    )),
    Rule("nice", lambda s: True, (
        "No jacket needed.",
        "No, you will be comfortable without one.",
        "No, you can leave it at home.",
        "No, short sleeves should be fine.",
    )),
)


def situation(current: Current, ahead: Ahead) -> Situation:
    now = current.feels_like if current.feels_like is not None else current.temp
    lows = [v for v in (now, ahead.feels_low) if v is not None]
    highs = [v for v in (now, ahead.feels_high) if v is not None]
    gusts = [v for v in (current.gust_mph, ahead.gust_mph) if v is not None]
    codes = set(ahead.codes)
    if current.code is not None:
        codes.add(current.code)
    return Situation(
        low=min(lows),
        high=max(highs),
        rain=ahead.rain_pct,
        gust=max(gusts, default=None),
        snow=bool(codes & SNOW_CODES),
        thunder=bool(codes & THUNDER_CODES),
    )


def rule_for(current: Current, ahead: Ahead) -> Rule:
    sit = situation(current, ahead)
    return next(rule for rule in RULES if rule.applies(sit))


def fields_in(line: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(line) if name}


_FORMATS = {
    "low": lambda v: f"{_round(v)}°",
    "high": lambda v: f"{_round(v)}°",
    "gust": lambda v: f"{_round(v)} mph",
    "rain": lambda v: f"{_round(v)}%",
}


def _round(value: float) -> int:
    return int(value // 1 + (1 if value % 1 >= 0.5 else 0))  # round half up, also for negatives


def render(line: str, values: dict) -> str:
    return line.format(**{name: _FORMATS[name](values[name]) for name in fields_in(line)})


def usable_lines(rule: Rule, values: dict) -> list[str]:
    """Lines whose placeholders all have a value."""
    return [line for line in rule.lines if all(values.get(n) is not None for n in fields_in(line))]


def advice(current: Current, ahead: Ahead, rng=random) -> str:
    sit = situation(current, ahead)
    rule = next(r for r in RULES if r.applies(sit))
    return render(rng.choice(usable_lines(rule, sit.values)), sit.values)
