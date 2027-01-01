"""Synthetic registry regressions for canonical engine deadline event selection."""

import asyncio
from dataclasses import replace
from datetime import date

import pytest

from app.models.enums import CalendarEventType
from app.rule_engine.deadlines import (
    DeadlineDefinition,
    DeadlineStatus,
    evaluate as evaluate_deadline,
    configure_deadline_registry,
    deadline_due_date_for_rule,
    get_deadline_definition,
    use_deadline_registry,
)
from app.rule_engine.engine import CompanyProfile, DirectorChange, NLCRuleEngine


def _definition(rule_id: str, event_type: CalendarEventType, days: int) -> DeadlineDefinition:
    director = rule_id in {"DIR-001", "DIR-002"}
    return DeadlineDefinition(
        rule_id=rule_id,
        event_type=event_type.value,
        form="FORM_XII" if director else "AUDITOR_APPOINTMENT",
        anchor_event={
            "DIR-001": "director_appointment_date",
            "DIR-002": "director_cessation_date",
            "AUD-001": "incorporation_date",
        }[rule_id],
        trigger_fact_key=(
            "director_appointment_or_change_date"
            if director else "incorporation_date"
        ),
        deadline_days=days,
        statutory_section="Synthetic source-linked period",
        source_url="https://example.invalid/test-only-deadline",
        scope="RJSC_PRIVATE_LTD",
        definition_version=f"synthetic-{event_type}-{days}",
        enabled=True,
        source_sha256="a" * 64,
        exclude_trigger_day=True,
        effective_from=date(2025, 1, 1),
    )


@pytest.mark.parametrize(
    ("rule_id", "change_type"), [("DIR-001", "appointment"), ("DIR-002", "resignation")]
)
@pytest.mark.parametrize("match_count", [0, 1, 2])
def test_form_xii_filters_registered_event_type_and_rejects_ambiguity(rule_id, change_type, match_count):
    matching = _definition(rule_id, CalendarEventType.FORM_XII, 14)
    unrelated = _definition(rule_id, CalendarEventType.OTHER, 60)
    candidate = replace(matching, deadline_days=21, definition_version="synthetic-overlap")
    engine = NLCRuleEngine(today=date(2026, 2, 1))
    engine._catalogue_binding_required = False
    company = CompanyProfile(
        company_id="synthetic-director-company",
        company_name="Synthetic director company",
        director_changes=[DirectorChange(
            director_id="synthetic-director",
            event_type=change_type,
            event_date=date(2026, 1, 1),
            event_date_verified=True,
            event_date_evidence_ref="evidence://test/director-event",
            form_filed=False,
            form_filed_verified=True,
            form_filed_evidence_ref="evidence://test/register-check",
        )],
    )

    with use_deadline_registry((unrelated, *(matching, candidate)[:match_count])):
        engine._run_director_rules(company)

    [flag] = [flag for flag in engine._flags if flag.rule_id == rule_id]
    if match_count == 1:
        assert flag.eval_state == "VIOLATION"
        assert flag.detail["deadline"] == "2026-01-15"
        assert flag.detail["delay"] == 17
        assert flag.detail["deadline_period_value"] == 14
        assert flag.detail["anchor_event"] == matching.anchor_event
    else:
        assert flag.flag_code == "DIRECTOR_FORM_XII_DEADLINE_NOT_EVALUATED"
        assert flag.detail["deadline_status"] == "INSUFFICIENT_DATA"
        assert flag.eval_state == "UNKNOWN"
        assert flag.score_impact == 0


