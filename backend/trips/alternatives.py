"""Finds three different routes, even when the routing service offers fewer."""

from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from math import cos, radians

from .domain.track import MILES_PER_DEGREE, LatLon, RouteTrack
from .providers.errors import NoRoute, ProviderError
from .providers.routing import Router

ROUTES_WANTED = 3

# A detour may take this many times as long as the best route before it stops being an option.
MAX_DETOUR_FACTOR = 1.6

# Routes that share more of their road than this are the same route to a driver.
SAME_ROUTE_SHARE = 0.85


def distinct(tracks: Sequence[RouteTrack]) -> list[RouteTrack]:
    """The tracks in order, without those that mostly repeat an earlier one."""
    if not tracks:
        return []
    # What counts as "the same road" grows with the trip: blocks in a city, miles across a country.
    cell_miles = min(3.0, max(0.25, tracks[0].length_miles / 100))
    scale = MILES_PER_DEGREE / cell_miles
    kept: list[tuple[RouteTrack, set]] = []
    for track in tracks:
        cells = {(round(s.lat * scale), round(s.lon * scale)) for s in track.sample(cell_miles / 2)}
        if all(len(cells & _widen(other)) / len(cells) < SAME_ROUTE_SHARE for _, other in kept):
            kept.append((track, cells))
    return [track for track, _ in kept]


def _widen(cells: set) -> set:
    return {(a + i, b + j) for a, b in cells for i in (-1, 0, 1) for j in (-1, 0, 1)}


def three_routes(
    router: Router, origin: LatLon, destination: LatLon, departure: datetime, load_lb: float
) -> list[RouteTrack]:
    """Three different routes, the best one first.

    Services often return fewer alternatives than asked. The gap is filled with routes through
    a point to the side of the best one, unless that is absurdly longer.
    """
    routes = distinct(router.routes([origin, destination], departure, load_lb))
    if len(routes) < ROUTES_WANTED:
        limit = min(route.duration_s for route in routes) * MAX_DETOUR_FACTOR

        def through(via: LatLon) -> list[RouteTrack]:
            try:
                found = router.routes([origin, via, destination], departure, load_lb)
            except (NoRoute, ProviderError):
                return []
            # A via point off the main road can send the route up a dead end and back.
            return [route.without_backtracking() for route in found]

        with ThreadPoolExecutor(4) as pool:
            found = [r for batch in pool.map(through, _via_points(routes[0])) for r in batch]
        extra = sorted((r for r in found if r.duration_s <= limit), key=lambda r: r.duration_s)
        routes = distinct([*routes, *extra])
    return routes[:ROUTES_WANTED]


def _via_points(track: RouteTrack) -> list[LatLon]:
    """Points left and right of the route's middle, near and far."""
    middle = track.at_seconds(track.duration_s / 2)
    (lat1, lon1), (lat2, lon2) = track.points[0], track.points[-1]
    squeeze = cos(radians(middle.lat))
    north, east = lat2 - lat1, (lon2 - lon1) * squeeze
    return [
        (middle.lat + east * offset, middle.lon - north * offset / squeeze)
        for offset in (0.12, -0.12, 0.25, -0.25)
    ]
