from dataclasses import replace
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.utils import timezone

from trips import views
from trips.domain.forecast import HourlySeries
from trips.domain.track import RouteTrack
from trips.providers.errors import NoRoute, ProviderError
from trips.services import Planner, Trip

HOUR = 3600


def track(lat, seconds):
    points = [(lat, -100 + i * 0.5) for i in range(21)]
    return RouteTrack(points, [i * 26.0 for i in range(21)], [seconds * i / 20 for i in range(21)])


class Router:
    name = "test"

    def routes(self, stops, departure, load_lb):
        return [track(40.0, 8 * HOUR), track(42.0, 9 * HOUR), track(44.0, 10 * HOUR)]


class StormInTheSouth:
    """46 mph wind below 41 degrees north, calm elsewhere."""

    def series(self, cells, start, end):
        hours = (end - start) // HOUR + 3
        base = start - start % HOUR

        def one(lat):
            wind = [46 if lat < 41 else 5] * hours
            zero = [0] * hours
            return HourlySeries(base, wind, wind, zero, zero, "America/Chicago")

        return {cell: one(cell[0]) for cell in cells}


def body(**changes):
    departure = timezone.now() + timedelta(hours=5)
    place = {"name": "Here", "lat": 40, "lon": -100, "timezone": "America/Chicago"}
    return {
        "origin": place,
        "destination": place | {"name": "There", "lon": -90},
        "departure": departure.strftime("%Y-%m-%dT%H:%M"),
        "load_lb": 20000,
        "interval_miles": 50,
    } | changes


@pytest.fixture
def plan(client, monkeypatch):
    planner = Planner(Router(), StormInTheSouth())
    monkeypatch.setattr(views, "get_planner", lambda: planner)

    def post(planner_override=None, **changes):
        if planner_override:
            monkeypatch.setattr(views, "get_planner", lambda: planner_override)
        return client.post("/api/trips/plan/", body(**changes), content_type="application/json")

    return post


def test_recommends_the_calm_route_over_the_fast_one(plan):
    data = plan().json()
    assert len(data["routes"]) == 3
    best = data["routes"][0]
    assert best["rank"] == 1 and best["duration_s"] == 9 * HOUR
    assert data["routes"][2]["miles_by_level"]["SEVERE"] == 520


def test_a_heavy_load_closes_the_windy_route(plan):
    data = plan(load_lb=35000).json()
    assert data["routes"][2]["is_open"] is False
    assert data["routes"][2]["max_level"] == "NO_TRAVEL"
    assert "35" not in data["routes"][0]["max_level"]


def test_checkpoints_follow_the_interval(plan):
    for interval, count in ((10, 53), (25, 22), (50, 12)):
        points = plan(interval_miles=interval).json()["routes"][0]["checkpoints"]
        assert len(points) == count


def test_departure_is_read_in_the_origins_time_zone(plan):
    data = plan(departure=(timezone.now() + timedelta(days=1)).strftime("%Y-%m-%dT12:00")).json()
    first = data["routes"][0]["checkpoints"][0]
    assert datetime.fromisoformat(first["eta"]).hour == 12
    assert datetime.fromisoformat(first["eta"]).utcoffset() in (
        timedelta(hours=-6),
        timedelta(hours=-5),
    )


def test_heatmap_has_49_hours_for_every_point(plan):
    heat = plan().json()["heatmap"]
    assert len(heat["hours"]) == 49
    assert heat["points"] and all(len(p["severity"]) == 49 for p in heat["points"])


@pytest.mark.parametrize(
    "changes",
    [
        {"load_lb": -1},
        {"interval_miles": 30},
        {"departure": "2020-01-01T00:00"},
        {"departure": "2099-01-01T00:00"},
        {"origin": {"name": "x", "lat": 99, "lon": 0, "timezone": "UTC"}},
        {"origin": {"name": "x", "lat": 9, "lon": 0, "timezone": "Mars/Base"}},
    ],
)
def test_bad_input_is_a_400(plan, changes):
    assert plan(**changes).status_code == 400


