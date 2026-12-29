from datetime import UTC, datetime

import httpx
import pytest

from trips.providers.errors import NoRoute, ProviderError
from trips.providers.routing import OsrmRouter, TomTomRouter

DEPART = datetime(2090, 1, 2, 12, tzinfo=UTC)
A, B = (40.0, -100.0), (40.0, -90.0)


def client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_osrm_builds_distance_and_time_along_the_line():
    def handler(request):
        assert request.url.path.endswith("/-100.0,40.0;-90.0,40.0")
        route = {
            "geometry": {"coordinates": [[-100, 40], [-95, 40], [-90, 40]]},
            "legs": [{"annotation": {"distance": [1609.344, 3218.688], "duration": [60, 90]}}],
        }
        return httpx.Response(200, json={"code": "Ok", "routes": [route]})

    [route] = OsrmRouter(client(handler)).routes([A, B], DEPART, 40_000)
    assert route.miles == pytest.approx([0, 1, 3])
    assert route.seconds == [0, 60, 150]
    assert route.points[1] == (40, -95)


def test_osrm_no_route():
    router = OsrmRouter(client(lambda r: httpx.Response(400, json={"code": "NoRoute"})))
    with pytest.raises(NoRoute):
        router.routes([A, B], DEPART, 0)


def test_osrm_outage_is_a_provider_error():
    router = OsrmRouter(client(lambda r: httpx.Response(503, text="down")))
    with pytest.raises(ProviderError):
        router.routes([A, B], DEPART, 0)


def test_tomtom_sends_a_loaded_truck_and_fills_progress_gaps():
    seen = {}

    def handler(request):
        seen.update(request.url.params)
        route = {
            "legs": [
                {
                    "points": [
                        {"latitude": 0, "longitude": 0},
                        {"latitude": 0, "longitude": 1},
                        {"latitude": 0, "longitude": 2},
                    ]
                }
            ],
            "progress": [
                {"pointIndex": 0, "distanceInMeters": 0, "travelTimeInSeconds": 0},
                {"pointIndex": 2, "distanceInMeters": 3218.688, "travelTimeInSeconds": 100},
            ],
        }
        return httpx.Response(200, json={"routes": [route]})

    [route] = TomTomRouter(client(handler), "k").routes([A, B], DEPART, 40_000)
    assert seen["travelMode"] == "truck"
    assert int(seen["vehicleWeight"]) == 34019  # 40,000 lb load + 35,000 lb empty truck
    assert seen["vehicleMaxSpeed"] == "105"  # km/h, 65 mph
    assert seen["departAt"] == "2090-01-02T12:00:00Z"
    assert route.miles == pytest.approx([0, 1, 2])
    assert route.seconds == pytest.approx([0, 50, 100])


def test_provider_errors_never_carry_the_key():
    router = TomTomRouter(client(lambda r: httpx.Response(403)), "secret-key")
    with pytest.raises(ProviderError) as error:
        router.routes([A, B], DEPART, 0)
    assert "secret-key" not in str(error.value)


@pytest.mark.parametrize("router", [OsrmRouter, lambda c: TomTomRouter(c, "secret-key")])
@pytest.mark.parametrize(
    "answer", [{"text": "<html>"}, {"json": {"code": "Ok"}}, {"json": {"routes": [{"legs": []}]}}]
)
def test_a_malformed_answer_is_a_provider_error(router, answer):
    with pytest.raises(ProviderError):
        router(client(lambda r: httpx.Response(200, **answer))).routes([A, B], DEPART, 0)


def test_tomtom_is_never_asked_about_the_past():
    seen = {}

    def handler(request):
        seen.update(request.url.params)
        return httpx.Response(500)

    with pytest.raises(ProviderError):
        TomTomRouter(client(handler), "k").routes([A, B], datetime(2020, 1, 1, tzinfo=UTC), 0)
    assert datetime.fromisoformat(seen["departAt"]) > datetime.now(UTC)
