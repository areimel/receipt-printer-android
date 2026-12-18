import io
import json
import struct
from pathlib import Path

import httpx
import pytest
from PIL import Image

import receipt_bridge as bridge
from receipt_bridge import BridgeError
from receipt_printer.core import protocol

FIXTURE = json.loads((Path(__file__).parent / "weather_fixture.json").read_text())


def client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def split(blob: bytes) -> list[bytes]:
    out, i = [], 0
    while i < len(blob):
        (n,) = struct.unpack(">H", blob[i:i + 2])
        out.append(blob[i + 2:i + 2 + n])
        i += 2 + n
    assert i == len(blob)
    return out


def energy_of(rendered) -> int:
    packet = next(p for p in split(rendered.packets) if p[2] == protocol.CMD_SET_ENERGY)
    return struct.unpack("<H", packet[6:8])[0]


def test_render_markdown_framing_and_png():
    r = bridge.render_markdown("# Hi\n\nHello there\n")
    packets = split(r.packets)
    assert len(packets) == 5 + r.height + 1  # 4 setup, blank row, rows, feed
    assert r.scanlines == r.height + 1
    assert sum(protocol.is_scanline(p) for p in packets) == r.scanlines
    assert packets[-1] == protocol.cmd_feed_paper(protocol.FINAL_FEED_DOTS)
    img = Image.open(io.BytesIO(r.png))
    assert img.mode == "1" and img.size == (384, r.height) and r.width == 384


def test_energy_default_and_override():
    assert energy_of(bridge.render_markdown("hello")) == protocol.DEFAULT_ENERGY
    assert energy_of(bridge.render_markdown("hello", energy=1234)) == 1234
    assert energy_of(bridge.render_markdown("---\nenergy: 5000\n---\nhello", energy=1234)) == 5000
    assert energy_of(bridge.render_markdown("---\nenergy: 24000\n---\nhello", energy=1234)) == 24000


def test_design_error_has_line_number():
    with pytest.raises(BridgeError, match=r"^Line \d+: ") as info:
        bridge.render_markdown("hi\n\n!text(size=999): x\n")
    assert "Traceback" not in str(info.value)


def test_unexpected_exception_is_wrapped(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("secret")

    monkeypatch.setattr(bridge, "render_design", boom)
    with pytest.raises(BridgeError) as info:
        bridge.render_markdown("hi")
    assert isinstance(info.value.__cause__, RuntimeError)


@pytest.fixture
def photo(tmp_path):
    path = tmp_path / "p.png"
    Image.linear_gradient("L").resize((100, 60)).save(path)
    return str(path)


@pytest.mark.parametrize("mode", bridge.dither_modes())
def test_render_photo_each_dither(photo, mode):
    r = bridge.render_photo(photo, dither=mode)
    assert Image.open(io.BytesIO(r.png)).size == (384, r.height)
    assert r.scanlines == r.height + 1


def test_render_photo_rotation_energy_and_tone(photo):
    flat = bridge.render_photo(photo)
    turned = bridge.render_photo(photo, rotate=90, brightness=0.2, contrast=-0.2, energy=777)
    assert turned.height > flat.height  # 60x100 is taller than 100x60
    assert energy_of(turned) == 777


def test_render_photo_errors(tmp_path):
    with pytest.raises(BridgeError):
        bridge.render_photo(str(tmp_path / "missing.png"))
    bad = tmp_path / "bad.png"
    bad.write_bytes(b"not an image")
    with pytest.raises(BridgeError):
        bridge.render_photo(str(bad))
    with pytest.raises(BridgeError):
        bridge.render_photo(str(bad), rotate=45)


def test_dither_modes():
    assert bridge.dither_modes() == ["atkinson", "floyd-steinberg", "ordered", "threshold"]


def test_todo_markdown():
    assert bridge.todo_markdown("nothing here") is None
    md = bridge.todo_markdown("- [ ] buy milk\n- [x] done thing\n")
    assert "buy milk" in md


def test_weather_markdown_with_mock_client():
    md = bridge.weather_markdown(39.95, -75.16, "Philadelphia",
                                 client=client(lambda r: httpx.Response(200, json=FIXTURE)))
    assert "Philadelphia" in md


def test_weather_error():
    with pytest.raises(BridgeError, match="Could not fetch"):
        bridge.weather_markdown(0, 0, "x", client=client(lambda r: httpx.Response(500)))


def test_no_network_gets_a_plain_message():
    def offline(request):
        raise httpx.ConnectError("[Errno 101] Network is unreachable")

    with pytest.raises(BridgeError, match="^No internet connection"):
        bridge.weather_markdown(0, 0, "x", client=client(offline))
    with pytest.raises(BridgeError, match="^No internet connection"):
        bridge.find_place("paris", client=client(offline))


def test_find_place():
    data = {"results": [{"name": "Paris", "admin1": "Île-de-France", "country": "France",
                         "latitude": 48.85, "longitude": 2.35}]}
    got = bridge.find_place("paris", client=client(lambda r: httpx.Response(200, json=data)))
    assert got == {"name": "Paris, Île-de-France, France", "latitude": 48.85, "longitude": 2.35}
    with pytest.raises(BridgeError, match="No place found for 'zz'."):
        bridge.find_place("zz", client=client(lambda r: httpx.Response(200, json={})))
    with pytest.raises(BridgeError):
        bridge.find_place("zz", client=client(lambda r: httpx.Response(500)))


def test_protocol_constants():
    c = bridge.protocol_constants()
    assert c == {
        "buffer_full": protocol.BUFFER_FULL_FRAME,
        "buffer_ready": protocol.BUFFER_READY_FRAME,
        "scanline_command": 0xA2,
        "cancel_feed_packet": protocol.cmd_feed_paper(200),
        "print_width": 384,
    }
