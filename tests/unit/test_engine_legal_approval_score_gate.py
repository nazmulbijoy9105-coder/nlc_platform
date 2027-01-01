from datetime import date

import pytest

from app.rule_engine.engine import (
    CompanyProfile,
    ComplianceFlag,
    NLCRuleEngine,
    RevenueTier,
    RuleState,
    Severity,
)
from canonical_architecture.legal_proposition import (
    AuthorityReference,
    QualifiedLegalProposition,
    TemporalQualification,
)


def _source_backed_proposition(rule_id: str) -> QualifiedLegalProposition:
    """A persisted, independently source-verified proposition for gate tests.

    ``persisted_scoring_approval_snapshot_complete`` runs the real
    ``nlc_rule_has_source`` predicate, so the synthetic registry must hold
    genuinely source-backed propositions (locked snapshot markers, a BD
    primary source and a sourced temporal version), not bare placeholders.
    """
    return QualifiedLegalProposition(
        rule_id=rule_id,
        revision=1,
        schema_version="2026-12",
        proposition_text="Synthetic source-backed proposition for release gating.",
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


def test_incomplete_persisted_approval_snapshot_withholds_score_even_if_switch_open(
    monkeypatch,
):
    import app.rule_engine.engine as engine_module

    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "legal_score_is_released", lambda: True)
    company = CompanyProfile(
        company_id="approval-gate-test",
        company_name="Synthetic approval-gate test company",
    )
    candidate = ComplianceFlag(
        rule_id="AGM-001",
        flag_code="AGM-001",
        severity=Severity.RED,
        score_impact=10,
        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
        description="Synthetic candidate only.",
        statutory_basis="Synthetic test proposition; not Bangladesh law.",
        state=RuleState.UNKNOWN,
        eval_state="UNKNOWN",
        detail={
            "candidate_state": RuleState.NON_COMPLIANT.value,
            "statutory_finding_authorized": False,
            "legal_validation_status": "PENDING_SOURCE_VERIFICATION_AND_OWNER_DISPOSITION",
        },
    )

    result = NLCRuleEngine(today=date(2026, 12, 15))._calculate_score(
        [candidate], company
    )

    assert result.final_score is None
    assert result.raw_total is None
    assert result.risk_band == Severity.NOT_EVALUATED
    assert result.exposure_band is None
    assert result.override_reason == "LEGAL_APPROVAL_SNAPSHOT_INCOMPLETE"


def test_every_in_scope_product_rule_requires_current_persisted_approval(monkeypatch):
    import app.rule_engine.engine as engine_module
    import canonical_architecture.legal_proposition as proposition_module

    monkeypatch.setattr(engine_module, "acceptance_matrix_ready_for_scoring", lambda: True)
    required = engine_module.PRODUCT_SCORING_RULE_IDS.intersection(
        engine_module.RJSC_IN_SCOPE_RULE_IDS
    )
    assert required
    company = CompanyProfile(
        company_id="all-rule-approval-test",
        company_name="Synthetic approval snapshot test company",
    )
    company.legal_proposition_registry = {
        rule_id: _source_backed_proposition(rule_id) for rule_id in required
    }
    company.qualified_legal_reviewer_ids = frozenset({"qualified-reviewer"})
    checked = []

    def approved(rule_id, **kwargs):
        checked.append(rule_id)
        assert kwargs["require_persisted"] is True
        assert kwargs["proposition_registry"] is company.legal_proposition_registry
        return {"authorized": True}

    monkeypatch.setattr(
        proposition_module, "proposition_authorization_status", approved
    )
    assert engine_module.persisted_scoring_approval_snapshot_complete(company) is True
    assert set(checked) == set(required)
    assert len(checked) == len(required)


def test_one_missing_or_expired_persisted_approval_blocks_all_scoring(monkeypatch):
    import app.rule_engine.engine as engine_module
    import canonical_architecture.legal_proposition as proposition_module

    monkeypatch.setattr(engine_module, "acceptance_matrix_ready_for_scoring", lambda: True)
    required = sorted(
        engine_module.PRODUCT_SCORING_RULE_IDS.intersection(
            engine_module.RJSC_IN_SCOPE_RULE_IDS
        )
    )
    company = CompanyProfile(
        company_id="incomplete-approval-test",
        company_name="Synthetic incomplete approval test company",
    )
    company.legal_proposition_registry = {
        rule_id: _source_backed_proposition(rule_id) for rule_id in required
    }
    company.qualified_legal_reviewer_ids = frozenset({"qualified-reviewer"})
    checked = []

    def approved(rule_id, **kwargs):
        checked.append(rule_id)
        return {
            "authorized": rule_id != required[-1],
            "reason": "EXPIRED_OR_MISSING_APPROVAL",
        }

    monkeypatch.setattr(
        proposition_module, "proposition_authorization_status", approved
    )
    assert engine_module.persisted_scoring_approval_snapshot_complete(company) is False
    assert required[-1] in checked


