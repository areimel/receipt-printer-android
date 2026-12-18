import httpx
import pytest

from receipt_weather.geocode import GeocodeError, Place, find_place


def client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_success_builds_display_name_and_query():
    seen = {}

    def handler(request):
        seen.update(request.url.params)
        return httpx.Response(200, json={"results": [
            {"name": "Philadelphia", "admin1": "Pennsylvania", "country": "United States",
             "latitude": 39.95, "longitude": -75.16}]})

    place = find_place(" Philadelphia ", client=client(handler))
    assert place == Place("Philadelphia, Pennsylvania, United States", 39.95, -75.16)
    assert seen["name"] == "Philadelphia" and seen["count"] == "1"
    assert seen["language"] == "en" and seen["format"] == "json"


def test_name_parts_are_deduplicated_and_optional():
    data = {"results": [{"name": "Singapore", "country": "Singapore", "latitude": 1.3, "longitude": 103.8}]}
    place = find_place("singapore", client=client(lambda r: httpx.Response(200, json=data)))
    assert place.name == "Singapore"


def test_not_found():
    for body in ({"generationtime_ms": 1.0}, {"results": []}):
        with pytest.raises(GeocodeError, match="No place found for 'xyz'."):
            find_place("xyz", client=client(lambda r, b=body: httpx.Response(200, json=b)))


def test_blank_name():
    with pytest.raises(GeocodeError):
        find_place("   ", client=client(lambda r: httpx.Response(200, json={})))


def test_http_and_network_errors_and_bad_json():
    with pytest.raises(GeocodeError, match="could not look up"):
        find_place("x", client=client(lambda r: httpx.Response(500)))

    def boom(request):
        raise httpx.ConnectError("no route")

    with pytest.raises(GeocodeError, match="could not look up"):
        find_place("x", client=client(boom))
    with pytest.raises(GeocodeError, match="invalid JSON"):
        find_place("x", client=client(lambda r: httpx.Response(200, content=b"nope")))


def test_malformed_result():
    with pytest.raises(GeocodeError):
        find_place("x", client=client(lambda r: httpx.Response(200, json={"results": [{"name": "A"}]})))
