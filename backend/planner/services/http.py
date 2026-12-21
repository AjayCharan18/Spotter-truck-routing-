from __future__ import annotations

import hashlib
import json
from typing import Any

import requests
from django.conf import settings
from django.core.cache import cache


class UpstreamError(Exception):
    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


def _headers() -> dict[str, str]:
    return {
        "User-Agent": settings.HTTP_USER_AGENT,
        "Accept": "application/json",
    }


def cache_key(prefix: str, payload: Any) -> str:
    raw = json.dumps(payload, sort_keys=True, default=str)
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return f"{prefix}:{digest}"


def get_json(url: str, params: dict | None = None, timeout: float | None = None) -> Any:
    try:
        response = requests.get(
            url,
            params=params,
            headers=_headers(),
            timeout=timeout or settings.HTTP_TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        raise UpstreamError("A mapping or weather service is temporarily unavailable") from exc
    if response.status_code >= 400:
        raise UpstreamError("A mapping or weather service is temporarily unavailable", status=502)
    try:
        return response.json()
    except ValueError as exc:
        raise UpstreamError("A mapping or weather service returned an unexpected response") from exc


def cached_get_json(
    prefix: str,
    url: str,
    params: dict | None = None,
    ttl: int = 900,
) -> Any:
    key = cache_key(prefix, {"url": url, "params": params or {}})
    hit = cache.get(key)
    if hit is not None:
        return hit
    data = get_json(url, params=params)
    cache.set(key, data, ttl)
    return data
