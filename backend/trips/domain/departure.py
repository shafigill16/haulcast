"""Looks for a later start that is safer, or as safe and home sooner."""

from collections.abc import Sequence
from dataclasses import dataclass, field, replace

from .recommend import RouteScore, rank
from .risk import RiskLevel

HOUR = 3600

# Arriving less than this sooner is not worth changing the plan for.
MIN_TIME_SAVED_S = 30 * 60


@dataclass(frozen=True)
class Option:
    """Leaving `delay_h` hours later, on the route with this score."""

    delay_h: int
    score: RouteScore
    # How much sooner the truck arrives than when it leaves as planned. Negative is later.
    saved_s: float = field(default=0, compare=False)

    @property
    def arrival_s(self) -> float:
        """Seconds from the original departure to the arrival."""
        return self.delay_h * HOUR + self.score.duration_s

    def describe(self) -> str:
        severe, high = self.score.miles(RiskLevel.SEVERE), self.score.miles(RiskLevel.HIGH)
        if not severe and not high:
            return "no Severe or High miles"
        parts = [(severe, "Severe"), (high, "High")] if severe else [(high, "High"), (0, "Severe")]
        return " and ".join(
            f"{count or 'no'} {name} mile{'' if count == 1 else 's'}" for count, name in parts
        )


def better_departure(scores_by_delay: Sequence[Sequence[RouteScore]]) -> Option | None:
    """The best later start, or None when leaving as planned is as good or no road is open.

    `scores_by_delay[h]` holds the score of every route when the truck leaves `h` hours later. Only
    the route that would be recommended at that hour counts, so the two never disagree.
    """
    options = [Option(h, scores[rank(scores)[0]]) for h, scores in enumerate(scores_by_delay)]
    now = options[0]
    best = min(options, key=lambda option: (option.score.danger, option.arrival_s))
    if best is now or not best.score.is_open:
        return None
    best = replace(best, saved_s=now.arrival_s - best.arrival_s)
    safer = best.score.danger < now.score.danger
    return best if safer or best.saved_s >= MIN_TIME_SAVED_S else None
