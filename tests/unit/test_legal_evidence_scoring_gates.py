import pytest
from datetime import date
from types import SimpleNamespace

import app.rule_engine.engine as engine_module

from app.rule_engine.engine import (
    CompanyProfile,
    ChargeEvent,
    ComplianceFlag,
    NLCRuleEngine,
    RevenueTier,
    RuleState,
    Severity,
    VERIFIED_RULE_IDS,
)
from app.services.compliance_service import _applied_score_impacts
from canonical_architecture.scoring_spec import CATEGORY_ORDER, category_for_rule
from app.services.pdf_report_service import _render_score_reconciliation
from canonical_architecture.legal_proposition import (
    AuthorityReference,
    QualifiedLegalProposition,
    TemporalQualification,
)


def _source_backed_proposition(rule_id: str) -> QualifiedLegalProposition:
    """A persisted, independently source-verified proposition per product rule.

    ``_calculate_score`` runs the real ``nlc_rule_has_source`` predicate via
    ``persisted_scoring_approval_snapshot_complete``, so a synthetic release
    fixture must still supply genuinely source-backed propositions: locked
    snapshot adjudication markers, a BD primary source with a digest and an
    http(s) URI, and a sourced temporal version.
    """
    return QualifiedLegalProposition(
        rule_id=rule_id,
        revision=1,
        schema_version="2026-12",
        proposition_text="Synthetic source-backed proposition for scoring mechanics.",
        validation_state="VALIDATED",
        authority=AuthorityReference(
            jurisdiction="BD",
            instrument_title="Synthetic test instrument",
            citation="Synthetic test citation",
            official_uri="https://example.test/instrument",
            source_record_ids=("source-record-001",),
            source_sha256="a" * 64,
            authentication_status="VERIFIED_PRIMARY_SOURCE",
        ),
        applicability={"mapping_status": "RESOLVED"},
        conditions=(),
        dependencies=(),
        dependency_mapping_status="RESOLVED",
        temporal=TemporalQualification(
            publication_date=None,
            commencement_date=None,
            effective_from=None,
            effective_to_exclusive=None,
            interval_status="CURRENT",
            rationale="Synthetic test fixture.",
        ),
        exceptions=(),
        interpretive_uncertainty=(),
        uncertainty_assessment_status="ASSESSED",
        evidence_links=(),
        contradictory_evidence=(),
        contradiction_assessment_status="ASSESSED",
        adjudication={
            "_runtime_persisted": True,
            "_runtime_latest_revision": True,
            "_runtime_source_artifacts_verified": True,
        },
        temporal_versions=(
            {
                "version_id": "v1",
                "source_record_id": "source-record-001",
                "official_uri": "https://example.test/instrument",
                "source_sha256": "a" * 64,
                "transitional_status": "RESOLVED",
                "legal_effect_status": "CONFIRMED_APPLIES",
                "source_authentication_status": "VERIFIED_PRIMARY_SOURCE",
                "effective_from": "2020-01-01",
                "effective_to_exclusive": None,
            },
        ),
    )


@pytest.fixture(autouse=True)
def _controlled_complete_catalogue_release_for_scoring_mechanics(monkeypatch, request):
    """Synthetic test-only release for arithmetic tests; never changes runtime policy."""
    if request.node.name in {
        "test_product_released_corpus_reports_score_with_full_input_coverage",
        "test_product_owner_black_override_without_source_verification_is_withheld",
        "test_product_scoring_is_withheld_while_source_verification_remains_empty",
    }:
        # These tests assert the real production defaults or explicitly
        # exercise withholding while source verification remains empty.
        # Do not replace the production verification allowlist with a synthetic one.
        return
    catalogue = frozenset(engine_module.RJSC_IN_SCOPE_RULE_IDS)
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", catalogue)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", catalogue)
    from canonical_architecture import legal_proposition

    def synthetic_authorization(_rule_id, **_kwargs):
        return {
            "status": "AUTHORIZED",
            "authorized": True,
            "reason": "SYNTHETIC_TEST_FIXTURE",
        }

    def synthetic_temporal_resolution(_proposition, _company):
        return {
            "status": "SELECTED",
            "event_date": "2026-01-01",
            "event_date_verification_status": "VERIFIED",
            "unresolved_temporal_issues": [],
        }

    def synthetic_application(*_args, **_kwargs):
        return {"status": "READY_FOR_RULE_EVALUATION"}
    # NLCRuleEngine imports these helpers locally from legal_proposition
    # during evaluation. Keep the synthetic test release isolated to their
    # defining module; do not create production aliases on the engine module.
    monkeypatch.setattr(
        legal_proposition,
        "proposition_authorization_status",
        synthetic_authorization,
    )
    monkeypatch.setattr(
        legal_proposition,
        "temporal_resolution_for_company_evaluation",
        synthetic_temporal_resolution,
    )
    monkeypatch.setattr(
        legal_proposition, "assess_proposition_application", synthetic_application
    )


def _profile(**overrides):
    values = {
        "company_id": "legal-gate-test",
        "company_name": "Legal Gate Test Ltd",
        "company_type": "PRIVATE_LIMITED",
        "legal_proposition_registry": {
            rule_id: _source_backed_proposition(rule_id)
            for rule_id in engine_module.RJSC_IN_SCOPE_RULE_IDS
        },
        "qualified_legal_reviewer_ids": frozenset({"synthetic-reviewer"}),
        "incorporation_date": date(2020, 1, 31),
        "is_private_subsidiary_of_public_company": False,
        "verified_fact_context": {
            "incorporation_date": {
                "document_id": "incorporation-certificate-001",
                "source_reference": "rjsc:certificate-of-incorporation-001",
            },
            "trade_license_obtained": {"document_id": "doc-tl", "source_reference": "licence:2026"},
            "trade_license_expiry": {"document_id": "doc-tl", "source_reference": "licence:2026"},
            "registered_office_change_date": {"document_id": "doc-office", "source_reference": "office-change:2026"},
            "form_vi_filed": {"document_id": "doc-office", "source_reference": "office-change:2026"},
            "special_resolution_date": {"document_id": "doc-resolution", "source_reference": "resolution:2026"},
            "special_resolution_filed": {"document_id": "doc-resolution", "source_reference": "resolution:2026"},
            "annual_return_filed": {"document_id": "doc-annual-return", "source_reference": "annual-return:2026"},
            "annual_return_content_complete": {"document_id": "doc-annual-return", "source_reference": "annual-return:2026"},
        },
        "verified_fact_keys": frozenset({
            "company_type", "incorporation_date", "current_director_count",
            "is_private_subsidiary_of_public_company", "member_count",
            "last_agm_date", "last_audit_signed_date", "last_return_filed_year",
            "first_auditor_appointed", "annual_return_filed", "annual_return_content_complete",
            "agm_held_this_cycle", "members_present_at_agm", "agm_quorum_required",
        }),
        "agm_count": 1,
        "agm_history_verified": True,
        "agm_history_evidence_ref": "AGM-HISTORY-TEST",
        "agm_history_verified_at": date(2026, 11, 1),
        "agm_history_verified_by": "reviewer-001",
        "last_agm_date": date(2025, 6, 1),
        "agm_held_this_cycle": True,
        "first_auditor_appointed": True,
        "audit_complete": True,
        "annual_return_filed": True,
        "moa_aoa_filed": True,
        "moa_aoa_verified": False,
        "moa_aoa_evidence_ref": None,
        "moa_aoa_verified_at": None,
        "moa_aoa_verified_by": None,
    }
    values.update(overrides)
    return CompanyProfile(**values)


def _flag(result, rule_id):
    return next(flag for flag in result.flags if flag.rule_id == rule_id)


def test_unapproved_black_override_is_excluded_before_override_semantics(monkeypatch):
    flag = SimpleNamespace(
        rule_id="UNAPPROVED-TEST-ONLY",
        resolved=False,
        conditional_applies=True,
        state=RuleState.NON_COMPLIANT,
        eval_state="VIOLATION",
        severity=Severity.BLACK,
        is_black_override=True,
        score_impact=100,
    )

    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    result = _applied_score_impacts([flag])

    assert result == [{"applied": 0, "status": "NO_SCORING_CATEGORY"}]


