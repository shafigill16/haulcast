from trips.domain.departure import Option, better_departure
from trips.domain.recommend import RouteScore
from trips.domain.risk import RiskLevel

L, M, H, S, N = RiskLevel
HOUR = 3600


def make(hours=10.0, no_travel=0.0, severe=0.0, high=0.0, avg=0.0):
    miles = {L: 0.0, M: 0.0, H: high, S: severe, N: no_travel}
    return RouteScore(miles_by_level=miles, average_risk=avg, duration_s=hours * HOUR)


def test_waits_for_a_storm_to_pass():
    options = [[make(severe=20)], [make(severe=9)], [make()], [make()]]
    assert better_departure(options) == Option(delay_h=2, score=options[2][0])


def test_nothing_to_suggest_when_leaving_now_is_as_good_as_it_gets():
    assert better_departure([[make()], [make()], [make()]]) is None


def test_a_later_start_wins_when_a_shorter_road_opens_and_the_truck_arrives_sooner():
    now = [make(hours=16), make(hours=10, severe=30)]
    later = [make(hours=16), make(hours=10)]
    assert better_departure([now, now, now, later]) == Option(delay_h=3, score=later[1])


def test_arriving_a_few_minutes_sooner_is_not_worth_a_new_plan():
    now = [make(hours=11.2), make(hours=10, severe=30)]
    assert better_departure([now, [make(hours=10)]]) is None


def test_never_suggests_a_closed_road():
    assert better_departure([[make(no_travel=50)], [make(no_travel=5)]]) is None


def test_the_safest_hour_beats_the_soonest_better_one():
    options = [[make(severe=20)], [make(high=9)], [make(high=2)]]
    assert better_departure(options).delay_h == 2


def test_text_for_a_clear_road():
    assert Option(2, make()).describe() == "no Severe or High miles"


def test_text_for_what_remains():
    assert Option(2, make(high=12)).describe() == "12 High miles and no Severe miles"
    assert Option(2, make(severe=1, high=0)).describe() == "1 Severe mile and no High miles"


def test_only_suggests_the_route_that_would_then_be_recommended():
    now = [make(hours=16), make(hours=10, severe=30)]
    later = [make(hours=16), make(hours=10, avg=1.0)]  # Quick, but not the one ranked first.
    assert better_departure([now, later]) is None


def test_knows_how_much_sooner_the_truck_arrives():
    now = [make(hours=16), make(hours=10, severe=30)]
    assert better_departure([now, now, [make(hours=16), make(hours=10)]]).saved_s == 4 * HOUR
