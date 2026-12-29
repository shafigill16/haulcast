"""Routing services behind one small interface."""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from itertools import accumulate, pairwise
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

# Asked for on top of the best route.
ALTERNATIVES = 2

SERVICE = "The routing service"


class Router(Protocol):
    """Routes from the first stop to the last, the best one first."""

    name: str

    def routes(
        self, stops: Sequence[LatLon], departure: datetime, load_lb: float
    ) -> list[RouteTrack]: ...


def _get(client: httpx.Client, url: str, params: dict) -> httpx.Response:
    try:
        response = client.get(url, params=params)
    except httpx.HTTPError:
        raise ProviderError(f"{SERVICE} did not answer. Please try again.") from None
    if response.status_code == 429:
        raise ProviderError(f"{SERVICE} is busy right now. Please try again in a minute.")
    return response


class OsrmRouter:
    """The open OSRM service. It needs no key, but it knows cars, not trucks."""

    name = "OSRM (car profile)"

    def __init__(self, client: httpx.Client, base_url="https://router.project-osrm.org"):
        self.client, self.base_url = client, base_url

    def routes(self, stops, departure, load_lb):
        path = ";".join(f"{float(lon)},{float(lat)}" for lat, lon in stops)
        params = {
            "alternatives": ALTERNATIVES if len(stops) == 2 else "false",
            "overview": "full",
            "geometries": "geojson",
            "annotations": "duration,distance",
        }
        url = f"{self.base_url}/route/v1/driving/{path}"
        response = _get(self.client, url, params)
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
            "maxAlternatives": ALTERNATIVES if len(stops) == 2 else 0,
            "departAt": departure.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "extendedRouteRepresentation": ["distance", "travelTime"],
        }
        url = f"{self.base_url}/routing/1/calculateRoute/{path}/json"
        response = _get(self.client, url, params)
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
