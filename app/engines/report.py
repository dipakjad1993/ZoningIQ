from __future__ import annotations

from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app import __version__
from app.config import ROOT, settings
from app.engines.short_term_rental import assess_claim
from app.schemas import AnalysisResult
from app.seo import json_ld, site_root

env = Environment(
    loader=FileSystemLoader([ROOT / "templates"]),
    autoescape=select_autoescape(["html", "xml"]),
)


def render_report(result: AnalysisResult, nonce: str = "") -> str:
    template = env.get_template("report.html")
    return template.render(
        result=result,
        generated_at=result.generated_at,
        score=result.scoring.score,
        nonce=nonce,
        noindex=True,
    )


def render_web_report(result: AnalysisResult, canonical_url: str, nonce: str = "") -> str:
    template = env.get_template("analysis.html")
    return template.render(
        result=result,
        generated_at=result.generated_at,
        score=result.scoring.score,
        canonical_url=canonical_url,
        json_ld=json_ld(result, nonce),
        nonce=nonce,
        noindex=settings.enforce_noindex,
    )


def render_law_changes(
    changes: list[dict],
    rules: list[dict],
    structured_data: str,
    nonce: str = "",
    canonical_url: str = "/law/changes",
) -> str:
    template = env.get_template("law_changes.html")
    return template.render(
        changes=changes,
        rules=rules,
        json_ld=structured_data,
        nonce=nonce,
        canonical_url=canonical_url,
    )


def render_info(
    template: str,
    *,
    title: str,
    section: str,
    current: str,
    path: str,
    description: str,
    nonce: str = "",
    structured: str = "",
    robots: str = "index,follow",
    **context: Any,
) -> str:
    return env.get_template(template).render(
        title=title,
        section=section,
        current=current,
        canonical_url=f"{site_root()}{path}",
        description=description,
        robots=robots,
        version=__version__,
        nonce=nonce,
        json_ld=structured,
        **context,
    )


def render_jurisdictions(jurisdictions: list[dict], nonce: str = "", structured: str = "") -> str:
    return render_info(
        "jurisdictions.html",
        title="Jurisdictions",
        section="Jurisdictions",
        current="jurisdictions",
        path="/jurisdictions",
        description="Covered jurisdictions, loaded zone districts, code effective dates and checked_at timestamps.",
        jurisdictions=jurisdictions,
        nonce=nonce,
        structured=structured,
    )


def render_jurisdiction_detail(
    jurisdiction: dict,
    zones: list[dict],
    law_changes: list[dict],
    record_checked_at: str | None = None,
    nonce: str = "",
) -> str:
    return render_info(
        "jurisdiction_detail.html",
        title=jurisdiction["name"],
        section="Jurisdictions",
        current="jurisdictions",
        path=f"/jurisdictions/{jurisdiction['slug']}",
        description=f"Captured zone districts and law changes for {jurisdiction['name']} with effective dates and verification classes.",
        jurisdiction=jurisdiction,
        zones=zones,
        law_changes=law_changes,
        record_checked_at=record_checked_at,
        nonce=nonce,
    )


def render_method(nonce: str = "") -> str:
    return render_info(
        "method.html",
        title="Method",
        section="Method",
        current="method",
        path="/method",
        description="How ZoningIQ resolves parcels, selects captured code snapshots, cites claims and classifies verification.",
        nonce=nonce,
    )


def render_docs(nonce: str = "") -> str:
    return render_info(
        "docs.html",
        title="API documentation",
        section="Docs",
        current="docs",
        path="/docs",
        description="ZoningIQ API endpoints, authentication, quick-start request and machine-readable OpenAPI specification.",
        nonce=nonce,
    )


def render_health(health: dict, rules: list[dict], nonce: str = "") -> str:
    return render_info(
        "health.html",
        title="Service health",
        section="Health",
        current="health",
        path="/health",
        description="ZoningIQ service status, version and captured law-freshness register with checked_at timestamps.",
        robots="noindex,nofollow,noarchive",
        health=health,
        rules=rules,
        nonce=nonce,
    )


