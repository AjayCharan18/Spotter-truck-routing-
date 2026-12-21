from __future__ import annotations

from planner.services.geo import (
    destination_point,
    haversine_miles,
    initial_bearing,
    meters_to_miles,
    polyline_length_miles,
)
from planner.services.http import UpstreamError, cached_get_json

OSRM_ENDPOINTS = (
    "https://router.project-osrm.org/route/v1/driving/",
    "https://routing.openstreetmap.de/routed-car/route/v1/driving/",
)

ROUTE_COLORS = ("#22c55e", "#38bdf8", "#c084fc")
ROUTE_NAMES = ("Route A", "Route B", "Route C")


def _coord_path(points: list[tuple[float, float]]) -> str:
    return ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in points)


def _osrm_route(points: list[tuple[float, float]], alternatives: int = 1) -> dict:
    path = _coord_path(points)
    params = {
        "overview": "full",
        "geometries": "geojson",
        "steps": "false",
        "annotations": "duration,distance",
        "alternatives": str(max(1, alternatives)),
    }
    for base in OSRM_ENDPOINTS:
        try:
            data = cached_get_json("osrm", f"{base}{path}", params, ttl=1800)
            if data.get("code") == "Ok" and data.get("routes"):
                return data
        except UpstreamError:
            continue
    raise UpstreamError("No drivable routes were found between those points")


def _geometry_latlon(route: dict) -> list[tuple[float, float]]:
    coords = route.get("geometry", {}).get("coordinates") or []
    return [(lat, lon) for lon, lat in coords]


def _cumulative_seconds(route: dict, coords: list[tuple[float, float]]) -> list[float]:
    legs = route.get("legs") or []
    annotation = (legs[0].get("annotation") if legs else None) or {}
    durations = annotation.get("duration") or []
    if durations and len(durations) == max(0, len(coords) - 1):
        cumulative = [0.0]
        running = 0.0
        for value in durations:
            running += float(value or 0.0)
            cumulative.append(running)
        return cumulative

    total = float(route.get("duration") or 0.0)
    if len(coords) < 2:
        return [0.0]
    miles = [0.0]
    for start, end in zip(coords, coords[1:]):
        miles.append(miles[-1] + haversine_miles(start[0], start[1], end[0], end[1]))
    total_miles = miles[-1] or 1.0
    return [total * (mark / total_miles) for mark in miles]


def _normalize_route(route: dict, source: str) -> dict:
    coords = _geometry_latlon(route)
    if len(coords) < 2:
        raise UpstreamError("Route geometry was empty")
    distance_miles = meters_to_miles(float(route.get("distance") or 0.0))
    if distance_miles <= 0:
        distance_miles = polyline_length_miles(coords)
    return {
        "coords": coords,
        "distance_miles": distance_miles,
        "duration_seconds": float(route.get("duration") or 0.0),
        "cumulative_seconds": _cumulative_seconds(route, coords),
        "source": source,
    }


def _route_signature(route: dict) -> tuple:
    coords = route["coords"]
    mid = coords[len(coords) // 2]
    return (
        round(route["distance_miles"], 1),
        round(mid[0], 2),
        round(mid[1], 2),
    )


def _is_distinct(candidate: dict, existing: list[dict]) -> bool:
    for route in existing:
        if abs(candidate["distance_miles"] - route["distance_miles"]) < 8:
            mid_a = candidate["coords"][len(candidate["coords"]) // 2]
            mid_b = route["coords"][len(route["coords"]) // 2]
            if haversine_miles(mid_a[0], mid_a[1], mid_b[0], mid_b[1]) < 12:
                return False
        # Sample a few points for corridor overlap.
        samples_a = candidate["coords"][:: max(1, len(candidate["coords"]) // 8)]
        samples_b = route["coords"][:: max(1, len(route["coords"]) // 8)]
        close = 0
        for lat_a, lon_a in samples_a:
            nearest = min(
                haversine_miles(lat_a, lon_a, lat_b, lon_b) for lat_b, lon_b in samples_b
            )
            if nearest < 8:
                close += 1
        if close >= max(3, int(0.75 * len(samples_a))):
            return False
    return True


def _offset_via_points(
    origin: tuple[float, float], destination: tuple[float, float]
) -> list[tuple[float, float]]:
    lat1, lon1 = origin
    lat2, lon2 = destination
    bearing = initial_bearing(lat1, lon1, lat2, lon2)
    span = haversine_miles(lat1, lon1, lat2, lon2)
    offset = min(90.0, max(25.0, span * 0.12))
    vias = []
    for along in (0.33, 0.5, 0.67):
        mid_lat = lat1 + (lat2 - lat1) * along
        mid_lon = lon1 + (lon2 - lon1) * along
        for side in (90, -90):
            vias.append(destination_point(mid_lat, mid_lon, bearing + side, offset))
            vias.append(destination_point(mid_lat, mid_lon, bearing + side, offset * 1.7))
    return vias


def fetch_three_routes(
    origin: tuple[float, float], destination: tuple[float, float]
) -> list[dict]:
    primary = _osrm_route([origin, destination], alternatives=3)
    routes: list[dict] = []
    for raw in primary.get("routes", []):
        candidate = _normalize_route(raw, "osrm")
        if not routes or _is_distinct(candidate, routes):
            routes.append(candidate)
        if len(routes) == 3:
            break

    if len(routes) < 3:
        for via in _offset_via_points(origin, destination):
            if len(routes) >= 3:
                break
            try:
                data = _osrm_route([origin, via, destination], alternatives=1)
            except UpstreamError:
                continue
            candidate = _normalize_route(data["routes"][0], "osrm-via")
            if _is_distinct(candidate, routes):
                routes.append(candidate)

    if len(routes) < 3:
        # Last resort: keep requesting unused via offsets even if similarity is closer,
        # then fall back to the primary geometry with a tiny labeled variant so the
        # API contract of three options still holds.
        for via in _offset_via_points(origin, destination):
            if len(routes) >= 3:
                break
            try:
                data = _osrm_route([origin, via, destination], alternatives=1)
            except UpstreamError:
                continue
            candidate = _normalize_route(data["routes"][0], "osrm-via-relaxed")
            signature = _route_signature(candidate)
            if all(_route_signature(existing) != signature for existing in routes):
                routes.append(candidate)

    if not routes:
        raise UpstreamError("No drivable routes were found between those points")

    while len(routes) < 3:
        clone = dict(routes[-1])
        clone["source"] = "duplicate-fallback"
        routes.append(clone)

    labeled = []
    for index, route in enumerate(routes[:3]):
        labeled.append(
            {
                **route,
                "index": index,
                "id": f"route-{index}",
                "name": ROUTE_NAMES[index],
                "color": ROUTE_COLORS[index],
            }
        )
    return labeled
