from unittest.mock import patch

from django.test import Client

from planner.services.ranking import recommend_route, summarize_route_risk
from planner.services.risk import evaluate_checkpoint_risk
from planner.services.scenarios import scenario_roles, scenario_weather


def _fake_routes():
    corridors = [
        [(41.88, -87.63), (41.2, -93.0), (40.4, -98.5), (39.74, -104.99)],
        [(41.88, -87.63), (40.6, -93.5), (39.4, -99.0), (39.74, -104.99)],
        [(41.88, -87.63), (39.8, -94.0), (38.6, -99.5), (39.74, -104.99)],
    ]
    routes = []
    for index, coords in enumerate(corridors):
        routes.append(
            {
                "id": f"route-{index}",
                "index": index,
                "name": f"Route {chr(65 + index)}",
                "color": "#fff",
                "source": "test",
                "coords": coords,
                "distance_miles": 1000 - index * 40,
                "duration_seconds": 60_000 + index * 2_000,
                "cumulative_seconds": [0.0, 20_000.0, 40_000.0, 60_000.0 + index * 2_000],
            }
        )
    return routes


def _plan(load_lbs, weather_mode):
    with patch("planner.services.planner.fetch_three_routes", return_value=_fake_routes()):
        response = Client().post(
            "/api/plan/",
            data={
                "origin": {"lat": 41.88, "lon": -87.63, "label": "Chicago"},
                "destination": {"lat": 39.74, "lon": -104.99, "label": "Denver"},
                "departure": "2026-12-20T12:00:00Z",
                "interval_miles": 50,
                "load_lbs": load_lbs,
                "weather_mode": weather_mode,
            },
            content_type="application/json",
        )
    assert response.status_code == 200, response.json()
    return response.json()


class TestScenarioWeatherUsesSpotterRules:
    def test_crosswind_primary_hits_load_bands(self):
        weather = scenario_weather("crosswind", "primary", 0.5, 0)
        assert 38 <= weather["wind_mph"] <= 52
        light = evaluate_checkpoint_risk(weather["wind_mph"], weather["rain_in"], weather["snow_in"], 15_000)
        heavy = evaluate_checkpoint_risk(weather["wind_mph"], weather["rain_in"], weather["snow_in"], 35_000)
        maximum = evaluate_checkpoint_risk(weather["wind_mph"], weather["rain_in"], weather["snow_in"], 45_000)
        assert light["overall_risk"] in {"High", "Severe"}
        if 35 <= weather["wind_mph"] < 45:
            assert light["overall_risk"] == "High"
            assert maximum["overall_risk"] == "Severe"
            assert maximum["load_rule_applied"]
        if 45 <= weather["wind_mph"] < 55:
            assert light["overall_risk"] == "Severe"
            assert heavy["overall_risk"] == "No Travel"
            assert heavy["load_rule_applied"]

    def test_blizzard_primary_uses_snow_and_wind_thresholds(self):
        weather = scenario_weather("blizzard", "primary", 0.56, 0)
        assert 1.2 <= weather["snow_in"] <= 2.8
        assert 35 <= weather["wind_mph"] <= 58
        scored = evaluate_checkpoint_risk(
            weather["wind_mph"], weather["rain_in"], weather["snow_in"], 35_000
        )
        assert scored["overall_risk"] in {"High", "Severe", "No Travel"}

    def test_southern_blizzard_stays_moderate_or_low(self):
        weather = scenario_weather("blizzard", "southern", 0.56, 0)
        scored = evaluate_checkpoint_risk(
            weather["wind_mph"], weather["rain_in"], weather["snow_in"], 35_000
        )
        assert scored["overall_risk"] in {"Low", "Moderate"}


class TestScenarioRecommendationChanges:
    def test_crosswind_recommendation_changes_across_load_rules(self):
        light = _plan(15_000, "crosswind")
        at_30k = _plan(30_000, "crosswind")
        heavy = _plan(35_000, "crosswind")
        at_40k = _plan(40_000, "crosswind")
        maximum = _plan(45_000, "crosswind")

        assert light["weather_mode"] == "crosswind"
        assert light["weather_source"]["simulated"] is True
        assert at_30k["recommendation"]["route_id"] != heavy["recommendation"]["route_id"]
        assert at_30k["recommendation"]["route_id"] == light["recommendation"]["route_id"]

        primary_40 = next(route for route in at_40k["routes"] if route["scenario_role"] == "primary")
        primary_45 = next(route for route in maximum["routes"] if route["scenario_role"] == "primary")
        band_40 = [
            cp for cp in primary_40["checkpoints"] if 35 <= cp["wind_mph"] < 45
        ]
        band_45 = [
            cp for cp in primary_45["checkpoints"] if 35 <= cp["wind_mph"] < 45
        ]
        assert band_40 and band_45
        assert all(cp["overall_risk"] == "High" for cp in band_40)
        assert all(cp["overall_risk"] == "Severe" for cp in band_45)
        assert all(cp["load_rule_applied"] for cp in band_45)
        assert at_40k["recommendation"]["route_id"] != maximum["recommendation"]["route_id"] or any(
            cp["overall_risk"] == "Severe" for cp in band_45
        )

        primary = next(route for route in heavy["routes"] if route["scenario_role"] == "primary")
        assert primary["load_rule_count"] > 0
        assert any(cp["load_rule_applied"] for cp in primary["checkpoints"])
        assert any(cp["overall_risk"] == "No Travel" for cp in primary["checkpoints"])

    def test_blizzard_recommends_safer_southern_route(self):
        payload = _plan(35_000, "blizzard")
        recommended = next(
            route for route in payload["routes"] if route["id"] == payload["recommendation"]["route_id"]
        )
        primary = next(route for route in payload["routes"] if route["scenario_role"] == "primary")
        assert recommended["id"] != primary["id"]
        assert payload["heatmap"]["points"]
        assert max(payload["heatmap"]["points"][0]["snow_in"]) >= 0

    def test_live_mode_remains_default(self):
        with patch("planner.services.planner.fetch_hourly_forecasts") as mock_weather:
            mock_weather.side_effect = lambda points, forecast_hours=80: [
                {
                    "times": [f"2026-12-20T{hour:02d}:00" for hour in range(24)]
                    + [f"2026-12-21T{hour:02d}:00" for hour in range(24)]
                    + [f"2026-12-22T{hour:02d}:00" for hour in range(24)],
                    "wind_mph": [12.0] * 72,
                    "rain_in": [0.0] * 72,
                    "snow_in": [0.0] * 72,
                }
                for _ in points
            ]
            with patch("planner.services.planner.fetch_three_routes", return_value=_fake_routes()):
                response = Client().post(
                    "/api/plan/",
                    data={
                        "origin": {"lat": 41.88, "lon": -87.63, "label": "Chicago"},
                        "destination": {"lat": 39.74, "lon": -104.99, "label": "Denver"},
                        "departure": "2026-12-20T12:00:00Z",
                        "interval_miles": 50,
                        "load_lbs": 35000,
                    },
                    content_type="application/json",
                )
        assert response.status_code == 200
        assert response.json()["weather_mode"] == "live"
        assert mock_weather.called


def test_scenario_roles_mark_shortest_as_primary():
    roles = scenario_roles(_fake_routes())
    assert roles[0] == "primary"
    assert "southern" in roles.values()