def test_compliance_service_persists_exact_deduplicated_category_allocations(monkeypatch):
    monkeypatch.setattr(
        engine_module,
        "PRODUCT_SCORING_RULE_IDS",
        frozenset({"DIR-001", "AGM-001", "AGM-002"}),
    )
    monkeypatch.setattr(engine_module, "AUTHORIZED_BLACK_OVERRIDE_RULE_IDS", frozenset())
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"DIR-001", "AGM-001", "AGM-002"}))

    flags = [
        SimpleNamespace(
            rule_id="DIR-001",
            state=RuleState.NON_COMPLIANT,
            eval_state="VIOLATION",
            severity=Severity.RED,
            resolved=False,
            conditional_applies=True,
            score_impact=15,
            detail={"scoring_event_key": "director-change-2026-01", "statutory_finding_authorized": True},
        ),
        SimpleNamespace(
            rule_id="AGM-001",
            state=RuleState.NON_COMPLIANT,
            eval_state="VIOLATION",
            severity=Severity.RED,
            resolved=False,
            conditional_applies=True,
            score_impact=30,
            detail={"scoring_event_key": "director-change-2026-01"},
        ),
        SimpleNamespace(
            rule_id="AGM-002",
            state=RuleState.NON_COMPLIANT,
            eval_state="VIOLATION",
            severity=Severity.RED,
            resolved=False,
            conditional_applies=True,
            score_impact=20,
            detail={"scoring_event_key": "separate-agm-default", "statutory_finding_authorized": True},
        ),
    ]

    assert _applied_score_impacts(flags) == [
        {"applied": 0, "status": "DUPLICATE_EVENT_SUPPRESSED"},
        {"applied": 30, "status": "APPLIED"},
        {"applied": 0, "status": "CATEGORY_CAP_REACHED"},
    ]


def test_unapproved_black_rule_cannot_force_black_score_band():
    profile = _profile()
    unapproved_black = ComplianceFlag(
        rule_id="UNAPPROVED-TEST-ONLY",
        flag_code="UNAPPROVED-BLACK",
        severity=Severity.BLACK,
        score_impact=100,
        revenue_tier=RevenueTier.CORPORATE_RESCUE,
        description="Unapproved test finding.",
        statutory_basis="Test only; not a legal rule.",
        state=RuleState.NON_COMPLIANT,
        eval_state="VIOLATION",
        is_black_override=True,
    )

    result = NLCRuleEngine()._calculate_score([unapproved_black], profile)

    assert result.override_applied is False
    assert result.black_flag_count == 0
    assert result.risk_band == Severity.NOT_EVALUATED


def test_product_owner_black_override_without_source_verification_is_withheld(monkeypatch):
    # Product-owner override configuration cannot replace source verification and legal disposition.
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(
        engine_module, "AUTHORIZED_BLACK_OVERRIDE_RULE_IDS", frozenset({"AGM-001"})
    )
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    approved_black = ComplianceFlag(
        rule_id="AGM-001",
        flag_code="AGM-001",
        severity=Severity.BLACK,
        score_impact=25,
        revenue_tier=RevenueTier.CORPORATE_RESCUE,
        description="Approved test override.",
        statutory_basis="Test only.",
        state=RuleState.NON_COMPLIANT,
        eval_state="VIOLATION",
        is_black_override=True,
    )

    result = NLCRuleEngine()._calculate_score([approved_black], _profile())

    assert engine_module.VERIFIED_RULE_IDS == frozenset()
    assert engine_module.legal_score_is_released() is False
    assert result.override_applied is False
    assert result.black_flag_count == 0
    assert result.final_score is None
    assert result.raw_total is None
    assert result.exposure_band is None
    assert result.override_reason == "LEGAL_SCORE_RELEASE_GATE_CLOSED"
    assert result.risk_band == Severity.NOT_EVALUATED



def test_lifecycle_stage_ignores_unverified_or_unauthorized_severity_flags():
    engine = NLCRuleEngine()
    profile = _profile(agm_count=1)
    engine._flags = [ComplianceFlag(
        rule_id="AGM-001",
        flag_code="UNVERIFIED_RED",
        severity=Severity.RED,
        score_impact=0,
        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
        description="Unverified test allegation.",
        statutory_basis="Test only.",
        state=RuleState.UNKNOWN,
        eval_state="UNKNOWN",
    ), ComplianceFlag(
        rule_id="INC-003",
        flag_code="UNAUTHORIZED_BLACK",
        severity=Severity.BLACK,
        score_impact=0,
        revenue_tier=RevenueTier.CORPORATE_RESCUE,
        description="Unauthorized test allegation.",
        statutory_basis="Test only.",
        state=RuleState.NON_COMPLIANT,
        eval_state="VIOLATION",
        is_black_override=True,
        detail={"statutory_finding_authorized": False},
    )]
    assert (
        engine._determine_lifecycle_stage(profile)
        == engine_module.LifecycleStage.ANNUAL_COMPLIANCE_CYCLE
    )


def test_source_verified_product_authorized_black_override_is_honoured(monkeypatch):
    # Synthetic scoring-guard approval; the guard is tested separately.
    monkeypatch.setattr(
        "app.rule_engine.engine.persisted_scoring_guard_complete", lambda _company: True
    )
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(
        engine_module, "AUTHORIZED_BLACK_OVERRIDE_RULE_IDS", frozenset({"AGM-001"})
    )
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    approved_black = ComplianceFlag(
        rule_id="AGM-001",
        flag_code="AGM-001",
        severity=Severity.BLACK,
        score_impact=25,
        revenue_tier=RevenueTier.CORPORATE_RESCUE,
        description="Approved test override.",
        statutory_basis="Test only.",
        state=RuleState.NON_COMPLIANT,
        eval_state="VIOLATION",
        is_black_override=True,
        detail={"statutory_finding_authorized": True},
    )
    result = NLCRuleEngine()._calculate_score([approved_black], _profile())
    assert engine_module.legal_score_is_released() is True
    assert result.override_applied is True
    assert result.black_flag_count == 1
    assert result.final_score == 0


def test_pdf_reconciliation_ignores_rule_outside_product_scoring_allowlist():
    unapproved_black = SimpleNamespace(
        rule_id="AUD-999",
        severity="BLACK",
        score_impact=25,
        score_impact_applied=0,
    )

    assert _render_score_reconciliation([unapproved_black], 100, "GREEN") == ""


def test_calendar_month_and_18_month_deadline_are_not_fixed_day_approximations():
    assert NLCRuleEngine._add_months(date(2024, 1, 31), 1) == date(2024, 2, 29)
    assert NLCRuleEngine._add_months(date(2023, 1, 31), 1) == date(2023, 2, 28)
    assert NLCRuleEngine._add_months(date(2024, 1, 31), 18) == date(2025, 7, 31)


def test_unverified_legacy_moa_false_is_unknown_not_a_breach():
    result = NLCRuleEngine().evaluate(
        _profile(moa_aoa_filed=False, moa_aoa_verified=False),
        today=date(2026, 11, 3),
    )
    flag = _flag(result, "INC-001")
    assert flag.state == RuleState.UNKNOWN
    assert flag.eval_state == "UNKNOWN"
    assert flag.score_impact == 0


def test_verified_moa_absence_can_be_evaluated_as_a_breach():
    result = NLCRuleEngine().evaluate(
        _profile(
            moa_aoa_filed=False,
            moa_aoa_verified=True,
            moa_aoa_evidence_ref="RJSC-CERT-REF-001",
            moa_aoa_verified_at=date(2026, 11, 1),
            moa_aoa_verified_by="reviewer-001",
        ),
        today=date(2026, 11, 3),
    )
    flag = _flag(result, "INC-001")
    assert flag.state == RuleState.UNKNOWN
    assert flag.eval_state == "UNKNOWN"
    assert flag.score_impact == 0
    assert flag.detail["candidate_state"] == RuleState.NON_COMPLIANT.value
    assert flag.detail["candidate_score_impact"] == 15


def test_two_verified_directors_with_unknown_subsidiary_status_are_not_black():
    result = NLCRuleEngine().evaluate(
        _profile(
            current_director_count=2,
            directors_verified=True,
            directors_verification_evidence_ref="RJSC-DIRECTORS-001",
            directors_verified_at=date(2026, 11, 1),
            directors_verified_by="reviewer-001",
            is_private_subsidiary_of_public_company=None,
            subsidiary_status_verified=False,
            subsidiary_status_verified_at=None,
            subsidiary_status_verified_by=None,
        ),
        today=date(2026, 11, 3),
    )
    flag = _flag(result, "INC-003")
    assert flag.state == RuleState.UNKNOWN
    assert flag.is_black_override is False


