from __future__ import annotations

import json
from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from app.config import settings
from app.engines.utils import slugify
from app.models import Jurisdiction, OrdinanceChange
from app.schemas import AnalysisResult


def site_root() -> str:
    return settings.public_base_url.rstrip("/")


def canonical_path(result: AnalysisResult) -> str:
    code = result.code_resolver
    jurisdiction = slugify(code.jurisdiction or "unknown")
    zone = slugify(code.zone_code or "unknown")
    use = slugify(result.request.intended_use)
    return f"/analysis/{jurisdiction}-{zone}-{use}-{result.id}"


def canonical_url(result: AnalysisResult) -> str:
    return f"{site_root()}{canonical_path(result)}"


def safe_json(value: Any) -> str:
    return (
        json.dumps(value, ensure_ascii=False, separators=(",", ":"))
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def json_ld_script(document: dict[str, Any], nonce: str = "") -> str:
    attribute = f' nonce="{nonce}"' if nonce else ""
    return f'<script type="application/ld+json"{attribute}>{safe_json(document)}</script>'


def json_ld(result: AnalysisResult, nonce: str = "") -> str:
    url = canonical_url(result)
    facts: list[dict[str, Any]] = []
    for citation in result.sources:
        if not citation.section:
            continue
        facts.append(
            {
                "@type": "DefinedTerm",
                "@id": f"{url}#fact-{citation.citation_id}",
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
                "name": f"ZoningIQ screening analysis {result.id}",
                "description": result.buildable_envelope_summary,
                "url": url,
                "dateModified": result.generated_at,
                "variableMeasured": facts[:40],
                "isAccessibleForFree": True,
            },
            {
                "@type": "WebSite",
                "@id": f"{site_root()}#website",
                "name": settings.app_name,
                "url": site_root(),
                "publisher": {"@id": f"{site_root()}#organization"},
            },
            {
                "@type": "Organization",
                "@id": f"{site_root()}#organization",
                "name": settings.app_name,
                "url": site_root(),
            },
            {
                "@type": "BreadcrumbList",
                "@id": f"{url}#breadcrumb",
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": 1,
                        "name": "Home",
                        "item": site_root(),
                    },
                    {
                        "@type": "ListItem",
                        "position": 2,
                        "name": result.code_resolver.jurisdiction or "Jurisdiction",
                        "item": f"{site_root()}/api/jurisdictions",
                    },
                    {
                        "@type": "ListItem",
                        "position": 3,
                        "name": f"Analysis {result.id}",
                        "item": url,
                    },
                ],
            },
        ],
    }
    return json_ld_script(document, nonce)


def entity_record(jurisdiction: Jurisdiction) -> dict[str, Any]:
    return {
        "@type": "AdministrativeArea",
        "name": jurisdiction.name,
        "slug": jurisdiction.slug,
        "sameAs": jurisdiction.same_as_url,
        "state": jurisdiction.state,
        "codeEffectiveDate": (
            jurisdiction.code_effective_date.isoformat() if jurisdiction.code_effective_date else None
        ),
        "verification": jurisdiction.verification,
    }


def robots_txt() -> str:
    base = site_root()
    lines = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /api/",
        "Disallow: /mcp/",
        "Disallow: /law/changes?",
    ]
    if settings.enforce_noindex:
        lines.append("Disallow: /analysis/")
    lines.append(f"Sitemap: {base}/sitemap.xml")
    return "\n".join(lines) + "\n"


def sitemap_xml(db: Session) -> str:
    today = date.today().isoformat()
    entries: list[tuple[str, str, str]] = [
        (f"{site_root()}/", today, "daily"),
        (f"{site_root()}/law/changes", today, "weekly"),
    ]
    jurisdictions = db.query(Jurisdiction).order_by(Jurisdiction.slug).all()
    for row in jurisdictions:
        checked = row.checked_at.date().isoformat() if row.checked_at else today
        entries.append((f"{site_root()}/api/jurisdictions/{row.slug}", checked, "weekly"))
    changes = db.query(OrdinanceChange).order_by(OrdinanceChange.changed_on.desc()).limit(50).all()
    for change in changes:
        checked = change.checked_at.date().isoformat() if change.checked_at else today
        entries.append((f"{site_root()}/law/changes#{change.id}", checked, "weekly"))
    body = "".join(
        f"  <url><loc>{loc}</loc><lastmod>{lastmod}</lastmod><changefreq>{freq}</changefreq></url>"
        for loc, lastmod, freq in entries
    )
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{body}\n</urlset>\n'
