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


def test_incomplete_persisted_approval_snapshot_withholds_score_even_if_switch_open(
    monkeypatch,
):
    import app.rule_engine.engine as engine_module

    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASE_FORCE_OFF", False)
    monkeypatch.setattr(engine_module, "legal_score_is_released", lambda _company: True)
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

    required = engine_module.PRODUCT_SCORING_RULE_IDS.intersection(
        engine_module.RJSC_IN_SCOPE_RULE_IDS
    )
    assert required
    company = CompanyProfile(
        company_id="all-rule-approval-test",
        company_name="Synthetic approval snapshot test company",
    )
    company.legal_proposition_registry = {rule_id: object() for rule_id in required}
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

    required = sorted(
        engine_module.PRODUCT_SCORING_RULE_IDS.intersection(
            engine_module.RJSC_IN_SCOPE_RULE_IDS
        )
    )
    company = CompanyProfile(
        company_id="incomplete-approval-test",
        company_name="Synthetic incomplete approval test company",
    )
    company.legal_proposition_registry = {rule_id: object() for rule_id in required}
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
    assert output.score_breakdown.override_reason == "COMPANY_TYPE_OUT_OF_SCOPE"\n\n
def test_release_requires_explicit_persisted_register_flags_and_force_on(monkeypatch):
    import app.rule_engine.engine as engine_module

    company = CompanyProfile(
        company_id="register-flags-test",
        company_name="Synthetic release-register test company",
    )
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASE_FORCE_OFF", False)
    # Missing register flags default to closed.
    assert engine_module.legal_score_is_released(company) is False
    company.legal_release_authorized = True
    assert engine_module.legal_score_is_released(company) is False
    company.scoring_release_authorized = True
    # Empty/unreadable proposition snapshot still blocks release.
    assert engine_module.legal_score_is_released(company) is False
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASE_FORCE_OFF", True)
    assert engine_module.legal_score_is_released(company) is False


def test_environment_switch_cannot_authorize_release(monkeypatch):
    import app.rule_engine.engine as engine_module

    company = CompanyProfile(
        company_id="env-cannot-authorize-test",
        company_name="Synthetic environment-switch test company",
        legal_release_authorized=True,
        scoring_release_authorized=True,
    )
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASE_FORCE_OFF", False)
    assert engine_module.legal_score_is_released(company) is False

