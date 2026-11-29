from __future__ import annotations

import re
from typing import Any

from app.provenance import citation_from_row, make_citation
from app.schemas import Citation


def norm(value: str | None) -> str:
    if not value:
        return ""
    text = value.lower().strip()
    text = re.sub(r"\b(city|county|village|town|borough)\s+of\b", " ", text)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def slugify(value: str | None) -> str:
    return norm(value).replace(" ", "-") or "unknown"


def citation_from_model(row: Any, label: str, role: str = "note") -> Citation:
    return citation_from_row(row, label, role)  # type: ignore[arg-type]


def as_float(value: Any) -> float | None:
    try:
        if value is None:
            return None
        result = float(value)
        return result if result >= 0 else None
    except (TypeError, ValueError):
        return None


def normalize_use(value: str | None) -> str:
    if not value:
        return "unknown"
    text = norm(value).replace(" ", "_")
    aliases = {
        "adu": "accessory_dwelling_unit",
        "accessory_dwelling_unit": "accessory_dwelling_unit",
        "jadu": "junior_accessory_dwelling_unit",
        "junior_accessory_dwelling_unit": "junior_accessory_dwelling_unit",
        "duplex": "duplex",
        "triplex": "triplex",
        "short_term_rental": "short_term_rental",
        "str": "short_term_rental",
        "home_office": "home_office",
        "addition": "addition",
        "accessory_structure": "accessory_structure",
    }
    return aliases.get(text, text)


def citation_from_any(row: Any, label: str, role: str = "note") -> Citation:
    return make_citation(
        label=label,
        section=getattr(row, "code_section", None),
        source_url=getattr(row, "source_url", None),
        effective_date=getattr(row, "effective_date", None),
        verification=getattr(row, "verification", "illustrative"),
        role=role,  # type: ignore[arg-type]
    )
