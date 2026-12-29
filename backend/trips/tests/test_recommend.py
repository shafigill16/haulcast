from trips.domain.recommend import RouteScore, explain, rank, score_route
from trips.domain.risk import RiskLevel

L, M, H, S, N = RiskLevel


def make(no_travel=0.0, severe=0.0, high=0.0, avg=0.0, seconds=0.0):
    miles = {L: 0.0, M: 0.0, H: high, S: severe, N: no_travel}
    return RouteScore(miles_by_level=miles, average_risk=avg, duration_s=seconds)


def test_fewest_severe_miles_beats_everything_below_it():
    assert rank([make(severe=20, seconds=1), make(severe=10, high=99, avg=3, seconds=9)])[0] == 1


def test_high_miles_break_a_severe_tie():
    assert rank([make(severe=5, high=30), make(severe=5, high=10, avg=2)])[0] == 1


def test_average_risk_breaks_a_high_tie():
    assert rank([make(avg=1.5, seconds=1), make(avg=0.5, seconds=9)])[0] == 1


def test_travel_time_breaks_a_full_tie():
    assert rank([make(seconds=200), make(seconds=100)]) == [1, 0]


def test_any_no_travel_route_ranks_below_every_open_route():
    assert rank([make(no_travel=1), make(severe=500, high=500, avg=3, seconds=9)]) == [1, 0]


def test_fewest_no_travel_miles_wins_when_every_route_is_closed():
    assert rank([make(no_travel=50), make(no_travel=10, severe=90)])[0] == 1


def test_differences_under_a_mile_do_not_outweigh_travel_time():
    assert rank([make(severe=10.0, seconds=900), make(severe=10.3, seconds=100)])[0] == 1


def test_checkpoints_share_the_miles_between_them():
    score = score_route([0, 50, 100], [L, S, L], duration_s=60)
    assert score.miles_by_level == {L: 50, M: 0, H: 0, S: 50, N: 0}
    assert score.average_risk == 1.5


def test_miles_add_up_with_a_short_last_segment():
    score = score_route([0, 50, 60], [H, L, S], duration_s=60)
    assert sum(score.miles_by_level.values()) == 60
    assert score.miles_by_level[S] == 5


def test_route_open_only_without_no_travel_miles():
    assert make(severe=1).is_open
    assert not make(no_travel=0.1).is_open


def test_nearly_equal_risk_does_not_cost_hours():
    assert rank([make(avg=0.02, seconds=57_800), make(avg=0.15, seconds=37_000)])[0] == 1


def test_there_is_no_cliff_between_nearly_equal_risks():
    for low in (0.0, 0.04, 0.06, 0.24, 0.26, 0.49, 0.51):
        assert rank([make(avg=low, seconds=200), make(avg=low + 0.2, seconds=100)])[0] == 1
        assert rank([make(avg=low, seconds=200), make(avg=low + 0.3, seconds=100)])[0] == 0


def test_every_route_is_ranked_once():
    scores = [make(avg=0.5), make(severe=3), make(no_travel=1), make(avg=0.1, seconds=5)]
    assert rank(scores) == [3, 0, 1, 2]


def test_reason_names_the_first_rule_that_separates_the_best_two():
    best, other = make(seconds=9000), make(severe=40, seconds=7200)
    assert explain([best, other]) == (
        "No Severe miles, against 40 on the next best route. "
        "It takes 30 min longer than the fastest."
    )


def test_reason_says_when_the_best_is_also_the_fastest():
    assert explain([make(high=5, seconds=60), make(high=9, seconds=120)]) == (
        "5 High miles, against 9 on the next best route. It is also the fastest."
    )


def test_reason_for_average_risk():
    assert explain([make(avg=0.2, seconds=60), make(avg=0.9, seconds=60)]) == (
        "Lowest average risk: 0.2, against 0.9 on the next best route. It is also the fastest."
    )


def test_reason_for_travel_time():
    assert explain([make(seconds=7200), make(seconds=11_000)]) == (
        "Weather risk is about equal on the best two routes, and this one is 1 h 3 min faster."
    )


def test_reason_when_the_next_route_is_closed():
    assert explain([make(), make(no_travel=12)]) == (
        "The next best route has 12 No Travel miles, so it is ruled out."
    )


def test_no_route_is_recommended_when_all_are_closed():
    assert explain([make(no_travel=0.3), make(no_travel=12)]) == (
        "Do not depart at this time. Even the best route has 1 No Travel mile."
    )


def test_reason_for_a_single_route():
    assert explain([make()]) == "This is the only route found."
