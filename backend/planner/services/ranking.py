from __future__ import annotations

from planner.services.risk import RISK_SCORE

RANKING_PRIORITY = (
    "no_travel_miles",
    "severe_miles",
    "high_miles",
    "average_risk",
    "duration_seconds",
)


def summarize_route_risk(checkpoints: list[dict], distance_miles: float) -> dict:
    buckets = {level: 0.0 for level in ("Low", "Moderate", "High", "Severe", "No Travel")}
    if not checkpoints:
        return {
            "low_miles": 0.0,
            "moderate_miles": 0.0,
            "high_miles": 0.0,
            "severe_miles": 0.0,
            "no_travel_miles": 0.0,
            "average_risk": 0.0,
            "max_risk": "Low",
        }

    weighted_score = 0.0
    covered = 0.0
    max_risk = "Low"

    if len(checkpoints) == 1:
        risk = checkpoints[0]["overall_risk"]
        buckets[risk] = distance_miles
        return {
            "low_miles": round(buckets["Low"], 2),
            "moderate_miles": round(buckets["Moderate"], 2),
            "high_miles": round(buckets["High"], 2),
            "severe_miles": round(buckets["Severe"], 2),
            "no_travel_miles": round(buckets["No Travel"], 2),
            "average_risk": float(RISK_SCORE[risk]),
            "max_risk": risk,
        }

    for current, nxt in zip(checkpoints, checkpoints[1:]):
        segment = max(0.0, nxt["mile"] - current["mile"])
        risk = current["overall_risk"]
        if RISK_SCORE[nxt["overall_risk"]] > RISK_SCORE[risk]:
            risk = nxt["overall_risk"]
        buckets[risk] += segment
        weighted_score += RISK_SCORE[risk] * segment
        covered += segment
        if RISK_SCORE[risk] > RISK_SCORE[max_risk]:
            max_risk = risk

    if covered <= 0:
        covered = distance_miles or 1.0
        risk = checkpoints[0]["overall_risk"]
        buckets[risk] = covered
        weighted_score = RISK_SCORE[risk] * covered
        max_risk = risk

    average_risk = round(weighted_score / covered, 3) if covered else 0.0
    target = float(distance_miles or covered)
    if covered > 0 and target > 0:
        scale = target / covered
        for level in buckets:
            buckets[level] *= scale
        covered = target

    rounded = {
        "low_miles": round(buckets["Low"], 2),
        "moderate_miles": round(buckets["Moderate"], 2),
        "high_miles": round(buckets["High"], 2),
        "severe_miles": round(buckets["Severe"], 2),
        "no_travel_miles": round(buckets["No Travel"], 2),
    }
    drift = round(target - sum(rounded.values()), 2)
    if drift:
        largest = max(rounded, key=rounded.get)
        rounded[largest] = round(rounded[largest] + drift, 2)

    return {
        **rounded,
        "average_risk": average_risk,
        "max_risk": max_risk,
    }


def ranking_tuple(route: dict) -> tuple:
    summary = route["summary"]
    return (
        summary["no_travel_miles"],
        summary["severe_miles"],
        summary["high_miles"],
        summary["average_risk"],
        route["duration_seconds"],
        route.get("index", 0),
    )


def recommend_route(routes: list[dict]) -> dict:
    ranked = sorted(routes, key=ranking_tuple)
    winner = ranked[0]
    reasons = []
    if len(ranked) > 1:
        runner_up = ranked[1]
        labels = {
            "no_travel_miles": "fewest No Travel miles",
            "severe_miles": "fewest Severe miles",
            "high_miles": "fewest High miles",
            "average_risk": "lowest average risk score",
            "duration_seconds": "shortest travel time",
        }
        winner_key = ranking_tuple(winner)
        runner_key = ranking_tuple(runner_up)
        for index, field in enumerate(RANKING_PRIORITY):
            if winner_key[index] < runner_key[index]:
                reasons.append(
                    f"{winner['name']} wins on {labels[field]} "
                    f"({_format_metric(field, winner)} vs {_format_metric(field, runner_up)})."
                )
                break
        else:
            reasons.append(
                f"{winner['name']} ties the next route on every ranking metric and is kept first."
            )
    else:
        reasons.append(f"{winner['name']} is the only available route.")

    warnings = []
    for route in routes:
        miles = route["summary"]["no_travel_miles"]
        if miles > 0:
            warnings.append(
                f"{route['name']} includes {miles:.1f} No Travel miles and is flagged for dispatch review."
            )

    rationale = " ".join(reasons)
    if winner["summary"]["no_travel_miles"] > 0:
        rationale += (
            " Warning: even the recommended route contains No Travel segments; "
            "delay departure or hold the load."
        )

    return {
        "route_id": winner["id"],
        "route_name": winner["name"],
        "priority": list(RANKING_PRIORITY),
        "rationale": rationale,
        "warnings": warnings,
        "ranked_route_ids": [route["id"] for route in ranked],
    }


def format_duration(seconds: float) -> str:
    total = int(round(float(seconds)))
    hours = total // 3600
    minutes = int(round((total % 3600) / 60))
    if minutes == 60:
        hours += 1
        minutes = 0
    return f"{hours}h {minutes}m"


def _format_metric(field: str, route: dict) -> str:
    if field == "duration_seconds":
        return format_duration(route["duration_seconds"])
    if field == "average_risk":
        return f"{route['summary']['average_risk']:.3f}"
    return f"{route['summary'][field]:.1f} mi"