def test_same_origin_and_destination_is_a_400(plan):
    assert plan(destination=body()["origin"]).status_code == 400


@pytest.mark.parametrize(("error", "status"), [(NoRoute("none"), 422), (ProviderError("x"), 502)])
def test_provider_failures_have_their_own_status(plan, error, status):
    class Broken:
        name = "broken"

        def routes(self, *args):
            raise error

    response = plan(Planner(Broken(), StormInTheSouth()))
    assert response.status_code == status
    assert response.json()["detail"]


def test_heatmap_agrees_with_all_low_risk(plan):
    heat = plan(load_lb=0).json()["heatmap"]
    calm = [p for p in heat["points"] if p["lat"] > 42]
    assert calm and all(max(p["severity"]) < 1 for p in calm)


def test_heatmap_shows_a_storm_that_only_a_checkpoint_sees(plan):
    class NarrowStorm(StormInTheSouth):
        """Calm at every heatmap grid point; a storm at the one checkpoint between them."""

        def series(self, cells, start, end):
            found = super().series(cells, start, end)
            hours = len(next(iter(found.values())).wind)
            for lat, lon in cells:
                stormy = 70 if (lat, lon) == storm else 5
                found[lat, lon] = HourlySeries(
                    start - start % HOUR,
                    *([stormy] * hours, [0] * hours, [0] * hours, [0] * hours),
                    "America/Chicago",
                )
            return found

    storm = (40.0, -99.05)
    data = plan(Planner(Router(), NarrowStorm())).json()
    south = next(r for r in data["routes"] if r["checkpoints"][0]["lat"] == 40)
    assert south["checkpoints"][1]["level"] == "NO_TRAVEL"
    assert max(max(p["severity"]) for p in data["heatmap"]["points"]) == 4


class CountingRouter(Router):
    def __init__(self):
        self.calls = 0

    def routes(self, *args):
        self.calls += 1
        return super().routes(*args)


def test_a_new_interval_reuses_the_routes(plan):
    router = CountingRouter()
    planner = Planner(router, StormInTheSouth())
    plan(planner, interval_miles=50)
    assert plan(planner, interval_miles=10).status_code == 200
    assert router.calls == 1


def test_a_new_load_asks_for_new_routes(plan):
    router = CountingRouter()
    planner = Planner(router, StormInTheSouth())
    plan(planner, load_lb=20_000)
    plan(planner, load_lb=45_000)
    assert router.calls == 2


def test_arrival_is_right_when_the_clocks_change_on_the_way():
    chicago = ZoneInfo("America/Chicago")
    trip = Trip((40, -100), (40, -90), datetime(2027, 3, 13, 20, tzinfo=chicago), 0, 50)
    route = Planner(Router(), StormInTheSouth()).plan(trip)["routes"][0]
    start, end = (datetime.fromisoformat(route["checkpoints"][i]["eta"]) for i in (0, -1))
    assert (end - start).total_seconds() == route["duration_s"]
    assert start.hour == 20


def test_the_plan_names_the_departure_time_zone(plan):
    assert plan().json()["timezone"] == "America/Chicago"


def test_a_short_answer_is_not_kept(plan):
    """The service was busy for the detours, so the next try must search again."""

    class BusyForDetours(CountingRouter):
        def routes(self, stops, *args):
            self.calls += 1
            if len(stops) > 2:
                raise ProviderError("busy")
            return [track(40.0, 8 * HOUR)]

    router = BusyForDetours()
    planner = Planner(router, StormInTheSouth())
    plan(planner)
    before = router.calls
    plan(planner)
    assert router.calls > before


def test_the_plan_explains_its_recommendation(plan):
    data = plan().json()
    assert data["recommendation"].endswith("this one is 1 h 0 min faster.")
    assert [route["duration_s"] for route in data["routes"][:2]] == [9 * HOUR, 10 * HOUR]


