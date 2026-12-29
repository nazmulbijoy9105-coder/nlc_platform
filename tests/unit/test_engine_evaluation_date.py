from datetime import date

from app.rule_engine.engine import (
    ComplianceFlag,
    NLCRuleEngine,
    RevenueTier,
    RuleState,
    Severity,
)


def _flag():
    return ComplianceFlag(
        rule_id="DIR-001",
        flag_code="TEST",
        severity=Severity.NOT_EVALUATED,
        score_impact=0,
        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
        description="test",
        statutory_basis="Companies Act 1994, section 115(2)",
        state=RuleState.UNKNOWN,
        eval_state="UNKNOWN",
    )


def test_engine_binds_default_finding_date_to_injected_evaluation_date():
    evaluation_date = date(2026, 12, 19)
    engine = NLCRuleEngine(today=evaluation_date)
    engine._catalogue_binding_required = False
    flag = _flag()

    engine._add_flag(flag)

    assert flag.triggered_date == evaluation_date


def test_engine_binds_explicit_finding_date_to_injected_evaluation_date():
    evaluation_date = date(2026, 12, 19)
    explicit_date = date(2026, 12, 1)
    engine = NLCRuleEngine(today=evaluation_date)
    engine._catalogue_binding_required = False
    flag = _flag()
    flag.triggered_date = explicit_date

    engine._add_flag(flag)

    # _add_flag intentionally normalizes all finding timestamps to the
    # deterministic evaluation date, including caller-supplied values.
    assert flag.triggered_date == evaluation_date
