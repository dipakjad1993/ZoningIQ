from __future__ import annotations

import logging
import math
import re
import time
from datetime import UTC
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.models import GeocodeCache
from app.provenance import sha256_text, utcnow
from app.providers.base import GeocodingProvider

logger = logging.getLogger(__name__)
_GEO_KEY_HINTS = {
    "state": ("state",),
    "county": ("count",),
    "place": ("place",),
    "tract": ("census tract", "tract"),
    "block": ("block",),
}
_DIRECTIONS = {"n": "north", "s": "south", "e": "east", "w": "west"}
_DIRECTION_WORDS = set(_DIRECTIONS.values()) | set(_DIRECTIONS.keys())


def _direction_tokens(text: str | None) -> set[str]:
    tokens = set(re.findall(r"\b[nsew]\b|\bnorth\b|\bsouth\b|\beast\b|\bwest\b", (text or "").lower()))
    return {_DIRECTIONS.get(token, token) for token in tokens}


def _extract_geography(geographies: dict[str, Any]) -> dict[str, Any]:
    found: dict[str, Any] = {}
    for key, value in geographies.items():
        if not isinstance(value, list) or not value or not isinstance(value[0], dict):
            continue
        lower = key.lower()
        for target, hints in _GEO_KEY_HINTS.items():
            if target in found:
                continue
            if any(hint in lower for hint in hints):
                record = value[0]
                found[target] = {
                    "name": record.get("NAME"),
                    "geoid": record.get("GEOID"),
                }
                break
    return found


def _cache_key(address: str | None, city: str | None, state: str | None) -> str:
    parts = [p.strip().lower() for p in (address, city, state) if p and p.strip()]
    return sha256_text("|".join(parts))[:32]


def _error(message: str, *, cache_hit: bool = False) -> dict[str, Any]:
    return {
        "ok": False,
        "provider": "US Census Bureau Geocoder (live)",
        "query": None,
        "matched_address": None,
        "latitude": None,
        "longitude": None,
        "geographies": {},
        "place": None,
        "county": None,
        "state": None,
        "cache_hit": cache_hit,
        "error": message,
    }


class CensusGeocoder(GeocodingProvider):
    name = "US Census Bureau Geocoder (live)"

    def geocode(
        self,
        address: str | None,
        city: str | None,
        state: str | None,
        db: Session | None = None,
    ) -> dict[str, Any]:
        parts = [p.strip() for p in (address, city, state) if p and p.strip()]
        if not parts:
            return _error("no address supplied")
        if not settings.geocode_enabled:
            return _error("geocoding disabled by configuration")

        key = _cache_key(address, city, state)
        if db is not None:
            cached = db.query(GeocodeCache).filter(GeocodeCache.cache_key == key).first()
            if cached is not None:
                captured = cached.captured_at
                if captured.tzinfo is None:
                    captured = captured.replace(tzinfo=UTC)
                age = (utcnow() - captured).total_seconds()
                if age <= settings.geocode_cache_ttl_s:
                    cached_payload = dict(cached.payload_json)
                    cached_payload["cache_hit"] = True
                    return cached_payload

        one_line = ", ".join(parts)
        params = {
            "address": one_line,
            "benchmark": settings.census_benchmark,
            "vintage": settings.census_vintage,
            "format": "json",
        }
        payload: dict[str, Any] | None = None
        last_error: Exception | None = None
        for attempt in range(3):
            try:
                response = httpx.get(
                    settings.census_geocoder_url,
                    params=params,
                    timeout=settings.request_timeout_s,
                    headers={"User-Agent": "ZoningIQ/2.0 (zoning feasibility research)"},
                )
                response.raise_for_status()
                payload = response.json()
                break
            except Exception as exc:
                last_error = exc
                logger.warning("Census geocoder attempt %s failed: %s", attempt + 1, type(exc).__name__)
                if attempt < 2:
                    time.sleep(math.pow(2, attempt) * 0.25)
        if payload is None:
            return _error(
                f"geocoder unavailable after 3 attempts ({type(last_error).__name__ if last_error else 'unknown'})"
            )

        matches = (payload.get("result") or {}).get("addressMatches") or []
        if not matches:
            result = _error("no census match for the supplied address")
        else:
            match = matches[0]
            coords = match.get("coordinates") or {}
            geo = _extract_geography(match.get("geographies") or {})
            result = {
                "ok": True,
                "provider": self.name,
                "query": one_line,
                "matched_address": match.get("matchedAddress"),
                "latitude": coords.get("y"),
                "longitude": coords.get("x"),
                "geographies": geo,
                "place": (geo.get("place") or {}).get("name"),
                "county": (geo.get("county") or {}).get("name"),
                "state": (geo.get("state") or {}).get("name"),
                "cache_hit": False,
                "error": None,
                "address_mismatch": False,
            }
            supplied = _direction_tokens(address)
            matched = _direction_tokens(match.get("matchedAddress"))
            if supplied and matched and supplied != matched:
                result = _error(
                    "Directional prefix mismatch: supplied "
                    f"{', '.join(sorted(supplied))} but geocoder returned "
                    f"{', '.join(sorted(matched))}. Confirm the address before relying on this analysis."
                )
                result["address_mismatch"] = True
                result["matched_address"] = match.get("matchedAddress")
                result["latitude"] = coords.get("y")
                result["longitude"] = coords.get("x")
        if db is not None and result.get("ok"):
            existing = db.query(GeocodeCache).filter(GeocodeCache.cache_key == key).first()
            if existing is None:
                db.add(
                    GeocodeCache(
                        cache_key=key,
                        payload_json={k: v for k, v in result.items() if k != "cache_hit"},
                        captured_at=utcnow(),
                    )
                )
            else:
                existing.payload_json = {k: v for k, v in result.items() if k != "cache_hit"}
                existing.captured_at = utcnow()
            db.commit()
        return result


geocoder = CensusGeocoder()
