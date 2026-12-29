from trips.domain.corridor import corridor_cells, simplify, snap_points

LINE = [(40.0, -100.0 + i * 0.05) for i in range(201)]


def test_snap_keeps_the_finest_grid_that_fits_the_budget():
    step, cells = snap_points(LINE[:20], budget=500)
    assert step == 0.05
    assert len(set(cells)) == 20


def test_snap_coarsens_until_it_fits():
    step, cells = snap_points(LINE, budget=30)
    assert step > 0.05
    assert len(set(cells)) <= 30
    assert len(cells) == len(LINE)


def test_nearby_points_share_a_cell():
    _, cells = snap_points([(40.0, -100.0), (40.001, -100.001)], budget=10)
    assert cells[0] == cells[1]


def test_corridor_is_a_regular_grid_wider_than_the_road():
    step, cells = corridor_cells([LINE], budget=250)
    assert len(cells) == len(set(cells)) <= 250
    lats = {lat for lat, _ in cells}
    assert min(lats) < 40 < max(lats)
    assert all(abs(lat / step - round(lat / step)) < 1e-6 for lat in lats)


def test_simplify_drops_points_on_a_straight_line():
    assert simplify(LINE, 0.001) == [LINE[0], LINE[-1]]


def test_simplify_keeps_corners():
    corner = [(0.0, 0.0), (0.0, 1.0), (1.0, 1.0)]
    assert simplify(corner, 0.001) == corner
