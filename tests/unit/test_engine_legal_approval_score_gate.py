from datetime import date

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
