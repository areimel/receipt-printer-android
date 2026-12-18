"""Look a place name up with Open-Meteo geocoding."""

from __future__ import annotations

from dataclasses import dataclass

import httpx

URL = "https://geocoding-api.open-meteo.com/v1/search"


class GeocodeError(Exception):
    """The place could not be looked up."""


@dataclass(frozen=True)
class Place:
    name: str  # "Philadelphia, Pennsylvania, United States"
    latitude: float
    longitude: float


def _display_name(result: dict) -> str:
    parts: list[str] = []
    for key in ("name", "admin1", "country"):
        value = result.get(key)
        if isinstance(value, str) and value.strip() and value.strip() not in parts:
            parts.append(value.strip())
    return ", ".join(parts)


def find_place(name: str, *, client: httpx.Client | None = None) -> Place:
    """Best match for ``name``. Pass ``client`` (e.g. with a MockTransport) in tests."""
    name = (name or "").strip()
    if not name:
        raise GeocodeError("Enter a place name.")
    own = client is None
    client = client or httpx.Client(timeout=10.0)
    try:
        response = client.get(URL, params={"name": name, "count": 1, "language": "en", "format": "json"})
        response.raise_for_status()
        data = response.json()
    except httpx.HTTPError as exc:
        raise GeocodeError(f"could not look up the place: {exc}") from exc
    except ValueError as exc:
        raise GeocodeError("the geocoding service returned invalid JSON") from exc
    finally:
        if own:
            client.close()
    results = data.get("results") if isinstance(data, dict) else None
    if not results:
        raise GeocodeError(f"No place found for '{name}'.")
    try:
        first = results[0]
        return Place(_display_name(first), float(first["latitude"]), float(first["longitude"]))
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise GeocodeError("unexpected geocoding response") from exc