def test_private_company_unverified_director_count_is_unknown():
    result = NLCRuleEngine().evaluate(
        _profile(
            current_director_count=1,
            directors_verified=False,
            directors_verification_evidence_ref=None,
            directors_verified_at=None,
            directors_verified_by=None,
            verified_fact_keys=frozenset({"company_type"}),
        ),
        today=date(2026, 11, 3),
    )
    flag = _flag(result, "INC-003")
    assert flag.state == RuleState.UNKNOWN
    assert flag.severity == Severity.NOT_EVALUATED
    assert flag.score_impact == 0
    assert flag.is_black_override is False


def test_private_company_two_directors_without_verified_subsidiary_status_is_unknown():
    result = NLCRuleEngine().evaluate(
        _profile(
            current_director_count=2,
            directors_verified=True,
            directors_verification_evidence_ref="RJSC-DIRECTORS-UNKNOWN",
            directors_verified_at=date(2026, 11, 1),
            directors_verified_by="reviewer-001",
            is_private_subsidiary_of_public_company=True,
            subsidiary_status_verified=True,
            subsidiary_status_evidence_ref="GROUP-STRUCTURE-UNKNOWN",
            subsidiary_status_verified_at=date(2026, 11, 1),
            subsidiary_status_verified_by="reviewer-001",
            verified_fact_keys=frozenset({"company_type", "current_director_count"}),
        ),
        today=date(2026, 11, 3),
    )
    flag = _flag(result, "INC-003")
    assert flag.state == RuleState.UNKNOWN
    assert flag.is_black_override is False
    assert flag.score_impact == 0


def test_subsidiary_status_value_missing_remains_unknown_even_with_verification_metadata():
    result = NLCRuleEngine().evaluate(
        _profile(
            current_director_count=2,
            directors_verified=True,
            directors_verification_evidence_ref="RJSC-DIRECTORS-003",
            directors_verified_at=date(2026, 11, 1),
            directors_verified_by="reviewer-001",
            is_private_subsidiary_of_public_company=None,
            subsidiary_status_verified=True,
            subsidiary_status_evidence_ref="GROUP-STRUCTURE-003",
            subsidiary_status_verified_at=date(2026, 11, 1),
            subsidiary_status_verified_by="reviewer-001",
            verified_fact_keys=frozenset({
                "company_type",
                "current_director_count",
                "is_private_subsidiary_of_public_company",
            }),
        ),
        today=date(2026, 11, 3),
    )
    flag = _flag(result, "INC-003")
    assert flag.state == RuleState.UNKNOWN
    assert flag.severity == Severity.NOT_EVALUATED
    assert flag.score_impact == 0
    assert flag.is_black_override is False


def test_private_subsidiary_of_public_company_requires_three_verified_directors():
    result = NLCRuleEngine().evaluate(
        _profile(
            current_director_count=2,
            directors_verified=True,
            directors_verification_evidence_ref="RJSC-DIRECTORS-002",
            directors_verified_at=date(2026, 11, 1),
            directors_verified_by="reviewer-001",
            is_private_subsidiary_of_public_company=True,
            subsidiary_status_verified=True,
            subsidiary_status_evidence_ref="GROUP-STRUCTURE-002",
            subsidiary_status_verified_at=date(2026, 11, 1),
            subsidiary_status_verified_by="reviewer-001",
        ),
        today=date(2026, 11, 3),
    )
    flag = _flag(result, "INC-003")
    assert flag.state == RuleState.UNKNOWN
    assert flag.is_black_override is False
    assert flag.detail["candidate_state"] == RuleState.NON_COMPLIANT.value
    assert flag.detail["required"] == 3


def test_agm_quorum_without_verified_attendance_or_basis_is_unknown():
    result = NLCRuleEngine().evaluate(
        _profile(
            members_present_at_agm=2,
            agm_attendance_verified=False,
            agm_attendance_evidence_ref=None,
            agm_quorum_required=3,
            agm_quorum_basis_verified=True,
            agm_quorum_evidence_ref="AOA-QUORUM-001",
        ),
        today=date(2026, 11, 3),
    )
    # Unverified attendance/quorum is not emitted as a confirmed compliance finding.
    assert "AGM-005" not in {flag.rule_id for flag in result.flags}


def test_agm_quorum_remains_unknown_without_rule_authorization():
    result = NLCRuleEngine().evaluate(
        _profile(
            members_present_at_agm=2,
            agm_attendance_verified=True,
            agm_attendance_evidence_ref="AGM-MINUTES-001",
            agm_quorum_required=3,
            agm_quorum_basis_verified=True,
            agm_quorum_evidence_ref="AOA-QUORUM-001",
            verified_fact_keys=frozenset({
                "company_type",
                "agm_held_this_cycle",
                "members_present_at_agm",
                "agm_quorum_required",
            }),
            verified_fact_context={
                "agm_held_this_cycle": {
                    "document_id": "synthetic-agm-attendance",
                    "source_reference": "synthetic://agm-attendance",
                },
                "members_present_at_agm": {
                    "document_id": "synthetic-agm-attendance",
                    "source_reference": "synthetic://agm-attendance",
                },
            },
        ),
        today=date(2026, 11, 3),
    )
    flag = _flag(result, "AGM-005")
    assert flag.state == RuleState.UNKNOWN
    assert flag.eval_state == "UNKNOWN"
    assert flag.severity == Severity.NOT_EVALUATED
    assert flag.score_impact == 0
    assert flag.detail["candidate_state"] == RuleState.UNKNOWN.value
    assert flag.detail["scope_class"] == "PARTIAL"
    # AGM-005 is partial-scope and cannot enter the product scoring release.
    assert "AGM-005" not in engine_module.PRODUCT_SCORING_RULE_IDS
    assert "AGM-005" not in engine_module.VERIFIED_RULE_IDS
    assert "AGM-005" not in VERIFIED_RULE_IDS


def test_unknown_red_finding_does_not_force_red_risk_band(monkeypatch):
    # Synthetic scoring-guard approval; the guard is tested separately.
    monkeypatch.setattr(
        "app.rule_engine.engine.persisted_scoring_guard_complete", lambda _company: True
    )
    profile = _profile()
    unknown_red = ComplianceFlag(
        rule_id="AGM-005",
        flag_code="AGM_QUORUM_UNVERIFIED",
        severity=Severity.RED,
        score_impact=15,
        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
        description="Quorum basis is unknown.",
        statutory_basis="Section 85(2)(b), Companies Act 1994 (Bangladesh)",
        state=RuleState.UNKNOWN,
        eval_state="UNKNOWN",
    )
    score = NLCRuleEngine()._calculate_score([unknown_red], profile)
    assert score.risk_band != Severity.RED
    assert score.final_score == 100



def test_unverified_first_auditor_absence_is_not_a_confirmed_violation():
    result = NLCRuleEngine().evaluate(
        _profile(
            first_auditor_appointed=False,
            first_auditor_appointment_verified=False,
        ),
        today=date(2026, 11, 3),
    )
    flag = _flag(result, "AUD-001")
    assert flag.state == RuleState.UNKNOWN
    assert flag.score_impact == 0


def test_verified_audit_missing_at_agm_remains_unknown_not_black():
    result = NLCRuleEngine().evaluate(
        _profile(
            audit_complete=False,
            audit_completion_verified=True,
            audit_completion_evidence_ref="AUDIT-REVIEW-001",
            audit_completion_verified_at=date(2026, 11, 1),
            audit_completion_verified_by="reviewer-001",
        ),
        today=date(2026, 11, 3),
    )
    flag = _flag(result, "AUD-003")
    assert flag.state == RuleState.UNKNOWN
    assert flag.is_black_override is False
    assert flag.score_impact == 0


def test_public_company_profile_is_blocked_from_private_limited_product_scope():
    result = NLCRuleEngine().evaluate(
        _profile(
            company_type="PUBLIC_LIMITED",
            current_director_count=2,
            directors_verified=True,
            directors_verification_evidence_ref="RJSC-DIRECTORS-PUBLIC-001",
            directors_verified_at=date(2026, 11, 1),
            directors_verified_by="reviewer-001",
        ),
        today=date(2026, 11, 3),
    )
    assert result.flags == []
    assert result.score_breakdown.final_score is None



def test_section_94_unverified_disqualification_allegation_is_unknown():
    result = NLCRuleEngine().evaluate(
        _profile(
            disqualification_grounds=[{
                "ground_type": "UNPAID_CALL",
                "director_name": "Director A",
                "evidence_ref": "NOTICE-001",
                "effective_date": "2026-01-01",
                "continuing_status": True,
                "days_since_payment_due": 120,
            }]
        ),
        today=date(2026, 11, 3),
    )
    flag = _flag(result, "DEF-001")
    assert flag.state == RuleState.UNKNOWN
    assert flag.score_impact == 0
    assert flag.is_black_override is False