@pytest.mark.parametrize(
    ("event_type", "rule_id"),
    [
        ("appointment", "DIR-001"),
        ("resignation", "DIR-002"),
        ("removal", "DIR-002"),
        ("death", "DIR-002"),
        ("other", "DIR-001"),
    ],
)
@pytest.mark.parametrize(
    ("has_event_date", "has_filing_status", "flag_code"),
    [
        (False, True, "DIRECTOR_EVENT_DATE_INSUFFICIENT_DATA"),
        (True, False, "DIRECTOR_FORM_XII_STATUS_UNKNOWN"),
        (True, True, "DIRECTOR_FORM_XII_DEADLINE_NOT_EVALUATED"),
    ],
)
def test_form_xii_unknown_outcomes_keep_the_event_rule_id(
    event_type, rule_id, has_event_date, has_filing_status, flag_code
):
    engine = NLCRuleEngine(today=date(2026, 2, 1))
    engine._catalogue_binding_required = False
    company = CompanyProfile(
        company_id="synthetic-director-company",
        company_name="Synthetic director company",
        director_changes=[
            DirectorChange(
                director_id="synthetic-director",
                event_type=event_type,
                event_date=date(2026, 1, 1) if has_event_date else None,
                event_date_verified=has_event_date,
                event_date_evidence_ref="evidence://test/director-event" if has_event_date else None,
                form_filed=False if has_filing_status else None,
                form_filed_verified=has_filing_status,
                form_filed_evidence_ref="evidence://test/register-check" if has_filing_status else None,
            ),
        ],
    )

    with use_deadline_registry(()):
        engine._run_director_rules(company)

    flags = [flag for flag in engine._flags if flag.rule_id in {"DIR-001", "DIR-002"}]
    if event_type == "other" and not has_event_date:
        assert not flags
    else:
        [flag] = flags
        assert flag.rule_id == rule_id
        assert flag.flag_code == flag_code
        assert flag.eval_state == "UNKNOWN"
        assert flag.score_impact == 0


def test_auditor_anchor_lookup_uses_event_type_before_the_date_is_known():
    appointment = _definition("AUD-001", CalendarEventType.AUDITOR_APPOINTMENT, 14)
    unrelated = replace(
        _definition("AUD-001", CalendarEventType.OTHER, 60),
        anchor_event="appointment_info_received_date",
    )
    engine = NLCRuleEngine(today=date(2026, 2, 1))
    engine._catalogue_binding_required = False
    company = CompanyProfile(
        company_id="synthetic-auditor-company",
        company_name="Synthetic auditor company",
        incorporation_date=date(2026, 1, 1),
        first_auditor_appointed=True,
        first_auditor_appointment_date=date(2026, 1, 20),
        verified_fact_keys=frozenset({
            "incorporation_date",
            "first_auditor_appointed",
            "first_auditor_appointment_date",
        }),
        verified_fact_context={
            "incorporation_date": {
                "document_id": "synthetic-incorporation-certificate",
                "source_reference": "synthetic://incorporation-certificate",
            },
            "first_auditor_appointed": {
                "document_id": "synthetic-auditor-appointment",
                "source_reference": "synthetic://auditor-appointment",
            },
            "first_auditor_appointment_date": {
                "document_id": "synthetic-auditor-appointment",
                "source_reference": "synthetic://auditor-appointment",
            },
        },
    )

    with use_deadline_registry((unrelated, appointment)):
        engine._run_auditor_rules(company)

    [flag] = [flag for flag in engine._flags if flag.rule_id == "AUD-001"]
    assert flag.flag_code == "FIRST_AUDITOR_APPOINTED_LATE"
    assert flag.statutory_basis == appointment.statutory_section
    assert flag.detail["anchor_event"] == "incorporation_date"
    assert flag.detail["deadline_date"] == "2026-01-15"
    assert flag.detail["delay_days"] == 5


