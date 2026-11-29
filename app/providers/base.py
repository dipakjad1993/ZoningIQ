from __future__ import annotations

from typing import Protocol

from app.schemas import Citation


class GeocodingProvider(Protocol):
    name: str

    def geocode(
        self, address: str | None, city: str | None, state: str | None
    ) -> dict: ...


class ZoningProvider(Protocol):
    name: str

    def resolve_zone(self, parcel: dict) -> dict: ...


class PermitProvider(Protocol):
    name: str

    def permits_for(self, parcel: dict) -> list[dict]: ...


def citation(
    label: str,
    section: str | None = None,
    source_url: str | None = None,
    effective_date: str | None = None,
    verification: str = "illustrative",
    quote: str | None = None,
) -> Citation:
    return Citation(
        label=label,
        section=section,
        source_url=source_url,
        effective_date=effective_date,
        verification=verification,  # type: ignore[arg-type]
        quote=quote,
    )