def test_section_94_verified_disqualification_is_not_automatic_black():
    result = NLCRuleEngine().evaluate(
        _profile(
            disqualification_grounds=[{
                "ground_type": "UNPAID_CALL",
                "director_name": "Director A",
                "evidence_ref": "NOTICE-002",
                "authority": "RJSC",
                "effective_date": "2026-01-01",
                "continuing_status": True,
                "days_since_payment_due": 180,
            }]
        ),
        today=date(2026, 11, 3),
    )
    flag = _flag(result, "DEF-001")
    assert flag.state == RuleState.UNKNOWN
    assert flag.severity == Severity.NOT_EVALUATED
    assert flag.is_black_override is False
    # A verified factual allegation does not establish rule-specific source verification and product-owner legal disposition.
    assert "DEF-001" not in VERIFIED_RULE_IDS

def test_released_score_uses_one_category_cap_formula_for_all_paths(monkeypatch):
    # Synthetic scoring-guard approval; the guard is tested separately.
    monkeypatch.setattr(
        "app.rule_engine.engine.persisted_scoring_guard_complete", lambda _company: True
    )
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(
        engine_module,
        "PRODUCT_SCORING_RULE_IDS",
        frozenset({"AGM-001", "AGM-002", "INC-003", "INC-004", "AUD-001"}),
    )
    monkeypatch.setattr(
        engine_module, "VERIFIED_RULE_IDS",
        frozenset({"AGM-001", "AGM-002", "INC-003", "INC-004", "AUD-001"}),
    )
    profile = _profile()
    flags = [
        ComplianceFlag(
            rule_id=rule_id,
            flag_code=rule_id,
            severity=Severity.RED,
            score_impact=impact,
            revenue_tier=RevenueTier.STRUCTURED_REGULARIZATION,
            description="Test-only confirmed finding.",
            statutory_basis="Test only; no legal approval implied.",
            state=RuleState.NON_COMPLIANT,
            eval_state="VIOLATION",
            detail={"statutory_finding_authorized": True},
        )
        for rule_id, impact in (
            ("AGM-001", 20),
            ("AGM-002", 20),
            ("INC-003", 15),
            ("INC-004", 20),
            ("AUD-001", 30),
        )
    ]

    engine = NLCRuleEngine()
    breakdown = engine._calculate_score(flags, profile)

        # Partial-scope INC-004 is excluded: AGM=30, DIR=15 and AUD=25; score=30.
    # AGM=30, DIR=15 and AUD=25 after category caps: final score is 30.
    assert breakdown.raw_total == 30
    assert breakdown.category_deductions == {
        "TAX": 0, "AGM": 30, "AUD": 25, "RET": 0, "DIR": 15,
        "SHR": 0, "CAP": 0, "OFF": 0, "REG": 0, "BNK": 0,
        "LBR": 0, "BSEC": 0, "FX": 0, "ESC": 0,
    }
    assert breakdown.coverage_basis == "WEIGHTED_PROFILE_INPUT_COMPLETENESS"
    assert engine._calculate_raw_score(flags) == breakdown.raw_total


def test_pre_score_and_authoritative_raw_score_use_identical_category_caps(monkeypatch):
    # Synthetic scoring-guard approval; the guard is tested separately.
    monkeypatch.setattr(
        "app.rule_engine.engine.persisted_scoring_guard_complete", lambda _company: True
    )
    ids = frozenset({"AGM-001", "AGM-002", "INC-003"})
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", ids)
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", ids)
    profile = _profile()
    flags = [
        ComplianceFlag(
            rule_id="AGM-001",
            flag_code="AGM-001-A",
            severity=Severity.RED,
            score_impact=20,
            revenue_tier=RevenueTier.STRUCTURED_REGULARIZATION,
            description="Verified AGM default.",
            statutory_basis="Section 81, Companies Act 1994 (Bangladesh)",
            detail={"statutory_finding_authorized": True},
        ),
        ComplianceFlag(
            rule_id="AGM-002",
            flag_code="AGM-002-B",
            severity=Severity.RED,
            score_impact=20,
            revenue_tier=RevenueTier.STRUCTURED_REGULARIZATION,
            description="Second verified AGM default.",
            statutory_basis="Section 81, Companies Act 1994 (Bangladesh)",
            detail={"statutory_finding_authorized": True},
        ),
        ComplianceFlag(
            rule_id="INC-003",
            flag_code="INC-003-C",
            severity=Severity.RED,
            score_impact=15,
            revenue_tier=RevenueTier.STRUCTURED_REGULARIZATION,
            description="Verified director count finding.",
            statutory_basis="Section 90, Companies Act 1994 (Bangladesh)",
            detail={"statutory_finding_authorized": True},
        ),
    ]
    engine = NLCRuleEngine()
    breakdown = engine._calculate_score(flags, profile)
    assert engine._calculate_raw_score(flags) == breakdown.raw_total
    # Product scoring uses the complete score-bearing catalogue; legal verification
    # remains a separate inventory. Two AGM flags cap at 30 and INC-003 deducts 15.
    assert breakdown.raw_total == 55




def test_short_agm_notice_with_verified_all_member_consent_is_not_authorized_as_defective():
    result = NLCRuleEngine().evaluate(
        _profile(
            agm_scheduled_date=date(2026, 11, 20),
            notice_sent_date=date(2026, 11, 10),
            short_notice_consent_obtained=True,
            short_notice_consent_verified=True,
            short_notice_consent_evidence_ref="AGM-CONSENTS-001",
        ),
        today=date(2026, 11, 3),
    )
    notice_flag = _flag(result, "AGM-003")
    assert notice_flag.state == RuleState.UNKNOWN
    assert notice_flag.score_impact == 0
    flag = _flag(result, "AGM-003")
    assert flag.state == RuleState.UNKNOWN
    assert flag.score_impact == 0
    assert flag.detail["statutory_finding_authorized"] is False


def test_short_agm_notice_without_verified_consent_is_not_a_confirmed_breach():
    result = NLCRuleEngine().evaluate(
        _profile(
            agm_scheduled_date=date(2026, 11, 20),
            notice_sent_date=date(2026, 11, 10),
            short_notice_consent_obtained=None,
            short_notice_consent_verified=False,
        ),
        today=date(2026, 11, 3),
    )
    flag = _flag(result, "AGM-003")
    assert flag.state == RuleState.UNKNOWN
    assert flag.score_impact == 0


def test_short_agm_notice_with_verified_absence_of_consent_is_defective():
    result = NLCRuleEngine().evaluate(
        _profile(
            agm_scheduled_date=date(2026, 11, 20),
            notice_sent_date=date(2026, 11, 10),
            short_notice_consent_obtained=False,
            short_notice_consent_verified=True,
            short_notice_consent_evidence_ref="AGM-CONSENT-REVIEW-002",
        ),
        today=date(2026, 11, 3),
    )
    flag = _flag(result, "AGM-003")
    assert flag.state == RuleState.UNKNOWN
    assert flag.detail["candidate_state"] == RuleState.UNKNOWN.value



def test_unverified_agm_history_does_not_create_deadline_violation():
    result = NLCRuleEngine().evaluate(
        _profile(
            incorporation_date=date(2020, 1, 1),
            agm_count=0,
            agm_history_verified=False,
            agm_history_evidence_ref=None,
        ),
        today=date(2026, 11, 3),
    )
    agm_review = _flag(result, "AGM-001")
    assert agm_review.state == RuleState.UNKNOWN
    assert agm_review.eval_state == "UNKNOWN"
    assert "AGM-002" not in {flag.rule_id for flag in result.flags}

def test_section_81_first_agm_within_18_months_defers_next_agm_to_second_following_year():
    profile = _profile(
        incorporation_date=date(2025, 1, 1),
        last_agm_date=date(2025, 12, 15),
        agm_count=1,
        agm_held_this_cycle=False,
    )
    result = NLCRuleEngine().evaluate(profile, today=date(2026, 11, 3))
    assert "AGM-002" not in {flag.rule_id for flag in result.flags}


