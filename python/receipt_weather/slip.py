"""Forecast -> Markdown for the receipt printer (384 px wide)."""

from __future__ import annotations

import random
from datetime import datetime, timezone

from receipt_weather import jacket
from receipt_weather.forecast import Forecast, icon_for, wind_chill
from receipt_weather.moon import moon_phase

FRONTMATTER = "---\nfont_family: mono\nfont_size: 22\nfiglet_font: ansi_shadow\n---\n"

CURRENT_ICON_SIZE = 72
CURRENT_TEXT_SIZE = 56
MOON_ICON_SIZE = 32
MOON_TEXT_SIZE = 20
OUTLOOK_ICON_SIZE = 24  # the largest that leaves room for 30 characters at 18px
OUTLOOK_TEXT_SIZE = 18


def _deg(value: float) -> str:
    return f"{round(value)}°"


def _clock(moment: datetime | None) -> str:
    return "--" if moment is None else f"{moment.hour % 12 or 12}:{moment:%M}"


def _pct(value: int | None) -> str:
    return "--" if value is None else f"{value}%"


def outlook_row(day) -> str:
    """One aligned icon row: ``Sun  38/27 Snow          60%``.

    The text is 30 characters wide for any value, so it never shrinks.
    """
    temps = f"{round(day.high)}/{round(day.low)}"
    text = f"{day.date:%a} {temps:>7} {day.condition[:13]:<13} {_pct(day.rain_pct):>4}"
    icon = icon_for(day.code)
    return f"!icon({icon}, size={OUTLOOK_ICON_SIZE}, text={OUTLOOK_TEXT_SIZE}): {text}"


def _feels_line(now) -> str | None:
    chill = wind_chill(now.temp, now.wind_mph)
    if chill is not None:
        return f"Wind chill {_deg(chill)}"
    if now.feels_like is not None:
        return f"Feels like {_deg(now.feels_like)}"
    return None


def build_slip(forecast: Forecast, place: str, today: datetime | None = None, rng=random) -> str:
    """Markdown for the slip. ``today`` (default: forecast day 0) prints in the date line."""
    now, day = forecast.current, forecast.days[0]
    stamp = today.date() if today else day.date
    moon = moon_phase(now.time_utc or datetime.now(timezone.utc))
    icon = icon_for(now.code, night=not now.is_day)

    details = [
        f"High {_deg(day.high)}, low {_deg(day.low)}",
        _feels_line(now),
        f"Rain {_pct(day.rain_pct)}, wind {round(now.wind_mph)} mph",
        None if now.gust_mph is None else f"Gusts up to {round(now.gust_mph)} mph",
        f"Sunrise {_clock(day.sunrise)}, sunset {_clock(day.sunset)}",
    ]
    lines = [
        FRONTMATTER,
        "# WEATHER",
        "",
        f"{stamp:%a %b} {stamp.day}",
        "",
        place,
        "",
        "---",
        "",
        f"!icon({icon}, size={CURRENT_ICON_SIZE}, text={CURRENT_TEXT_SIZE}): **{round(now.temp)}°F**",
        "",
        f"## {now.condition}",
        "",
    ]
    for text in details:
        if text:
            lines += [text, ""]
    lines += [
        f"!icon({moon.icon}, size={MOON_ICON_SIZE}, text={MOON_TEXT_SIZE}): {moon.name}, {moon.percent}% lit",
        "",
        "---",
        "",
        "### Do I need a jacket?",
        "",
        jacket.advice(now, forecast.ahead, rng),
        "",
        "---",
        "",
        *[outlook_row(d) for d in forecast.days],
    ]
    return "\n".join(lines).rstrip() + "\n"