def variance_brief(result: AnalysisResult) -> str:
    parts: list[str] = []
    flags = [c for c in result.geometry.checks if c.verdict == "needs_variance"]
    if flags:
        parts.append(
            "To proceed you would need a variance or administrative relief for: "
            + ", ".join(c.dimension for c in flags)
            + ". The argument must be grounded in the district's findings language "
            "and in how comparable parcels were treated."
        )
    elif any(c.verdict == "unknown" for c in result.geometry.checks):
        parts.append(
            "Dimensional feasibility could not be determined because required "
            "measurements or district standards are missing; do not interpret this "
            "as an absence of variance risk."
        )
    elif not result.geometry.checks:
        parts.append("No dimensional checks were run; variance risk is unknown.")
    else:
        parts.append(
            "No dimensional variance is indicated by the supplied scope against the "
            "loaded district standards."
        )
    if result.use_matrix.intended_use_status == "prohibited":
        parts.append(
            "The intended use is listed as prohibited in the loaded use matrix. "
            "Feasibility is assessed as does-not-fit unless the code text is superseded "
            "by a verified state-law override."
        )
    if result.use_matrix.intended_use_status == "conditional":
        parts.append(
            "The use is conditional, so a discretionary permit and findings are "
            "required even where the geometry fits."
        )
    if result.overlays.overlays:
        parts.append(
            "Overlays flagged for this parcel: "
            + ", ".join(item["overlay"] for item in result.overlays.overlays)
            + ". Each requires separate review of the adopted overlay ordinance."
        )
    parts.append(result.precedent.brief)
    if result.change_watcher.flagged_count:
        parts.append(
            f"Code changes matched ({result.change_watcher.flagged_count}); "
            f"{result.change_watcher.future_effective_count} take effect after the "
            "as-of date. Confirm effective dates before filing."
        )
    for killer in result.adu.application_killers:
        if killer.get("assessment") == "triggered":
            parts.append(f"Triggered ADU condition: {killer['label']}.")
    return " ".join(parts)


_PRIORITY = {
    "Contradicted as stated": 5,
    "Contradicted": 5,
    "Cannot verify": 4,
    "Supported with conditions": 3,
    "Check against envelope": 2,
    "Check against precedent": 2,
    "Check against fee basis": 2,
}


def _first_citation_id(citations: list[Any]) -> str:
    for citation in citations:
        if citation.citation_id:
            return citation.citation_id
    return ""


def claim_checks(result: AnalysisResult) -> list[dict[str, str]]:
    claims = [item.strip() for item in (result.request.agent_claims or "").splitlines() if item.strip()]
    output: list[dict[str, str]] = []
    for claim in claims:
        lower = claim.lower()
        findings: list[tuple[str, str, str]] = []

        mentions_adu = any(phrase in lower for phrase in ("adu", "accessory dwelling", "jadu", "granny flat"))
        if mentions_adu:
            status = result.use_matrix.intended_use_status
            triggered = [
                item["label"]
                for item in result.adu.application_killers
                if item.get("assessment") == "triggered"
            ]
            if status == "prohibited":
                findings.append(
                    ("Contradicted", "The intended use is prohibited in the loaded use matrix.", "")
                )
            elif result.adu.eligible is False:
                findings.append(
                    (
                        "Contradicted as stated",
                        "The ADU analysis failed: " + (", ".join(triggered) or "a state-law ceiling"),
                        _first_citation_id(result.adu.citations),
                    )
                )
            elif result.adu.eligible is None:
                findings.append(
                    (
                        "Cannot verify",
                        "No proposed scope was supplied, so size and setback limits were not tested.",
                        _first_citation_id(result.adu.citations),
                    )
                )
            else:
                local_illustrative = any(
                    citation.verification == "illustrative" for citation in result.adu.citations
                )
                suffix = (
                    " Local standards in this dataset are illustrative; confirm the adopted "
                    "ordinance before relying on this."
                    if local_illustrative
                    else ""
                )
                findings.append(
                    (
                        "Supported with conditions",
                        "State-law floors and ceilings are satisfied by the supplied scope." + suffix,
                        _first_citation_id(result.adu.citations),
                    )
                )

        str_finding = assess_claim(result.short_term_rental, claim)
        if str_finding:
            findings.append(
                (
                    str_finding[0],
                    str_finding[1],
                    _first_citation_id(result.short_term_rental.citations),
                )
            )

        if any(word in lower for word in ("setback", "coverage", "far", "height")):
            findings.append(
                (
                    "Check against envelope",
                    result.buildable_envelope_summary,
                    _first_citation_id(result.geometry.citations),
                )
            )
        if any(word in lower for word in ("variance", "entitlement", "approval")):
            findings.append(
                (
                    "Check against precedent",
                    result.precedent.brief,
                    _first_citation_id(result.precedent.citations),
                )
            )
        if any(word in lower for word in ("fee", "impact")):
            findings.append(
                (
                    "Check against fee basis",
                    result.fees.note or result.fees.method,
                    _first_citation_id(result.fees.citations),
                )
            )

        if not findings:
            findings.append(("Cannot verify", "No automated rule matched this claim.", ""))
        worst = max(findings, key=lambda item: _PRIORITY.get(item[0], 1))
        output.append(
            {
                "claim": claim,
                "assessment": worst[0],
                "evidence": " ".join(item[1] for item in findings if item[1]).strip(),
                "citation_id": worst[2] or next((item[2] for item in findings if item[2]), ""),
            }
        )
    return output
