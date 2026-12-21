from __future__ import annotations

from datetime import datetime, timedelta, timezone

from planner.services.http import UpstreamError, cached_get_json

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
BATCH_SIZE = 40
HOURLY_FIELDS = "wind_speed_10m,precipitation,rain,snowfall"


def _chunk(items: list, size: int):
    for index in range(0, len(items), size):
        yield items[index : index + size]


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def fetch_hourly_forecasts(points: list[dict], forecast_hours: int = 72) -> list[dict]:
    """Return one hourly series per input point, aligned by index."""
    if not points:
        return []

    series: list[dict] = []
    for batch in _chunk(points, BATCH_SIZE):
        params = {
            "latitude": ",".join(f"{point['lat']:.4f}" for point in batch),
            "longitude": ",".join(f"{point['lon']:.4f}" for point in batch),
            "hourly": HOURLY_FIELDS,
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",
            "timezone": "GMT",
            "forecast_hours": forecast_hours,
        }
        payload = cached_get_json("open-meteo", OPEN_METEO_URL, params, ttl=900)
        rows = payload if isinstance(payload, list) else [payload]
        if len(rows) != len(batch):
            raise UpstreamError("Open-Meteo returned a mismatched batch size")
        for row in rows:
            hourly = row.get("hourly") or {}
            series.append(
                {
                    "times": hourly.get("time") or [],
                    "wind_mph": [float(v or 0.0) for v in hourly.get("wind_speed_10m") or []],
                    "rain_in": [
                        float(v or 0.0)
                        for v in (hourly.get("rain") or hourly.get("precipitation") or [])
                    ],
                    "snow_in": [float(v or 0.0) for v in hourly.get("snowfall") or []],
                }
            )
    return series


def weather_at_eta(series: dict, eta: datetime) -> dict:
    times = series.get("times") or []
    if not times:
        return {"wind_mph": 0.0, "rain_in": 0.0, "snow_in": 0.0, "forecast_time": None}

    eta = _as_utc(eta).replace(minute=0, second=0, microsecond=0)
    target = eta.strftime("%Y-%m-%dT%H:%M")
    if target in times:
        index = times.index(target)
    else:
        parsed = [datetime.fromisoformat(stamp).replace(tzinfo=timezone.utc) for stamp in times]
        index = min(range(len(parsed)), key=lambda i: abs((parsed[i] - eta).total_seconds()))

    def _value(key: str) -> float:
        values = series.get(key) or []
        if not values:
            return 0.0
        return float(values[min(index, len(values) - 1)])

    return {
        "wind_mph": _value("wind_mph"),
        "rain_in": _value("rain_in"),
        "snow_in": _value("snow_in"),
        "forecast_time": times[min(index, len(times) - 1)],
    }


def slice_hours(series: dict, start: datetime, hours: int = 49) -> dict:
    start = _as_utc(start).replace(minute=0, second=0, microsecond=0)
    stamps = [(start + timedelta(hours=offset)).strftime("%Y-%m-%dT%H:%M") for offset in range(hours)]
    lookup = {stamp: index for index, stamp in enumerate(series.get("times") or [])}

    def pick(key: str) -> list[float]:
        values = series.get(key) or []
        picked = []
        for stamp in stamps:
            index = lookup.get(stamp)
            if index is None or index >= len(values):
                picked.append(float(values[-1]) if values else 0.0)
            else:
                picked.append(float(values[index]))
        return picked

    return {
        "times": stamps,
        "wind_mph": pick("wind_mph"),
        "rain_in": pick("rain_in"),
        "snow_in": pick("snow_in"),
    }
