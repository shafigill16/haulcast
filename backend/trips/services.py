"""Plans one trip: routes, checkpoints, weather on arrival, risk, ranking and heatmap."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import cache
from hashlib import sha256
from zoneinfo import ZoneInfo

import httpx
from django.conf import settings
from django.core.cache import caches

from .alternatives import ROUTES_WANTED, three_routes
from .domain.corridor import corridor_cells, simplify, snap_points
from .domain.forecast import HOUR, HourlySeries
from .domain.heat import refine
from .domain.recommend import RouteScore, explain, rank, score_route
from .domain.risk import assess, severity
from .domain.track import MILES_PER_DEGREE, LatLon, RouteTrack
from .providers.routing import OsrmRouter, Router, TomTomRouter
from .providers.weather import OpenMeteo

# The free weather plan counts every place as a call and allows 600 a minute, 10,000 a day.
CHECKPOINT_PLACES = 300
HEATMAP_PLACES = 120
HEATMAP_HOURS = 48
CORRIDOR_SAMPLE_MILES = 5
ROUTE_CACHE_SECONDS = 15 * 60

# About 1,000 feet: invisible at the closest zoom, and a tenth of the points.
LINE_TOLERANCE_DEG = 0.003


@dataclass(frozen=True)
class Trip:
    """What the driver asked for. The departure is in the origin's time zone."""

    origin: LatLon
    destination: LatLon
    departure: datetime
    load_lb: float
    interval_miles: int


class Planner:
    """Turns a trip into the full answer for the browser."""

    def __init__(self, router: Router, weather):
        self.router, self.weather = router, weather

    def plan(self, trip: Trip) -> dict:
        tracks = self._tracks(trip)
        start = int(trip.departure.timestamp())
        end = start + max(HEATMAP_HOURS * HOUR, *(int(t.duration_s) for t in tracks))

        samples = [track.sample(trip.interval_miles) for track in tracks]
        spots = [(s.lat, s.lon) for route in samples for s in route]
        step, snapped = snap_points(spots, CHECKPOINT_PLACES)
        heat_step, heat_cells = corridor_cells(
            [[(s.lat, s.lon) for s in t.sample(CORRIDOR_SAMPLE_MILES)] for t in tracks],
            HEATMAP_PLACES,
        )
        weather = self.weather.series([*snapped, *heat_cells], start, end)

        cells = iter(snapped)
        routes = [
            self._route(track, route, [weather[next(cells)] for _ in route], trip)
            for track, route in zip(tracks, samples, strict=True)
        ]
        order = rank([score for score, _ in routes])
        return {
            "routing": self.router.name,
            "timezone": str(trip.departure.tzinfo),
            "weather_grid_miles": round(step * MILES_PER_DEGREE),
            "recommendation": explain([routes[i][0] for i in order]),
            "routes": [routes[i][1] | {"rank": n} for n, i in enumerate(order, start=1)],
            "heatmap": self._heatmap(heat_step, heat_cells, set(snapped), weather, start, trip),
        }

    def _tracks(self, trip: Trip) -> list[RouteTrack]:
        """Long routes take many seconds to find, so a changed interval must not repeat that."""
        search = (trip.origin, trip.destination, trip.departure, trip.load_lb)
        key = "routes:" + sha256(repr((self.router.name, *search)).encode()).hexdigest()
        tracks = caches["routes"].get(key)
        if tracks is None:
            tracks = three_routes(self.router, *search)
            # Fewer may only mean the service was busy, so the next try searches again.
            if len(tracks) == ROUTES_WANTED:
                caches["routes"].set(key, tracks, ROUTE_CACHE_SECONDS)
        return tracks

    @staticmethod
    def _heatmap(step, cells, checkpoint_places, weather, start: int, trip: Trip) -> dict:
        hours = [start + h * HOUR for h in range(HEATMAP_HOURS + 1)]

        def by_hour(places) -> dict[LatLon, list[float]]:
            return {p: [severity(weather[p].at(t), trip.load_lb) for t in hours] for p in places}

        fine_step, points = refine(step, by_hour(cells), by_hour(checkpoint_places))
        return {
            "step_deg": fine_step,
            "hours": hours,
            "points": [
                {"lat": lat, "lon": lon, "severity": [round(value, 2) for value in values]}
                for (lat, lon), values in points.items()
            ],
        }

    def _route(
        self, track: RouteTrack, samples, series: list[HourlySeries], trip: Trip
    ) -> tuple[RouteScore, dict]:
        checkpoints, levels = [], []
        # In UTC, because adding hours to a local time is wrong on the night the clocks change.
        departure = trip.departure.astimezone(UTC)
        for sample, place in zip(samples, series, strict=True):
            eta = departure + timedelta(seconds=sample.seconds)
            when = eta.timestamp()
            now = place.at(when)
            result = assess(now, trip.load_lb)
            levels.append(result.level)
            checkpoints.append(
                {
                    "mile": round(sample.mile, 1),
                    "lat": round(sample.lat, 5),
                    "lon": round(sample.lon, 5),
                    "eta": eta.astimezone(ZoneInfo(place.timezone)).isoformat(timespec="minutes"),
                    "wind_mph": round(now.wind_mph, 1),
                    "gust_mph": place.gust_at(when),
                    "rain_in_hr": round(now.rain_in_hr, 2),
                    "snow_in_hr": round(now.snow_in_hr, 2),
                    "level": result.level.name,
                    "reasons": result.reasons,
                }
            )
        score = score_route([s.mile for s in samples], levels, track.duration_s)
        return score, {
            "distance_miles": round(track.length_miles, 1),
            "duration_s": round(track.duration_s),
            "arrival": checkpoints[-1]["eta"],
            "is_open": score.is_open,
            "max_level": max(levels).name,
            "average_risk": score.rounded_risk,
            "miles_by_level": {k.name: round(v, 1) for k, v in score.miles_by_level.items()},
            "line": [
                [round(lon, 5), round(lat, 5)]
                for lat, lon in simplify(track.points, LINE_TOLERANCE_DEG)
            ],
            "checkpoints": checkpoints,
        }


@cache
def http_client() -> httpx.Client:
    return httpx.Client(timeout=40, headers={"User-Agent": "haulcast/1.0"})


@cache
def get_planner() -> Planner:
    client = http_client()
    key = settings.TOMTOM_API_KEY
    router = TomTomRouter(client, key) if key else OsrmRouter(client)
    return Planner(router, OpenMeteo(client))