def test_unavailable_or_candidate_only_approval_snapshot_fails_closed():
    import app.rule_engine.engine as engine_module

    company = CompanyProfile(
        company_id="unavailable-approval-test",
        company_name="Synthetic unavailable approval test company",
    )
    assert engine_module.persisted_scoring_approval_snapshot_complete(company) is False
    company.legal_proposition_registry = {}
    company.qualified_legal_reviewer_ids = frozenset({"untrusted"})
    assert engine_module.persisted_scoring_approval_snapshot_complete(company) is False
    company.legal_proposition_registry = {
        rule_id: object()
        for rule_id in engine_module.PRODUCT_SCORING_RULE_IDS.intersection(
            engine_module.RJSC_IN_SCOPE_RULE_IDS
        )
    }
    company.legal_proposition_load_failed = True
    assert engine_module.persisted_scoring_approval_snapshot_complete(company) is False


@pytest.mark.parametrize(
    "state",
    [RuleState.UNKNOWN, RuleState.DISPUTED, RuleState.REQUIRES_LAWYER_JUDGMENT],
)
def test_unknown_disputed_and_lawyer_judgment_states_never_enter_adverse_score(state):
    engine = NLCRuleEngine(today=date(2026, 12, 15))
    flag = ComplianceFlag(
        rule_id="AGM-001",
        flag_code="AGM-001",
        severity=Severity.RED,
        score_impact=25,
        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
        description="Synthetic unresolved legal state.",
        statutory_basis="Synthetic test proposition; not Bangladesh law.",
        state=state,
        eval_state="VIOLATION",
        detail={"statutory_finding_authorized": True},
    )
    assert engine._eligible_scoring_flags([flag]) == []


@pytest.mark.parametrize(
    "company_type",
    ["PUBLIC_LIMITED", "ONE_PERSON", "FOREIGN_BRANCH", "UNKNOWN"],
)
def test_non_private_company_types_are_excluded_from_rjsc_assessment(company_type):
    company = CompanyProfile(
        company_id=f"out-of-scope-{company_type.lower()}",
        company_name="Synthetic non-private company",
        company_type=company_type,
    )
    output = NLCRuleEngine(today=date(2026, 12, 15)).evaluate(company)
    assert output.flags == []
    assert output.rescue_sequence == []
    assert output.rescue_dispositions == []
    assert output.score_breakdown.final_score is None
    assert output.score_breakdown.raw_total is None
    assert output.score_breakdown.risk_band == Severity.NOT_EVALUATED
    assert output.score_breakdown.override_reason == "COMPANY_TYPE_OUT_OF_SCOPE"



def test_15_point_acceptance_matrix_is_a_mandatory_persisted_scoring_precondition(monkeypatch):
    import app.rule_engine.engine as engine_module

    monkeypatch.setattr(engine_module, "acceptance_matrix_ready_for_scoring", lambda: False)
    company = CompanyProfile(
        company_id="acceptance-matrix-block",
        company_name="Synthetic acceptance-matrix block test",
        legal_proposition_registry={"placeholder": object()},
        qualified_legal_reviewer_ids=frozenset({"synthetic-reviewer"}),
    )
    assert engine_module.persisted_scoring_approval_snapshot_complete(company) is False


def test_global_release_switch_cannot_bypass_incomplete_15_point_matrix(monkeypatch):
    import app.rule_engine.engine as engine_module

    required = engine_module.PRODUCT_SCORING_RULE_IDS.intersection(
        engine_module.RJSC_IN_SCOPE_RULE_IDS
    )
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset(required))
    monkeypatch.setattr(engine_module, "acceptance_matrix_ready_for_scoring", lambda: False)
    monkeypatch.setattr(engine_module, "assert_rjsc_scope_parity", lambda registry: None)
    assert engine_module.legal_score_is_released() is False
