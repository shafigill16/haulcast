import pytest

from trips.domain.forecast import ForecastGap, HourlySeries

SERIES = HourlySeries(
    start=7200,
    wind=[10, 20, 30],
    gusts=[15, 25, 35],
    rain=[0.1, 0.2, 0.3],
    snow=[0, 1, 2],
    timezone="America/Chicago",
)


def test_wind_is_interpolated_between_hours():
    assert SERIES.at(7200 + 1800).wind_mph == 15


def test_rain_and_snow_come_from_the_hour_the_truck_is_in():
    # Totals are stamped at the end of their hour, so 02:30 belongs to the 03:00 value.
    now = SERIES.at(7200 + 1800)
    assert (now.rain_in_hr, now.snow_in_hr) == (0.2, 1)


def test_gusts_use_the_same_hour_as_rain():
    assert SERIES.gust_at(7200 + 1800) == 25


def test_exact_hour():
    assert SERIES.at(7200 + 3600).wind_mph == 20


@pytest.mark.parametrize("when", [7199, 7200 + 7201])
def test_outside_the_forecast(when):
    with pytest.raises(ForecastGap):
        SERIES.at(when)


def test_missing_value_is_a_gap_not_calm_weather():
    series = HourlySeries(0, [None, 5], [1, 1], [0, 0], [0, 0], "UTC")
    with pytest.raises(ForecastGap):
        series.at(0)
