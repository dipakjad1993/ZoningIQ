from __future__ import annotations

from app.db import SessionLocal
from app.engines.utils import normalize_use
from app.law_registry import LAW_RULES, in_effect, registry_citation, seed_law_freshness
from app.models import LawFreshness
from app.provenance import (
    VERIFICATION_RANK,
    date_precision,
    dedupe_citations,
    iso_date,
    make_citation,
    safe_url,
    sha256_text,
    stable_citation_id,
    verification_quality,
)


def test_sha256_is_stable():
    assert sha256_text("abc") == sha256_text(b"abc")
    assert sha256_text("abc") != sha256_text("abd")


def test_safe_url_rejects_javascript_scheme():
    assert safe_url("javascript:alert(1)") is None
    assert safe_url("https://example.gov/law") == "https://example.gov/law"


def test_citation_drops_unsafe_url():
    citation = make_citation("x", source_url="javascript:alert(1)")
    assert citation.source_url is None


def test_date_precision():
    assert date_precision("2026-01-01") == "day"
    assert date_precision("2026-01") == "month"
    assert date_precision("2026") == "year"
    assert date_precision(None) == "unknown"
    assert iso_date("2026") == "2026-01-01"


def test_stable_citation_id():
    assert stable_citation_id("a", "b", "c") == stable_citation_id("a", "b", "c")
    assert stable_citation_id("a", "b", "c") != stable_citation_id("a", "b", "d")


def test_dedupe_keeps_highest_verification():
    weak = make_citation("same", "s1", "https://x.gov", verification="illustrative")
    strong = make_citation("same", "s1", "https://x.gov", verification="snapshot")
    result = dedupe_citations([weak, strong])
    assert len(result) == 1
    assert result[0].verification == "snapshot"


def test_dedupe_keeps_newest_checked_at():
    old = make_citation("same", "s1", "https://x.gov", verification="snapshot", checked_at="2026-01-01")
    new = make_citation("same", "s1", "https://x.gov", verification="snapshot", checked_at="2026-11-01")
    assert dedupe_citations([old, new])[0].checked_at == "2026-11-01"


def test_verification_rank_order():
    assert VERIFICATION_RANK["live"] > VERIFICATION_RANK["snapshot"]
    assert VERIFICATION_RANK["stale_pending_review"] > VERIFICATION_RANK["illustrative"]


def test_role_weighted_quality_excludes_precedent():
    statute = make_citation("law", "§1", verification="verified", role="statute")
    precedent = make_citation("case", "c1", verification="illustrative", role="precedent")
    score, selected = verification_quality([statute, precedent], {"statute"})
    assert score == 1.0
    assert selected == [statute]


def test_exact_setback_quote_is_not_narrowed():
    quote = LAW_RULES["setback_ft"].exact_quote.lower()
    assert "not converted from an existing structure" in quote
    assert "no setback shall be required" in quote


def test_ab956_and_sb1117_effective_2027():
    from datetime import date

    assert not in_effect("ab956", date(2026, 12, 31))
    assert in_effect("ab956", date(2027, 1, 1))
    assert not in_effect("sb1117", date(2026, 11, 29))
    assert in_effect("sb1117", date(2027, 1, 1))


def test_registry_citation_is_snapshot_with_check():
    citation = registry_citation("detached_max_sf")
    assert citation.verification == "snapshot"
    assert citation.checked_at
    assert citation.quote_exact


def test_law_freshness_seeded_for_every_rule():
    with SessionLocal() as db:
        seed_law_freshness(db)
        rows = db.query(LawFreshness).all()
        assert {row.rule_key for row in rows} == set(LAW_RULES)


def test_no_minimum_lot_size_cites_correct_section():
    citation = registry_citation("no_min_lot_size")
    assert "66314(b)(1)" in citation.section


def test_normalize_use_jadu():
    assert normalize_use("JADU") == "junior_accessory_dwelling_unit"