class StormUntil(StormInTheSouth):
    """60 mph wind everywhere until some hours after departure, then calm."""

    def __init__(self, hours):
        self.hours = hours

    def series(self, cells, start, end):
        base = start - start % HOUR
        count = (end - start) // HOUR + 3
        wind = [60 if h <= self.hours else 5 for h in range(count)]
        zero = [0] * count
        place = HourlySeries(base, wind, wind, zero, zero, "America/Chicago")
        return dict.fromkeys(cells, place)


def test_suggests_leaving_after_the_storm(plan):
    asked = (timezone.now() + timedelta(hours=5)).replace(minute=0)
    data = plan(Planner(Router(), StormUntil(3)), departure=asked.strftime("%Y-%m-%dT%H:%M")).json()
    local = datetime.fromisoformat(data["routes"][0]["checkpoints"][0]["eta"])
    better = data["better_departure"]
    assert data["recommendation"].startswith("Do not depart")
    assert better["departure"] == (local + timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M")
    assert "no Severe or High miles" in better["text"]


def test_the_suggested_departure_really_is_better(plan):
    planner = Planner(Router(), StormUntil(3))
    asked = (timezone.now() + timedelta(hours=5)).replace(minute=0).strftime("%Y-%m-%dT%H:%M")
    suggested = plan(planner, departure=asked).json()["better_departure"]["departure"]

    class SameStorm(StormUntil):
        def series(self, cells, start, end):
            return super().series(cells, start - 4 * HOUR, end)

    again = plan(Planner(Router(), SameStorm(3)), departure=suggested).json()
    assert again["routes"][0]["is_open"] and again["better_departure"] is None


def test_says_so_when_no_departure_helps(plan):
    better = plan(Planner(Router(), StormUntil(500))).json()["better_departure"]
    assert better["departure"] is None
    assert better["text"] == "No departure in the 24 hours after this one has an open route."


def test_no_suggestion_when_the_weather_is_calm(plan):
    assert plan(Planner(Router(), StormUntil(-1))).json()["better_departure"] is None


def test_a_gap_late_in_the_forecast_does_not_spoil_the_plan(plan):
    class LongWay(Router):
        def routes(self, stops, departure, load_lb):
            return [track(40.0, 45 * HOUR), track(42.0, 46 * HOUR), track(44.0, 47 * HOUR)]

    class EndsEarly(StormUntil):
        def series(self, cells, start, end):
            found = super().series(cells, start, end)
            place = next(iter(found.values()))
            wind = [mph if hour < 54 else None for hour, mph in enumerate(place.wind)]
            return dict.fromkeys(found, replace(place, wind=wind))

    better = plan(Planner(LongWay(), EndsEarly(3))).json()["better_departure"]
    assert "no Severe or High miles" in better["text"]


def test_the_suggestion_says_when_waiting_still_arrives_sooner(plan):
    class ShortRoadBlocked(StormUntil):
        """The storm covers only the road below 41 degrees north."""

        def series(self, cells, start, end):
            stormy = super().series(cells, start, end)
            calm = StormUntil(-1).series(cells, start, end)
            return {cell: (stormy if cell[0] < 41 else calm)[cell] for cell in cells}

    class ShortAndLong(Router):
        def routes(self, stops, departure, load_lb):
            return [track(40.0, 8 * HOUR), track(43.0, 15 * HOUR), track(45.0, 16 * HOUR)]

    asked = (timezone.now() + timedelta(hours=5)).replace(minute=0).strftime("%Y-%m-%dT%H:%M")
    better = plan(Planner(ShortAndLong(), ShortRoadBlocked(1)), departure=asked).json()
    assert better["better_departure"]["text"].endswith(
        "It takes 8 h 0 min and still arrives 5 h 0 min sooner."
    )
