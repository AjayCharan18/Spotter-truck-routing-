from planner.services.ranking import recommend_route, summarize_route_risk


def _route(route_id, name, summary, duration, index):
    return {
        "id": route_id,
        "name": name,
        "index": index,
        "duration_seconds": duration,
        "summary": summary,
    }


def _summary(**overrides):
    base = {
        "low_miles": 100.0,
        "moderate_miles": 0.0,
        "high_miles": 0.0,
        "severe_miles": 0.0,
        "no_travel_miles": 0.0,
        "average_risk": 1.0,
        "max_risk": "Low",
    }
    base.update(overrides)
    return base


class TestRouteSummary:
    def test_segment_miles_use_worse_endpoint_risk(self):
        checkpoints = [
            {"mile": 0, "overall_risk": "Low"},
            {"mile": 25, "overall_risk": "High"},
            {"mile": 50, "overall_risk": "Low"},
        ]
        summary = summarize_route_risk(checkpoints, 50)
        assert summary["high_miles"] == 50
        assert summary["low_miles"] == 0
        assert summary["max_risk"] == "High"

    def test_risk_miles_sum_to_reported_route_distance(self):
        checkpoints = [
            {"mile": 0, "overall_risk": "Low"},
            {"mile": 501.55, "overall_risk": "Low"},
            {"mile": 1003.1, "overall_risk": "Moderate"},
        ]
        distance_miles = 1005.1
        summary = summarize_route_risk(checkpoints, distance_miles)
        total = (
            summary["low_miles"]
            + summary["moderate_miles"]
            + summary["high_miles"]
            + summary["severe_miles"]
            + summary["no_travel_miles"]
        )
        assert abs(total - distance_miles) <= 0.1
        assert summary["low_miles"] > 0
        assert summary["moderate_miles"] > 0


class TestRecommendationPriority:
    def test_fewest_no_travel_miles_wins_first(self):
        routes = [
            _route("a", "Route A", _summary(no_travel_miles=10, average_risk=1.1), 1000, 0),
            _route("b", "Route B", _summary(no_travel_miles=0, severe_miles=40, average_risk=3.0), 5000, 1),
            _route("c", "Route C", _summary(no_travel_miles=4, average_risk=1.2), 1200, 2),
        ]
        result = recommend_route(routes)
        assert result["route_id"] == "b"
        assert "No Travel" in result["rationale"]
        assert result["warnings"]

    def test_fewest_severe_miles_breaks_no_travel_tie(self):
        routes = [
            _route("a", "Route A", _summary(severe_miles=20, high_miles=0), 1000, 0),
            _route("b", "Route B", _summary(severe_miles=5, high_miles=80), 4000, 1),
        ]
        assert recommend_route(routes)["route_id"] == "b"

    def test_fewest_high_miles_breaks_severe_tie(self):
        routes = [
            _route("a", "Route A", _summary(severe_miles=5, high_miles=30), 1000, 0),
            _route("b", "Route B", _summary(severe_miles=5, high_miles=10), 4000, 1),
        ]
        assert recommend_route(routes)["route_id"] == "b"

    def test_lowest_average_risk_breaks_high_tie(self):
        routes = [
            _route("a", "Route A", _summary(high_miles=10, average_risk=2.4), 1000, 0),
            _route("b", "Route B", _summary(high_miles=10, average_risk=1.8), 4000, 1),
        ]
        assert recommend_route(routes)["route_id"] == "b"

    def test_shortest_travel_time_is_final_tiebreak(self):
        routes = [
            _route("a", "Route A", _summary(average_risk=1.5), 8000, 0),
            _route("b", "Route B", _summary(average_risk=1.5), 5000, 1),
        ]
        result = recommend_route(routes)
        assert result["route_id"] == "b"
        assert "shortest travel time" in result["rationale"]
        assert "1h 23m vs 2h 13m" in result["rationale"]

    def test_complete_tie_keeps_stable_first_route(self):
        routes = [
            _route("a", "Route A", _summary(), 5000, 0),
            _route("b", "Route B", _summary(), 5000, 1),
        ]
        assert recommend_route(routes)["route_id"] == "a"
