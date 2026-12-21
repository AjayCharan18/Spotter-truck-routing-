from datetime import datetime, timedelta, timezone

from planner.services.geo import (
    cumulative_vertex_miles,
    interpolate_duration_seconds,
    sample_along_polyline,
)
from planner.services.weather import weather_at_eta


def _eastbound_line(miles: float, step_miles: float = 5.0):
    """Approximate an east-west line at the equator, ~69 miles per degree lon."""
    coords = []
    traveled = 0.0
    lon = 0.0
    while traveled < miles - 1e-9:
        coords.append((0.0, lon))
        lon += step_miles / 69.0
        traveled += step_miles
    coords.append((0.0, miles / 69.0))
    return coords


class TestCheckpointSampling:
    def test_samples_every_25_miles_and_includes_destination(self):
        coords = _eastbound_line(100)
        samples = sample_along_polyline(coords, 25)
        miles = [round(sample["mile"], 1) for sample in samples]
        assert miles[0] == 0.0
        assert 25.0 in miles
        assert 50.0 in miles
        assert 75.0 in miles
        assert samples[-1]["lat"] == coords[-1][0]
        assert samples[-1]["lon"] == coords[-1][1]

    def test_10_and_50_mile_intervals(self):
        coords = _eastbound_line(100)
        ten = sample_along_polyline(coords, 10)
        fifty = sample_along_polyline(coords, 50)
        assert len(ten) > len(fifty)
        assert abs(ten[1]["mile"] - 10) < 0.2
        assert abs(fifty[1]["mile"] - 50) < 0.2

    def test_eta_interpolates_from_cumulative_duration(self):
        coords = [(0.0, 0.0), (0.0, 1.0), (0.0, 2.0)]
        cumulative_miles = cumulative_vertex_miles(coords)
        # 2 hours to first vertex, 2 more hours to destination.
        cumulative_seconds = [0.0, 7200.0, 14400.0]
        samples = sample_along_polyline(coords, 30)
        departure = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
        etas = []
        for sample in samples:
            elapsed = interpolate_duration_seconds(
                sample, coords, cumulative_seconds, cumulative_miles
            )
            etas.append(departure + timedelta(seconds=elapsed))
        assert etas[0] == departure
        assert etas[-1] == departure + timedelta(hours=4)
        # Mid-route ETA should land strictly between departure and arrival.
        mid = etas[len(etas) // 2]
        assert departure < mid < etas[-1]


class TestWeatherAtEta:
    def test_picks_the_hour_containing_eta(self):
        series = {
            "times": ["2026-12-20T12:00", "2026-12-20T13:00", "2026-12-20T14:00"],
            "wind_mph": [10.0, 22.0, 40.0],
            "rain_in": [0.0, 0.12, 0.4],
            "snow_in": [0.0, 0.0, 0.6],
        }
        eta = datetime(2026, 12, 20, 13, 41, tzinfo=timezone.utc)
        weather = weather_at_eta(series, eta)
        assert weather["wind_mph"] == 22.0
        assert weather["rain_in"] == 0.12
        assert weather["forecast_time"] == "2026-12-20T13:00"
