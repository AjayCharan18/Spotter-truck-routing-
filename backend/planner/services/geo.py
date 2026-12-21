from __future__ import annotations

import math
from typing import Iterable, Sequence

EARTH_RADIUS_MILES = 3958.7613
METERS_PER_MILE = 1609.344


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    )
    return 2 * EARTH_RADIUS_MILES * math.asin(min(1.0, math.sqrt(a)))


def meters_to_miles(meters: float) -> float:
    return meters / METERS_PER_MILE


def interpolate_point(
    lat1: float, lon1: float, lat2: float, lon2: float, fraction: float
) -> tuple[float, float]:
    fraction = min(1.0, max(0.0, fraction))
    return lat1 + (lat2 - lat1) * fraction, lon1 + (lon2 - lon1) * fraction


def polyline_length_miles(coords: Sequence[tuple[float, float]]) -> float:
    total = 0.0
    for (lat1, lon1), (lat2, lon2) in zip(coords, coords[1:]):
        total += haversine_miles(lat1, lon1, lat2, lon2)
    return total


def destination_point(
    lat: float, lon: float, bearing_deg: float, distance_miles: float
) -> tuple[float, float]:
    """Move from a start point along a bearing for a given distance."""
    angular = distance_miles / EARTH_RADIUS_MILES
    bearing = math.radians(bearing_deg)
    phi1 = math.radians(lat)
    lambda1 = math.radians(lon)
    phi2 = math.asin(
        math.sin(phi1) * math.cos(angular)
        + math.cos(phi1) * math.sin(angular) * math.cos(bearing)
    )
    lambda2 = lambda1 + math.atan2(
        math.sin(bearing) * math.sin(angular) * math.cos(phi1),
        math.cos(angular) - math.sin(phi1) * math.sin(phi2),
    )
    return math.degrees(phi2), (math.degrees(lambda2) + 540) % 360 - 180


def initial_bearing(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_lambda = math.radians(lon2 - lon1)
    y = math.sin(d_lambda) * math.cos(phi2)
    x = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(
        d_lambda
    )
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def sample_along_polyline(
    coords: Sequence[tuple[float, float]], interval_miles: float
) -> list[dict]:
    """Return origin, every interval_miles, and destination samples."""
    if not coords:
        return []
    if len(coords) == 1:
        lat, lon = coords[0]
        return [{"lat": lat, "lon": lon, "mile": 0.0, "vertex_index": 0, "fraction": 0.0}]

    samples = [
        {
            "lat": coords[0][0],
            "lon": coords[0][1],
            "mile": 0.0,
            "vertex_index": 0,
            "fraction": 0.0,
        }
    ]
    next_mark = interval_miles
    traveled = 0.0

    for index, ((lat1, lon1), (lat2, lon2)) in enumerate(zip(coords, coords[1:])):
        segment = haversine_miles(lat1, lon1, lat2, lon2)
        if segment <= 0:
            continue
        while traveled + segment >= next_mark - 1e-9:
            fraction = (next_mark - traveled) / segment
            lat, lon = interpolate_point(lat1, lon1, lat2, lon2, fraction)
            samples.append(
                {
                    "lat": lat,
                    "lon": lon,
                    "mile": next_mark,
                    "vertex_index": index,
                    "fraction": fraction,
                }
            )
            next_mark += interval_miles
        traveled += segment

    dest_lat, dest_lon = coords[-1]
    if haversine_miles(samples[-1]["lat"], samples[-1]["lon"], dest_lat, dest_lon) > 0.05:
        samples.append(
            {
                "lat": dest_lat,
                "lon": dest_lon,
                "mile": traveled,
                "vertex_index": len(coords) - 2,
                "fraction": 1.0,
            }
        )
    else:
        samples[-1]["lat"] = dest_lat
        samples[-1]["lon"] = dest_lon
        samples[-1]["mile"] = traveled
    return samples


def cumulative_vertex_miles(coords: Sequence[tuple[float, float]]) -> list[float]:
    miles = [0.0]
    for (lat1, lon1), (lat2, lon2) in zip(coords, coords[1:]):
        miles.append(miles[-1] + haversine_miles(lat1, lon1, lat2, lon2))
    return miles


def interpolate_duration_seconds(
    sample: dict,
    coords: Sequence[tuple[float, float]],
    cumulative_seconds: Sequence[float],
    cumulative_miles: Sequence[float],
) -> float:
    index = sample["vertex_index"]
    fraction = sample["fraction"]
    if index >= len(cumulative_seconds) - 1:
        return float(cumulative_seconds[-1])
    start_s = cumulative_seconds[index]
    end_s = cumulative_seconds[index + 1]
    start_m = cumulative_miles[index]
    end_m = cumulative_miles[index + 1]
    if end_m - start_m <= 1e-9:
        return start_s + (end_s - start_s) * fraction
    mile_fraction = (sample["mile"] - start_m) / (end_m - start_m)
    mile_fraction = min(1.0, max(0.0, mile_fraction))
    return start_s + (end_s - start_s) * mile_fraction


def downsample_coords(
    coords: Sequence[tuple[float, float]], max_points: int = 400
) -> list[list[float]]:
    if len(coords) <= max_points:
        return [[lat, lon] for lat, lon in coords]
    step = (len(coords) - 1) / (max_points - 1)
    picked = []
    for i in range(max_points):
        lat, lon = coords[round(i * step)]
        picked.append([lat, lon])
    picked[-1] = [coords[-1][0], coords[-1][1]]
    return picked


def unique_corridor_points(
    polylines: Iterable[Sequence[tuple[float, float]]], interval_miles: float = 20.0
) -> list[dict]:
    seen: set[tuple[int, int]] = set()
    points: list[dict] = []
    for coords in polylines:
        for sample in sample_along_polyline(coords, interval_miles):
            key = (round(sample["lat"] * 50), round(sample["lon"] * 50))
            if key in seen:
                continue
            seen.add(key)
            points.append({"lat": sample["lat"], "lon": sample["lon"], "mile": sample["mile"]})
    return points
