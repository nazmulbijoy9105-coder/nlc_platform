from datetime import date

from app.compliance.fact_provenance import coerce_company_profile_fact_value
from app.rule_engine.deadlines import DeadlineDefinition, use_deadline_registry
from app.rule_engine.engine import CompanyProfile, NLCRuleEngine, RuleState, Severity


def _first_agm_test_definition():
    # Isolated test data for deadline arithmetic; not a legal source approval.
    return DeadlineDefinition(
        rule_id="AGM-001",
        form="AGM",
        anchor_event="incorporation_date",
        deadline_days=None,
        statutory_section="Section 81(1), Companies Act 1994 (Bangladesh)",
        source_url="https://example.invalid/test-only/companies-act-1994",
        scope="RJSC_PRIVATE_LTD",
        definition_version="TEST_ONLY_AGM001_18_MONTHS",
        enabled=True,
        source_sha256="a" * 64,
        deadline_unit="MONTHS",
        deadline_value=18,
        event_type="FIRST_AGM",
    )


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
    keys = {"agm_history_verified", "incorporation_date"}
    context = {
        "incorporation_date": {
            "document_id": "incorporation-certificate-001",
            "source_reference": "rjsc:certificate-of-incorporation-001",
        }
    }
    if verified:
        keys.add("agm_court_order_evidence")
        context["agm_court_order_evidence"] = {
            "document_id": "order-document-001",
            "source_reference": "court-order:case-12-2026",
        }
    if decision is not None:
        keys.add("agm_court_order_lawyer_decision")
        context["agm_court_order_lawyer_decision"] = {
            "document_id": "decision-document-001",
            "source_reference": "legal-review:agm-001-2026-01",
            "verified_by": "counsel-uuid",
        }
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
        verified_fact_context=context,
    )


def _run_agm(profile):
    # Exercise the same public catalogue-binding initialization as production.
    # The test fixture supplies the exact active AGM catalogue identities; it
    # must not disable binding or hand-populate private engine state.
    profile.catalogue_binding_required = True
    profile.catalogue_rule_versions = {
        f"AGM-{number:03d}": "2.8" for number in range(1, 8)
    }
    profile.catalogue_rule_active = {
        f"AGM-{number:03d}": True for number in range(1, 8)
    }
    profile.catalogue_rule_bases = {
        "AGM-001": "Section 81(1), Companies Act 1994 (Bangladesh)",
        "AGM-002": "Section 81(1), Companies Act 1994 (Bangladesh)",
        "AGM-003": "Section 85(1)(a), Companies Act 1994 (Bangladesh)",
        "AGM-004": "Section 85(1)(a), Companies Act 1994 (Bangladesh)",
        "AGM-005": "Section 85(2)(b), Companies Act 1994 (Bangladesh), read with the Articles",
        "AGM-006": "Section 89(1), Companies Act 1994 (Bangladesh)",
        "AGM-007": "Companies Act 1994, Section 85 and the company Articles; exact adjournment provision requires legal mapping",
    }
    engine = NLCRuleEngine(today=date(2026, 11, 27))
    with use_deadline_registry((_first_agm_test_definition(),)):
        engine.evaluate(profile)
    engine._flags = [flag for flag in engine._flags if flag.rule_id.startswith("AGM-")]
    return engine


def test_verified_court_order_routes_first_agm_to_review_and_blocks_default_score(monkeypatch):
    profile = _profile_with_order()
    engine = _run_agm(profile)

    assert len(engine._flags) == 1
    flag = engine._flags[0]
    assert flag.rule_id == "AGM-001"
    assert flag.flag_code == "AGM_COURT_ORDER_REQUIRES_REVIEW"
    assert flag.state == RuleState.REQUIRES_LAWYER_JUDGMENT
    assert flag.eval_state == "UNKNOWN"
    assert flag.severity == Severity.NOT_EVALUATED
    assert flag.score_impact == 0
    assert flag.is_black_override is False
    assert flag.detail["court_order_review"]["automatic_clearance"] is False
    assert flag.detail["court_order_review"]["score_uplift"] == 0
    import app.rule_engine.engine as engine_module
    monkeypatch.setattr(engine_module, "_input_coverage", lambda _company: 1.0)
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    score = engine._calculate_score(engine._flags, profile)
    assert score.final_score is None
    # Neither a numeric value nor a published risk band survives pending review.
    assert score.risk_band == Severity.NOT_EVALUATED


