from unittest.mock import patch

from django.test import Client


def test_health():
    response = Client().get("/api/health/")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_plan_rejects_invalid_interval():
    response = Client().post(
        "/api/plan/",
        data={
            "origin": {"lat": 41.88, "lon": -87.63, "label": "Chicago"},
            "destination": {"lat": 39.74, "lon": -104.99, "label": "Denver"},
            "interval_miles": 15,
            "load_lbs": 35000,
        },
        content_type="application/json",
    )
    assert response.status_code == 400
    assert "10, 25, or 50" in response.json()["error"]


@patch("planner.services.planner.fetch_hourly_forecasts")
@patch("planner.services.planner.fetch_three_routes")
def test_plan_returns_three_routes_and_recommendation(mock_routes, mock_weather):
    coords = [(41.88, -87.63), (41.0, -90.0), (39.74, -104.99)]
    mock_routes.return_value = [
        {
            "id": f"route-{index}",
            "index": index,
            "name": f"Route {chr(65 + index)}",
            "color": "#fff",
            "source": "test",
            "coords": coords,
            "distance_miles": 100 + index,
            "duration_seconds": 10_000 + index * 100,
            "cumulative_seconds": [0.0, 4000.0, 10_000.0],
        }
        for index in range(3)
    ]

    def fake_weather(points, forecast_hours=80):
        series = []
        for _ in points:
            series.append(
                {
                    "times": [f"2026-12-20T{hour:02d}:00" for hour in range(24)]
                    + [f"2026-12-21T{hour:02d}:00" for hour in range(24)]
                    + [f"2026-12-22T{hour:02d}:00" for hour in range(24)],
                    "wind_mph": [12.0] * 72,
                    "rain_in": [0.0] * 72,
                    "snow_in": [0.0] * 72,
                }
            )
        return series

    mock_weather.side_effect = fake_weather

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
    assert response.status_code == 200, response.json()
    payload = response.json()
    assert len(payload["routes"]) == 3
    assert payload["recommendation"]["route_id"]
    assert payload["heatmap"]["points"]
    assert len(payload["heatmap"]["hours"]) == 49
    assert payload["weather_mode"] == "live"
    assert payload["weather_source"]["simulated"] is False
    for route in payload["routes"]:
        assert route["checkpoints"]
        assert "overall_risk" in route["checkpoints"][0]
        assert "eta" in route["checkpoints"][0]
        assert "load_rule_applied" in route["checkpoints"][0]
        assert "load_rule_count" in route


def _assert_not_disallowed_host(response):
    assert b"Bad Request (400)" not in response.content
    assert b"DisallowedHost" not in response.content


def test_published_host_allows_health_and_geocode():
    client = Client()
    health = client.get("/api/health/", HTTP_HOST="truck-routing.apps.grok.bot")
    _assert_not_disallowed_host(health)
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    geocode = client.get("/api/geocode/", HTTP_HOST="truck-routing.apps.grok.bot")
    _assert_not_disallowed_host(geocode)
    assert geocode.status_code != 400 or geocode.headers.get("Content-Type", "").startswith("application/json")


def test_published_host_allows_plan():
    response = Client().post(
        "/api/plan/",
        data={
            "origin": {"lat": 41.88, "lon": -87.63, "label": "Chicago"},
            "destination": {"lat": 39.74, "lon": -104.99, "label": "Denver"},
            "interval_miles": 15,
            "load_lbs": 35000,
        },
        content_type="application/json",
        HTTP_HOST="truck-routing.apps.grok.bot",
    )
    _assert_not_disallowed_host(response)
    assert response.status_code == 400
    assert "10, 25, or 50" in response.json()["error"]


def test_plan_rejects_unknown_weather_mode():
    response = Client().post(
        "/api/plan/",
        data={
            "origin": {"lat": 41.88, "lon": -87.63, "label": "Chicago"},
            "destination": {"lat": 39.74, "lon": -104.99, "label": "Denver"},
            "interval_miles": 25,
            "load_lbs": 35000,
            "weather_mode": "hurricane",
        },
        content_type="application/json",
    )
    assert response.status_code == 400
    assert "weather_mode" in response.json()["error"]
