"""One Open-Meteo request, parsed into small dataclasses."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

import httpx

URL = "https://api.open-meteo.com/v1/forecast"
DAYS = 7  # today + 6 following days
AHEAD_HOURS = 12

# WMO weather interpretation code -> (short words, day icon, night icon).
# Icons are Weather Icons names without the "wi-" prefix. Precipitation icons
# are the same by day and night.
WEATHER_CODES = {
    0: ("Clear", "day-sunny", "night-clear"),
    1: ("Mostly clear", "day-sunny-overcast", "night-alt-partly-cloudy"),
    2: ("Partly cloudy", "day-cloudy", "night-alt-cloudy"),
    3: ("Overcast", "cloudy", "cloudy"),
    45: ("Fog", "fog", "fog"),
    48: ("Rime fog", "fog", "fog"),
    51: ("Drizzle", "sprinkle", "sprinkle"),
    53: ("Drizzle", "sprinkle", "sprinkle"),
    55: ("Drizzle", "sprinkle", "sprinkle"),
    56: ("Frzg drizzle", "rain-mix", "rain-mix"),
    57: ("Frzg drizzle", "rain-mix", "rain-mix"),
    61: ("Light rain", "rain", "rain"),
    63: ("Rain", "rain", "rain"),
    65: ("Heavy rain", "rain", "rain"),
    66: ("Frzg rain", "sleet", "sleet"),
    67: ("Frzg rain", "sleet", "sleet"),
    71: ("Light snow", "snow", "snow"),
    73: ("Snow", "snow", "snow"),
    75: ("Heavy snow", "snow", "snow"),
    77: ("Snow grains", "snow", "snow"),
    80: ("Showers", "showers", "showers"),
    81: ("Showers", "showers", "showers"),
    82: ("Heavy showers", "showers", "showers"),
    85: ("Snow showers", "snow", "snow"),
    86: ("Snow showers", "snow", "snow"),
    95: ("Thunderstorm", "thunderstorm", "thunderstorm"),
    96: ("Thunder, hail", "storm-showers", "storm-showers"),
    99: ("Thunder, hail", "storm-showers", "storm-showers"),
}


def describe(code: int | None) -> str:
    """Words for a WMO weather code; unknown codes read "Unknown"."""
    return WEATHER_CODES.get(code, ("Unknown",))[0]


def icon_for(code: int | None, night: bool = False) -> str:
    """Weather Icons name for a WMO code; ``na`` for unknown codes."""
    entry = WEATHER_CODES.get(code)
    return "na" if entry is None else entry[2 if night else 1]


def wind_chill(temp: float, wind_mph: float) -> float | None:
    """US National Weather Service wind chill (deg F); None when it does not apply."""
    if temp > 50 or wind_mph <= 3:
        return None
    v = wind_mph ** 0.16
    return 35.74 + 0.6215 * temp - 35.75 * v + 0.4275 * temp * v


class ForecastError(Exception):
    """The forecast could not be fetched or understood."""


@dataclass(frozen=True)
class Current:
    temp: float
    condition: str
    wind_mph: float
    code: int | None = None
    is_day: bool = True
    feels_like: float | None = None
    gust_mph: float | None = None
    time_utc: datetime | None = None  # timezone-aware UTC


@dataclass(frozen=True)
class Day:
    date: date
    high: float
    low: float
    condition: str
    rain_pct: int | None
    sunrise: datetime | None
    sunset: datetime | None
    code: int | None = None


@dataclass(frozen=True)
class Ahead:
    """The next 12 hours; number fields are None when no hour had a value."""

    feels_low: float | None
    feels_high: float | None
    rain_pct: int | None
    gust_mph: float | None
    codes: tuple[int, ...]


@dataclass(frozen=True)
class Forecast:
    current: Current
    days: list[Day]  # days[0] is today, then six more
    ahead: Ahead = Ahead(None, None, None, None, ())


def _params(latitude: float, longitude: float) -> dict:
    return {
        "latitude": latitude,
        "longitude": longitude,
        "current": "temperature_2m,weather_code,wind_speed_10m,apparent_temperature,is_day,wind_gusts_10m",
        "daily": ("weather_code,temperature_2m_max,temperature_2m_min,"
                  "precipitation_probability_max,sunrise,sunset"),
        "hourly": "apparent_temperature,precipitation_probability,wind_gusts_10m,weather_code",
        "forecast_hours": AHEAD_HOURS,
        "temperature_unit": "fahrenheit",
        "wind_speed_unit": "mph",
        "timezone": "auto",
        "forecast_days": DAYS,
    }


def _optional(convert, value):
    """Open-Meteo sends null for values it cannot give (e.g. no sunrise in polar winter)."""
    return None if value is None else convert(value)


def _utc_time(cur: dict, offset) -> datetime:
    """current.time is local wall time; subtract the UTC offset to get aware UTC."""
    try:
        local = datetime.fromisoformat(cur["time"])
        return (local - timedelta(seconds=offset or 0)).replace(tzinfo=timezone.utc)
    except (KeyError, TypeError, ValueError):
        return datetime.now(timezone.utc)


def _ahead(hourly) -> Ahead:
    """Aggregate the first 12 hourly entries, ignoring nulls; tolerate a missing block."""
    def values(key):
        series = hourly.get(key) if isinstance(hourly, dict) else None
        if not isinstance(series, list):
            return []
        return [v for v in series[:AHEAD_HOURS] if isinstance(v, (int, float))]

    feels, rain, gusts = values("apparent_temperature"), values("precipitation_probability"), values("wind_gusts_10m")
    codes = tuple(dict.fromkeys(int(c) for c in values("weather_code")))
    return Ahead(
        feels_low=min(feels, default=None),
        feels_high=max(feels, default=None),
        rain_pct=int(max(rain)) if rain else None,
        gust_mph=max(gusts, default=None),
        codes=codes,
    )


def parse(data: dict) -> Forecast:
    """Build a Forecast from an Open-Meteo JSON body."""
    try:
        cur, daily = data["current"], data["daily"]
        current = Current(
            cur["temperature_2m"],
            describe(cur["weather_code"]),
            cur["wind_speed_10m"],
            code=cur["weather_code"],
            is_day=bool(cur.get("is_day", 1)),
            feels_like=cur.get("apparent_temperature"),
            gust_mph=cur.get("wind_gusts_10m"),
            time_utc=_utc_time(cur, data.get("utc_offset_seconds")),
        )
        if len(daily["time"]) < DAYS:
            raise ForecastError(f"expected {DAYS} forecast days, got {len(daily['time'])}")
        days = [
            Day(
                date=date.fromisoformat(daily["time"][i]),
                high=daily["temperature_2m_max"][i],
                low=daily["temperature_2m_min"][i],
                condition=describe(daily["weather_code"][i]),
                rain_pct=_optional(int, daily["precipitation_probability_max"][i]),
                sunrise=_optional(datetime.fromisoformat, daily["sunrise"][i]),
                sunset=_optional(datetime.fromisoformat, daily["sunset"][i]),
                code=daily["weather_code"][i],
            )
            for i in range(DAYS)
        ]
    except ForecastError:
        raise
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise ForecastError(f"unexpected forecast response ({type(exc).__name__}: {exc})") from exc
    if any(v is None for v in (current.temp, current.wind_mph)) or any(
        d.high is None or d.low is None for d in days
    ):
        raise ForecastError("forecast response is missing temperature values")
    return Forecast(current, days, _ahead(data.get("hourly")))


def fetch_forecast(latitude: float, longitude: float, *, client: httpx.Client | None = None) -> Forecast:
    """Fetch and parse the forecast. Pass ``client`` (e.g. with a MockTransport) in tests."""
    own = client is None
    client = client or httpx.Client(timeout=10.0)
    try:
        response = client.get(URL, params=_params(latitude, longitude))
        response.raise_for_status()
        data = response.json()
    except httpx.HTTPError as exc:
        raise ForecastError(f"could not fetch the forecast: {exc}") from exc
    except ValueError as exc:
        raise ForecastError("the weather service returned invalid JSON") from exc
    finally:
        if own:
            client.close()
    return parse(data)