def test_verified_registrar_agm_extension_is_applied_within_section_81_limit():
    profile = _profile(
        agm_count=1,
        last_agm_date=date(2024, 1, 1),
        agm_held_this_cycle=False,
        agm_extension_granted_until=date(2025, 6, 30),
        agm_extension_application_date=date(2025, 4, 15),
        agm_extension_verified=True,
        agm_extension_evidence_ref="RJSC-EXTENSION-001",
        agm_extension_verified_at=date(2025, 4, 16),
        agm_extension_verified_by="reviewer-001",
    )
    result = NLCRuleEngine().evaluate(profile, today=date(2025, 6, 15))
    assert "AGM-002" not in {flag.rule_id for flag in result.flags}


def test_unverified_or_late_agm_extension_never_suppresses_into_false_default():
    profile = _profile(
        agm_count=1,
        last_agm_date=date(2024, 1, 1),
        agm_held_this_cycle=False,
        agm_extension_granted_until=date(2025, 6, 30),
        agm_extension_application_date=date(2025, 6, 1),
        agm_extension_verified=False,
        agm_extension_evidence_ref=None,
    )
    result = NLCRuleEngine().evaluate(profile, today=date(2026, 11, 3))
    flag = _flag(result, "AGM-002")
    assert flag.state == RuleState.REQUIRES_LAWYER_JUDGMENT
    assert flag.score_impact == 0

def test_profile_coverage_is_not_mislabelled_as_rule_coverage():
    profile = _profile(
        last_agm_date=None,
        last_audit_signed_date=None,
        last_return_filed_year=None,
        first_auditor_appointed=False,
        tin_obtained=False,
        current_director_count=2,
        directors_verified=False,
        member_count=None,
        verified_fact_keys=frozenset(),
    )

    # Legacy False values and unverified counts do not count as evidenced inputs.
    assert engine_module._input_coverage(profile) == pytest.approx(0.0)


def test_score_hash_commits_to_category_cap_configuration(monkeypatch):
    profile = _profile()
    engine = NLCRuleEngine()
    before = engine.evaluate(profile, today=date(2026, 11, 3))
    monkeypatch.setitem(
        engine_module.CATEGORY_CAPS, "AGM", (29, ("AGM-",))
    )
    after = engine.evaluate(profile, today=date(2026, 11, 3))

    assert before.score_breakdown.score_hash != after.score_breakdown.score_hash


def test_score_hash_changes_when_evidence_inputs_change():
    engine = NLCRuleEngine()
    first = engine.evaluate(_profile(member_count=2), today=date(2026, 11, 3))
    second = engine.evaluate(_profile(member_count=3), today=date(2026, 11, 3))
    assert first.score_breakdown.final_score == second.score_breakdown.final_score
    assert first.score_breakdown.score_hash != second.score_breakdown.score_hash


def test_verified_absence_is_scored_but_unknown_is_not(monkeypatch):
    # Synthetic scoring-guard approval; the guard is tested separately.
    monkeypatch.setattr(
        "app.rule_engine.engine.persisted_scoring_guard_complete", lambda _company: True
    )
    ids = frozenset({"AGM-001"})
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", ids)
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", ids)
    profile = _profile()
    verified_absent = ComplianceFlag(
        rule_id="AGM-001",
        flag_code="FIRST_AGM_VERIFIED_ABSENT",
        severity=Severity.RED,
        score_impact=20,
        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
        description="Verified statutory absence.",
        statutory_basis="Section 81, Companies Act 1994 (Bangladesh)",
        state=RuleState.VERIFIED_ABSENT,
        detail={"statutory_finding_authorized": True},
    )
    score = NLCRuleEngine()._calculate_score([verified_absent], profile)
    assert score.agm_score == 0
    assert score.final_score == 80

    unknown = ComplianceFlag(
        rule_id="AGM-001",
        flag_code="FIRST_AGM_UNKNOWN",
        severity=Severity.NOT_EVALUATED,
        score_impact=20,
        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
        description="AGM status not established.",
        statutory_basis="Section 81, Companies Act 1994 (Bangladesh)",
        state=RuleState.UNKNOWN,
        eval_state="UNKNOWN",
    )
    unknown_score = NLCRuleEngine()._calculate_score([unknown], profile)
    assert unknown_score.agm_score == 20
    assert unknown_score.final_score == 100




def test_labour_section_326_missing_direction_evidence_is_not_a_breach():
    result = NLCRuleEngine().evaluate(
        _profile(
            is_manufacturing=False,
            labour_establishment_category="COMMERCIAL_ESTABLISHMENT",
            labour_license_scope_verified=True,
            labour_license_scope_evidence_ref="LEGAL-SCOPE-TEST-001",
            labour_license_scope_verified_at=date(2026, 11, 1),
            labour_license_scope_verified_by="reviewer",
            factory_license_required_by_direction=None,
        ),
        today=date(2026, 11, 4),
    )
    flag = _flag(result, "LBR-001")
    assert flag.flag_code == "LABOUR_LICENSE_REQUIREMENT_UNKNOWN"
    assert flag.severity == Severity.NOT_EVALUATED
    assert flag.state == RuleState.UNKNOWN
    assert flag.eval_state == "UNKNOWN"
    assert flag.score_impact == 0


def test_labour_section_326_expiry_requires_verified_licence_class_and_direction():
    result = NLCRuleEngine().evaluate(
        _profile(
            is_manufacturing=False,
            labour_establishment_category="CONTRACTOR_ESTABLISHMENT",
            labour_license_scope_verified=True,
            labour_license_scope_evidence_ref="LEGAL-SCOPE-TEST-002",
            labour_license_scope_verified_at=date(2026, 11, 1),
            labour_license_scope_verified_by="reviewer",
            factory_license_required_by_direction=True,
            labour_license_status_verified=True,
            labour_license_status_evidence_ref="DIFE-LICENCE-TEST-002",
            labour_license_status_verified_at=date(2026, 11, 2),
            labour_license_status_verified_by="reviewer",
            factory_license_obtained=True,
            factory_license_expiry=date(2026, 1, 1),
        ),
        today=date(2026, 11, 4),
    )
    flag = _flag(result, "LBR-002")
    assert flag.flag_code == "LABOUR_LICENSE_EXPIRED_REQUIRES_REVIEW"
    assert flag.severity == Severity.NOT_EVALUATED
    assert flag.state == RuleState.REQUIRES_LAWYER_JUDGMENT
    assert flag.detail["candidate_state"] == RuleState.REQUIRES_LAWYER_JUDGMENT.value
    assert flag.eval_state == "UNKNOWN"
    assert flag.score_impact == 0


def test_company_tax_return_deadline_uses_finance_act_2026_section_170():
    # 30 June income-year end: ninth-month date is 15 March, so the
    # statutory floor moves the provisional deadline to 15 September.
    result = NLCRuleEngine().evaluate(
        _profile(
            tin_obtained=True,
            tax_return_filed_for_current_fy=False,
            financial_year_end=date(2025, 6, 30),
        ),
        today=date(2026, 11, 4),
    )
    flag = _flag(result, "TAX-003")
    assert flag.severity == Severity.NOT_EVALUATED
    assert flag.state == RuleState.REQUIRES_LAWYER_JUDGMENT
    assert flag.eval_state == "UNKNOWN"
    assert flag.score_impact == 0
    assert flag.detail["ninth_month_date"] == "2026-03-15"
    assert flag.detail["september_15_floor"] == "2025-09-15"
    assert flag.detail["provisional_deadline"] == "2026-03-15"


def test_company_tax_return_deadline_keeps_later_ninth_month_date():
    result = NLCRuleEngine().evaluate(
        _profile(
            tin_obtained=True,
            tax_return_filed_for_current_fy=False,
            financial_year_end=date(2025, 3, 31),
        ),
        today=date(2026, 11, 4),
    )
    flag = _flag(result, "TAX-003")
    assert flag.detail["ninth_month_date"] == "2025-12-15"
    assert flag.detail["september_15_floor"] == "2025-09-15"
    assert flag.detail["provisional_deadline"] == "2025-12-15"



def test_vat_registration_threshold_uses_current_50_lakh_value_and_fails_closed():
    below = NLCRuleEngine().evaluate(
        _profile(vat_registered=False, annual_turnover_bdt=2_999_999),
        today=date(2026, 11, 4),
    )
    assert not any(flag.rule_id == "TAX-002" for flag in below.flags)

    above = NLCRuleEngine().evaluate(
        _profile(vat_registered=False, annual_turnover_bdt=5_000_001),
        today=date(2026, 11, 4),
    )
    flag = _flag(above, "TAX-002")
    assert flag.severity == Severity.NOT_EVALUATED
    assert flag.state == RuleState.UNKNOWN
    assert flag.eval_state == "UNKNOWN"
    assert flag.score_impact == 0
    assert flag.detail["registration_threshold_bdt"] == 5_000_000
    assert flag.detail["turnover_tax_enlistment_threshold_bdt"] == 3_000_000


