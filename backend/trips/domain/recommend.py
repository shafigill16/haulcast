"""Turns checkpoint risk into route totals, and ranks the routes."""

from collections.abc import Sequence
from dataclasses import dataclass

from .risk import RiskLevel


@dataclass(frozen=True)
class RouteScore:
    miles_by_level: dict[RiskLevel, float]
    average_risk: float
    duration_s: float

    @property
    def is_open(self) -> bool:
        return self.miles_by_level[RiskLevel.NO_TRAVEL] == 0

    @property
    def sort_key(self) -> tuple:
        """Fewest Severe miles, fewest High miles, lowest average risk, shortest time.

        Routes with No Travel miles come after every open route. Miles are compared to the whole
        mile and average risk to a tenth of a level: finer differences are forecast noise, and
        chasing them would trade hours of driving for nothing.
        """
        miles = self.miles_by_level
        return (
            not self.is_open,
            round(miles[RiskLevel.NO_TRAVEL]),
            round(miles[RiskLevel.SEVERE]),
            round(miles[RiskLevel.HIGH]),
            round(self.average_risk, 1),
            self.duration_s,
        )


def score_route(
    miles: Sequence[float], levels: Sequence[RiskLevel], duration_s: float
) -> RouteScore:
    """Each checkpoint stands for the road halfway to its neighbours, so the miles add up."""
    totals = dict.fromkeys(RiskLevel, 0.0)
    last = len(miles) - 1
    for i, level in enumerate(levels):
        start = miles[0] if i == 0 else (miles[i - 1] + miles[i]) / 2
        end = miles[last] if i == last else (miles[i] + miles[i + 1]) / 2
        totals[level] += end - start
    length = sum(totals.values())
    weighted = sum(level * total for level, total in totals.items())
    return RouteScore(totals, weighted / length if length else 0.0, duration_s)


def rank(scores: Sequence[RouteScore]) -> list[int]:
    """Indexes of the routes, best first."""
    return sorted(range(len(scores)), key=lambda i: scores[i].sort_key)
