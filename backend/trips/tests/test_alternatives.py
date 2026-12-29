from datetime import UTC, datetime

import pytest

from trips.alternatives import distinct, three_routes
from trips.domain.track import RouteTrack

DEPART = datetime(2090, 1, 2, 12, tzinfo=UTC)
A, B = (40.0, -100.0), (40.0, -90.0)


def track(lat, seconds=1000.0):
    points = [(lat, -100 + i * 0.5) for i in range(21)]
    miles = [i * 26.0 for i in range(21)]
    return RouteTrack(points, miles, [seconds * i / 20 for i in range(21)])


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


def line(length_miles, shift=lambda mile: 0.0, step=0.5):
    count = round(length_miles / step)
    miles = [i * step for i in range(count + 1)]
    points = [(40 + shift(m) / 69, -120 + m / 52.9) for m in miles]
    return RouteTrack(points, miles, miles)


@pytest.mark.parametrize("length", [300, 1850, 2200, 2900])
@pytest.mark.parametrize("detour", [1, 3, 5, 7])
def test_a_small_local_detour_is_the_same_route_at_any_length(length, detour):
    aside = line(length, lambda mile: 4 if 100 < mile < 100 + detour else 0)
    late = RouteTrack(aside.points[3:], [m - 1.5 for m in aside.miles[3:]], aside.seconds[3:])
    assert len(distinct([line(length), late])) == 1


def test_parallel_roads_are_different_on_a_short_trip():
    assert len(distinct([line(31), line(31, lambda mile: 3.5)])) == 2
