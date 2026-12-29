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
