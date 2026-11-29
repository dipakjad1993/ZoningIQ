from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.config import ROOT
from app.schemas import AnalysisResult

env = Environment(
    loader=FileSystemLoader(ROOT / "templates"),
    autoescape=select_autoescape(["html", "xml"]),
)


def render_report(result: AnalysisResult) -> str:
    template = env.get_template("report.html")
    return template.render(
        result=result,
        generated_at=result.generated_at,
        score=result.scoring.score,
    )


def variance_brief(result: AnalysisResult) -> str:
    parts = []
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
    if result.use_matrix.intended_use_status == "conditional":
        parts.append(
            "The use is conditional, so a discretionary permit and findings are "
            "required even where the geometry fits."
        )
    parts.append(result.precedent.brief)
    if result.change_watcher.flagged_count:
        parts.append(
            f"Pending or recent code changes ({result.change_watcher.flagged_count}) "
            "may change this analysis; confirm effective dates before filing."
        )
    return " ".join(parts)


def claim_checks(result: AnalysisResult) -> list[dict[str, str]]:
    claims = [
        c.strip()
        for c in (result.request.agent_claims or "").splitlines()
        if c.strip()
    ]
    output = []
    envelope = result.buildable_envelope_summary
    status = result.use_matrix.intended_use_status
    for claim in claims:
        lower = claim.lower()
        if "adu" in lower and status == "prohibited":
            assessment, evidence = "Contradicted", "Use matrix lists this use as prohibited."
        elif "adu" in lower and status == "permitted":
            assessment, evidence = "Supported in principle", "Use matrix lists this use as permitted; dimensional limits still apply."
        elif "setback" in lower or "coverage" in lower or "far" in lower or "height" in lower:
            assessment, evidence = "Check against envelope", envelope
        elif any(word in lower for word in ("variance", "entitlement", "approval")):
            assessment, evidence = "Check against precedent", result.precedent.brief
        else:
            assessment, evidence = "Requires source review", "No automated rule matched this claim."
        output.append({"claim": claim, "assessment": assessment, "evidence": evidence})
    return output