def test_verified_absent_consent_with_unresolved_deadline_is_not_evaluated():
    engine = NLCRuleEngine(today=date(2026, 2, 1))
    engine._catalogue_binding_required = False
    company = CompanyProfile(
        company_id="synthetic-director-company",
        company_name="Synthetic director company",
        director_changes=[DirectorChange(
            director_id="synthetic-director",
            event_type="appointment",
            event_date=date(2026, 1, 1),
            event_date_verified=True,
            event_date_evidence_ref="evidence://test/appointment",
            consent_filed=False,
            consent_verified=True,
            consent_evidence_ref="evidence://test/consent-register",
        )],
    )

    with use_deadline_registry(()):
        engine._run_director_rules(company)

    [flag] = [flag for flag in engine._flags if flag.rule_id == "DIR-007"]
    assert flag.flag_code == "DIRECTOR_CONSENT_LEGAL_BASIS_UNRESOLVED"
    assert flag.eval_state == "UNKNOWN"
    assert flag.score_impact == 0


def test_historical_definitions_with_same_anchor_allow_anchor_discovery():
    first = _definition("AUD-001", CalendarEventType.AUDITOR_APPOINTMENT, 14)
    second = replace(
        first,
        effective_from=date(2026, 1, 1),
        definition_version="synthetic-2026",
        deadline_days=21,
    )
    with use_deadline_registry((first, second)):
        discovered = get_deadline_definition(
            "AUD-001", event_type=CalendarEventType.AUDITOR_APPOINTMENT
        )
    assert discovered is not None
    assert discovered.anchor_event == "incorporation_date"


def test_form_23b_receipt_anchor_cannot_be_evaluated_as_aud001():
    appointment = replace(
        _definition("AUD-001", CalendarEventType.AUDITOR_APPOINTMENT, 30),
        anchor_event="appointment_info_received_date",
        form="Form 23B",
        statutory_section="Section 210(2)",
    )
    engine = NLCRuleEngine(today=date(2026, 2, 1))
    engine._catalogue_binding_required = False
    company = CompanyProfile(
        company_id="synthetic-auditor-company",
        company_name="Synthetic auditor company",
        incorporation_date=date(2026, 1, 1),
        first_auditor_appointed=True,
        first_auditor_appointment_date=date(2026, 1, 20),
        auditor_appointment_info_received_date=date(2026, 1, 10),
        verified_fact_keys=frozenset({
            "incorporation_date",
            "first_auditor_appointed",
            "first_auditor_appointment_date",
            "auditor_appointment_info_received_date",
        }),
        verified_fact_context={
            "incorporation_date": {
                "document_id": "synthetic-incorporation-certificate",
                "source_reference": "synthetic://incorporation-certificate",
            },
            "first_auditor_appointed": {
                "document_id": "synthetic-auditor-appointment",
                "source_reference": "synthetic://auditor-appointment",
            },
            "first_auditor_appointment_date": {
                "document_id": "synthetic-auditor-appointment",
                "source_reference": "synthetic://auditor-appointment",
            },
            "auditor_appointment_info_received_date": {
                "document_id": "synthetic-auditor-intimation",
                "source_reference": "synthetic://auditor-intimation-received",
            },
        },
    )

    with use_deadline_registry((appointment,)):
        engine._run_auditor_rules(company)

    flags = [flag for flag in engine._flags if flag.rule_id == "AUD-001"]
    mismatch_flags = [
        flag for flag in flags
        if flag.flag_code == "AUDITOR_DEADLINE_ANCHOR_MISMATCH"
    ]
    assert len(mismatch_flags) == 1
    assert mismatch_flags[0].eval_state == "UNKNOWN"
    assert all(flag.eval_state == "UNKNOWN" for flag in flags)
    assert all(flag.score_impact == 0 for flag in flags)


