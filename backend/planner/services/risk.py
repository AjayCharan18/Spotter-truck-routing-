"""Weather and load risk classification for truck routing.

Boundary policy (documented and unit-tested):
- Shared numeric edges take the higher risk class, except PDF rules that
  explicitly keep the upper edge in Severe (`rain <= 1.00`, `snow <= 3.0`).
- Wind bands are half-open on the upper edge so 25–34 / 35–44 / 45–54 stay
  contiguous with the next integer threshold.
"""

from __future__ import annotations

RISK_LEVELS = ("Low", "Moderate", "High", "Severe", "No Travel")
RISK_SCORE = {name: index + 1 for index, name in enumerate(RISK_LEVELS)}


def worse_risk(*levels: str) -> str:
    return max(levels, key=lambda level: RISK_SCORE[level])


def classify_wind(mph: float) -> str:
    if mph < 25:
        return "Low"
    if mph < 35:
        return "Moderate"
    if mph < 45:
        return "High"
    if mph < 55:
        return "Severe"
    return "No Travel"


def classify_rain(inches_per_hour: float) -> str:
    if inches_per_hour < 0.10:
        return "Low"
    if inches_per_hour < 0.25:
        return "Moderate"
    if inches_per_hour < 0.50:
        return "High"
    if inches_per_hour <= 1.00:
        return "Severe"
    return "No Travel"


def classify_snow(inches_per_hour: float) -> str:
    if inches_per_hour < 0.5:
        return "Low"
    if inches_per_hour < 1.0:
        return "Moderate"
    if inches_per_hour < 2.0:
        return "High"
    if inches_per_hour <= 3.0:
        return "Severe"
    return "No Travel"


def load_adjusted_wind_risk(wind_mph: float, load_lbs: float) -> tuple[str, list[str]]:
    """Apply PDF load rules on top of the base wind classification."""
    triggers: list[str] = []
    risk = classify_wind(wind_mph)

    if wind_mph >= 55:
        triggers.append("Wind ≥55 mph → No Travel for any load")
        return "No Travel", triggers

    if 45 <= wind_mph < 55 and load_lbs > 30_000:
        triggers.append("Wind 45–54 mph and load >30,000 lb → No Travel")
        return "No Travel", triggers

    if 35 <= wind_mph < 45 and load_lbs > 40_000:
        triggers.append("Wind 35–44 mph and load >40,000 lb → Severe")
        return worse_risk(risk, "Severe"), triggers

    return risk, triggers


def evaluate_checkpoint_risk(
    wind_mph: float,
    rain_in_per_hour: float,
    snow_in_per_hour: float,
    load_lbs: float,
) -> dict:
    wind_risk = classify_wind(wind_mph)
    rain_risk = classify_rain(rain_in_per_hour)
    snow_risk = classify_snow(snow_in_per_hour)
    load_wind_risk, load_triggers = load_adjusted_wind_risk(wind_mph, load_lbs)
    overall = worse_risk(wind_risk, rain_risk, snow_risk, load_wind_risk)
    return {
        "wind_risk": wind_risk,
        "rain_risk": rain_risk,
        "snow_risk": snow_risk,
        "load_wind_risk": load_wind_risk,
        "overall_risk": overall,
        "risk_score": RISK_SCORE[overall],
        "load_rule_triggers": load_triggers,
        "load_rule_applied": format_load_rule_applied(wind_mph, load_lbs, load_triggers),
    }


def format_load_rule_applied(wind_mph: float, load_lbs: float, triggers: list[str]) -> str | None:
    if not triggers:
        return None
    wind_label = f"{wind_mph:.0f} mph"
    if load_lbs % 1000 == 0:
        load_label = f"{load_lbs / 1000:.0f}k lb"
    else:
        load_label = f"{load_lbs:,.0f} lb"
    if wind_mph >= 55:
        return f"Load rule: {wind_label} → No Travel"
    if 45 <= wind_mph < 55 and load_lbs > 30_000:
        return f"Load rule: {wind_label} + {load_label} → No Travel"
    if 35 <= wind_mph < 45 and load_lbs > 40_000:
        return f"Load rule: {wind_label} + {load_label} → Severe"
    return triggers[0]
