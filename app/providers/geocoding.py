from __future__ import annotations

from typing import Any

import httpx

from app.config import settings
from app.providers.base import GeocodingProvider

_GEO_KEY_HINTS = {
    "state": ("state",),
    "county": ("count",),
    "place": ("place",),
    "tract": ("census tract", "tract"),
    "block": ("block",),
}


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


class CensusGeocoder(GeocodingProvider):
    """Live geocoding against the free, no-key US Census Bureau geocoder.

    Returns coordinates and Census geographies only. Zoning is *never* inferred
    from coordinates by this provider - that requires an authoritative local
    GIS/zoning feed and is handled by the pluggable zoning providers.
    """

    name = "US Census Bureau Geocoder (live)"

    def geocode(
        self, address: str | None, city: str | None, state: str | None
    ) -> dict[str, Any]:
        parts = [p.strip() for p in (address, city, state) if p and p.strip()]
        if not parts:
            return _error("no address supplied")
        if not settings.geocode_enabled:
            return _error("geocoding disabled by configuration")

        one_line = ", ".join(parts)
        params = {
            "address": one_line,
            "benchmark": settings.census_benchmark,
            "vintage": settings.census_vintage,
            "format": "json",
        }
        try:
            response = httpx.get(
                settings.census_geocoder_url,
                params=params,
                timeout=settings.request_timeout_s,
                headers={"User-Agent": "ZoningIQ/1.0 (zoning feasibility research)"},
            )
            response.raise_for_status()
            payload = response.json()
        except Exception as exc:  # network / parse failures must never crash analysis
            return _error(f"geocoder unavailable: {type(exc).__name__}: {exc}")

        matches = (payload.get("result") or {}).get("addressMatches") or []
        if not matches:
            return _error("no census match for the supplied address")

        match = matches[0]
        coords = match.get("coordinates") or {}
        geo = _extract_geography(match.get("geographies") or {})
        return {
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
            "error": None,
        }


def _error(message: str) -> dict[str, Any]:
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
        "error": message,
    }


geocoder = CensusGeocoder()
