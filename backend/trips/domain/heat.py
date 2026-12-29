"""A finer heatmap grid from the few places the forecast was asked for."""

from collections.abc import Mapping, Sequence
from math import floor

from .track import LatLon

FACTOR = 3
AROUND = (-1, 0, 1)


def refine(
    step: float,
    grid: Mapping[LatLon, Sequence[float]],
    checkpoints: Mapping[LatLon, Sequence[float]],
) -> tuple[float, dict[LatLon, list[float]]]:
    """Blend the hourly grid values to a third of the spacing, then raise it to the checkpoints.

    A checkpoint is a forecast for that exact place, so a blend must never look calmer than it.
    """
    coarse = {(round(lat / step), round(lon / step)): hours for (lat, lon), hours in grid.items()}
    fine: dict[tuple[int, int], list[float]] = {}
    for row, column in coarse:
        for i in AROUND:
            for j in AROUND:
                key = row * FACTOR + i, column * FACTOR + j
                fine[key] = _blend(coarse, key[0] / FACTOR, key[1] / FACTOR)

    fine_step = step / FACTOR
    for (lat, lon), hours in checkpoints.items():
        row, column = round(lat / fine_step), round(lon / fine_step)
        for i in AROUND:
            for j in AROUND:
                key = row + i, column + j
                if key in fine:
                    fine[key] = [max(pair) for pair in zip(fine[key], hours, strict=True)]
    return fine_step, {
        (round(row * fine_step, 4), round(column * fine_step, 4)): hours
        for (row, column), hours in fine.items()
    }


def _blend(coarse: Mapping, row: float, column: float) -> list[float]:
    """Bilinear, using only the corners that have a forecast."""
    top, left = floor(row), floor(column)
    corners = []
    for r in (top, top + 1):
        for c in (left, left + 1):
            weight = (1 - abs(row - r)) * (1 - abs(column - c))
            if weight > 1e-9 and (r, c) in coarse:
                corners.append((weight, coarse[r, c]))
    total = sum(weight for weight, _ in corners)
    hours = range(len(corners[0][1]))
    return [sum(weight * values[h] for weight, values in corners) / total for h in hours]
