from __future__ import annotations

from planner.services.http import UpstreamError, cached_get_json

PHOTON_URL = "https://photon.komoot.io/api/"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"


def _label_from_photon(props: dict) -> str:
    parts = [
        props.get("name"),
        props.get("street"),
        props.get("city") or props.get("town") or props.get("village"),
        props.get("state"),
        props.get("country"),
    ]
    seen = []
    for part in parts:
        if part and part not in seen:
            seen.append(part)
    return ", ".join(seen) if seen else "Unknown place"


MAX_QUERY_LENGTH = 120


def suggest_places(query: str, limit: int = 6) -> list[dict]:
    query = (query or "").strip()
    if len(query) < 2:
        return []
    if len(query) > MAX_QUERY_LENGTH:
        raise UpstreamError("Search text is too long", status=400)
    data = cached_get_json(
        "photon",
        PHOTON_URL,
        {"q": query, "limit": limit, "lang": "en"},
        ttl=3600,
    )
    results = []
    for feature in data.get("features", []):
        coords = feature.get("geometry", {}).get("coordinates") or []
        if len(coords) < 2:
            continue
        lon, lat = coords[0], coords[1]
        props = feature.get("properties") or {}
        results.append(
            {
                "label": _label_from_photon(props),
                "lat": float(lat),
                "lon": float(lon),
                "country": props.get("country"),
                "source": "photon",
            }
        )
    return results


def geocode_place(query: str) -> dict:
    query = (query or "").strip()
    if not query:
        raise UpstreamError("A place name or address is required", status=400)
    if len(query) > MAX_QUERY_LENGTH:
        raise UpstreamError("Search text is too long", status=400)

    suggestions = suggest_places(query, limit=1)
    if suggestions:
        return suggestions[0]

    data = cached_get_json(
        "nominatim",
        NOMINATIM_URL,
        {"q": query, "format": "json", "limit": 1, "addressdetails": 0},
        ttl=3600,
    )
    if not data:
        raise UpstreamError("Could not find that place", status=404)
    hit = data[0]
    return {
        "label": hit.get("display_name") or query,
        "lat": float(hit["lat"]),
        "lon": float(hit["lon"]),
        "country": None,
        "source": "nominatim",
    }


def resolve_location(value) -> dict:
    if isinstance(value, dict) and value.get("lat") is not None and value.get("lon") is not None:
        lat = float(value["lat"])
        lon = float(value["lon"])
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise UpstreamError("Coordinates are out of range", status=400)
        return {
            "label": value.get("label") or f"{lat:.4f}, {lon:.4f}",
            "lat": lat,
            "lon": lon,
        }
    if isinstance(value, str):
        return geocode_place(value)
    raise UpstreamError("Origin and destination must be a place name or coordinates", status=400)
