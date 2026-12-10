from datetime import date

from app.rule_engine.engine import CompanyProfile, NLCRuleEngine


BASIS = "Section 81(1), Companies Act 1994 (Bangladesh)"


def _profile(*, verified_key: bool, freshness: str):
    return CompanyProfile(
        company_id="court-order-company",
        company_name="Court Order Company Ltd",
        agm_count=0,
        agm_court_order_evidence={
            "court_name": "High Court Division",
            "case_number": "Company Matter 12 of 2026",
            "order_date": "2025-01-01",
            "operative_paragraphs": "The order addresses the first AGM timetable.",
            "affected_event": "FIRST_AGM_2025",
            "statutory_power_claimed": "Companies Act 1994, section 81",
            "evidence_ref": "document:verified-order-001",
            "authenticated": True,
            "verified_by": "independent-reviewer",
            "verified_at": "2025-01-02T10:00:00+06:00",
            "order_status": "IN_FORCE",
        },
        verified_fact_keys=frozenset(
            {"agm_court_order_evidence"} if verified_key else set()
        ),
        verified_fact_context={
            "agm_court_order_evidence": {
                "verification_status": "VERIFIED",
                "freshness_status": freshness,
                "verified_by": "independent-reviewer",
                "verified_at": "2025-01-02T10:00:00+06:00",
                "source_reference": "document:verified-order-001",
            }
        },
    )


def _run(profile, *, bind_catalogue: bool):
    engine = NLCRuleEngine(today=date(2026, 11, 28))
    engine._flags = []
    engine._catalogue_binding_required = bind_catalogue
    engine._rule_versions = {"AGM-001": "1.0"}
    engine._rule_active = {"AGM-001": True}
    engine._rule_bases = {"AGM-001": BASIS}
    engine._run_agm_rules(profile)
    return engine._flags


def test_stale_verified_court_order_still_holds_affected_deadline_track():
    flags = _run(_profile(verified_key=False, freshness="STALE"), bind_catalogue=False)
    review = next(
        flag for flag in flags
        if flag.rule_id == "AGM-001"
        and flag.flag_code == "AGM_COURT_ORDER_REQUIRES_REVIEW"
    )
    assert review.detail["publication_hold"] is True
    assert review.detail["status_refresh_required"] is True
    assert review.score_impact == 0


def test_court_order_review_finding_preserves_canonical_catalogue_basis():
    flags = _run(_profile(verified_key=True, freshness="FRESH"), bind_catalogue=True)
    review = next(
        flag for flag in flags
        if flag.rule_id == "AGM-001"
        and flag.flag_code == "AGM_COURT_ORDER_REQUIRES_REVIEW"
    )
    assert review.statutory_basis == BASIS
    assert review.detail["publication_hold"] is True
    assert not any(
        flag.rule_id == "AGM-001"
        and flag.detail.get("rule_catalogue_binding") == "STATUTORY_BASIS_MISMATCH"
        for flag in flags
    )
