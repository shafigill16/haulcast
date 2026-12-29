import pytest

from trips.domain.track import RouteTrack, haversine_miles

EAST = [(0.0, 0.0), (0.0, 1.0), (0.0, 2.0)]


def test_one_degree_at_the_equator():
    assert haversine_miles((0, 0), (0, 1)) == pytest.approx(69.1, abs=0.1)


def test_samples_start_end_and_every_interval():
    track = RouteTrack(points=EAST, miles=[0, 60, 120], seconds=[0, 3600, 10800])
    assert [s.mile for s in track.sample(50)] == [0, 50, 100, 120]


def test_eta_follows_the_speed_of_each_stretch():
    track = RouteTrack(points=EAST, miles=[0, 60, 120], seconds=[0, 3600, 10800])
    samples = track.sample(30)
    assert [s.seconds for s in samples] == [0, 1800, 3600, 7200, 10800]


def test_position_is_interpolated():
    track = RouteTrack(points=EAST, miles=[0, 60, 120], seconds=[0, 3600, 10800])
    assert track.sample(30)[1].lon == pytest.approx(0.5)


def test_no_tiny_last_segment_when_the_route_ends_on_an_interval():
    track = RouteTrack(points=EAST, miles=[0, 60, 100.0000001], seconds=[0, 1, 2])
    assert len(track.sample(50)) == 3


def test_route_shorter_than_the_interval_has_two_checkpoints():
    track = RouteTrack(points=EAST[:2], miles=[0, 4], seconds=[0, 300])
    assert [s.mile for s in track.sample(50)] == [0, 4]


def test_position_at_a_time():
    track = RouteTrack(points=EAST, miles=[0, 60, 120], seconds=[0, 3600, 10800])
    assert track.at_seconds(7200).mile == pytest.approx(90)
    assert track.at_seconds(99999).mile == 120


def path(points):
    miles = [0.0]
    for a, b in zip(points, points[1:], strict=False):
        miles.append(miles[-1] + haversine_miles(a, b))
    return RouteTrack(points, miles, [m * 60 for m in miles])


def east(start, end, lat=40.0):
    step = 0.01 if end > start else -0.01
    return [(lat, round(start + i * step, 4)) for i in range(round((end - start) / step) + 1)]


def north(start, end, lon):
    step = 0.01 if end > start else -0.01
    return [(round(start + i * step, 4), lon) for i in range(round((end - start) / step) + 1)]


def test_a_dead_end_and_back_is_cut_out():
    main = east(-100, -98)
    middle = main.index((40.0, -99.0))
    spur = north(40.01, 40.5, -99.0) + north(40.49, 40.01, -99.0)
    track = path([*main[: middle + 1], *spur, *main[middle:]]).without_backtracking()
    assert track.length_miles == pytest.approx(path(main).length_miles, rel=0.01)
    assert track.duration_s == pytest.approx(track.length_miles * 60)
    assert max(lat for lat, _ in track.points) < 40.05


def test_a_route_that_never_turns_back_is_unchanged():
    track = path([*east(-100, -99), *north(40.01, 41, -99.0)])
    assert track.without_backtracking() == track


def test_a_small_interchange_loop_is_kept():
    loop = [(40.0, -99.0), (40.004, -99.0), (40.004, -99.004), (40.0, -99.0)]
    track = path([(40.0, -99.5), *loop, (40.0, -98.5)])
    assert track.without_backtracking() == track
