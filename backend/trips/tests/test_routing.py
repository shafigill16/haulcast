from datetime import UTC, datetime

import httpx
import pytest

from trips.domain.track import RouteTrack
from trips.providers.errors import NoRoute, ProviderError
from trips.providers.routing import OsrmRouter, TomTomRouter, distinct, three_routes

DEPART = datetime(2027, 1, 2, 12, tzinfo=UTC)
A, B = (40.0, -100.0), (40.0, -90.0)


def client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def track(lat, seconds=1000.0):
    points = [(lat, -100 + i * 0.5) for i in range(21)]
    miles = [i * 26.0 for i in range(21)]
    return RouteTrack(points, miles, [seconds * i / 20 for i in range(21)])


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
    assert seen["departAt"] == "2027-01-02T12:00:00Z"
    assert route.miles == pytest.approx([0, 1, 2])
    assert route.seconds == pytest.approx([0, 50, 100])


def test_provider_errors_never_carry_the_key():
    router = TomTomRouter(client(lambda r: httpx.Response(403)), "secret-key")
    with pytest.raises(ProviderError) as error:
        router.routes([A, B], DEPART, 0)
    assert "secret-key" not in str(error.value)


def test_near_identical_routes_are_dropped():
    assert len(distinct([track(40.0), track(40.001), track(41.0)])) == 2


class FakeRouter:
    name = "fake"

    def __init__(self, direct, detours):
        self.direct, self.detours, self.calls = direct, detours, 0

    def routes(self, stops, departure, load_lb):
        if len(stops) == 2:
            return self.direct
        self.calls += 1
        lat = 41.0 if stops[1][0] > 40 else 39.0
        return [track(lat, self.detours)]


def test_no_detours_are_needed_when_the_service_gives_three():
    router = FakeRouter([track(40), track(41), track(42)], 1)
    assert len(three_routes(router, A, B, DEPART, 0)) == 3
    assert router.calls == 0


def test_missing_alternatives_come_from_via_points():
    router = FakeRouter([track(40)], 1200)
    assert len(three_routes(router, A, B, DEPART, 0)) == 3


def test_absurdly_long_detours_are_not_offered():
    router = FakeRouter([track(40)], 5000)
    assert len(three_routes(router, A, B, DEPART, 0)) == 1


def test_a_detour_that_only_backtracks_is_not_a_new_route():
    main = track(40)

    class DeadEnd:
        name = "dead end"

        def routes(self, stops, departure, load_lb):
            if len(stops) == 2:
                return [main]
            out = [(40 + i * 0.01, -95.0) for i in range(1, 60)]
            points = [*main.points[:11], *out, *reversed(out), *main.points[10:]]
            extra = len(points) - len(main.points)
            miles = [*main.miles[:11], *(260 + 0.7 * i for i in range(1, extra + 1))]
            miles += [m + 0.7 * extra for m in main.miles[11:]]
            return [RouteTrack(points, miles, [float(m) for m in miles])]

    assert len(three_routes(DeadEnd(), A, B, DEPART, 0)) == 1
