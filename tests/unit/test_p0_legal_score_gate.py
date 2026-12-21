"""P0 regressions: source verification gates scoring; external counsel is optional."""
from datetime import date, datetime, timezone
from types import SimpleNamespace

import app.rule_engine.engine as engine_module
import app.services.pdf_report_service as report_module
from app.rule_engine.engine import (
    CompanyProfile,
    ComplianceFlag as EngineFlag,
    NLCRuleEngine,
    RevenueTier,
    RuleState,
    Severity,
)
from app.services.compliance_service import _applied_score_impacts
from app.services.pdf_report_service import _verified_flag_score, build_compliance_report_html


def _engine_flag(rule_id="AUD-003", severity=Severity.BLACK, black=True):
    return EngineFlag(
        rule_id=rule_id,
        flag_code=rule_id,
        severity=severity,
        score_impact=25,
        revenue_tier=RevenueTier.CORPORATE_RESCUE,
        description="test",
        statutory_basis="test source",
        is_black_override=black,
        state=RuleState.NON_COMPLIANT,
        eval_state="VIOLATION",
        detail={"statutory_finding_authorized": True},
    )


def test_clean_score_requires_current_persisted_approval_for_every_in_scope_rule(monkeypatch):
    import canonical_architecture.legal_proposition as legal_proposition
    from canonical_architecture.legal_proposition import QUALIFIED_LEGAL_PROPOSITION_REGISTRY

    product_ids = frozenset({"AGM-001", "AGM-002", "INC-006"})
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", product_ids)
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", product_ids)

    profile = CompanyProfile(
        company_id="persisted-release-gate",
        company_name="Persisted Release Gate Ltd",
        legal_proposition_registry=QUALIFIED_LEGAL_PROPOSITION_REGISTRY,
        qualified_legal_reviewer_ids=frozenset({"reviewer-test"}),
    )
    calls = []

    def _gate(rule_id, **kwargs):
        calls.append((rule_id, kwargs.get("require_persisted")))
        return {"authorized": rule_id == "AGM-001"}

    monkeypatch.setattr(legal_proposition, "proposition_authorization_status", _gate)
    withheld = NLCRuleEngine(today=date(2026, 11, 5))._calculate_score([], profile)
    assert calls == [("AGM-001", True), ("AGM-002", True)]
    assert withheld.final_score is None
    assert withheld.risk_band == Severity.NOT_EVALUATED
    assert withheld.override_reason == "LEGAL_APPROVAL_SNAPSHOT_INCOMPLETE"

    approved_calls = []

    def _all_approved(rule_id, **kwargs):
        approved_calls.append((rule_id, kwargs.get("require_persisted")))
        return {"authorized": kwargs.get("require_persisted") is True}

    monkeypatch.setattr(legal_proposition, "proposition_authorization_status", _all_approved)
    released = NLCRuleEngine(today=date(2026, 11, 5))._calculate_score([], profile)
    assert approved_calls == [("AGM-001", True), ("AGM-002", True)]
    assert released.final_score == 100


def test_rule_outside_product_scoring_allowlist_cannot_force_zero(monkeypatch):
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset())
    result = NLCRuleEngine(today=date(2026, 11, 5))._calculate_score(
        [_engine_flag()], CompanyProfile(company_id="x", company_name="Test")
    )
    assert result.override_applied is False
    assert result.black_flag_count == 0
    assert result.final_score is None
    assert result.risk_band == Severity.NOT_EVALUATED


def _stub_persisted_rule_approvals(monkeypatch, authorized_rule_ids):
    import canonical_architecture.legal_proposition as legal_proposition

    monkeypatch.setattr(
        legal_proposition,
        "proposition_authorization_status",
        lambda rule_id, **_kwargs: {"authorized": rule_id in authorized_rule_ids},
    )


def test_product_allowlisted_black_override_requires_explicit_override_authorisation(monkeypatch):
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AUD-003"}))
    monkeypatch.setattr(
        engine_module, "AUTHORIZED_BLACK_OVERRIDE_RULE_IDS", frozenset({"AUD-003"})
    )
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AUD-003"}))
    _stub_persisted_rule_approvals(monkeypatch, {"AUD-003"})
    result = NLCRuleEngine(today=date(2026, 11, 5))._calculate_score(
        [_engine_flag()],
        CompanyProfile(
            company_id="x", company_name="Test",
            legal_proposition_registry={"AUD-003": object()},
        ),
    )
    assert result.override_applied is True
    assert result.black_flag_count == 1
    assert result.final_score == 0


