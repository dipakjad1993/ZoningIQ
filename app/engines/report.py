from __future__ import annotations

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.config import ROOT
from app.schemas import AnalysisResult
from app.seo import json_ld

env = Environment(
    loader=FileSystemLoader([ROOT / "templates"]),
    autoescape=select_autoescape(["html", "xml"]),
)


def render_report(result: AnalysisResult) -> str:
    template = env.get_template("report.html")
    return template.render(
        result=result,
        generated_at=result.generated_at,
        score=result.scoring.score,
    )


def render_web_report(result: AnalysisResult, canonical_url: str) -> str:
    template = env.get_template("analysis.html")
    return template.render(
        result=result,
        generated_at=result.generated_at,
        score=result.scoring.score,
        canonical_url=canonical_url,
        json_ld=json_ld(result),
    )


def render_law_changes(changes: list[dict], rules: list[dict], structured_data: str) -> str:
    template = env.get_template("law_changes.html")
    return template.render(changes=changes, rules=rules, json_ld=structured_data)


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


def claim_checks(result: AnalysisResult) -> list[dict[str, str]]:
    claims = [item.strip() for item in (result.request.agent_claims or "").splitlines() if item.strip()]
    output: list[dict[str, str]] = []
    envelope = result.buildable_envelope_summary
    status = result.use_matrix.intended_use_status
    for claim in claims:
        lower = claim.lower()
        citation_id: str | None = None
        if "adu" in lower and status == "prohibited":
            assessment, evidence = "Contradicted", "Use matrix lists this use as prohibited."
        elif "adu" in lower and status == "permitted":
            assessment, evidence = (
                "Supported in principle",
                "Use matrix lists this use as permitted; dimensional limits still apply.",
            )
        elif any(word in lower for word in ("setback", "coverage", "far", "height")):
            assessment, evidence = "Check against envelope", envelope
        elif any(word in lower for word in ("variance", "entitlement", "approval")):
            assessment, evidence = "Check against precedent", result.precedent.brief
        elif any(word in lower for word in ("fee", "impact")):
            assessment, evidence = "Check against fee basis", result.fees.note
        else:
            assessment, evidence = "Requires source review", "No automated rule matched this claim."
        for source in result.sources:
            if source.role in {"statute", "ordinance"} and source.effective_date:
                citation_id = source.citation_id
                break
        output.append(
            {
                "claim": claim,
                "assessment": assessment,
                "evidence": evidence,
                "citation_id": citation_id or "",
            }
        )
    return output
