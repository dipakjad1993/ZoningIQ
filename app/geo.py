from __future__ import annotations

import math
from typing import Any

from app.engines.utils import norm


def _ring(value: Any) -> list[tuple[float, float]]:
    try:
        geometry = value or {}
        coordinates = geometry["coordinates"][0]
        return [(float(lon), float(lat)) for lon, lat in coordinates]
    except (KeyError, IndexError, TypeError, ValueError):
        return []


def point_in_ring(lon: float, lat: float, ring: list[tuple[float, float]]) -> bool:
    inside = False
    count = len(ring)
    if count < 3:
        return False
    for i in range(count):
        x1, y1 = ring[i]
        x2, y2 = ring[(i + 1) % count]
        if (y1 > lat) != (y2 > lat):
            crossing = x1 + (lat - y1) * (x2 - x1) / (y2 - y1)
            if lon < crossing:
                inside = not inside
    return inside


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 3958.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


def match_parcel_by_point(
    parcels: list[Any], latitude: float | None, longitude: float | None
) -> tuple[Any | None, dict[str, Any]]:
    detail: dict[str, Any] = {
        "method": "none",
        "confidence": 0.0,
        "candidates": 0,
        "note": "No coordinates or parcel geometries available.",
    }
    if latitude is None or longitude is None:
        return None, detail
    contained: list[tuple[Any, float]] = []
    distances: list[tuple[Any, float]] = []
    for parcel in parcels:
        ring = _ring(getattr(parcel, "geometry", None))
        if parcel.latitude is not None and parcel.longitude is not None:
            distance = haversine_miles(latitude, longitude, parcel.latitude, parcel.longitude)
            distances.append((parcel, distance))
        if ring and point_in_ring(longitude, latitude, ring):
            contained.append((parcel, 0.0))
    detail["candidates"] = len(parcels)
    if contained:
        detail.update(
            {
                "method": "point_in_polygon",
                "confidence": 1.0,
                "contained_count": len(contained),
                "note": "Point falls inside an authoritative parcel polygon.",
            }
        )
        return contained[0][0], detail
    if distances:
        nearest = min(distances, key=lambda pair: pair[1])
        detail.update(
            {
                "method": "nearest_centroid",
                "confidence": max(0.0, 1.0 - min(nearest[1], 0.5) / 0.5),
                "distance_miles": round(nearest[1], 4),
                "note": (
                    "No polygon contained the point; nearest centroid is informational "
                    "and must be confirmed against the assessor parcel map."
                ),
            }
        )
        if nearest[1] <= 0.02:
            return nearest[0], detail
    return None, detail


def match_jurisdiction_by_norm(name_candidates: list[str | None], jurisdictions: list[Any]) -> Any | None:
    for candidate in name_candidates:
        key = norm(candidate)
        if not key:
            continue
        for jurisdiction in jurisdictions:
            names = [jurisdiction.name, *jurisdiction.aliases]
            if any(key == norm(item) or key in norm(item) for item in names):
                return jurisdiction
    return None