def test_rule_outside_product_allowlist_is_excluded_from_score_reconciliation(monkeypatch):
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset())
    flag = SimpleNamespace(
        rule_id="AUD-003", severity="BLACK", score_impact=25,
        state=RuleState.NON_COMPLIANT, resolved=False,
        conditional_applies=True, eval_state="VIOLATION",
        is_black_override=True,
    )
    assert _applied_score_impacts([flag]) == [
        {"applied": 0, "status": "LEGAL_SCORE_NOT_RELEASED"}
    ]


def test_service_score_reconciliation_withholds_unverified_product_rule(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AUD-003"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset())
    flag = _engine_flag(rule_id="AUD-003", severity=Severity.RED, black=False)
    assert _applied_score_impacts([flag]) == [
        {"applied": 0, "status": "LEGAL_SCORE_NOT_RELEASED"}
    ]


def test_pdf_score_reconciliation_ignores_rule_outside_product_allowlist(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(report_module, "SCORE_DEDUCTION_RULE_IDS", frozenset({"AGM-001"}))
    flag = SimpleNamespace(
        rule_id="AUD-003", severity="BLACK", score_impact=25,
        eval_state="VIOLATION",
    )
    assert engine_module.legal_score_is_released() is True
    assert _verified_flag_score([flag]) == (100, False)


def test_pdf_score_reconciliation_withholds_unverified_product_rules(monkeypatch):
    monkeypatch.setattr(
        engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001", "AUD-003"})
    )
    monkeypatch.setattr(
        report_module, "SCORE_DEDUCTION_RULE_IDS", frozenset({"AGM-001"})
    )
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    approved = SimpleNamespace(
        rule_id="AGM-001", severity="RED", score_impact=15, eval_state="VIOLATION"
    )
    unapproved = SimpleNamespace(
        rule_id="AUD-003", severity="BLACK", score_impact=25, eval_state="VIOLATION"
    )
    assert report_module._legal_score_is_released() is False
    assert _verified_flag_score([approved, unapproved]) == (0, False)


def test_release_switch_without_product_rules_does_not_release_a_score(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset())
    result = NLCRuleEngine(today=date(2026, 11, 5))._calculate_score(
        [_engine_flag()], CompanyProfile(company_id="x", company_name="Test")
    )
    assert engine_module.legal_score_is_released() is False
    assert result.final_score is None  # closed release gate publishes no score
    assert result.risk_band == Severity.NOT_EVALUATED
    assert result.override_applied is False
    assert _applied_score_impacts([_engine_flag()]) == [
        {"applied": 0, "status": "LEGAL_SCORE_NOT_RELEASED"}
    ]


def test_pdf_requires_explicit_authorisation_for_black_override(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(report_module, "AUTHORIZED_BLACK_OVERRIDE_RULE_IDS", frozenset())
    flag = SimpleNamespace(
        rule_id="AGM-001",
        severity="BLACK",
        score_impact=25,
        is_black_override=True,
        eval_state="VIOLATION",
    )
    score, override = _verified_flag_score([flag])
    assert score == 75
    assert override is False

    monkeypatch.setattr(
        report_module, "AUTHORIZED_BLACK_OVERRIDE_RULE_IDS", frozenset({"AGM-001"})
    )
    score, override = _verified_flag_score([flag])
    assert score == 0
    assert override is True


def test_product_release_scores_only_source_verified_product_findings(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AUD-003"}))
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AUD-003"}))
    _stub_persisted_rule_approvals(monkeypatch, {"AUD-003"})
    result = NLCRuleEngine(today=date(2026, 11, 5))._calculate_score(
        [_engine_flag(severity=Severity.RED, black=False)],
        CompanyProfile(
            company_id="x", company_name="Test",
            legal_proposition_registry={"AUD-003": object()},
        ),
    )
    assert engine_module.legal_score_is_released() is True
    assert engine_module.VERIFIED_RULE_IDS == frozenset({"AUD-003"})
    assert result.category_deductions["AUD"] == 25
    assert result.final_score == 75
    assert result.override_applied is False
    assert result.black_flag_count == 0
    assert result.risk_band == Severity.RED


def test_verified_director_minimum_violation_emits_one_candidate_black_override(monkeypatch, build_profile):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", False)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset())
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset())
    # This test exercises candidate generation only: explicit product-owner
    # override authority is intentionally absent.
    monkeypatch.setattr(engine_module, "AUTHORIZED_BLACK_OVERRIDE_RULE_IDS", frozenset())
    profile = build_profile(
        company_type="PRIVATE_LIMITED",
        current_director_count=1,
        directors_verified=True,
        directors_verification_evidence_ref="rjsc://company/directors/current",
        directors_verified_at=date(2026, 11, 5),
        directors_verified_by="super-admin-1",
    )

    output = NLCRuleEngine(today=date(2026, 11, 5)).evaluate(profile)
    director_findings = [flag for flag in output.flags if flag.rule_id == "INC-003"]

    assert len(director_findings) == 1
    # Verified director facts do not authorize an unapproved legal proposition.
    assert director_findings[0].is_black_override is False
    assert director_findings[0].state == RuleState.UNKNOWN
    assert director_findings[0].eval_state == "UNKNOWN"
    assert director_findings[0].severity == Severity.NOT_EVALUATED
    assert director_findings[0].score_impact == 0
    assert output.score_breakdown.override_applied is False
    assert output.score_breakdown.final_score is None
    assert output.score_breakdown.risk_band == Severity.NOT_EVALUATED


def test_product_owner_black_override_is_withheld_without_source_verification(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", False)
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset())
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset())
    flag = _engine_flag(rule_id="INC-003", severity=Severity.BLACK, black=True)

    result = NLCRuleEngine(today=date(2026, 11, 5))._calculate_score(
        [flag], CompanyProfile(company_id="x", company_name="Test")
    )

    assert engine_module.legal_score_is_released() is False
    assert engine_module.VERIFIED_RULE_IDS == frozenset()
    assert engine_module.AUTHORIZED_BLACK_OVERRIDE_RULE_IDS == frozenset({"INC-003"})
    assert result.override_applied is False
    assert result.black_flag_count == 0
    assert result.final_score is None
    assert result.risk_band == Severity.NOT_EVALUATED


def test_pdf_html_is_unsigned_and_discloses_optional_lawyer_review_when_scoring_is_released(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    company = SimpleNamespace(
        company_name="Test Company",
        registration_number="TEST-001",
        current_compliance_score=88,
        current_risk_band="GREEN",
    )

    html = build_compliance_report_html(
        company=company,
        flags=[],
        generated_at=datetime(2026, 11, 13, tzinfo=timezone.utc),
    )

    assert "AUTOMATED REPORT — EVIDENCE AND REVIEW STATUS" in html
    assert "LIABILITY AND RELIANCE NOTICE" in html
    assert "A signature on this system-generated report is not required." in html
    assert "LEGAL REVIEW GOVERNANCE" in html
    assert "NO SIGNATURE REQUIRED" in html
    assert "Lawyer Review &amp; Signature" not in html
    assert "Product risk score:" in html


def test_pdf_reconciliation_fails_closed_for_unknown_persisted_finding(monkeypatch):
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(report_module, "SCORE_DEDUCTION_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    unknown = SimpleNamespace(
        rule_id="AGM-001",
        evaluation_state="UNKNOWN",
        flag_status="ACTIVE",
        resolved_date=None,
        score_impact=15,
        detail={},
    )

    assert _verified_flag_score([unknown]) == (100, False)
    assert report_module._render_score_reconciliation([unknown], 100, "GREEN") == ""


def test_pdf_reconciliation_requires_active_explicit_violation(monkeypatch):
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(report_module, "SCORE_DEDUCTION_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    confirmed = SimpleNamespace(
        rule_id="AGM-001",
        evaluation_state="VIOLATION",
        flag_status="ACTIVE",
        resolved_date=None,
        score_impact=15,
        detail={},
    )

    assert _verified_flag_score([confirmed]) == (85, False)
    rendered = report_module._render_score_reconciliation(
        [confirmed], 85, "YELLOW"
    )
    assert "Score reconciliation" in rendered
    assert "15" in rendered


def test_lawyer_judgment_escalation_is_explicit_and_does_not_require_independent_counsel():
    import json
    from pathlib import Path

    docket = json.loads(
        Path("docs/legal/85_rule_legal_release_completion_blockers_v1.json").read_text(
            encoding="utf-8"
        )
    )
    policy = docket["escalation_policy"]
    assert policy["status"] == "REQUIRES_LAWYER_JUDGMENT"
    assert len(policy["escalate_when"]) >= 4
    assert any("court order" in item.lower() for item in policy["escalate_when"])
    assert any("internal or external" in item.lower() for item in policy["required_handling"])
    assert any("not a mandatory product-release gate" in item.lower() for item in policy["required_handling"])
    assert "No score eligibility" in policy["release_effect"]
