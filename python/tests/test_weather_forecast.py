import json
import re
from pathlib import Path

import httpx
import pytest

from datetime import datetime, timezone

from receipt_weather.forecast import (
    Ahead,
    ForecastError,
    WEATHER_CODES,
    describe,
    fetch_forecast,
    icon_for,
    parse,
    wind_chill,
)

FIXTURE = json.loads((Path(__file__).parent / "weather_fixture.json").read_text())


def client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_parses_fixture_and_sends_expected_query():
    seen = {}

    def handler(request):
        seen.update(request.url.params)
        return httpx.Response(200, json=FIXTURE)

    fc = fetch_forecast(39.95, -75.16, client=client(handler))
    assert seen["temperature_unit"] == "fahrenheit"
    assert seen["wind_speed_unit"] == "mph"
    assert seen["timezone"] == "auto"
    assert fc.current.temp == 41.3 and fc.current.condition == "Partly cloudy"
    assert seen["forecast_days"] == "7" and seen["forecast_hours"] == "12"
    for name in ("apparent_temperature", "is_day", "wind_gusts_10m"):
        assert name in seen["current"]
    for name in ("apparent_temperature", "precipitation_probability", "wind_gusts_10m", "weather_code"):
        assert name in seen["hourly"]
    assert len(fc.days) == 7
    assert (fc.days[0].high, fc.days[0].low, fc.days[0].rain_pct) == (44.1, 31.0, 20)
    assert fc.days[1].condition == "Snow"
    assert fc.days[1].code == 73 and fc.days[6].code == 1
    assert fc.days[0].sunrise.hour == 7 and fc.days[0].sunset.hour == 16


def test_current_fields_and_utc_time():
    cur = parse(FIXTURE).current
    assert (cur.code, cur.is_day, cur.feels_like, cur.gust_mph) == (2, True, 36.2, 17.4)
    # 09:00 local at UTC-5 is 14:00 UTC
    assert cur.time_utc == datetime(2026, 12, 12, 14, 0, tzinfo=timezone.utc)
    assert cur.time_utc.utcoffset().total_seconds() == 0


def test_ahead_aggregates_twelve_hours():
    ahead = parse(FIXTURE).ahead
    assert ahead == Ahead(feels_low=29.0, feels_high=40.1, rain_pct=40, gust_mph=22.0, codes=(2, 3))
    assert isinstance(ahead.codes, tuple)


def test_ahead_ignores_nulls_and_extra_hours():
    data = json.loads(json.dumps(FIXTURE))
    h = data["hourly"]
    h["apparent_temperature"][0] = None
    h["apparent_temperature"][11] = None
    h["precipitation_probability"] = [None] * 12
    h["wind_gusts_10m"][3] = None
    h["weather_code"][1] = None
    ahead = parse(data).ahead
    assert ahead.feels_low == 29.8 and ahead.feels_high == 40.1
    assert ahead.rain_pct is None
    assert ahead.gust_mph == 21.5
    assert ahead.codes == (2, 3)
    for key in h:
        h[key] = h[key] + h[key][:3]  # beyond 12 hours is ignored
    h["apparent_temperature"][12] = -50.0
    assert parse(data).ahead.feels_low == 29.8


def test_missing_hourly_block_still_parses():
    data = {k: v for k, v in FIXTURE.items() if k != "hourly"}
    ahead = parse(data).ahead
    assert ahead == Ahead(None, None, None, None, ())
    data["hourly"] = {}
    assert parse(data).ahead == Ahead(None, None, None, None, ())


def test_missing_or_null_new_current_fields_do_not_fail():
    data = json.loads(json.dumps(FIXTURE))
    for key in ("apparent_temperature", "is_day", "wind_gusts_10m"):
        data["current"].pop(key)
    del data["utc_offset_seconds"]
    cur = parse(data).current
    assert cur.feels_like is None and cur.gust_mph is None
    assert cur.time_utc.tzinfo is not None
    data["current"]["apparent_temperature"] = None
    data["current"]["wind_gusts_10m"] = None
    assert parse(data).current.feels_like is None


def test_night_flag():
    data = json.loads(json.dumps(FIXTURE))
    data["current"]["is_day"] = 0
    assert parse(data).current.is_day is False


def test_null_temperature_still_raises():
    data = json.loads(json.dumps(FIXTURE))
    data["current"]["temperature_2m"] = None
    with pytest.raises(ForecastError, match="missing temperature"):
        parse(data)
    data = json.loads(json.dumps(FIXTURE))
    data["daily"]["temperature_2m_min"][5] = None
    with pytest.raises(ForecastError, match="missing temperature"):
        parse(data)


def test_icons():
    assert icon_for(0) == "day-sunny" and icon_for(0, night=True) == "night-clear"
    assert icon_for(2) == "day-cloudy" and icon_for(2, night=True) == "night-alt-cloudy"
    assert icon_for(3) == icon_for(3, night=True) == "cloudy"
    assert icon_for(95) == "thunderstorm"
    assert icon_for(1234) == "na" and icon_for(None) == "na"
    assert icon_for(None, night=True) == "na"
    assert len({icon_for(c) for c in WEATHER_CODES}) >= 10  # varied by meaning
    assert all(re.fullmatch(r"[a-z-]+", icon_for(c, n)) for c in WEATHER_CODES for n in (False, True))
    for code in (51, 61, 63, 65, 66, 71, 73, 80, 85, 95):
        assert icon_for(code) == icon_for(code, night=True)  # precipitation is the same day or night


def test_wind_chill():
    assert wind_chill(30, 15) == pytest.approx(35.74 + 0.6215 * 30 - 35.75 * 15**0.16 + 0.4275 * 30 * 15**0.16)
    assert round(wind_chill(30, 15)) == 19
    assert wind_chill(50, 10) is not None
    assert wind_chill(50.1, 10) is None
    assert wind_chill(30, 3) is None
    assert wind_chill(30, 3.1) is not None
    assert wind_chill(-10, 20) < -10


def test_weather_codes():
    assert describe(0) == "Clear"
    assert describe(95) == "Thunderstorm"
    assert describe(1234) == "Unknown"
    assert describe(None) == "Unknown"


def test_http_error():
    with pytest.raises(ForecastError, match="could not fetch"):
        fetch_forecast(0, 0, client=client(lambda r: httpx.Response(500)))


def test_network_error():
    def boom(request):
        raise httpx.ConnectError("no route")

    with pytest.raises(ForecastError, match="could not fetch"):
        fetch_forecast(0, 0, client=client(boom))


def test_short_and_malformed_responses():
    short = json.loads(json.dumps(FIXTURE))
    short["daily"] = {k: v[:2] for k, v in short["daily"].items()}
    with pytest.raises(ForecastError, match="forecast days"):
        fetch_forecast(0, 0, client=client(lambda r: httpx.Response(200, json=short)))
    with pytest.raises(ForecastError, match="unexpected"):
        fetch_forecast(0, 0, client=client(lambda r: httpx.Response(200, json={"current": {}})))
    with pytest.raises(ForecastError, match="invalid JSON"):
        fetch_forecast(0, 0, client=client(lambda r: httpx.Response(200, text="nope")))
