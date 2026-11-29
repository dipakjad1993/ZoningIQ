from __future__ import annotations

from typing import Any, Protocol

from app.provenance import make_citation
from app.schemas import Citation, CitationRole, Verification


class GeocodingProvider(Protocol):
    name: str

    def geocode(self, address: str | None, city: str | None, state: str | None) -> dict[str, Any]: ...


def citation(
    label: str,
    section: str | None = None,
    source_url: str | None = None,
    effective_date: Any = None,
    verification: Verification = "illustrative",
    quote: str | None = None,
    *,
    role: CitationRole = "note",
    captured_at: str | None = None,
    checked_at: str | None = None,
    source_sha256: str | None = None,
    quote_exact: str | None = None,
    freshness_note: str | None = None,
) -> Citation:
    return make_citation(
        label=label,
        section=section,
        source_url=source_url,
        effective_date=effective_date,
        verification=verification,
        quote=quote,
        role=role,
        captured_at=captured_at,
        checked_at=checked_at,
        source_sha256=source_sha256,
        quote_exact=quote_exact,
        freshness_note=freshness_note,
    )
