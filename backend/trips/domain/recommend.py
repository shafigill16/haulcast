"""Turns checkpoint risk into route totals, ranks the routes and explains the choice."""

from collections.abc import Sequence
from dataclasses import dataclass

from .risk import RiskLevel

# Average risk this close, in levels, counts as equal: chasing less could cost hours of driving.
EQUAL_RISK = 0.25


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
    def danger(self) -> tuple:
        """What makes a route worse, most serious first. Any No Travel mile outweighs the rest."""
        return (
            not self.is_open,
            self.miles(RiskLevel.NO_TRAVEL),
            self.miles(RiskLevel.SEVERE),
            self.miles(RiskLevel.HIGH),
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
    """Indexes of the routes, best first.

    Fewest No Travel, Severe and High miles, then lowest average risk, then shortest time.
    """
    left = list(range(len(scores)))
    order = []
    while left:
        least = min(scores[i].danger for i in left)
        safest = [i for i in left if scores[i].danger == least]
        lowest = min(scores[i].average_risk for i in safest)
        equal = [i for i in safest if scores[i].average_risk <= lowest + EQUAL_RISK]
        best = min(equal, key=lambda i: scores[i].duration_s)
        order.append(best)
        left.remove(best)
    return order


def explain(ranked: Sequence[RouteScore]) -> str:
    """Why the first route won, in one or two sentences. Follows `rank` rule by rule."""
    best = ranked[0]
    if not best.is_open:
        return f"Do not depart at this time. Even the best route has {_closed_miles(best)}."
    if len(ranked) == 1:
        return "This is the only route found."
    second = ranked[1]
    if not second.is_open:
        return f"The next best route has {_closed_miles(second)}, so it is ruled out."

    extra = best.duration_s - min(score.duration_s for score in ranked)
    cost = (
        f"It takes {format_duration(extra)} longer than the fastest."
        if extra >= 60
        else "It is also the fastest."
    )
    for level, name in ((RiskLevel.SEVERE, "Severe"), (RiskLevel.HIGH, "High")):
        mine, theirs = best.miles(level), second.miles(level)
        if mine != theirs:
            return f"{mine or 'No'} {name} miles, against {theirs} on the next best route. {cost}"
    if second.average_risk > best.average_risk + EQUAL_RISK:
        return (
            f"Lowest average risk: {best.average_risk:.1f}, against {second.average_risk:.1f} "
            f"on the next best route. {cost}"
        )
    faster = format_duration(second.duration_s - best.duration_s)
    return f"Weather risk is about equal on the best two routes, and this one is {faster} faster."


def _closed_miles(score: RouteScore) -> str:
    miles = max(1, score.miles(RiskLevel.NO_TRAVEL))
    return f"{miles} No Travel mile{'' if miles == 1 else 's'}"


def format_duration(seconds: float) -> str:
    hours, minutes = divmod(round(seconds / 60), 60)
    return f"{hours} h {minutes} min" if hours else f"{minutes} min"
