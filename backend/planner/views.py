from pathlib import Path
from time import time

from django.conf import settings
from django.core.cache import cache
from django.http import FileResponse, HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from rest_framework.decorators import api_view
from rest_framework.response import Response

from planner.services.geocode import geocode_place, suggest_places
from planner.services.http import UpstreamError
from planner.services.planner import plan_trip

RATE_WINDOW_SECONDS = 60
RATE_LIMITS = {
    "suggest": 40,
    "geocode": 20,
    "plan": 40,
}
MAX_QUERY_LENGTH = 120


def _client_ip(request) -> str:
    # Use the direct peer address. Forwarded headers are client-controlled
    # unless a trusted proxy overwrites them.
    return request.META.get("REMOTE_ADDR") or "unknown"


def _allow(request, bucket: str) -> bool:
    key = f"rate:{bucket}:{_client_ip(request)}"
    now = time()
    hits = [stamp for stamp in cache.get(key, []) if now - stamp < RATE_WINDOW_SECONDS]
    if len(hits) >= RATE_LIMITS[bucket]:
        cache.set(key, hits, RATE_WINDOW_SECONDS)
        return False
    hits.append(now)
    cache.set(key, hits, RATE_WINDOW_SECONDS)
    return True


def _query(request) -> str:
    query = (request.query_params.get("q") or "").strip()
    if len(query) > MAX_QUERY_LENGTH:
        raise UpstreamError("Search text is too long", status=400)
    return query


def _error_response(exc: Exception, fallback: str, status: int = 500):
    if isinstance(exc, UpstreamError) and exc.status < 500:
        return Response({"error": str(exc)}, status=exc.status)
    return Response({"error": fallback}, status=status if not isinstance(exc, UpstreamError) else exc.status)


@api_view(["GET"])
def health(_request):
    return Response({"status": "ok", "service": "weather-aware-truck-routing"})


@api_view(["GET"])
def suggest(request):
    if not _allow(request, "suggest"):
        return Response({"error": "Too many searches. Wait a minute and try again."}, status=429)
    try:
        return Response({"results": suggest_places(_query(request))})
    except Exception as exc:
        return _error_response(exc, "Place search is temporarily unavailable", 502)


@api_view(["GET"])
def geocode(request):
    if not _allow(request, "geocode"):
        return Response({"error": "Too many searches. Wait a minute and try again."}, status=429)
    try:
        return Response(geocode_place(_query(request)))
    except Exception as exc:
        return _error_response(exc, "Place lookup is temporarily unavailable", 502)


@csrf_exempt
@api_view(["POST"])
def plan(request):
    if not _allow(request, "plan"):
        return Response(
            {"error": "Too many route plans. Wait a minute and try again."},
            status=429,
        )
    try:
        payload = request.data if isinstance(request.data, dict) else {}
        return Response(plan_trip(payload))
    except Exception as exc:
        return _error_response(exc, "Route planning is temporarily unavailable", 502)


def spa_index(_request):
    index = Path(settings.FRONTEND_DIST) / "index.html"
    if index.exists():
        return FileResponse(index.open("rb"), content_type="text/html")
    return HttpResponse(
        "Frontend build not found. Run `npm --prefix frontend run build` "
        "or start the Vite dev server.",
        status=503,
        content_type="text/plain",
    )


def handler404(request, exception=None):  # pragma: no cover
    if request.path.startswith("/api/"):
        return JsonResponse({"error": "Not found"}, status=404)
    return spa_index(request)
