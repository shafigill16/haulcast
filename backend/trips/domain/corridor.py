"""Which places to ask the weather for, and lighter route lines for the browser."""

from collections.abc import Sequence
from math import hypot

from .track import LatLon

GRID_STEPS = (0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0)


def snap(point: LatLon, step: float) -> LatLon:
    """The center of the grid cell that holds this point."""
    return round(round(point[0] / step) * step, 4), round(round(point[1] / step) * step, 4)


def snap_points(points: Sequence[LatLon], budget: int) -> tuple[float, list[LatLon]]:
    """Every point moved to the finest grid that needs at most `budget` different places."""
    for step in GRID_STEPS:
        cells = [snap(point, step) for point in points]
        if len(set(cells)) <= budget:
            break
    return step, cells


def corridor_cells(lines: Sequence[Sequence[LatLon]], budget: int) -> tuple[float, list[LatLon]]:
    """An even grid over all the routes, one cell wider than the road on each side."""
    for step in GRID_STEPS:
        cells = set()
        for line in lines:
            for lat, lon in {snap(point, step) for point in line}:
                cells |= {
                    snap((lat + i * step, lon + j * step), step)
                    for i in (-1, 0, 1)
                    for j in (-1, 0, 1)
                }
        if len(cells) <= budget:
            break
    return step, sorted(cells)


def simplify(line: Sequence[LatLon], tolerance: float) -> list[LatLon]:
    """Douglas-Peucker with a stack, so long routes cannot hit the recursion limit."""
    keep = {0, len(line) - 1}
    stack = [(0, len(line) - 1)]
    while stack:
        first, last = stack.pop()
        worst, index = tolerance, None
        for i in range(first + 1, last):
            distance = _distance_to_segment(line[i], line[first], line[last])
            if distance > worst:
                worst, index = distance, i
        if index is not None:
            keep.add(index)
            stack += [(first, index), (index, last)]
    return [line[i] for i in sorted(keep)]


def _distance_to_segment(p: LatLon, a: LatLon, b: LatLon) -> float:
    dy, dx = b[0] - a[0], b[1] - a[1]
    length = dy * dy + dx * dx
    t = ((p[0] - a[0]) * dy + (p[1] - a[1]) * dx) / length if length else 0.0
    t = min(1.0, max(0.0, t))
    return hypot(p[0] - a[0] - t * dy, p[1] - a[1] - t * dx)
