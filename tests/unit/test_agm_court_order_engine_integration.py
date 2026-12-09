from datetime import date

from app.compliance.fact_provenance import coerce_company_profile_fact_value
from app.rule_engine.engine import CompanyProfile, NLCRuleEngine, RuleState, Severity


def _profile_with_order(*, verified=True, decision=None, affected_event="FIRST_AGM_2026"):
    evidence = {
        "court_name": "High Court Division",
        "case_number": "Company Matter 12 of 2026",
        "order_date": "2026-10-01",
        "operative_paragraphs": "Paragraph 4 directs the respondent to ...",
        "affected_event": affected_event,
        "statutory_power_claimed": "Companies Act 1994, section 85",
        "evidence_ref": "document:verified-order-001",
        "authenticated": True,
        "verified_by": "reviewer-uuid",
        "verified_at": "2026-10-02T10:00:00+06:00",
        "order_status": "IN_FORCE",
    }
    keys = {"agm_history_verified"}
    if verified:
        keys.add("agm_court_order_evidence")
    if decision is not None:
        keys.add("agm_court_order_lawyer_decision")
    return CompanyProfile(
        company_id="agm-court-order-integration",
        company_name="AGM Court Order Integration Ltd",
        incorporation_date=date(2024, 1, 1),
        agm_count=0,
        agm_history_verified=True,
        agm_history_evidence_ref="agm-history:verified",
        agm_history_verified_at=date(2026, 1, 1),
        agm_history_verified_by="agm-reviewer",
        agm_court_order_evidence=evidence,
        agm_court_order_lawyer_decision=decision,
        verified_fact_keys=frozenset(keys),
        verified_fact_context={
            "agm_court_order_evidence": {
                "document_id": "order-document-001",
                "source_reference": "court-order:case-12-2026",
            }
        } if verified else {},
    )


def _run_agm(profile):
    # Exercise the same catalogue-binding initialization used by production
    # evaluation instead of disabling the binding guard in the test helper.
    profile.catalogue_binding_required = True
    profile.catalogue_rule_versions = {"AGM-001": "2.2", "AGM-002": "2.2"}
    profile.catalogue_rule_active = {"AGM-001": True, "AGM-002": True}
    profile.catalogue_rule_bases = {
        "AGM-001": "Section 81(1), Companies Act 1994 (Bangladesh)",
        "AGM-002": "Section 81(1), Companies Act 1994 (Bangladesh)",
    }
    engine = NLCRuleEngine(today=date(2026, 11, 27))
    engine._run_agm_rules(profile)
    return engine


def test_verified_court_order_routes_first_agm_to_review_and_blocks_default_score(monkeypatch):
    profile = _profile_with_order()
    engine = _run_agm(profile)

    assert len(engine._flags) == 1
    flag = engine._flags[0]
    assert flag.rule_id == "AGM-001"
    assert flag.flag_code == "AGM_COURT_ORDER_REQUIRES_REVIEW"
    assert flag.state is RuleState.REQUIRES_LAWYER_JUDGMENT
    assert flag.eval_state == "UNKNOWN"
    assert flag.severity is Severity.NOT_EVALUATED
    assert flag.score_impact == 0
    assert flag.is_black_override is False
    assert flag.detail["court_order_review"]["automatic_clearance"] is False
    assert flag.detail["court_order_review"]["score_uplift"] == 0
    import app.rule_engine.engine as engine_module
    monkeypatch.setattr(engine_module, "_input_coverage", lambda _company: 1.0)
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    score = engine._calculate_score(engine._flags, profile)
    assert score.final_score is None
    # A complete profile must not turn a verified unresolved order into GREEN.
    assert score.risk_band is Severity.NOT_EVALUATED


