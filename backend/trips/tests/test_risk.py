import pytest

from trips.domain.risk import Conditions, RiskLevel, assess

L, M, H, S, N = RiskLevel


def level(wind=0.0, rain=0.0, snow=0.0, load=0):
    return assess(Conditions(wind_mph=wind, rain_in_hr=rain, snow_in_hr=snow), load).level


@pytest.mark.parametrize(
    ("wind", "expected"),
    [(0, L), (24.9, L), (25, M), (34.9, M), (35, H), (44.9, H), (45, S), (54.9, S), (55, N)],
)
def test_wind_bands(wind, expected):
    assert level(wind=wind) == expected


@pytest.mark.parametrize(
    ("rain", "expected"),
    [(0.09, L), (0.10, M), (0.24, M), (0.25, H), (0.49, H), (0.50, S), (1.00, S), (1.01, N)],
)
def test_rain_bands(rain, expected):
    assert level(rain=rain) == expected


@pytest.mark.parametrize(
    ("snow", "expected"),
    [(0.4, L), (0.5, M), (0.9, M), (1.0, H), (1.9, H), (2.0, S), (3.0, S), (3.1, N)],
)
def test_snow_bands(snow, expected):
    assert level(snow=snow) == expected


@pytest.mark.parametrize(
    ("wind", "load", "expected"),
    [
        (45, 30_000, S),
        (45, 30_001, N),
        (54.9, 30_001, N),
        (35, 40_000, H),
        (35, 40_001, S),
        (44.9, 40_001, S),
        (34.9, 80_000, M),
        (55, 0, N),
    ],
)
def test_load_raises_wind_risk(wind, load, expected):
    assert level(wind=wind, load=load) == expected


def test_worst_condition_wins():
    assert level(wind=26, rain=0.3, snow=2.5) == S


def test_reasons_name_every_condition_at_the_worst_level():
    result = assess(Conditions(wind_mph=46, rain_in_hr=0.6, snow_in_hr=0.6), 0)
    assert result.reasons == ("Wind 46 mph", "Rain 0.60 in/hr")


def test_reason_mentions_the_load_when_the_load_raised_the_level():
    result = assess(Conditions(wind_mph=46, rain_in_hr=0, snow_in_hr=0), 35_000)
    assert result.reasons == ("Wind 46 mph with a load over 30,000 lb",)


def test_low_risk_has_no_reasons():
    assert assess(Conditions(1, 0, 0), 0).reasons == ()
