import pytest

from trips.domain.risk import Conditions, assess, severity


@pytest.mark.parametrize(
    ("conditions", "expected"),
    [
        (Conditions(0, 0, 0), 0),
        (Conditions(12.5, 0, 0), 0.5),
        (Conditions(30, 0, 0), 1.5),
        (Conditions(0, 0.75, 0), 3.5),
        (Conditions(90, 0, 0), 4),
        (Conditions(5, 0, 1.5), 2.5),
    ],
)
def test_severity_moves_smoothly_between_levels(conditions, expected):
    assert severity(conditions, 0) == pytest.approx(expected)


@pytest.mark.parametrize("load", [0, 35_000, 45_000])
@pytest.mark.parametrize("wind", [0, 24, 25, 36, 44, 46, 54, 55, 70])
def test_severity_never_disagrees_with_the_level(wind, load):
    conditions = Conditions(wind, 0, 0)
    assert int(severity(conditions, load)) == assess(conditions, load).level
