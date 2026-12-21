"""Deterministic storm scenarios sampled on real route geometry.

These modes never replace the Spotter classifier. They only supply wind,
rain, and snow values that then flow through the same risk, load, and
ranking engine as live Open-Meteo forecasts.
"""

from __future__ import annotations

import math

WEATHER_MODES = ("live", "crosswind", "blizzard")

SCENARIO_META = {
    "live": {
        "id": "live",
        "label": "Live Weather",
        "simulated": False,
        "description": "Open-Meteo hourly forecast at each checkpoint ETA.",
    },
    "crosswind": {
        "id": "crosswind",
        "label": "Crosswind",
        "simulated": True,
        "description": "I-80 / Plains Gust Front stress test. Simulated weather, real routes and Spotter rules.",
    },
    "blizzard": {
        "id": "blizzard",
        "label": "Blizzard",
        "simulated": True,
        "description": "Mountain Snow & Freezing Squall stress test. Simulated weather, real routes and Spotter rules.",
    },
}


def normalize_weather_mode(value) -> str:
    mode = str(value or "live").strip().lower()
    if mode not in WEATHER_MODES:
        raise ValueError("weather_mode must be live, crosswind, or blizzard")
    return mode


def scenario_roles(routes: list[dict]) -> dict[int, str]:
    """Assign primary / alternate / southern roles from real route geometry."""
    if not routes:
        return {}
    primary = min(routes, key=lambda route: (route["duration_seconds"], route["index"]))
    southern = min(
        routes,
        key=lambda route: (
            route["coords"][len(route["coords"]) // 2][0],
            route["index"],
        ),
    )
    roles = {}
    for route in routes:
        if route["index"] == primary["index"]:
            roles[route["index"]] = "primary"
        elif route["index"] == southern["index"]:
            roles[route["index"]] = "southern"
        else:
            roles[route["index"]] = "alternate"
    if southern["index"] == primary["index"] and len(routes) > 1:
        other = next(route for route in routes if route["index"] != primary["index"])
        roles[other["index"]] = "southern"
    return roles


def _pulse(progress: float, hour: float, center: float, width: float) -> float:
    drift = 0.16 * math.sin((hour / 48.0) * math.pi)
    distance = abs(progress - (center + drift))
    return max(0.0, 1.0 - distance / width)


def scenario_weather(
    mode: str,
    role: str,
    progress: float,
    hour: float,
) -> dict:
    progress = min(1.0, max(0.0, progress))
    hour = min(48.0, max(0.0, hour))

    if mode == "crosswind":
        return _crosswind(role, progress, hour)
    if mode == "blizzard":
        return _blizzard(role, progress, hour)
    raise ValueError(f"No synthetic weather for mode {mode}")


def _crosswind(role: str, progress: float, hour: float) -> dict:
    gust = _pulse(progress, hour, center=0.48, width=0.34)
    shoulder = _pulse(progress, hour, center=0.48, width=0.48)
    if role == "primary":
        # Plains gust front: shoulders sit in the 35–44 mph load-rule band,
        # the core reaches 45–52 mph so Heavy loads become No Travel.
        wind = 30.0 + shoulder * 10.0 + gust * 12.0
        wind = min(52.0, max(28.0, wind))
        rain = 0.02 + gust * 0.04
        snow = 0.0
    elif role == "southern":
        # Lighter 20–32 mph winds, but a long Severe-rain shield keeps this
        # detour from winning until the primary load-escalates to No Travel.
        wind = 20.0 + gust * 12.0
        rain = 0.56 + gust * 0.22
        snow = 0.0
    else:
        wind = 36.0 + gust * 6.0
        rain = 0.52 + gust * 0.18
        snow = 0.0
    return {
        "wind_mph": round(wind, 2),
        "rain_in": round(rain, 3),
        "snow_in": round(snow, 3),
    }


def _blizzard(role: str, progress: float, hour: float) -> dict:
    squall = _pulse(progress, hour, center=0.56, width=0.30)
    if role == "primary":
        wind = 35.0 + squall * 23.0
        snow = 1.2 + squall * 1.6
        rain = 0.04
    elif role == "southern":
        wind = 16.0 + squall * 10.0
        snow = 0.05 + squall * 0.25
        rain = 0.02 + squall * 0.04
    else:
        wind = 28.0 + squall * 10.0
        snow = 0.4 + squall * 0.5
        rain = 0.03
    return {
        "wind_mph": round(min(58.0, wind), 2),
        "rain_in": round(rain, 3),
        "snow_in": round(min(2.8, snow), 3),
    }


def scenario_series(mode: str, role: str, progress: float, hours: int = 49) -> dict:
    samples = [scenario_weather(mode, role, progress, hour) for hour in range(hours)]
    return {
        "wind_mph": [sample["wind_mph"] for sample in samples],
        "rain_in": [sample["rain_in"] for sample in samples],
        "snow_in": [sample["snow_in"] for sample in samples],
    }