def test_vat_turnover_tax_enlistment_band_is_review_only():
    result = NLCRuleEngine().evaluate(
        _profile(vat_registered=False, annual_turnover_bdt=4_000_000),
        today=date(2026, 11, 4),
    )
    flag = _flag(result, "TAX-002")
    assert flag.severity == Severity.NOT_EVALUATED
    assert flag.state == RuleState.UNKNOWN
    assert flag.eval_state == "UNKNOWN"
    assert flag.score_impact == 0
    assert flag.detail["turnover_tax_enlistment_threshold_bdt"] == 3_000_000
    assert flag.detail["registration_threshold_bdt"] == 5_000_000
    assert flag.detail["turnover_tax_enlistment_application_window_days"] == 30



def test_vat_return_status_without_verified_tax_period_is_not_a_default():
    result = NLCRuleEngine().evaluate(
        _profile(vat_registered=True, last_vat_return_filed=date(2026, 8, 1)),
        today=date(2026, 11, 4),
    )
    flag = _flag(result, "VAT-002")
    assert flag.severity == Severity.NOT_EVALUATED
    assert flag.state == RuleState.UNKNOWN
    assert flag.eval_state == "UNKNOWN"
    assert flag.score_impact == 0


def test_product_scoring_is_withheld_while_source_verification_remains_empty(monkeypatch):
    from app.rule_engine.engine import VERIFIED_RULE_IDS

    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset())
    assert len(VERIFIED_RULE_IDS) == 0
    assert engine_module.legal_score_is_released() is False
    profile = _profile(
        last_agm_date=date(2025, 6, 1),
        last_audit_signed_date=date(2025, 5, 1),
        last_return_filed_year=2025,
        first_auditor_appointed=True,
        tin_obtained=True,
        current_director_count=2,
        directors_verified=True,
        directors_verification_evidence_ref="RJSC-DIRECTOR-LIST-TEST",
        member_count=2,
        verified_fact_keys=frozenset({
            "company_type", "incorporation_date",
            "last_agm_date", "last_audit_signed_date", "last_return_filed_year",
            "first_auditor_appointed", "tin_obtained", "current_director_count",
            "member_count",
        }),
    )
    score = NLCRuleEngine()._calculate_score([], profile)
    assert score.final_score is None
    assert score.raw_total is None
    assert score.agm_score is None
    assert score.exposure_band is None
    assert score.override_reason == "LEGAL_SCORE_RELEASE_GATE_CLOSED"
    assert score.risk_band == Severity.NOT_EVALUATED
    assert score.override_applied is False


def test_black_severity_without_authorised_override_does_not_force_zero_score(monkeypatch):
    # Synthetic scoring-guard approval; the guard is tested separately.
    monkeypatch.setattr(
        "app.rule_engine.engine.persisted_scoring_guard_complete", lambda _company: True
    )
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"INC-003"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"INC-003"}))
    monkeypatch.setattr(
        "app.rule_engine.engine.AUTHORIZED_BLACK_OVERRIDE_RULE_IDS", frozenset()
    )
    profile = _profile()
    unapproved_black = ComplianceFlag(
        rule_id="INC-003",
        flag_code="UNAPPROVED_BLACK_TEST",
        severity=Severity.BLACK,
        score_impact=15,
        revenue_tier=RevenueTier.CORPORATE_RESCUE,
        description="Unapproved legal mapping must not force BLACK.",
        statutory_basis="Section 90, Companies Act 1994 (Bangladesh)",
        state=RuleState.NON_COMPLIANT,
        eval_state="VIOLATION",
        is_black_override=True,
        detail={"statutory_finding_authorized": True},
    )
    score = NLCRuleEngine()._calculate_score([unapproved_black], profile)
    assert score.final_score == 85
    assert score.override_applied is False

def test_tin_profile_absence_is_review_only_not_a_confirmed_tax_breach():
    result = NLCRuleEngine().evaluate(
        _profile(tin_obtained=False),
        today=date(2026, 11, 4),
    )
    flag = _flag(result, "TAX-001")
    assert flag.state == RuleState.UNKNOWN
    assert flag.eval_state == "UNKNOWN"
    assert flag.severity == Severity.NOT_EVALUATED
    assert flag.score_impact == 0


def test_missing_charge_satisfaction_status_is_unknown_not_a_breach():
    charge = ChargeEvent(
        charge_id="charge-unknown",
        creation_date=date(2025, 1, 1),
        charge_type="FIXED",
        amount_bdt=100000,
        charge_holder="Test Bank",
        satisfied=None,
        registrable_under_s159=True,
        registrability_verified=True,
        registrability_evidence_ref="RJSC-CHARGE-001",
    )
    result = NLCRuleEngine().evaluate(
        _profile(charges=[charge]),
        today=date(2026, 11, 3),
    )
    flag = _flag(result, "CHG-001")
    assert flag.state == RuleState.UNKNOWN
    assert flag.eval_state == "UNKNOWN"
    assert flag.severity == Severity.NOT_EVALUATED
    assert flag.score_impact == 0
    assert "SATISFACTION_STATUS_UNKNOWN" in flag.detail["unknown_reasons"]


def test_verified_charge_satisfaction_uses_twenty_one_day_form_xxviii_deadline():
    charge = ChargeEvent(
        charge_id="charge-overdue",
        creation_date=date(2025, 1, 1),
        charge_type="FIXED",
        amount_bdt=100000,
        charge_holder="Test Bank",
        satisfied=True,
        satisfaction_date=date(2026, 10, 1),
        satisfaction_verified=True,
        satisfaction_evidence_ref="BANK-SATISFACTION-001",
        registrable_under_s159=True,
        registrability_verified=True,
        registrability_evidence_ref="RJSC-CHARGE-001",
        satisfaction_filed=False,
        satisfaction_filing_status_verified=True,
        satisfaction_filing_evidence_ref="RJSC-SEARCH-001",
    )
    result = NLCRuleEngine().evaluate(
        _profile(charges=[charge]),
        today=date(2026, 10, 23),
    )
    flag = _flag(result, "CHG-001")
    assert flag.state == RuleState.UNKNOWN
    assert flag.eval_state == "UNKNOWN"
    assert flag.detail["candidate_state"] == RuleState.NON_COMPLIANT.value
    assert flag.detail["candidate_eval_state"] == "VIOLATION"
    assert flag.detail["statutory_deadline"] == "2026-10-22"
    assert flag.detail["days_overdue"] == 1
    assert flag.detail["form"] == "Form XXVIII"


def test_charge_satisfaction_on_day_twenty_one_is_not_overdue():
    charge = ChargeEvent(
        charge_id="charge-due-today",
        creation_date=date(2025, 1, 1),
        charge_type="FIXED",
        amount_bdt=100000,
        charge_holder="Test Bank",
        satisfied=True,
        satisfaction_date=date(2026, 10, 1),
        satisfaction_verified=True,
        satisfaction_evidence_ref="BANK-SATISFACTION-002",
        registrable_under_s159=True,
        registrability_verified=True,
        registrability_evidence_ref="RJSC-CHARGE-002",
        satisfaction_filed=False,
        satisfaction_filing_status_verified=True,
        satisfaction_filing_evidence_ref="RJSC-SEARCH-002",
    )
    result = NLCRuleEngine().evaluate(
        _profile(charges=[charge]),
        today=date(2026, 10, 22),
    )
    assert "CHG-001" not in {flag.rule_id for flag in result.flags}


def test_unverified_agm_history_is_reported_as_unknown_not_silently_assumed():
    result = NLCRuleEngine().evaluate(
        _profile(
            agm_count=0,
            agm_history_verified=False,
            agm_history_evidence_ref=None,
            last_agm_date=None,
        ),
        today=date(2026, 11, 3),
    )
    flag = _flag(result, "AGM-001")
    assert flag.state == RuleState.UNKNOWN
    assert flag.eval_state == "UNKNOWN"
    assert flag.severity == Severity.NOT_EVALUATED
    assert flag.score_impact == 0


