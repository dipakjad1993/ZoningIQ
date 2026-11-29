from __future__ import annotations

import json
from typing import Any

from app.config import settings
from app.engines.utils import slugify
from app.schemas import AnalysisResult


def canonical_url(result: AnalysisResult) -> str:
    code = result.code_resolver
    jurisdiction = slugify(code.jurisdiction or "unknown")
    zone = slugify(code.zone_code or "unknown")
    use = slugify(result.request.intended_use)
    return f"/analysis/{jurisdiction}-{zone}-{use}-{result.id}"


def json_ld(result: AnalysisResult) -> str:
    url = canonical_url(result)
    facts: list[dict[str, Any]] = []
    for citation in result.sources:
        if not citation.section:
            continue
        facts.append(
            {
                "@type": "DefinedTerm",
                "name": citation.label,
                "description": (
                    f"{citation.section}; effective {citation.effective_date or 'unknown'}; "
                    f"verification {citation.verification}"
                ),
                "url": citation.source_url,
            }
        )
    for check in result.geometry.checks:
        facts.append(
            {
                "@type": "PropertyValue",
                "name": check.dimension,
                "value": f"{check.verdict} ({check.margin or 'no margin'})",
            }
        )
    document: dict[str, Any] = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Dataset",
                "@id": f"{url}#dataset",
                "name": f"ZoningIQ feasibility analysis {result.id}",
                "description": result.buildable_envelope_summary,
                "dateModified": result.generated_at,
                "license": "https://opensource.org/licenses/MIT",
                "variableMeasured": facts[:40],
            },
            {
                "@type": "FAQPage",
                "@id": f"{url}#faq",
                "mainEntity": [
                    {
                        "@type": "Question",
                        "name": "Can I build this on this parcel?",
                        "acceptedAnswer": {
                            "@type": "Answer",
                            "text": result.variance_risk_brief,
                        },
                    },
                    {
                        "@type": "Question",
                        "name": "What is the confidence in this answer?",
                        "acceptedAnswer": {
                            "@type": "Answer",
                            "text": (
                                f"Heuristic score {result.scoring.score:.0f} of 100, "
                                f"band {result.scoring.band_low:.0f} to "
                                f"{result.scoring.band_high:.0f}. "
                                f"{result.scoring.band_kind}."
                            ),
                        },
                    },
                ],
            },
        ],
    }
    return json.dumps(document, ensure_ascii=False)


def entity_record(jurisdiction: Any) -> dict[str, Any]:
    return {
        "name": jurisdiction.name,
        "slug": jurisdiction.slug,
        "@type": "AdministrativeArea",
        "sameAs": jurisdiction.same_as_url,
        "state": jurisdiction.state,
        "codeEffectiveDate": (
            jurisdiction.code_effective_date.isoformat() if jurisdiction.code_effective_date else None
        ),
        "verification": jurisdiction.verification,
    }


def site_root() -> str:
    return getattr(settings, "public_base_url", "")
