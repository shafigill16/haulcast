"""A route as a line with distance and time along it, and the checkpoints on it."""

from bisect import bisect_left
from collections.abc import Sequence
from dataclasses import dataclass
from math import asin, cos, radians, sin, sqrt

EARTH_RADIUS_MILES = 3958.8
MILES_PER_DEGREE = 69  # of latitude, near enough for grids

# An interval this close to the end would only repeat the last checkpoint.
MIN_LAST_SEGMENT_MILES = 0.5

# Coming back this close to a place already passed, after this long, is doubling back.
# Interchange loops are shorter, and mountain switchbacks stay further apart.
SAME_ROAD_MILES = 0.12
MIN_LOOP_MILES = 2.0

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

    def without_backtracking(self) -> "RouteTrack":
        """The route without stretches that leave the way and return to the same spot."""
        cuts = self._loops()
        if not cuts:
            return self
        points, miles, seconds = [], [], []
        skipped_miles = skipped_seconds = 0.0

        def add(point: TrackPoint) -> None:
            points.append((point.lat, point.lon))
            miles.append(point.mile - skipped_miles)
            seconds.append(point.seconds - skipped_seconds)

        i = 0
        for start, end in cuts:
            while self.miles[i] < start.mile:
                add(TrackPoint(*self.points[i], self.miles[i], self.seconds[i]))
                i += 1
            add(start)
            skipped_miles += end.mile - start.mile
            skipped_seconds += end.seconds - start.seconds
            while i < len(self.miles) and self.miles[i] <= end.mile:
                i += 1
        for j in range(i, len(self.miles)):
            add(TrackPoint(*self.points[j], self.miles[j], self.seconds[j]))
        return RouteTrack(points, miles, seconds)

    def _loops(self) -> list[tuple[TrackPoint, TrackPoint]]:
        """Where each loop leaves the way and where it returns, in order."""
        kept: list[TrackPoint] = []
        places: dict[tuple[int, int], list[int]] = {}
        cuts: list[tuple[TrackPoint, TrackPoint]] = []

        def place(point: TrackPoint) -> tuple[int, int]:
            return round(point.lat * 500), round(point.lon * 500)

        for point in self.sample(SAME_ROAD_MILES * 0.8):
            row, column = place(point)
            passed = [
                n
                for i in (-1, 0, 1)
                for j in (-1, 0, 1)
                for n in places.get((row + i, column + j), ())
                if point.mile - kept[n].mile > MIN_LOOP_MILES
                and haversine_miles((point.lat, point.lon), (kept[n].lat, kept[n].lon))
                < SAME_ROAD_MILES
            ]
            if passed:
                back_to = min(passed)
                while len(kept) > back_to + 1:
                    places[place(kept.pop())].pop()
                while cuts and cuts[-1][0].mile >= kept[-1].mile:
                    cuts.pop()
                cuts.append((kept[-1], point))
                continue
            places.setdefault((row, column), []).append(len(kept))
            kept.append(point)
        return cuts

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
