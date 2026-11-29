from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable
from datetime import UTC, date, datetime
from typing import Any

from app.schemas import Citation, CitationRole, Verification

VERIFICATION_RANK: dict[str, int] = {
    "live": 5,
    "verified": 4,
    "snapshot": 3,
    "stale_pending_review": 2,
    "illustrative": 1,
    "superseded": 0,
}

ROLE_WEIGHT: dict[str, float] = {
    "statute": 1.0,
    "ordinance": 0.9,
    "geocoding": 0.7,
    "parcel": 0.6,
    "permit": 0.5,
    "precedent": 0.4,
    "note": 0.2,
}

VERIFICATION_SCORE: dict[str, float] = {
    "live": 1.0,
    "verified": 1.0,
    "snapshot": 0.75,
    "stale_pending_review": 0.4,
    "illustrative": 0.25,
    "superseded": 0.0,
}


def utcnow() -> datetime:
    return datetime.now(UTC)


def utcnow_iso() -> str:
    return utcnow().isoformat()


def sha256_text(text: str | bytes) -> str:
    payload = text.encode("utf-8") if isinstance(text, str) else text
    return hashlib.sha256(payload).hexdigest()


def iso_date(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    text = str(value).strip()
    if not text:
        return None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return text
    if re.fullmatch(r"\d{4}-\d{2}", text):
        return text + "-01"
    if re.fullmatch(r"\d{4}", text):
        return text + "-01-01"
    return text


def date_precision(value: Any) -> str:
    text = str(value or "")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return "day"
    if re.fullmatch(r"\d{4}-\d{2}", text):
        return "month"
    if re.fullmatch(r"\d{4}", text):
        return "year"
    return "unknown"


def safe_url(value: str | None) -> str | None:
    if not value:
        return None
    text = value.strip()
    lowered = text.lower()
    if lowered.startswith("https://") or lowered.startswith("http://"):
        return text
    return None


def stable_citation_id(label: str, section: str | None, source_url: str | None) -> str:
    seed = "|".join((label, section or "", source_url or ""))
    return "cit_" + sha256_text(seed)[:16]


def make_citation(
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
    effective = iso_date(effective_date)
    return Citation(
        citation_id=stable_citation_id(label, section, source_url),
        label=label,
        section=section,
        source_url=safe_url(source_url),
        effective_date=effective,
        effective_date_precision=date_precision(effective_date),
        verification=verification,
        quote=quote,
        quote_exact=quote_exact,
        role=role,
        captured_at=captured_at,
        checked_at=checked_at or captured_at,
        source_sha256=source_sha256,
        freshness_note=freshness_note,
    )


def citation_from_row(row: Any, label: str, role: CitationRole = "note") -> Citation:
    return make_citation(
        label=label,
        section=getattr(row, "code_section", None),
        source_url=getattr(row, "source_url", None),
        effective_date=getattr(row, "effective_date", None),
        verification=getattr(row, "verification", "illustrative"),
        role=role,
        captured_at=iso_date(getattr(row, "captured_at", None)) or utcnow_iso(),
        checked_at=iso_date(getattr(row, "checked_at", None)),
        source_sha256=getattr(row, "source_sha256", None),
    )


def _best(citations: Iterable[Citation]) -> Citation:
    return max(
        citations,
        key=lambda c: (
            VERIFICATION_RANK.get(c.verification, 0),
            c.checked_at or "",
            c.captured_at or "",
            bool(c.quote_exact),
        ),
    )


def dedupe_citations(citations: Iterable[Citation]) -> list[Citation]:
    groups: dict[tuple[str, str | None, str | None], list[Citation]] = {}
    for citation in citations:
        key = (citation.label, citation.source_url, citation.section)
        groups.setdefault(key, []).append(citation)
    output: list[Citation] = []
    for members in groups.values():
        winner = _best(members)
        losers = [c for c in members if c.citation_id != winner.citation_id]
        for loser in losers:
            loser.verification = "superseded"
            if winner.citation_id:
                loser.superseded_by = winner.citation_id
        if losers:
            winner.freshness_note = f"{len(losers)} lower-ranked duplicate(s) marked superseded."
        output.append(winner)
    return output


def verification_quality(
    citations: Iterable[Citation], roles: set[str] | None = None
) -> tuple[float, list[Citation]]:
    selected = [c for c in citations if roles is None or c.role in roles]
    if not selected:
        return 0.0, []
    weighted = sum(
        VERIFICATION_SCORE.get(c.verification, 0.25) * ROLE_WEIGHT.get(c.role, 0.2) for c in selected
    )
    total_weight = sum(ROLE_WEIGHT.get(c.role, 0.2) for c in selected)
    return (weighted / total_weight if total_weight else 0.25), selected
