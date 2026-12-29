"""Routing services behind one small interface, and the search for three different routes."""

from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from itertools import accumulate, pairwise
from math import cos, radians
from typing import Protocol

import httpx

from trips.domain.track import LatLon, RouteTrack, haversine_miles

from .errors import NoRoute, ProviderError, reading

METERS_PER_MILE = 1609.344
KG_PER_LB = 0.45359237

# A typical empty tractor and 53 ft trailer; the driver only enters the load.
EMPTY_TRUCK_LB = 35_000

# Most fleets limit their trucks to about 65 mph, whatever the road allows.
TRUCK_MAX_KMH = 105

ROUTES_WANTED = 3
MAX_DETOUR_FACTOR = 1.6
SAME_ROUTE_SHARE = 0.85

SERVICE = "The routing service"


class Router(Protocol):
    name: str

    def routes(
        self, stops: Sequence[LatLon], departure: datetime, load_lb: float
    ) -> list[RouteTrack]: ...


def _get(client: httpx.Client, service: str, url: str, params: dict) -> httpx.Response:
    try:
        response = client.get(url, params=params)
    except httpx.HTTPError:
        raise ProviderError(f"{service} did not answer. Please try again.") from None
    if response.status_code == 429:
        raise ProviderError(f"{service} is busy right now. Please try again in a minute.")
    return response


class OsrmRouter:
    """The open OSRM service. It needs no key, but it knows cars, not trucks."""

    name = "OSRM (car profile)"

    def __init__(self, client: httpx.Client, base_url="https://router.project-osrm.org"):
        self.client, self.base_url = client, base_url

    def routes(self, stops, departure, load_lb):
        path = ";".join(f"{float(lon)},{float(lat)}" for lat, lon in stops)
        params = {
            "alternatives": ROUTES_WANTED if len(stops) == 2 else "false",
            "overview": "full",
            "geometries": "geojson",
            "annotations": "duration,distance",
        }
        url = f"{self.base_url}/route/v1/driving/{path}"
        response = _get(self.client, SERVICE, url, params)
        with reading(SERVICE):
            body = response.json() if response.status_code in (200, 400) else {}
        if body.get("code") in ("NoRoute", "NoSegment"):
            raise NoRoute("No road route was found between these places.")
        if body.get("code") != "Ok":
            raise ProviderError("The routing service failed. Please try again.")
        with reading(SERVICE):
            return [self._track(route) for route in body["routes"]]

    @staticmethod
    def _track(route: dict) -> RouteTrack:
        notes = [leg["annotation"] for leg in route["legs"]]
        meters = accumulate((d for n in notes for d in n["distance"]), initial=0)
        seconds = accumulate((d for n in notes for d in n["duration"]), initial=0)
        return RouteTrack(
            points=[(lat, lon) for lon, lat in route["geometry"]["coordinates"]],
            miles=[m / METERS_PER_MILE for m in meters],
            seconds=list(seconds),
        )


class TomTomRouter:
    """TomTom in truck mode, so weight, height and length limits shape the routes."""

    name = "TomTom (truck profile)"

    def __init__(self, client: httpx.Client, key: str, base_url="https://api.tomtom.com"):
        self.client, self.key, self.base_url = client, key, base_url

    def routes(self, stops, departure, load_lb):
        path = ":".join(f"{lat},{lon}" for lat, lon in stops)
        # The form accepts a truck that has just left; TomTom plans only from now on.
        departure = max(departure, datetime.now(UTC) + timedelta(minutes=1))
        params = {
            "key": self.key,
            "travelMode": "truck",
            "vehicleCommercial": "true",
            "vehicleWeight": round((load_lb + EMPTY_TRUCK_LB) * KG_PER_LB),
            "vehicleMaxSpeed": TRUCK_MAX_KMH,
            "vehicleLength": 21.3,
            "vehicleWidth": 2.6,
            "vehicleHeight": 4.11,
            "maxAlternatives": ROUTES_WANTED - 1 if len(stops) == 2 else 0,
            "departAt": departure.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "extendedRouteRepresentation": ["distance", "travelTime"],
        }
        url = f"{self.base_url}/routing/1/calculateRoute/{path}/json"
        response = _get(self.client, SERVICE, url, params)
        if response.status_code == 400 and "NO_ROUTE" in response.text.upper():
            raise NoRoute("No truck route was found between these places.")
        if response.status_code != 200:
            raise ProviderError("The routing service failed. Please try again.")
        with reading(SERVICE):
            return [self._track(route) for route in response.json()["routes"]]

    @staticmethod
    def _track(route: dict) -> RouteTrack:
        points = [(p["latitude"], p["longitude"]) for leg in route["legs"] for p in leg["points"]]
        miles, seconds = [0.0], [0.0]
        for a, b in pairwise(route["progress"]):
            line = points[a["pointIndex"] : b["pointIndex"] + 1]
            steps = list(accumulate((haversine_miles(*pair) for pair in pairwise(line)), initial=0))
            total = steps[-1] or 1.0
            for step in steps[1:]:
                share = step / total
                meters = _between(a["distanceInMeters"], b["distanceInMeters"], share)
                miles.append(meters / METERS_PER_MILE)
                seconds.append(_between(a["travelTimeInSeconds"], b["travelTimeInSeconds"], share))
        return RouteTrack(points, miles, seconds)


def _between(a: float, b: float, share: float) -> float:
    return a + (b - a) * share


def distinct(tracks: Sequence[RouteTrack]) -> list[RouteTrack]:
    """The tracks in order, without those that mostly repeat an earlier one."""
    if not tracks:
        return []
    # What counts as "the same road" grows with the trip: blocks in a city, miles across a country.
    cell_miles = min(3.0, max(0.25, tracks[0].length_miles / 100))
    kept: list[tuple[RouteTrack, set]] = []
    for track in tracks:
        cells = {
            (round(s.lat * 69 / cell_miles), round(s.lon * 69 / cell_miles))
            for s in track.sample(cell_miles / 2)
        }
        if all(len(cells & _widen(other)) / len(cells) < SAME_ROUTE_SHARE for _, other in kept):
            kept.append((track, cells))
    return [track for track, _ in kept]


def _widen(cells: set) -> set:
    return {(a + i, b + j) for a, b in cells for i in (-1, 0, 1) for j in (-1, 0, 1)}


def three_routes(
    router: Router, origin: LatLon, destination: LatLon, departure: datetime, load_lb: float
) -> list[RouteTrack]:
    """Three different routes, the fastest first.

    Services often return fewer alternatives than asked. The gap is filled with routes through
    a point to the side of the fastest one, unless that is absurdly longer.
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