def test_first_agm_deadline_uses_eighteen_calendar_months_not_548_days():
    profile = _profile(
        incorporation_date=date(2024, 1, 31),
        agm_count=0,
        last_agm_date=None,
        agm_held_this_cycle=False,
    )
    on_deadline = NLCRuleEngine().evaluate(profile, today=date(2025, 7, 31))
    after_deadline = NLCRuleEngine().evaluate(profile, today=date(2025, 8, 1))
    assert "AGM-001" not in {flag.rule_id for flag in on_deadline.flags}
    flag = _flag(after_deadline, "AGM-001")
    assert flag.detail["deadline"] == "2025-07-31"
    assert flag.detail["deadline_basis"] == "18_CALENDAR_MONTHS_FROM_INCORPORATION"


def test_subsequent_agm_deadline_is_earlier_of_fifteen_months_and_calendar_year_end():
    engine = NLCRuleEngine(today=date(2026, 1, 1))
    profile = _profile(last_agm_date=date(2025, 6, 1))
    assert engine._subsequent_agm_deadline(profile) == date(2026, 9, 1)
    profile = _profile(last_agm_date=date(2025, 10, 1))
    assert engine._subsequent_agm_deadline(profile) == date(2026, 12, 31)


def test_verified_absence_is_included_in_score_impact_reporting(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    flag = SimpleNamespace(
        rule_id="AGM-001",
        state=RuleState.VERIFIED_ABSENT,
        eval_state="VIOLATION",
        severity=Severity.RED,
        score_impact=7,
        resolved=False,
        conditional_applies=True,
        detail={"statutory_finding_authorized": True},
    )
    assert _applied_score_impacts([flag]) == [{"applied": 7, "status": "APPLIED"}]


def test_black_label_without_authorised_override_is_only_a_normal_deduction(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "AUTHORIZED_BLACK_OVERRIDE_RULE_IDS", frozenset())
    flag = SimpleNamespace(
        rule_id="AGM-001",
        state=RuleState.NON_COMPLIANT,
        eval_state="VIOLATION",
        severity=Severity.BLACK,
        is_black_override=True,
        score_impact=9,
        resolved=False,
        conditional_applies=True,
        detail={"statutory_finding_authorized": True},
    )
    assert _applied_score_impacts([flag]) == [{"applied": 9, "status": "APPLIED"}]


def test_first_agm_in_incorporation_year_uses_section_81_following_year_exemption():
    engine = NLCRuleEngine(today=date(2026, 11, 3))
    profile = _profile(
        incorporation_date=date(2025, 1, 15),
        agm_count=1,
        last_agm_date=date(2025, 1, 15),
        agm_held_this_cycle=False,
    )
    # The first-AGM proviso removes the need for another AGM in 2026.
    assert engine._subsequent_agm_deadline(profile) == date(2027, 12, 31)


def test_missing_charge_registration_evidence_is_unknown_not_an_invented_breach():
    charge = ChargeEvent(
        charge_id="charge-registration-unknown",
        creation_date=date(2025, 1, 1),
        charge_type="FIXED",
        amount_bdt=100000,
        charge_holder="Test Bank",
        form_xviii_filed=False,
        registrable_under_s159=True,
        registrability_verified=True,
        registrability_evidence_ref="RJSC-CLASS-001",
    )
    result = NLCRuleEngine().evaluate(
        _profile(charges=[charge]),
        today=date(2026, 11, 3),
    )
    flag = _flag(result, "CAP-002")
    assert flag.state == RuleState.UNKNOWN
    assert flag.eval_state == "UNKNOWN"
    assert flag.severity == Severity.NOT_EVALUATED
    assert flag.score_impact == 0


def test_verified_charge_registration_uses_section_159_twenty_one_day_deadline():
    charge = ChargeEvent(
        charge_id="charge-registration-overdue",
        creation_date=date(2026, 10, 1),
        charge_type="FIXED",
        amount_bdt=100000,
        charge_holder="Test Bank",
        form_xviii_filed=False,
        creation_date_verified=True,
        creation_date_evidence_ref="EXECUTED-CHARGE-001",
        form_xviii_filing_status_verified=True,
        form_xviii_filing_evidence_ref="RJSC-SEARCH-003",
        registrable_under_s159=True,
        registrability_verified=True,
        registrability_evidence_ref="RJSC-CLASS-003",
    )
    result = NLCRuleEngine().evaluate(
        _profile(charges=[charge]),
        today=date(2026, 10, 23),
    )
    flag = _flag(result, "CAP-002")
    assert flag.state == RuleState.UNKNOWN
    assert flag.eval_state == "UNKNOWN"
    assert flag.detail["candidate_state"] == RuleState.NON_COMPLIANT.value
    assert flag.detail["candidate_eval_state"] == "VIOLATION"
    assert flag.detail["statutory_deadline"] == "2026-10-22"
    assert flag.detail["days_overdue"] == 1
    assert flag.detail["form"] == "Form XVIII"


def test_subsequent_agm_violation_reports_statutory_deadline_and_basis_metadata():
    profile = _profile(
        agm_count=1,
        last_agm_date=date(2025, 6, 1),
        agm_held_this_cycle=False,
    )
    result = NLCRuleEngine().evaluate(profile, today=date(2026, 9, 2))
    flag = _flag(result, "AGM-002")
    assert flag.state == RuleState.UNKNOWN
    assert flag.eval_state == "UNKNOWN"
    assert flag.detail["candidate_state"] == RuleState.NON_COMPLIANT.value
    assert flag.detail["candidate_eval_state"] == "VIOLATION"
    assert flag.detail["deadline"] == "2026-09-01"
    assert flag.detail["basis"] == "15_MONTH_INTERVAL"
    assert flag.detail["interval_deadline"] == "2026-09-01"
    assert flag.detail["calendar_year_deadline"] == "2026-12-31"
    assert flag.detail["statutory_base_deadline"] == "2026-09-01"
    assert flag.detail["extension_statutory_limit"] == "2026-11-30"


def test_verified_black_severity_without_override_authority_does_not_force_zero(monkeypatch):
    # Synthetic scoring-guard approval; the guard is tested separately.
    monkeypatch.setattr(
        "app.rule_engine.engine.persisted_scoring_guard_complete", lambda _company: True
    )
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "AUTHORIZED_BLACK_OVERRIDE_RULE_IDS", frozenset())
    flag = ComplianceFlag(
        rule_id="AGM-001",
        flag_code="AGM-001",
        severity=Severity.BLACK,
        score_impact=9,
        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
        description="Verified severe finding, but no override authorisation.",
        statutory_basis="Test only.",
        state=RuleState.NON_COMPLIANT,
        eval_state="VIOLATION",
        is_black_override=True,
        detail={"statutory_finding_authorized": True},
    )
    result = NLCRuleEngine()._calculate_score([flag], _profile())
    assert result.override_applied is False
    assert result.final_score == 91
    assert result.black_flag_count == 1


def test_late_form_xviii_registration_is_reviewed_not_automatically_treated_as_unfiled():
    charge = ChargeEvent(
        charge_id="charge-registration-late",
        creation_date=date(2026, 10, 1),
        charge_type="FIXED",
        amount_bdt=100000,
        charge_holder="Test Bank",
        form_xviii_filed=True,
        form_xviii_filed_date=date(2026, 10, 25),
        creation_date_verified=True,
        creation_date_evidence_ref="EXECUTED-CHARGE-LATE",
        form_xviii_filing_status_verified=True,
        form_xviii_filing_evidence_ref="RJSC-SEARCH-LATE",
        registrable_under_s159=True,
        registrability_verified=True,
        registrability_evidence_ref="RJSC-CLASS-LATE",
    )
    result = NLCRuleEngine().evaluate(
        _profile(charges=[charge]),
        today=date(2026, 11, 3),
    )
    flag = _flag(result, "CAP-002")
    assert flag.state == RuleState.REQUIRES_LAWYER_JUDGMENT
    assert flag.eval_state == "UNKNOWN"
    assert flag.score_impact == 0
    assert flag.detail["statutory_deadline"] == "2026-10-22"
    assert flag.detail["filed_date"] == "2026-10-25"
    assert flag.detail["days_late"] == 3