@pytest.mark.parametrize(
    ("form", "statutory_section"),
    [("Form 23B", "Section 210(6)"), ("AUDITOR_APPOINTMENT", "Section 210(2)")],
)
def test_form_23b_proposition_cannot_be_disguised_with_incorporation_anchor(
    form, statutory_section
):
    definition = replace(
        _definition("AUD-001", CalendarEventType.AUDITOR_APPOINTMENT, 30),
        anchor_event="incorporation_date",
        form=form,
        statutory_section=statutory_section,
    )
    engine = NLCRuleEngine(today=date(2026, 2, 1))
    engine._catalogue_binding_required = False
    company = CompanyProfile(
        company_id="synthetic-auditor-company",
        company_name="Synthetic auditor company",
        incorporation_date=date(2026, 1, 1),
        first_auditor_appointed=True,
        first_auditor_appointment_date=date(2026, 1, 20),
        verified_fact_keys=frozenset({
            "incorporation_date",
            "first_auditor_appointed",
            "first_auditor_appointment_date",
        }),
        verified_fact_context={
            "incorporation_date": {
                "document_id": "synthetic-incorporation-certificate",
                "source_reference": "synthetic://incorporation-certificate",
            },
            "first_auditor_appointed": {
                "document_id": "synthetic-auditor-appointment",
                "source_reference": "synthetic://auditor-appointment",
            },
            "first_auditor_appointment_date": {
                "document_id": "synthetic-auditor-appointment",
                "source_reference": "synthetic://auditor-appointment",
            },
        },
    )

    with use_deadline_registry((definition,)):
        engine._run_auditor_rules(company)

    flags = [flag for flag in engine._flags if flag.rule_id == "AUD-001"]
    [flag] = flags
    assert flag.flag_code == "AUDITOR_DEADLINE_PROPOSITION_MISMATCH"
    assert flag.eval_state == "UNKNOWN"
    assert flag.score_impact == 0


def test_deadline_computation_requires_the_exact_approved_trigger_fact_key():
    definition = replace(
        _definition("DIR-001", CalendarEventType.FORM_XII, 14),
        trigger_fact_key="director_appointment_or_change_date",
    )
    event_date = date(2026, 1, 1)

    with use_deadline_registry((definition,)):
        assert deadline_due_date_for_rule(
            "DIR-001",
            event_date,
            event_type=CalendarEventType.FORM_XII,
            trigger_fact_key="director_appointment_or_change_date",
        ) is not None
        assert deadline_due_date_for_rule(
            "DIR-001",
            event_date,
            event_type=CalendarEventType.FORM_XII,
            trigger_fact_key="director_appointment_date",
        ) is None
        assert deadline_due_date_for_rule(
            "DIR-001",
            event_date,
            event_type=CalendarEventType.FORM_XII,
        ) is None




def test_concurrent_deadline_registry_loads_keep_context_local_snapshots():
    async def due_date_for(period_days):
        definition = replace(
            _definition("AUD-001", CalendarEventType.AUDITOR_APPOINTMENT, period_days),
            trigger_fact_key="incorporation_date",
        )
        configure_deadline_registry((definition,))
        await asyncio.sleep(0)
        return deadline_due_date_for_rule(
            "AUD-001",
            date(2026, 1, 1),
            event_type=CalendarEventType.AUDITOR_APPOINTMENT,
            trigger_fact_key="incorporation_date",
        )

    async def run():
        return await asyncio.gather(due_date_for(30), due_date_for(45))

    first, second = asyncio.run(run())
    assert first == date(2026, 1, 31)
    assert second == date(2026, 2, 15)



def test_evaluator_returns_insufficient_data_for_mismatched_trigger_even_with_verified_absence():
    definition = _definition("AUD-001", CalendarEventType.AUDITOR_APPOINTMENT, 30)
    with use_deadline_registry((definition,)):
        status = evaluate_deadline(
            "AUD-001",
            date(2026, 1, 1),
            None,
            evaluation_timestamp=date(2026, 3, 1),
            filing_absence_verified=True,
            event_type=CalendarEventType.AUDITOR_APPOINTMENT,
            trigger_fact_key="appointment_info_received_date",
        )
    assert status == DeadlineStatus.INSUFFICIENT_DATA


