"""Regression tests for event-date versioned AGM notice deadlines."""

from datetime import date

from app.rule_engine.deadlines import (
    DeadlineDefinition,
    deadline_due_date_for_rule,
    get_deadline_definition,
    use_deadline_registry,
)
from app.rule_engine.engine import CompanyProfile, NLCRuleEngine


def _notice_version(
    *,
    effective_from: date,
    effective_to: date | None,
    days: int,
    source_url: str,
) -> DeadlineDefinition:
    # Synthetic test fixtures exercise date selection only. They do not
    # authenticate or release either legal version.
    return DeadlineDefinition(
        rule_id="AGM-003",
        form="AGM_NOTICE",
        anchor_event="agm_date",
        deadline_days=days,
        statutory_section="Section 85(1)(a), Companies Act 1994 (Bangladesh)",
        source_url=source_url,
        scope="RJSC_PRIVATE_LTD",
        definition_version=f"section85-notice-{days}-days",
        enabled=True,
        source_sha256="a" * 64,
        deadline_unit="DAY",
        deadline_value=days,
        deadline_direction="BEFORE_EVENT",
        counting_convention="CLEAR_DAYS",
        exclude_trigger_day=True,
        effective_from=effective_from,
        effective_to=effective_to,
    )


def test_agm003_selects_fourteen_day_version_before_2020_amendment():
    old = _notice_version(
        effective_from=date(1994, 12, 1),
        effective_to=date(2020, 11, 25),
        days=14,
        source_url="https://bdlaws.minlaw.gov.bd/act-print-788.html",
    )
    current = _notice_version(
        effective_from=date(2020, 11, 26),
        effective_to=None,
        days=21,
        source_url="https://bdlaws.minlaw.gov.bd/act-print-1353.html",
    )
    with use_deadline_registry((old, current)):
        selected = get_deadline_definition("AGM-003", date(2020, 11, 25))
        assert selected is old
        assert selected.deadline_value == 14
        assert deadline_due_date_for_rule(
            "AGM-003", date(2020, 11, 25)
        ) == date(2020, 11, 10)


def test_agm003_selects_twenty_one_day_version_from_2020_amendment_date():
    old = _notice_version(
        effective_from=date(1994, 12, 1),
        effective_to=date(2020, 11, 25),
        days=14,
        source_url="https://bdlaws.minlaw.gov.bd/act-print-788.html",
    )
    current = _notice_version(
        effective_from=date(2020, 11, 26),
        effective_to=None,
        days=21,
        source_url="https://bdlaws.minlaw.gov.bd/act-print-1353.html",
    )
    with use_deadline_registry((old, current)):
        selected = get_deadline_definition("AGM-003", date(2020, 11, 26))
        assert selected is current
        assert selected.deadline_value == 21
        assert deadline_due_date_for_rule(
            "AGM-003", date(2020, 11, 26)
        ) == date(2020, 11, 4)


def test_agm003_overlapping_historical_versions_are_not_guessed():
    first = _notice_version(
        effective_from=date(1994, 12, 1),
        effective_to=None,
        days=14,
        source_url="https://bdlaws.minlaw.gov.bd/act-print-788.html",
    )
    second = _notice_version(
        effective_from=date(2020, 11, 26),
        effective_to=None,
        days=21,
        source_url="https://bdlaws.minlaw.gov.bd/act-print-1353.html",
    )
    with use_deadline_registry((first, second)):
        assert get_deadline_definition("AGM-003", date(2021, 1, 1)) is None
        assert deadline_due_date_for_rule("AGM-003", date(2021, 1, 1)) is None


def test_agm_notice_defect_is_review_only_until_counsel_approval():
    definition = _notice_version(
        effective_from=date(2020, 11, 26),
        effective_to=None,
        days=21,
        source_url="https://example.invalid/test-only-notice",
    )
    engine = NLCRuleEngine(today=date(2026, 5, 15))
    engine._catalogue_binding_required = False
    company = CompanyProfile(
        company_id="agm-short-notice-review",
        company_name="AGM short notice review test",
        agm_scheduled_date=date(2026, 5, 31),
        notice_sent_date=date(2026, 5, 14),
        short_notice_consent_obtained=False,
        short_notice_consent_verified=True,
        short_notice_consent_evidence_ref="evidence://test/verified-no-consent",
        verified_fact_keys=frozenset({
            "agm_scheduled_date",
            "notice_sent_date",
            "short_notice_consent_obtained",
        }),
        verified_fact_context={
            key: {
                "document_id": "agm-notice-pack-2026",
                "source_reference": "RJSC-AGM-2026-01",
            }
            for key in (
                "agm_scheduled_date",
                "notice_sent_date",
                "short_notice_consent_obtained",
            )
        },
    )
    with use_deadline_registry((definition,)):
        engine._run_agm_rules(company)

    flag = next(flag for flag in engine._flags if flag.rule_id == "AGM-003")
    assert flag.flag_code == "AGM_NOTICE_DEFECTIVE"
    assert flag.state.value == "REQUIRES_LAWYER_JUDGMENT"
    assert flag.eval_state == "REQUIRES_LAWYER_JUDGMENT"
    assert flag.severity.value == "NOT_EVALUATED"
    assert flag.score_impact == 0


def test_agm_notice_checks_verified_facts_without_court_order():
    definition = _notice_version(
        effective_from=date(2020, 11, 26),
        effective_to=None,
        days=21,
        source_url="https://example.invalid/test-only-notice",
    )
    engine = NLCRuleEngine(today=date(2026, 5, 15))
    engine._catalogue_binding_required = False
    company = CompanyProfile(
        company_id="agm-without-order",
        company_name="AGM notice test",
        agm_scheduled_date=date(2026, 5, 31),
        notice_sent_date=date(2026, 5, 14),
        short_notice_consent_obtained=True,
        short_notice_consent_verified=True,
        short_notice_consent_evidence_ref="evidence://test/consent",
    )
    with use_deadline_registry((definition,)):
        engine._run_agm_rules(company)

    notice_flags = [flag for flag in engine._flags if flag.rule_id == "AGM-003"]
    assert [flag.flag_code for flag in notice_flags] == ["AGM_NOTICE_DATES_REQUIRES_VERIFICATION"]
    assert notice_flags[0].eval_state == "UNKNOWN"
    assert notice_flags[0].score_impact == 0
