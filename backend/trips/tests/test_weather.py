import httpx
import pytest

from trips.providers.errors import ProviderError
from trips.providers.weather import OpenMeteo

HOUR = 3600


def payload(lat):
    return {
        "timezone": "America/Denver",
        "hourly": {
            "time": [0, HOUR],
            "wind_speed_10m": [lat, lat],
            "wind_gusts_10m": [50, 50],
            "rain": [0.1, 0.1],
            "showers": [0.2, 0.2],
            "snowfall": [0, 0],
        },
    }


def service(calls, status=200):
    def handler(request):
        lats = request.url.params["latitude"].split(",")
        calls.append(len(lats))
        body = [payload(float(lat)) for lat in lats]
        return httpx.Response(status, json=body if len(body) > 1 else body[0])

    return OpenMeteo(httpx.Client(transport=httpx.MockTransport(handler)))


def test_each_place_gets_its_own_series_across_batches():
    calls = []
    cells = [(float(i % 80), float(i)) for i in range(150)]
    series = service(calls).series(cells, 0, HOUR)
    assert sum(calls) == 150 and max(calls) <= 100
    assert all(series[cell].at(0).wind_mph == cell[0] for cell in cells)


def test_rain_includes_showers():
    series = service([]).series([(1.0, 1.0)], 0, HOUR)
    assert series[(1.0, 1.0)].at(HOUR).rain_in_hr == pytest.approx(0.3)


def test_second_request_is_served_from_the_cache():
    calls = []
    weather = service(calls)
    weather.series([(1.0, 1.0), (2.0, 2.0)], 0, HOUR)
    weather.series([(1.0, 1.0), (3.0, 3.0)], 0, HOUR)
    assert calls == [2, 1]


def test_rate_limit_is_a_provider_error():
    with pytest.raises(ProviderError):
        service([], status=429).series([(1.0, 1.0), (2.0, 2.0)], 0, HOUR)


def test_a_failed_batch_does_not_waste_the_others():
    calls = []

    def handler(request):
        lats = request.url.params["latitude"].split(",")
        calls.append(len(lats))
        if len(lats) == 50 and calls.count(50) == 1:
            return httpx.Response(429)
        return httpx.Response(200, json=[payload(float(lat)) for lat in lats])

    weather = OpenMeteo(httpx.Client(transport=httpx.MockTransport(handler)))
    cells = [(float(i % 80), float(i)) for i in range(150)]
    with pytest.raises(ProviderError):
        weather.series(cells, 0, HOUR)
    weather.series(cells, 0, HOUR)
    assert sorted(calls) == [50, 50, 100]


def test_a_malformed_forecast_is_a_provider_error():
    transport = httpx.MockTransport(lambda r: httpx.Response(200, json={"oops": 1}))
    with pytest.raises(ProviderError):
        OpenMeteo(httpx.Client(transport=transport)).series([(1.0, 1.0)], 0, HOUR)