def test_unverified_company_fact_cannot_authenticate_court_order():
    profile = _profile_with_order(verified=False)
    engine = _run_agm(profile)

    review_flag = next(
        item for item in engine._flags
        if item.flag_code == "AGM_COURT_ORDER_REQUIRES_REVIEW"
    )
    assert review_flag.state == RuleState.UNKNOWN
    assert review_flag.detail["court_order_review"]["evidence_verified"] is False
    assert review_flag.score_impact == 0
    assert review_flag.is_black_override is False
    # An unverified order assertion cannot suppress the independently
    # evidenced first-AGM default or improve the score.
    default_flag = next(
        item for item in engine._flags if item.flag_code == "FIRST_AGM_DEFAULT"
    )
    assert default_flag.state == RuleState.UNKNOWN
    assert default_flag.severity == Severity.NOT_EVALUATED
    assert default_flag.score_impact == 0
    assert default_flag.detail["candidate_score_impact"] > 0


def test_scoped_lawyer_decision_still_withholds_scoring_until_rule_logic_is_implemented():
    decision = {
        "reviewer_id": "counsel-uuid",
        "decided_at": "2026-10-03T12:00:00+06:00",
        "decision_reference": "legal-review:agm-001-2026-01",
        "reasoning": "The operative order applies only to this event.",
        "affected_event": "FIRST_AGM_2026",
        "outcome": "DEADLINE_MODIFIED",
        "order_evidence_ref": "document:verified-order-001",
        "effective_from": "2026-10-01",
        "effective_to": None,
        "reviewer_qualification_reference": "bar-register:reviewed",
        "reviewer_qualification_verified": True,
    }
    profile = _profile_with_order(decision=decision)
    engine = _run_agm(profile)

    flag = engine._flags[0]
    assert flag.state == RuleState.REQUIRES_LAWYER_JUDGMENT
    assert flag.eval_state == "UNKNOWN"
    assert flag.severity == Severity.NOT_EVALUATED
    assert flag.score_impact == 0
    assert flag.is_black_override is False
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
        "reviewer_qualification_evidence_ref": "bar-register:reviewed",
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
    assert review_flag.state == RuleState.UNKNOWN
    assert review_flag.eval_state == "UNKNOWN"
    assert review_flag.severity == Severity.NOT_EVALUATED
    assert review_flag.score_impact == 0
    assert review_flag.is_black_override is False
    assert review_flag.detail["court_order_review"]["reason"].startswith(
        "INVALID_OR_INCOMPLETE_ORDER_EVIDENCE:"
    )
    assert any(item.flag_code == "FIRST_AGM_DEFAULT" for item in engine._flags)


def test_court_order_status_check_becomes_stale_without_erasing_order_identity():
    from app.compliance.fact_provenance import fact_freshness_status

    assert fact_freshness_status(
        "agm_court_order_evidence",
        date(2026, 1, 1),
        date(2026, 11, 27),
    ) == "STALE"


def test_first_agm_order_after_first_meeting_holds_subsequent_deadline():
    profile = _profile_with_order(affected_event="FIRST_AGM_2026")
    profile.agm_count = 1
    profile.last_agm_date = date(2025, 6, 1)
    engine = _run_agm(profile)
    assert any(
        item.rule_id == "AGM-002"
        and item.flag_code == "AGM_COURT_ORDER_REQUIRES_REVIEW"
        for item in engine._flags
    )


def test_verified_order_does_not_skip_independent_agm_notice_check():
    profile = _profile_with_order()
    profile.agm_scheduled_date = date(2026, 12, 1)
    profile.notice_sent_date = date(2026, 11, 20)
    profile.verified_fact_keys = frozenset(
        set(profile.verified_fact_keys) | {"agm_scheduled_date", "notice_sent_date"}
    )
    profile.verified_fact_context = {
        **profile.verified_fact_context,
        "agm_scheduled_date": {"document_id": "agm-notice-001"},
        "notice_sent_date": {"document_id": "agm-notice-001"},
    }
    engine = _run_agm(profile)
    notice = next(
        item for item in engine._flags
        if item.rule_id == "AGM-003"
    )
    assert notice.flag_code == "AGM_SHORT_NOTICE_CONSENT_UNVERIFIED"
    # The independent notice check runs, but its Section 84 candidate basis
    # does not match this test fixture's Section 85 catalogue identity.
    assert notice.state == RuleState.UNKNOWN
    assert notice.severity == Severity.NOT_EVALUATED
    assert notice.score_impact == 0
    assert notice.detail["rule_catalogue_binding"] == "STATUTORY_BASIS_MISMATCH"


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
    assert score.risk_band == Severity.NOT_EVALUATED
