"""Hourly forecasts from Open-Meteo, many places per request, cached per place."""

from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from itertools import batched

import httpx
from django.core.cache import cache

from trips.domain.forecast import HourlySeries
from trips.domain.track import LatLon

from .errors import ProviderError, reading

URL = "https://api.open-meteo.com/v1/forecast"
PLACES_PER_REQUEST = 100
CACHE_SECONDS = 60 * 60


class OpenMeteo:
    def __init__(self, client: httpx.Client):
        self.client = client

    def series(self, cells: Sequence[LatLon], start: int, end: int) -> dict[LatLon, HourlySeries]:
        """The forecast from `start` to `end` (unix seconds) for every cell."""
        # Dates are read in each place's own time zone, so a day of margin covers them all.
        first = (datetime.fromtimestamp(start, UTC) - timedelta(days=1)).date().isoformat()
        last = (datetime.fromtimestamp(end, UTC) + timedelta(days=1)).date().isoformat()
        keys = {cell: f"wx:{cell[0]}:{cell[1]}:{first}:{last}" for cell in dict.fromkeys(cells)}
        cached = cache.get_many(keys.values())
        found = {cell: cached[key] for cell, key in keys.items() if key in cached}
        missing = [cell for cell in keys if cell not in found]

        def load(batch: Sequence[LatLon]) -> dict[LatLon, HourlySeries]:
            fresh = self._fetch(batch, first, last)
            # Kept at once: if another batch fails, a retry does not pay for this one again.
            cache.set_many({keys[cell]: series for cell, series in fresh.items()}, CACHE_SECONDS)
            return fresh

        with ThreadPoolExecutor(4) as pool:
            for fresh in pool.map(load, batched(missing, PLACES_PER_REQUEST, strict=False)):
                found |= fresh
        return found

    def _fetch(self, cells: Sequence[LatLon], first: str, last: str) -> dict[LatLon, HourlySeries]:
        params = {
            "latitude": ",".join(str(lat) for lat, _ in cells),
            "longitude": ",".join(str(lon) for _, lon in cells),
            "hourly": "wind_speed_10m,wind_gusts_10m,rain,showers,snowfall",
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",
            "timeformat": "unixtime",
            "timezone": "auto",
            "start_date": first,
            "end_date": last,
        }
        try:
            response = self.client.get(URL, params=params)
        except httpx.HTTPError:
            raise ProviderError("The weather service did not answer. Please try again.") from None
        if response.status_code == 429:
            raise ProviderError("The weather service is busy. Please try again in a minute.")
        if response.status_code != 200:
            raise ProviderError("The weather service failed. Please try again.")
        with reading("The weather service"):
            body = response.json()
            places = body if isinstance(body, list) else [body]
            return {cell: _series(place) for cell, place in zip(cells, places, strict=True)}


def _series(place: dict) -> HourlySeries:
    hourly = place["hourly"]
    return HourlySeries(
        start=hourly["time"][0],
        wind=hourly["wind_speed_10m"],
        gusts=hourly["wind_gusts_10m"],
        # `rain` is steady rain only; thunderstorms are in `showers`.
        rain=[
            None if None in pair else sum(pair)
            for pair in zip(hourly["rain"], hourly["showers"], strict=True)
        ],
        snow=hourly["snowfall"],
        timezone=place["timezone"],
    )
