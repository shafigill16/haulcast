"""Hourly weather at one place, read at any moment."""

from collections.abc import Sequence
from dataclasses import dataclass
from math import ceil

from .risk import Conditions

HOUR = 3600


class ForecastGap(Exception):
    """There is no forecast for that place and time."""


@dataclass(frozen=True)
class HourlySeries:
    """Values one hour apart from `start` (unix seconds).

    Wind is the speed at the stamp. Gusts, rain and snow describe the hour that ends at the stamp.
    """

    start: int
    wind: Sequence[float | None]
    gusts: Sequence[float | None]
    rain: Sequence[float | None]
    snow: Sequence[float | None]
    timezone: str

    def at(self, when: float) -> Conditions:
        position = self._position(when)
        before, after = int(position), ceil(position)
        wind_before, wind_after = self._read(self.wind, before), self._read(self.wind, after)
        return Conditions(
            wind_mph=wind_before + (wind_after - wind_before) * (position - before),
            rain_in_hr=self._read(self.rain, after),
            snow_in_hr=self._read(self.snow, after),
        )

    def gust_at(self, when: float) -> float | None:
        return self.gusts[ceil(self._position(when))]

    def _position(self, when: float) -> float:
        position = (when - self.start) / HOUR
        if not 0 <= position <= len(self.wind) - 1:
            raise ForecastGap("The forecast does not cover this time.")
        return position

    @staticmethod
    def _read(values: Sequence[float | None], index: int) -> float:
        value = values[index]
        if value is None:
            raise ForecastGap("The forecast has no value for this time.")
        return value
