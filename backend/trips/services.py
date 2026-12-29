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
from .domain.departure import MIN_TIME_SAVED_S, better_departure
from .domain.forecast import HOUR, ForecastGap, HourlySeries
from .domain.heat import refine
from .domain.recommend import RouteScore, explain, format_duration, rank, score_route
from .domain.risk import assess, severity
from .domain.track import MILES_PER_DEGREE, LatLon, RouteTrack
from .providers.routing import OsrmRouter, Router, TomTomRouter
from .providers.weather import OpenMeteo

# The free weather plan counts every place as a call and allows 600 a minute, 10,000 a day.
CHECKPOINT_PLACES = 300
HEATMAP_PLACES = 120
HEATMAP_HOURS = 48

# How much later a departure may be suggested.
LATER_HOURS = 24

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
        longest = max(int(track.duration_s) for track in tracks)
        end = start + max(HEATMAP_HOURS * HOUR, LATER_HOURS * HOUR + longest)

        samples = [track.sample(trip.interval_miles) for track in tracks]
        spots = [(s.lat, s.lon) for route in samples for s in route]
        step, snapped = snap_points(spots, CHECKPOINT_PLACES)
        heat_step, heat_cells = corridor_cells(
            [[(s.lat, s.lon) for s in t.sample(CORRIDOR_SAMPLE_MILES)] for t in tracks],
            HEATMAP_PLACES,
        )
        weather = self.weather.series([*snapped, *heat_cells], start, end)

        cells = iter(snapped)
        places = [[weather[next(cells)] for _ in route] for route in samples]
        routes = [
            self._route(track, route, series, trip)
            for track, route, series in zip(tracks, samples, places, strict=True)
        ]
        order = rank([score for score, _ in routes])
        return {
            "routing": self.router.name,
            "timezone": str(trip.departure.tzinfo),
            "weather_grid_miles": round(step * MILES_PER_DEGREE),
            "recommendation": explain([routes[i][0] for i in order]),
            "better_departure": self._better_departure(tracks, samples, places, trip),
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
    def _better_departure(tracks, samples, places, trip: Trip) -> dict | None:
        """The same routes, with the same driving times, for every hour of the next day."""
        start = trip.departure.timestamp()

        def score(delay_h: int, track: RouteTrack, route, series) -> RouteScore:
            leave = start + delay_h * HOUR
            levels = [
                assess(place.at(leave + sample.seconds), trip.load_lb).level
                for sample, place in zip(route, series, strict=True)
            ]
            return score_route([sample.mile for sample in route], levels, track.duration_s)

        scores = []
        for delay_h in range(LATER_HOURS + 1):
            try:
                options = zip(tracks, samples, places, strict=True)
                scores.append([score(delay_h, *option) for option in options])
            except ForecastGap:
                break  # The forecast ends here. The hours before it still count.
        best = better_departure(scores)
        if best is None:
            if any(route.is_open for hour in scores for route in hour):
                return None
            text = f"No departure in the {LATER_HOURS} hours after this one has an open route."
            return {"departure": None, "text": text}

        # Worked out in UTC, because the clocks may change before the truck leaves.
        departure = trip.departure.astimezone(UTC) + timedelta(hours=best.delay_h)
        local = departure.astimezone(trip.departure.tzinfo)
        text = (
            f"Leave {_clock(local)} instead for a route with {best.describe()}. "
            f"It takes {format_duration(best.score.duration_s)}"
        )
        if best.saved_s >= MIN_TIME_SAVED_S:
            text += f" and still arrives {format_duration(best.saved_s)} sooner"
        text += "."
        return {"departure": local.strftime("%Y-%m-%dT%H:%M"), "text": text}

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
            "average_risk": round(score.average_risk, 1),
            "miles_by_level": {k.name: round(v, 1) for k, v in score.miles_by_level.items()},
            "line": [
                [round(lon, 5), round(lat, 5)]
                for lat, lon in simplify(track.points, LINE_TOLERANCE_DEG)
            ],
            "checkpoints": checkpoints,
        }


def _clock(when: datetime) -> str:
    return f"{when:%a} {when.hour % 12 or 12}:{when:%M %p}"


@cache
def http_client() -> httpx.Client:
    return httpx.Client(timeout=40, headers={"User-Agent": "haulcast/1.0"})


@cache
def get_planner() -> Planner:
    client = http_client()
    key = settings.TOMTOM_API_KEY
    router = TomTomRouter(client, key) if key else OsrmRouter(client)
    return Planner(router, OpenMeteo(client))