def test_unverified_company_fact_cannot_authenticate_court_order():
    profile = _profile_with_order(verified=False)
    engine = _run_agm(profile)

    review_flag = next(
        item for item in engine._flags
        if item.flag_code == "AGM_COURT_ORDER_REQUIRES_REVIEW"
    )
    assert review_flag.state is RuleState.UNKNOWN
    assert review_flag.detail["court_order_review"]["evidence_verified"] is False
    assert review_flag.score_impact == 0
    assert review_flag.is_black_override is False
    # An unverified order assertion cannot suppress the independently
    # evidenced first-AGM default or improve the score.
    default_flag = next(
        item for item in engine._flags if item.flag_code == "FIRST_AGM_DEFAULT"
    )
    assert default_flag.score_impact > 0


def test_scoped_lawyer_decision_still_withholds_scoring_until_rule_logic_is_implemented():
    decision = {
        "reviewer_id": "counsel-uuid",
        "decided_at": "2026-10-03T12:00:00+06:00",
        "decision_reference": "legal-review:agm-001-2026-01",
        "reasoning": "The operative order applies only to this event.",
        "affected_event": "FIRST_AGM_2026",
        "outcome": "DEADLINE_MODIFIED",
        "court_name": "High Court Division",
        "case_number": "Company Matter 12 of 2026",
        "order_date": "2026-10-01",
        "evidence_ref": "document:verified-order-001",
        "effective_from": "2026-10-01",
        "effective_until": None,
        "reviewer_qualification_verified": True,
        "reviewer_qualification_evidence_ref": "counsel-register:verified-001",
        "reviewer_qualification_verified_by": "independent-credential-reviewer",
        "reviewer_qualification_verified_at": "2026-10-02T09:00:00+06:00",
    }
    profile = _profile_with_order(decision=decision)
    engine = _run_agm(profile)

    flag = engine._flags[0]
    assert flag.state is RuleState.REQUIRES_LAWYER_JUDGMENT
    assert flag.eval_state == "UNKNOWN"
    assert flag.severity is Severity.NOT_EVALUATED
    assert flag.score_impact == 0
    assert flag.is_black_override is False
    # Production evaluation has no trusted counsel registry wired yet; asserted
    # qualification fields must therefore leave the matter routed for review.
    assert flag.detail["court_order_review"]["state"] == "REQUIRES_LAWYER_JUDGMENT"
    assert flag.detail["court_order_review"]["automatic_clearance"] is False


def test_subsequent_agm_order_does_not_suppress_first_agm_rule_when_count_is_zero():
    profile = _profile_with_order(affected_event="SUBSEQUENT_AGM_2026")
    engine = _run_agm(profile)
    # A subsequent-AGM order is not applied to an unheld first AGM.
    assert len(engine._flags) == 1
    assert engine._flags[0].rule_id == "AGM-001"
    assert engine._flags[0].flag_code == "FIRST_AGM_DEFAULT"

def test_ambiguous_order_is_scoped_to_first_agm_when_verified_count_is_zero():
    profile = _profile_with_order(affected_event="UNSCOPED_ORDER")
    engine = _run_agm(profile)
    assert len(engine._flags) == 1
    assert engine._flags[0].rule_id == "AGM-001"
    assert engine._flags[0].flag_code == "AGM_COURT_ORDER_REQUIRES_REVIEW"


def test_subsequent_agm_order_routes_only_subsequent_rule_after_first_agm():
    profile = _profile_with_order(affected_event="SUBSEQUENT_AGM_2026")
    profile.agm_count = 1
    profile.last_agm_date = date(2025, 6, 1)
    engine = _run_agm(profile)
    assert len(engine._flags) == 1
    assert engine._flags[0].rule_id == "AGM-002"
    assert engine._flags[0].flag_code == "AGM_COURT_ORDER_REQUIRES_REVIEW"

