import pytest

from trips.domain.heat import refine


def at(result, lat, lon):
    return next(v for (a, b), v in result.items() if abs(a - lat) < 1e-6 and abs(b - lon) < 1e-6)


def test_values_blend_between_grid_points():
    step, fine = refine(0.3, {(0.0, 0.0): [0.0], (0.0, 0.3): [3.0]}, {})
    assert step == pytest.approx(0.1)
    assert at(fine, 0, 0.1) == [pytest.approx(1)]
    assert at(fine, 0, 0.2) == [pytest.approx(2)]


def test_missing_neighbours_do_not_count_as_calm():
    _, fine = refine(0.3, {(0.0, 0.0): [2.0]}, {})
    assert all(value == [pytest.approx(2)] for value in fine.values())


def test_a_checkpoint_raises_the_map_around_it():
    _, fine = refine(0.3, {(0.0, 0.0): [1.0, 1.0]}, {(0.0, 0.0): [4.0, 0.5]})
    assert at(fine, 0, 0) == [4.0, 1.0]
    assert at(fine, 0.1, -0.1) == [4.0, 1.0]


def test_the_fine_grid_is_even_without_repeats():
    coarse = {(i * 0.3, j * 0.3): [0.0] for i in range(2) for j in range(2)}
    _, fine = refine(0.3, coarse, {})
    assert len(fine) == 36
