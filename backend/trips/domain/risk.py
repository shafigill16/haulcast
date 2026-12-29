"""Weather risk at one checkpoint: the published thresholds plus the load rules."""

from bisect import bisect_right
from dataclasses import dataclass
from enum import IntEnum


class RiskLevel(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4


# Each number is where the next level starts, so a value on a shared edge takes the higher level.
WIND_MPH = (25, 35, 45, 55)
RAIN_IN_HR = (0.10, 0.25, 0.50)
SNOW_IN_HR = (0.5, 1.0, 2.0)

# The one exception: rain and snow close the road only *above* these amounts.
RAIN_NO_TRAVEL_ABOVE = 1.00
SNOW_NO_TRAVEL_ABOVE = 3.0


@dataclass(frozen=True)
class LoadRule:
    wind_from: float
    load_over_lb: int
    level: RiskLevel


# Strictest first: the first rule that applies wins.
LOAD_RULES = (
    LoadRule(wind_from=45, load_over_lb=30_000, level=RiskLevel.NO_TRAVEL),
    LoadRule(wind_from=35, load_over_lb=40_000, level=RiskLevel.SEVERE),
)


@dataclass(frozen=True)
class Conditions:
    wind_mph: float
    rain_in_hr: float
    snow_in_hr: float


@dataclass(frozen=True)
class Assessment:
    level: RiskLevel
    reasons: tuple[str, ...]


def assess(conditions: Conditions, load_lb: float) -> Assessment:
    """The worst of wind (raised by load), rain and snow, and what caused it."""
    wind_level, wind_reason = _wind(conditions.wind_mph, load_lb)
    rain, snow = conditions.rain_in_hr, conditions.snow_in_hr
    findings = (
        (wind_level, wind_reason),
        (_precipitation(rain, RAIN_IN_HR, RAIN_NO_TRAVEL_ABOVE), f"Rain {rain:.2f} in/hr"),
        (_precipitation(snow, SNOW_IN_HR, SNOW_NO_TRAVEL_ABOVE), f"Snow {snow:.1f} in/hr"),
    )
    worst = max(level for level, _ in findings)
    if worst == RiskLevel.LOW:
        return Assessment(worst, ())
    return Assessment(worst, tuple(reason for level, reason in findings if level == worst))


def _wind(mph: float, load_lb: float) -> tuple[RiskLevel, str]:
    level = RiskLevel(bisect_right(WIND_MPH, mph))
    reason = f"Wind {mph:.0f} mph"
    for rule in LOAD_RULES:
        if mph >= rule.wind_from and load_lb > rule.load_over_lb:
            if rule.level > level:
                return rule.level, f"{reason} with a load over {rule.load_over_lb:,} lb"
            break
    return level, reason


def _precipitation(amount: float, starts: tuple[float, ...], no_travel_above: float) -> RiskLevel:
    if amount > no_travel_above:
        return RiskLevel.NO_TRAVEL
    return RiskLevel(bisect_right(starts, amount))


def severity(conditions: Conditions, load_lb: float) -> float:
    """The same rules as `assess` on a smooth 0-4 scale, for the heatmap.

    The whole part is always the level; the fraction is how far into that level it is.
    """
    level = assess(conditions, load_lb).level
    if level == RiskLevel.NO_TRAVEL:
        return float(level)
    scales = (
        (conditions.wind_mph, WIND_MPH),
        (conditions.rain_in_hr, (*RAIN_IN_HR, RAIN_NO_TRAVEL_ABOVE)),
        (conditions.snow_in_hr, (*SNOW_IN_HR, SNOW_NO_TRAVEL_ABOVE)),
    )
    # A load rule can lift the level above the weather itself; the weather still sets the fraction.
    smooth = max(_position(value, starts) for value, starts in scales)
    fraction = smooth - int(smooth) if smooth < level else smooth - level
    return level + min(fraction, 0.999)


def _position(value: float, starts: tuple[float, ...]) -> float:
    band = bisect_right(starts, value)
    if band == len(starts):
        return float(band)
    low = starts[band - 1] if band else 0
    return band + (value - low) / (starts[band] - low)