def test_acc002_computes_only_from_verified_agm_fact_and_stays_unknown_without_rjsc_filing_evidence():
    definition = DeadlineDefinition(
        rule_id="ACC-002",
        event_type=CalendarEventType.FINANCIAL_STATEMENTS.value,
        form="Financial statements",
        anchor_event="agm_date",
        trigger_fact_key="agm_date",
        deadline_days=30,
        statutory_section="Section 190(1)",
        source_url="https://example.invalid/test-only-section-190",
        scope="RJSC_PRIVATE_LTD",
        definition_version="synthetic-acc002-30-days",
        enabled=True,
        source_sha256="c" * 64,
        effective_from=date(1994, 12, 1),
    )
    engine = NLCRuleEngine(today=date(2026, 2, 15))
    company = CompanyProfile(
        company_id="synthetic-acc002-company",
        company_name="Synthetic ACC-002 Company",
        financial_statements_filed=False,
        last_agm_date=date(2026, 1, 1),
        agm_history_verified=True,
        agm_history_evidence_ref="evidence://agm/history",
        agm_history_verified_at=date(2026, 1, 2),
        agm_history_verified_by="independent-reviewer",
    )

    with use_deadline_registry((definition,)):
        engine._run_accounts_rules(company)

    [flag] = [x for x in engine._flags if x.rule_id == "ACC-002"]
    assert flag.flag_code == "FINANCIAL_STATEMENTS_FILING_REQUIRES_VERIFICATION"
    assert flag.eval_state == "UNKNOWN"
    assert flag.score_impact == 0
    assert flag.detail["trigger_fact_key"] == "agm_date"
    assert flag.detail["agm_date"] == "2026-01-01"
    assert flag.detail["statutory_deadline"] == "2026-01-31"
    assert flag.detail["filing_status_verification"] == "UNVERIFIED_PROFILE_ASSERTION"


def test_verified_first_annual_list_status_uses_agm_anchored_schedule_x_deadline():
    definition = DeadlineDefinition(
        rule_id="AR-001",
        event_type=CalendarEventType.FIRST_ANNUAL_LIST.value,
        form="Schedule X",
        anchor_event="agm_date",
        trigger_fact_key="agm_date",
        deadline_days=21,
        statutory_section="Section 36",
        source_url="https://example.invalid/test-only-schedule-x",
        scope="RJSC_PRIVATE_LTD",
        definition_version="synthetic-schedule-x-21-days",
        enabled=True,
        source_sha256="b" * 64,
        effective_from=date(1994, 12, 1),
    )
    engine = NLCRuleEngine(today=date(2026, 1, 1))
    engine._catalogue_binding_required = False
    company = CompanyProfile(
        company_id="synthetic-schedule-x-company",
        company_name="Synthetic Schedule X Company",
        incorporation_date=date(2024, 1, 1),
        has_share_capital=True,
        agm_count=1,
        first_agm_date=date(2025, 12, 1),
        first_agm_date_verified=True,
        first_agm_date_evidence_ref="evidence://rjsc/agm-minutes",
        first_agm_date_verified_at=date(2025, 12, 2),
        first_agm_date_verified_by="independent-reviewer",
        first_annual_list_filed=False,
        first_annual_list_status_verified=True,
        first_annual_list_status_evidence_ref="evidence://rjsc/first-annual-list-status",
        first_annual_list_status_verified_at=date(2025, 12, 30),
        first_annual_list_status_verified_by="independent-reviewer",
        verified_fact_keys=frozenset({"has_share_capital", "first_agm_date"}),
        verified_fact_context={
            "has_share_capital": {
                "source_reference": "evidence://rjsc/incorporation-certificate",
                "verification_status": "VERIFIED",
                "verified_by": "independent-reviewer",
                "verified_at": "2024-01-01T00:00:00+06:00",
            }
        },
    )

    with use_deadline_registry((definition,)):
        engine._run_annual_return_rules(company)

    [flag] = [
        flag for flag in engine._flags
        if flag.rule_id == "AR-001" and flag.flag_code == "ANNUAL_RETURN_DEFAULT"
    ]
    assert flag.eval_state == "VIOLATION"
    assert flag.detail["statutory_deadline"] == "2025-12-22"
    assert flag.detail["delay_days"] == 10
    assert flag.detail["form"] == "Schedule X"