def test_court_order_and_lawyer_decision_are_supported_company_fact_payloads():
    order = {
        "court_name": "High Court Division",
        "case_number": "Company Matter 12 of 2026",
        "order_date": "2026-10-01",
        "operative_paragraphs": "Paragraph 4 ...",
        "affected_event": "FIRST_AGM_2026",
        "statutory_power_claimed": "Companies Act 1994, section 85",
        "evidence_ref": "document:order-001",
        "authenticated": True,
        "verified_by": "reviewer-uuid",
        "verified_at": "2026-10-02T10:00:00+06:00",
        "order_status": "IN_FORCE",
    }
    decision = {
        "reviewer_id": "counsel-uuid",
        "decided_at": "2026-10-03T12:00:00+06:00",
        "decision_reference": "legal-review:agm-001-2026-01",
        "reasoning": "Scoped interpretation recorded.",
        "affected_event": "FIRST_AGM_2026",
        "outcome": "NO_EFFECT",
        "court_name": "High Court Division",
        "case_number": "Company Matter 12 of 2026",
        "order_date": "2026-10-01",
        "evidence_ref": "document:order-001",
        "effective_from": "2026-10-01",
        "effective_until": None,
        "reviewer_qualification_verified": True,
        "reviewer_qualification_evidence_ref": "counsel-register:verified-001",
        "reviewer_qualification_verified_by": "independent-credential-reviewer",
        "reviewer_qualification_verified_at": "2026-10-02T09:00:00+06:00",
    }

    assert coerce_company_profile_fact_value("agm_court_order_evidence", order) == order
    assert (
        coerce_company_profile_fact_value("agm_court_order_lawyer_decision", decision)
        == decision
    )

def test_malformed_non_object_order_fact_fails_closed_in_engine():
    profile = _profile_with_order()
    profile.agm_court_order_evidence = ["not", "an", "object"]
    engine = _run_agm(profile)

    review_flag = next(
        item for item in engine._flags
        if item.flag_code == "AGM_COURT_ORDER_REQUIRES_REVIEW"
    )
    assert review_flag.rule_id == "AGM-001"
    assert review_flag.state is RuleState.UNKNOWN
    assert review_flag.eval_state == "UNKNOWN"
    assert review_flag.severity is Severity.NOT_EVALUATED
    assert review_flag.score_impact == 0
    assert review_flag.is_black_override is False
    assert review_flag.detail["court_order_review"]["reason"].startswith(
        "INVALID_OR_INCOMPLETE_ORDER_EVIDENCE:"
    )
    assert any(item.flag_code == "FIRST_AGM_DEFAULT" for item in engine._flags)


def test_first_agm_order_after_a_meeting_holds_subsequent_deadline():
    profile = _profile_with_order(affected_event="FIRST_AGM_2024")
    profile.agm_count = 1
    profile.last_agm_date = date(2024, 10, 1)
    engine = _run_agm(profile)
    assert any(
        item.rule_id == "AGM-002"
        and item.flag_code == "AGM_COURT_ORDER_REQUIRES_REVIEW"
        for item in engine._flags
    )


def test_verified_order_does_not_skip_independent_notice_review():
    profile = _profile_with_order()
    profile.agm_scheduled_date = date(2026, 12, 1)
    profile.notice_sent_date = date(2026, 11, 20)
    engine = _run_agm(profile)
    assert any(
        item.rule_id == "AGM-003"
        and item.flag_code == "AGM_SHORT_NOTICE_CONSENT_UNVERIFIED"
        for item in engine._flags
    )


def test_stale_previously_verified_order_still_withholds_numeric_score(monkeypatch):
    profile = _profile_with_order(verified=False)
    profile.verified_fact_context = {
        "agm_court_order_evidence": {
            "verification_status": "VERIFIED",
            "freshness_status": "STALE",
        }
    }
    engine = _run_agm(profile)
    review = next(
        item for item in engine._flags
        if item.flag_code == "AGM_COURT_ORDER_REQUIRES_REVIEW"
    )
    assert review.detail["publication_hold"] is True
    import app.rule_engine.engine as engine_module
    monkeypatch.setattr(engine_module, "_input_coverage", lambda _company: 1.0)
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    score = engine._calculate_score(engine._flags, profile)
    assert score.final_score is None
    assert score.risk_band is Severity.NOT_EVALUATED
