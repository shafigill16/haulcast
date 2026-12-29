"""Turns checkpoint risk into route totals, ranks the routes and explains the choice."""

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

    def miles(self, level: RiskLevel) -> int:
        """Whole miles: finer differences are forecast noise, not safety."""
        return round(self.miles_by_level[level])

    @property
    def rounded_risk(self) -> float:
        """To a tenth of a level: chasing less could add hours of driving for nothing."""
        return round(self.average_risk, 1)

    @property
    def sort_key(self) -> tuple:
        """Fewest Severe miles, fewest High miles, lowest average risk, shortest time.

        Routes with No Travel miles come after every open route.
        """
        return (
            not self.is_open,
            self.miles(RiskLevel.NO_TRAVEL),
            self.miles(RiskLevel.SEVERE),
            self.miles(RiskLevel.HIGH),
            self.rounded_risk,
            self.duration_s,
        )


def score_route(
    miles: Sequence[float], levels: Sequence[RiskLevel], duration_s: float
) -> RouteScore:
    """Each checkpoint stands for the road halfway to its neighbors, so the miles add up."""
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


def explain(ranked: Sequence[RouteScore]) -> str:
    """Why the first route won, in one or two sentences. Follows `sort_key` rule by rule."""
    best = ranked[0]
    if not best.is_open:
        return (
            f"Do not depart at this time. Even the best route has {_closed_miles(best)}. "
            "Try another departure time."
        )
    if len(ranked) == 1:
        return "This is the only route found."
    second = ranked[1]
    if not second.is_open:
        return f"The next best route has {_closed_miles(second)}, so it is ruled out."

    extra = best.duration_s - min(score.duration_s for score in ranked)
    cost = (
        f"It takes {_duration(extra)} longer than the fastest."
        if extra >= 60
        else "It is also the fastest."
    )
    for level, name in ((RiskLevel.SEVERE, "Severe"), (RiskLevel.HIGH, "High")):
        mine, theirs = best.miles(level), second.miles(level)
        if mine != theirs:
            return f"{mine or 'No'} {name} miles, against {theirs} on the next best route. {cost}"
    if best.rounded_risk != second.rounded_risk:
        return (
            f"Lowest average risk: {best.rounded_risk}, against {second.rounded_risk} "
            f"on the next best route. {cost}"
        )
    faster = _duration(second.duration_s - best.duration_s)
    return f"Weather risk is equal on the best two routes, and this one is {faster} faster."


def _closed_miles(score: RouteScore) -> str:
    miles = max(1, score.miles(RiskLevel.NO_TRAVEL))
    return f"{miles} No Travel mile{'' if miles == 1 else 's'}"


def _duration(seconds: float) -> str:
    hours, minutes = divmod(round(seconds / 60), 60)
    return f"{hours} h {minutes} min" if hours else f"{minutes} min"
