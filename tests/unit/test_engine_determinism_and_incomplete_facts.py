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


def test_present_but_unverified_director_event_date_stays_indeterminate():
    evaluation_date = date(2026, 1, 20)
    engine = NLCRuleEngine(today=evaluation_date)
    engine._catalogue_binding_required = False
    company = CompanyProfile(
        company_id="fixture-company",
        company_name="Fixture Private Limited",
        director_changes=[
            DirectorChange(
                director_id="fixture-director",
                event_type="appointment",
                event_date=date(2026, 1, 1),
                event_date_verified=False,
                event_date_evidence_ref=None,
                form_filed=False,
                form_filed_verified=True,
                form_filed_evidence_ref="fixture-rjsc-response",
            )
        ],
    )

    engine._run_director_rules(company)

    assert len(engine._flags) == 1
    finding = engine._flags[0]
    assert finding.rule_id == "DIR-001"
    assert finding.state == RuleState.UNKNOWN
    assert finding.eval_state == "UNKNOWN"
    assert finding.score_impact == 0


def test_verified_appointment_and_cessation_dates_use_separate_rule_ids():
    from app.rule_engine.deadlines import (
        DeadlineDefinition,
        configure_deadline_registry,
    )

    def definition(rule_id, anchor):
        return DeadlineDefinition(
            rule_id=rule_id,
            form="FORM_XII",
            anchor_event=anchor,
            deadline_days=14,
            statutory_section="Section 115(2)",
            source_url="https://bdlaws.minlaw.gov.bd/act-788.html",
            scope="RJSC_PRIVATE_LTD",
            definition_version="unit-fixture-only",
            enabled=True,
            source_sha256="d" * 64,
        )

    original = [
        definition("DIR-001", "director_appointment_date"),
        definition("DIR-002", "director_cessation_date"),
    ]
    configure_deadline_registry(original)
    try:
        engine = NLCRuleEngine(today=date(2026, 1, 20))
        engine._catalogue_binding_required = False
        company = CompanyProfile(
            company_id="fixture-company",
            company_name="Fixture Private Limited",
            director_changes=[
                DirectorChange(
                    director_id="appointed-director",
                    event_type="appointment",
                    event_date=date(2026, 1, 1),
                    event_date_verified=True,
                    event_date_evidence_ref="appointment-resolution",
                    form_filed=False,
                    form_filed_verified=True,
                    form_filed_evidence_ref="rjsc-search-appointment",
                ),
                DirectorChange(
                    director_id="ceased-director",
                    event_type="resignation",
                    event_date=date(2026, 1, 1),
                    event_date_verified=True,
                    event_date_evidence_ref="resignation-resolution",
                    form_filed=False,
                    form_filed_verified=True,
                    form_filed_evidence_ref="rjsc-search-cessation",
                ),
            ],
        )

        engine._run_director_rules(company)

        definitive = [
            item for item in engine._flags
            if item.state == RuleState.NON_COMPLIANT
            and item.eval_state == "VIOLATION"
        ]
        assert {item.rule_id for item in definitive} == {"DIR-001", "DIR-002"}
        assert all(item.score_impact > 0 for item in definitive)
    finally:
        configure_deadline_registry(())
