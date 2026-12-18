"""The one module the Android app calls. No click, bleak or serial; writes no files."""

from __future__ import annotations

import functools
import io
from dataclasses import dataclass
from pathlib import Path

import httpx
import yaml

from receipt_printer.core import images, protocol
from receipt_printer.core.markdown_parser import _FRONTMATTER_RE, DesignError, parse_document
from receipt_printer.core.renderer import image_to_packets, pad_for_print, render_design
from receipt_todo.slip import slip_from_text
from receipt_weather import geocode
from receipt_weather.forecast import ForecastError, fetch_forecast
from receipt_weather.slip import build_slip


class BridgeError(Exception):
    """Every failure the app should show the user; str(exc) is one plain sentence."""


@dataclass(frozen=True)
class Rendered:
    png: bytes
    packets: bytes  # every packet in send order, each prefixed by its length (2 bytes, big-endian)
    width: int
    height: int
    scanlines: int  # raster-row packets, for progress


def _sentence(message: str) -> str:
    """Engine messages start lower-case, for use after a prefix; shown alone they need a capital."""
    return message[:1].upper() + message[1:]


def _bridged(func):
    """Translate any failure into a BridgeError (original kept as __cause__)."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except BridgeError:
            raise
        except DesignError as exc:
            where = f"Line {exc.line}: " if exc.line is not None else ""
            raise BridgeError(f"{where}{exc.message}") from exc
        except (ForecastError, geocode.GeocodeError) as exc:
            if isinstance(exc.__cause__, httpx.TransportError):
                raise BridgeError("No internet connection. Check the network and try again.") from exc
            raise BridgeError(_sentence(str(exc))) from exc
        except images.ImageLoadError as exc:
            raise BridgeError(_sentence(str(exc))) from exc
        except FileNotFoundError as exc:
            raise BridgeError("That file could not be found.") from exc
        except ValueError as exc:
            raise BridgeError(str(exc) or "Invalid value.") from exc
        except Exception as exc:
            raise BridgeError(f"Something went wrong ({type(exc).__name__}).") from exc
    return wrapper


def _package(image, settings: dict) -> Rendered:
    packets = image_to_packets(image, settings)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    framed = b"".join(len(p).to_bytes(2, "big") + p for p in packets)
    scanlines = sum(1 for p in packets if protocol.is_scanline(p))
    return Rendered(buffer.getvalue(), framed, image.width, image.height, scanlines)


def _frontmatter_sets_energy(text: str) -> bool:
    match = _FRONTMATTER_RE.match(text.removeprefix("\ufeff"))
    try:
        data = yaml.safe_load(match.group(1) or "") if match else None
    except yaml.YAMLError:
        return False
    return isinstance(data, dict) and "energy" in data


@_bridged
def render_markdown(text: str, base_dir: str | None = None, energy: int | None = None) -> Rendered:
    settings, elements = parse_document(text, base_dir=Path(base_dir) if base_dir else None)
    if energy is not None and not _frontmatter_sets_energy(text):
        settings["energy"] = energy
    return _package(render_design(settings, elements), settings)


@_bridged
def render_photo(path: str, rotate: int = 0, brightness: float = 0.0, contrast: float = 0.0,
                 dither: str = "atkinson", energy: int | None = None) -> Rendered:
    options = images.PhotoOptions(rotate=rotate, brightness=brightness, contrast=contrast, dither=dither)
    bitmap = pad_for_print(images.render_photo(images.load_image(path), options))
    return _package(bitmap, {} if energy is None else {"energy": energy})


@_bridged
def weather_markdown(latitude: float, longitude: float, place: str, *, client=None) -> str:
    return build_slip(fetch_forecast(latitude, longitude, client=client), place)


@_bridged
def todo_markdown(text: str, include_done: bool = False) -> str | None:
    return slip_from_text(text, include_done=include_done)


@_bridged
def find_place(name: str, *, client=None) -> dict:
    place = geocode.find_place(name, client=client)
    return {"name": place.name, "latitude": place.latitude, "longitude": place.longitude}


def protocol_constants() -> dict:
    return {
        "buffer_full": protocol.BUFFER_FULL_FRAME,
        "buffer_ready": protocol.BUFFER_READY_FRAME,
        "scanline_command": protocol.CMD_RAW_SCANLINE,
        "cancel_feed_packet": protocol.cmd_feed_paper(protocol.FINAL_FEED_DOTS),
        "print_width": protocol.PRINT_WIDTH,
    }


def dither_modes() -> list[str]:
    return list(images.DITHER_MODES)
