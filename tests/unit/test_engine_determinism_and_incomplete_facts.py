from datetime import date

from app.rule_engine.engine import (
    CompanyProfile,
    ComplianceFlag,
    DirectorChange,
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
        statutory_basis="Section 115(2)",
        state=RuleState.UNKNOWN,
        eval_state="UNKNOWN",
    )


def test_engine_binds_default_finding_date_to_injected_evaluation_date():
    evaluation_date = date(2026, 12, 12)
    engine = NLCRuleEngine(today=evaluation_date)
    engine._catalogue_binding_required = False
    flag = _flag()

    engine._add_flag(flag)

    assert flag.triggered_date == evaluation_date


def test_explicit_finding_date_is_preserved():
    evaluation_date = date(2026, 12, 12)
    explicit_date = date(2026, 11, 30)
    engine = NLCRuleEngine(today=evaluation_date)
    engine._catalogue_binding_required = False
    flag = _flag()
    flag.triggered_date = explicit_date

    engine._add_flag(flag)

    assert flag.triggered_date == explicit_date


def test_missing_director_appointment_date_emits_only_indeterminate_finding():
    evaluation_date = date(2026, 12, 12)
    engine = NLCRuleEngine(today=evaluation_date)
    engine._catalogue_binding_required = False
    company = CompanyProfile(
        company_id="fixture-company",
        company_name="Fixture Private Limited",
        director_changes=[
            DirectorChange(
                director_id="fixture-director",
                event_type="appointment",
                event_date=None,
                form_filed=False,
                form_filed_verified=True,
                form_filed_evidence_ref="fixture-registry-query",
            )
        ],
    )

    engine._run_director_rules(company)

    assert len(engine._flags) == 1
    finding = engine._flags[0]
    assert finding.rule_id == "DIR-001"
    assert finding.state == RuleState.UNKNOWN
    assert finding.eval_state == "UNKNOWN"
    assert finding.severity == Severity.NOT_EVALUATED
    assert finding.score_impact == 0
    assert finding.triggered_date == evaluation_date