def test_subsequent_agm_uses_verified_first_agm_when_last_agm_is_not_recorded():
    definition = DeadlineDefinition(
        rule_id="AGM-002",
        event_type=CalendarEventType.SUBSEQUENT_AGM.value,
        form="AGM",
        anchor_event="first_agm_date",
        trigger_fact_key="first_agm_date",
        deadline_days=None,
        deadline_unit="MONTHS",
        deadline_value=15,
        statutory_section="Section 81(1)",
        source_url="https://example.invalid/test-only-agm",
        scope="RJSC_PRIVATE_LTD",
        definition_version="synthetic-subsequent-agm-15-months",
        enabled=True,
        source_sha256="d" * 64,
        effective_from=date(1994, 12, 1),
    )
    engine = NLCRuleEngine(today=date(2026, 2, 1))
    company = CompanyProfile(
        company_id="synthetic-agm-company",
        company_name="Synthetic AGM Company",
        agm_count=1,
        first_agm_date=date(2026, 1, 1),
        first_agm_date_verified=True,
        first_agm_date_evidence_ref="evidence://agm/first-minutes",
        first_agm_date_verified_at=date(2026, 1, 2),
        first_agm_date_verified_by="independent-reviewer",
        verified_fact_keys=frozenset({"first_agm_date"}),
    )
    with use_deadline_registry((definition,)):
        components = engine._subsequent_agm_deadline_components(company)
    assert components is not None
    assert components[0] == date(2027, 4, 1)


def test_unverified_incorporation_date_cannot_drive_agm_default_years():
    engine = NLCRuleEngine(today=date(2026, 2, 1))
    company = CompanyProfile(
        company_id="synthetic-unverified-incorporation",
        company_name="Synthetic Company",
        agm_count=0,
        agm_history_verified=True,
        agm_history_evidence_ref="evidence://agm/history",
        agm_history_verified_at=date(2026, 1, 1),
        agm_history_verified_by="independent-reviewer",
        incorporation_date=date(2024, 1, 1),
        verified_fact_keys=frozenset(),
    )
    assert engine._calculate_agm_default_years(company) == 0


def test_acc002_does_not_report_disabled_definition_as_available():
    definition = DeadlineDefinition(
        rule_id="ACC-002",
        event_type=CalendarEventType.FINANCIAL_STATEMENTS.value,
        form="Financial statements",
        anchor_event="agm_date",
        trigger_fact_key="agm_date",
        deadline_days=30,
        statutory_section="Section 190(1)",
        source_url="https://example.invalid/test-only-section-190",
        scope="RJSC_PRIVATE_LTD",
        definition_version="synthetic-disabled-acc002",
        enabled=False,
        source_sha256="e" * 64,
        effective_from=date(1994, 12, 1),
    )
    engine = NLCRuleEngine(today=date(2026, 2, 15))
    company = CompanyProfile(
        company_id="synthetic-disabled-acc002",
        company_name="Synthetic Company",
        financial_statements_filed=False,
        last_agm_date=date(2026, 1, 1),
        agm_history_verified=True,
        agm_history_evidence_ref="evidence://agm/history",
        agm_history_verified_at=date(2026, 1, 2),
        agm_history_verified_by="independent-reviewer",
    )
    with use_deadline_registry((definition,)):
        engine._run_accounts_rules(company)
    [flag] = [x for x in engine._flags if x.rule_id == "ACC-002"]
    assert flag.detail["statutory_deadline"] is None
    assert flag.detail["deadline_definition_available"] is False
