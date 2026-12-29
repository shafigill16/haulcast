"""A route as a line with distance and time along it, and the checkpoints on it."""

from bisect import bisect_left
from collections.abc import Sequence
from dataclasses import dataclass
from math import asin, cos, radians, sin, sqrt

EARTH_RADIUS_MILES = 3958.8

# An interval this close to the end would only repeat the last checkpoint.
MIN_LAST_SEGMENT_MILES = 0.5

LatLon = tuple[float, float]


def haversine_miles(a: LatLon, b: LatLon) -> float:
    lat1, lon1, lat2, lon2 = map(radians, (*a, *b))
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_MILES * asin(sqrt(h))


@dataclass(frozen=True)
class TrackPoint:
    lat: float
    lon: float
    mile: float
    seconds: float


@dataclass(frozen=True)
class RouteTrack:
    points: Sequence[LatLon]
    miles: Sequence[float]
    seconds: Sequence[float]

    @property
    def length_miles(self) -> float:
        return self.miles[-1]

    @property
    def duration_s(self) -> float:
        return self.seconds[-1]

    def sample(self, interval_miles: float) -> list[TrackPoint]:
        """The start, every `interval_miles`, and the end."""
        samples, mile = [], 0.0
        while mile < self.length_miles - MIN_LAST_SEGMENT_MILES:
            samples.append(self._at(self.miles, mile))
            mile += interval_miles
        samples.append(self._at(self.miles, self.length_miles))
        return samples

    def at_seconds(self, seconds: float) -> TrackPoint:
        return self._at(self.seconds, seconds)

    def _at(self, axis: Sequence[float], value: float) -> TrackPoint:
        value = min(max(value, axis[0]), axis[-1])
        end = max(1, bisect_left(axis, value))
        start = end - 1
        span = axis[end] - axis[start]
        t = (value - axis[start]) / span if span else 0.0

        def between(a: float, b: float) -> float:
            return a + (b - a) * t

        (lat1, lon1), (lat2, lon2) = self.points[start], self.points[end]
        return TrackPoint(
            lat=between(lat1, lat2),
            lon=between(lon1, lon2),
            mile=between(self.miles[start], self.miles[end]),
            seconds=between(self.seconds[start], self.seconds[end]),
        )