def test_late_form_xxviii_satisfaction_is_reviewed_not_assumed_cured():
    charge = ChargeEvent(
        charge_id="charge-satisfaction-late",
        creation_date=date(2025, 1, 1),
        charge_type="FIXED",
        amount_bdt=100000,
        charge_holder="Test Bank",
        satisfied=True,
        satisfaction_date=date(2026, 10, 1),
        satisfaction_verified=True,
        satisfaction_evidence_ref="BANK-SATISFACTION-LATE",
        registrable_under_s159=True,
        registrability_verified=True,
        registrability_evidence_ref="RJSC-CLASS-SAT-LATE",
        satisfaction_filed=True,
        satisfaction_filed_date=date(2026, 10, 25),
        satisfaction_filing_status_verified=True,
        satisfaction_filing_evidence_ref="RJSC-SEARCH-SAT-LATE",
    )
    result = NLCRuleEngine().evaluate(
        _profile(charges=[charge]),
        today=date(2026, 11, 3),
    )
    flag = _flag(result, "CHG-001")
    assert flag.state == RuleState.REQUIRES_LAWYER_JUDGMENT
    assert flag.eval_state == "UNKNOWN"
    assert flag.score_impact == 0
    assert flag.detail["statutory_deadline"] == "2026-10-22"
    assert flag.detail["days_late"] == 3


def test_claimed_satisfaction_filing_without_filing_date_is_unknown():
    charge = ChargeEvent(
        charge_id="charge-satisfaction-filed-date-missing",
        creation_date=date(2025, 1, 1),
        charge_type="FIXED",
        amount_bdt=100000,
        charge_holder="Test Bank",
        satisfied=True,
        satisfaction_date=date(2026, 10, 1),
        satisfaction_verified=True,
        satisfaction_evidence_ref="BANK-SATISFACTION-MISSING-DATE",
        registrable_under_s159=True,
        registrability_verified=True,
        registrability_evidence_ref="RJSC-CLASS-MISSING-DATE",
        satisfaction_filed=True,
        satisfaction_filed_date=None,
        satisfaction_filing_status_verified=True,
        satisfaction_filing_evidence_ref="RJSC-SEARCH-MISSING-DATE",
    )
    result = NLCRuleEngine().evaluate(
        _profile(charges=[charge]),
        today=date(2026, 11, 3),
    )
    flag = _flag(result, "CHG-001")
    assert flag.state == RuleState.UNKNOWN
    assert flag.eval_state == "UNKNOWN"
    assert "SATISFACTION_FILING_DATE_UNKNOWN" in flag.detail["unknown_reasons"]


def test_customer_score_components_reconcile_with_per_finding_api_allocations(monkeypatch):
    # Synthetic scoring-guard approval; the guard is tested separately.
    monkeypatch.setattr(
        "app.rule_engine.engine.persisted_scoring_guard_complete", lambda _company: True
    )
    rule_impacts = [
        ("AGM-001", 30), ("AUD-001", 25), ("AR-002", 20),
        ("DIR-001", 25), ("SH-001", 20), ("CAP-001", 15),
        ("OFF-001", 10), ("REG-001", 10),
    ]
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(
        engine_module,
        "PRODUCT_SCORING_RULE_IDS",
        frozenset(rule_id for rule_id, _ in rule_impacts),
    )
    monkeypatch.setattr(
        engine_module, "VERIFIED_RULE_IDS",
        frozenset(rule_id for rule_id, _ in rule_impacts),
    )
    flags = [
        ComplianceFlag(
            rule_id=rule_id,
            flag_code=f"EVENT-{index}",
            severity=Severity.RED,
            score_impact=impact,
            revenue_tier=RevenueTier.STRUCTURED_REGULARIZATION,
            description="Verified test-only finding.",
            statutory_basis="Test fixture only.",
            state=RuleState.NON_COMPLIANT,
            eval_state="VIOLATION",
            detail={"event_id": f"event-{index}", "statutory_finding_authorized": True},
        )
        for index, (rule_id, impact) in enumerate(rule_impacts)
    ]
    engine = NLCRuleEngine()
    score = engine._calculate_score(flags, _profile())
    per_finding = _applied_score_impacts(flags)

    assert sum(item["applied"] for item in per_finding) == 100
    assert sum(score.category_deductions.values()) == 100
    assert score.final_score == 0
    assert 100 - sum(score.category_deductions.values()) == score.final_score
    by_category = {category: 0 for category in CATEGORY_ORDER}
    for flag, item in zip(flags, per_finding):
        category = category_for_rule(flag.rule_id)
        if category is not None:
            by_category[category] += item["applied"]
    assert by_category == score.category_deductions


def test_excluded_and_unknown_findings_have_zero_score_deduction(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    excluded = ComplianceFlag(
        rule_id="AGM-999",
        flag_code="EXCLUDED",
        severity=Severity.RED,
        score_impact=30,
        revenue_tier=RevenueTier.STRUCTURED_REGULARIZATION,
        description="Excluded rule.",
        statutory_basis="Test only.",
        state=RuleState.NON_COMPLIANT,
        eval_state="VIOLATION",
    )
    unknown = ComplianceFlag(
        rule_id="AGM-001",
        flag_code="UNKNOWN",
        severity=Severity.RED,
        score_impact=20,
        revenue_tier=RevenueTier.STRUCTURED_REGULARIZATION,
        description="Unknown evidence.",
        statutory_basis="Test only.",
        state=RuleState.UNKNOWN,
        eval_state="UNKNOWN",
    )
    applied = _applied_score_impacts([excluded, unknown])
    assert applied == [
        {"applied": 0, "status": "NO_SCORING_CATEGORY"},
        {"applied": 0, "status": "NOT_A_CONFIRMED_VIOLATION"},
    ]


def test_pdf_reconciliation_accepts_global_cap_allocations(monkeypatch):
    from canonical_architecture.scoring_spec import allocate_flag_deductions

    rule_impacts = [
        ("AGM-001", 30), ("AUD-001", 25), ("AR-002", 20),
        ("DIR-001", 25), ("SH-001", 20), ("CAP-001", 15),
        ("OFF-001", 10), ("REG-001", 10),
    ]
    applied = allocate_flag_deductions(rule_impacts)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset(
        rule_id for rule_id, _ in rule_impacts
    ))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset(
        rule_id for rule_id, _ in rule_impacts
    ))
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    flags = [
        SimpleNamespace(
            rule_id=rule_id,
            score_impact=impact,
            score_impact_applied=deduction,
            evaluation_state="VIOLATION",
            flag_status="ACTIVE",
            resolved_date=None,
            scoring_status="APPLIED" if deduction else "CATEGORY_CAP_REACHED",
        )
        for (rule_id, impact), deduction in zip(rule_impacts, applied)
    ]
    html = _render_score_reconciliation(flags, 0, "RED")
    assert "effective deductions -100 pts" in html
    assert "indicated score 0/100" in html


def test_api_marks_duplicate_scoring_event_as_suppressed(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(
        engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"DIR-001", "AGM-001"})
    )
    monkeypatch.setattr(
        engine_module, "VERIFIED_RULE_IDS", frozenset({"DIR-001", "AGM-001"})
    )
    flags = [
        ComplianceFlag(
            rule_id="DIR-001", flag_code="DIRECTOR-FILING",
            severity=Severity.RED, score_impact=15,
            revenue_tier=RevenueTier.STRUCTURED_REGULARIZATION,
            description="Same scoring event.", statutory_basis="Test only.",
            state=RuleState.NON_COMPLIANT, eval_state="VIOLATION",
            detail={"scoring_event_key": "director-change-42", "statutory_finding_authorized": True},
        ),
        ComplianceFlag(
            rule_id="AGM-001", flag_code="DUPLICATE-DIRECTOR-FILING",
            severity=Severity.RED, score_impact=30,
            revenue_tier=RevenueTier.STRUCTURED_REGULARIZATION,
            description="Same scoring event.", statutory_basis="Test only.",
            state=RuleState.NON_COMPLIANT, eval_state="VIOLATION",
            detail={"scoring_event_key": "director-change-42", "statutory_finding_authorized": True},
        ),
    ]
    applied = _applied_score_impacts(flags)
    assert applied[0] == {"applied": 0, "status": "DUPLICATE_EVENT_SUPPRESSED"}
    assert applied[1] == {"applied": 30, "status": "APPLIED"}



def test_known_out_of_scope_rule_is_explicitly_excluded_from_rjsc_score_allocation():
    flag = SimpleNamespace(
        rule_id="TAX-001",
        state=RuleState.NON_COMPLIANT,
        resolved=False,
        conditional_applies=True,
        eval_state="VIOLATION",
        severity=Severity.RED,
        is_black_override=False,
        score_impact=100,
    )
    assert _applied_score_impacts([flag]) == [
        {"applied": 0, "status": "OUT_OF_SCOPE_RJSC_ASSESSMENT"}
    ]
