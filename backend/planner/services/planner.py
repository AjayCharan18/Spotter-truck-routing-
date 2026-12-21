from __future__ import annotations

from datetime import datetime, timedelta, timezone

from planner.services.geo import (
    cumulative_vertex_miles,
    downsample_coords,
    interpolate_duration_seconds,
    sample_along_polyline,
    unique_corridor_points,
)
from planner.services.geocode import resolve_location
from planner.services.http import UpstreamError
from planner.services.ranking import recommend_route, summarize_route_risk
from planner.services.risk import RISK_SCORE, evaluate_checkpoint_risk
from planner.services.routing import fetch_three_routes
from planner.services.scenarios import (
    SCENARIO_META,
    normalize_weather_mode,
    scenario_roles,
    scenario_series,
    scenario_weather,
)
from planner.services.weather import fetch_hourly_forecasts, slice_hours, weather_at_eta

ALLOWED_INTERVALS = {10, 25, 50}
MAX_CHECKPOINTS_PER_ROUTE = 120
MAX_CORRIDOR_POINTS = 90


def parse_departure(value: str | None) -> datetime:
    if not value:
        now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
        return now + timedelta(hours=1)
    text = value.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as exc:
        raise UpstreamError("Departure must be an ISO-8601 date/time", status=400) from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def plan_trip(payload: dict) -> dict:
    origin = resolve_location(payload.get("origin"))
    destination = resolve_location(payload.get("destination"))
    if (
        abs(origin["lat"] - destination["lat"]) < 1e-4
        and abs(origin["lon"] - destination["lon"]) < 1e-4
    ):
        raise UpstreamError("Origin and destination must be different places", status=400)

    try:
        load_lbs = float(payload.get("load_lbs", 35000))
    except (TypeError, ValueError) as exc:
        raise UpstreamError("Load weight must be a number of pounds", status=400) from exc
    if load_lbs <= 0 or load_lbs > 80_000:
        raise UpstreamError("Load weight must be between 1 and 80,000 lb", status=400)

    try:
        interval = int(payload.get("interval_miles", 25))
    except (TypeError, ValueError) as exc:
        raise UpstreamError("Checkpoint interval must be 10, 25, or 50 miles", status=400) from exc
    if interval not in ALLOWED_INTERVALS:
        raise UpstreamError("Checkpoint interval must be 10, 25, or 50 miles", status=400)

    try:
        weather_mode = normalize_weather_mode(payload.get("weather_mode", "live"))
    except ValueError as exc:
        raise UpstreamError(str(exc), status=400) from exc

    departure = parse_departure(payload.get("departure"))
    raw_routes = fetch_three_routes(
        (origin["lat"], origin["lon"]),
        (destination["lat"], destination["lon"]),
    )
    roles = scenario_roles(raw_routes)

    checkpoint_points = []
    route_samples = []
    for route in raw_routes:
        sample_interval = interval
        samples = sample_along_polyline(route["coords"], sample_interval)
        while len(samples) > MAX_CHECKPOINTS_PER_ROUTE and sample_interval < 200:
            sample_interval += interval
            samples = sample_along_polyline(route["coords"], sample_interval)
        if len(samples) > MAX_CHECKPOINTS_PER_ROUTE:
            samples = samples[: MAX_CHECKPOINTS_PER_ROUTE - 1] + [samples[-1]]
        route_samples.append(samples)
        checkpoint_points.extend({"lat": sample["lat"], "lon": sample["lon"]} for sample in samples)

    corridor_interval = 18.0
    corridor_points = _corridor_points(raw_routes, corridor_interval, weather_mode)
    while len(corridor_points) > MAX_CORRIDOR_POINTS and corridor_interval < 80:
        corridor_interval += 8
        corridor_points = _corridor_points(raw_routes, corridor_interval, weather_mode)
    corridor_points = corridor_points[:MAX_CORRIDOR_POINTS]

    forecasts = None
    if weather_mode == "live":
        weather_points = checkpoint_points + [
            {"lat": point["lat"], "lon": point["lon"]} for point in corridor_points
        ]
        forecasts = fetch_hourly_forecasts(weather_points, forecast_hours=80)

    routes = []
    cursor = 0
    for route, samples in zip(raw_routes, route_samples):
        cumulative_miles = cumulative_vertex_miles(route["coords"])
        route_miles = samples[-1]["mile"] if samples else route["distance_miles"]
        checkpoints = []
        load_rule_count = 0
        for sample_index, sample in enumerate(samples):
            elapsed = interpolate_duration_seconds(
                sample,
                route["coords"],
                route["cumulative_seconds"],
                cumulative_miles,
            )
            eta = departure + timedelta(seconds=elapsed)
            if weather_mode == "live":
                weather = weather_at_eta(forecasts[cursor], eta)
                cursor += 1
            else:
                progress = sample["mile"] / route_miles if route_miles else 0.0
                hour = elapsed / 3600.0
                weather = scenario_weather(
                    weather_mode, roles[route["index"]], progress, hour
                )
                weather["forecast_time"] = None
            risk = evaluate_checkpoint_risk(
                weather["wind_mph"], weather["rain_in"], weather["snow_in"], load_lbs
            )
            if risk["load_rule_applied"]:
                load_rule_count += 1
            checkpoints.append(
                {
                    "id": f"{route['id']}-cp-{sample_index}",
                    "index": sample_index,
                    "mile": round(sample["mile"], 2),
                    "lat": round(sample["lat"], 5),
                    "lon": round(sample["lon"], 5),
                    "eta": _iso(eta),
                    "elapsed_seconds": round(elapsed),
                    "forecast_time": weather["forecast_time"],
                    "wind_mph": round(weather["wind_mph"], 2),
                    "rain_in": round(weather["rain_in"], 3),
                    "snow_in": round(weather["snow_in"], 3),
                    **risk,
                }
            )

        summary = summarize_route_risk(checkpoints, route["distance_miles"])
        arrival = departure + timedelta(seconds=route["duration_seconds"])
        routes.append(
            {
                "id": route["id"],
                "index": route["index"],
                "name": route["name"],
                "color": route["color"],
                "source": route["source"],
                "distance_miles": round(route["distance_miles"], 2),
                "duration_seconds": round(route["duration_seconds"]),
                "duration_hours": round(route["duration_seconds"] / 3600, 2),
                "departure": _iso(departure),
                "arrival": _iso(arrival),
                "geometry": downsample_coords(route["coords"]),
                "checkpoints": checkpoints,
                "summary": summary,
                "load_rule_count": load_rule_count,
                "scenario_role": roles.get(route["index"]),
            }
        )

    recommendation = recommend_route(routes)
    for route in routes:
        route["recommended"] = route["id"] == recommendation["route_id"]
        if route["recommended"]:
            route["rationale"] = recommendation["rationale"]
        else:
            route["rationale"] = (
                f"{route['name']} ranks behind {recommendation['route_name']} "
                f"on No Travel / Severe / High miles, average risk, then duration."
            )

    heatmap_points = []
    for point in corridor_points:
        if weather_mode == "live":
            sliced = slice_hours(forecasts[cursor], departure, hours=49)
            cursor += 1
        else:
            sliced = scenario_series(
                weather_mode,
                roles[point["route_index"]],
                point["progress"],
                hours=49,
            )
        risk_scores = []
        risk_levels = []
        for hour in range(49):
            evaluated = evaluate_checkpoint_risk(
                sliced["wind_mph"][hour],
                sliced["rain_in"][hour],
                sliced["snow_in"][hour],
                load_lbs,
            )
            risk_scores.append(evaluated["risk_score"])
            risk_levels.append(evaluated["overall_risk"])
        heatmap_points.append(
            {
                "lat": round(point["lat"], 5),
                "lon": round(point["lon"], 5),
                "wind_mph": [round(v, 2) for v in sliced["wind_mph"]],
                "rain_in": [round(v, 3) for v in sliced["rain_in"]],
                "snow_in": [round(v, 3) for v in sliced["snow_in"]],
                "risk_score": risk_scores,
                "risk_level": risk_levels,
            }
        )

    hours = [
        _iso(departure.replace(minute=0, second=0, microsecond=0) + timedelta(hours=offset))
        for offset in range(49)
    ]

    return {
        "origin": origin,
        "destination": destination,
        "departure": _iso(departure),
        "load_lbs": load_lbs,
        "interval_miles": interval,
        "weather_mode": weather_mode,
        "weather_source": SCENARIO_META[weather_mode],
        "risk_score_legend": RISK_SCORE,
        "routes": routes,
        "recommendation": recommendation,
        "heatmap": {
            "hours": hours,
            "points": heatmap_points,
            "load_lbs": load_lbs,
        },
    }


def _corridor_points(routes: list[dict], interval_miles: float, weather_mode: str) -> list[dict]:
    if weather_mode == "live":
        return [
            {**point, "route_index": 0, "progress": 0.0}
            for point in unique_corridor_points(
                [route["coords"] for route in routes], interval_miles
            )
        ]

    points = []
    for route in routes:
        samples = sample_along_polyline(route["coords"], interval_miles)
        total = samples[-1]["mile"] if samples else 1.0
        for sample in samples:
            points.append(
                {
                    "lat": sample["lat"],
                    "lon": sample["lon"],
                    "mile": sample["mile"],
                    "route_index": route["index"],
                    "progress": (sample["mile"] / total) if total else 0.0,
                }
            )
    return points
