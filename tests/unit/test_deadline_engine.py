import asyncio
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.rule_engine.deadlines import (
    DeadlineDefinition,
    DeadlineStatus,
    active_deadline_table_hash,
    configure_deadline_registry,
    deadline_due_date,
    deadline_due_date_for_rule,
    deadline_table_hash,
    evaluate,
    get_deadline_definition,
    use_deadline_registry,
    validate_deadline_registry,
)

ROOT = Path(__file__).resolve().parents[2]


def row(days: int = 21, *, enabled: bool = True, scope: str = "RJSC_ONLY"):
    return DeadlineDefinition(
        rule_id="CAP-002",
        form="FORM_XVIII",
        anchor_event="charge_creation_date",
        deadline_days=days,
        statutory_section="Section 159(1)",
        source_url="https://bdlaws.minlaw.gov.bd/act-788.html",
        scope=scope,
        definition_version="candidate-1",
        enabled=enabled,
        exclude_trigger_day=True,
        source_sha256="a" * 64,
    )


@pytest.mark.parametrize("days", [14, 15, 21, 28, 30, 60, 90])
def test_deadline_boundary_is_inclusive_and_next_day_is_late(days):
    definition = row(days)
    event = date(2026, 1, 1)
    from datetime import timedelta
    due = event + timedelta(days=days)
    assert evaluate("CAP-002", event, due, definitions=[definition]) == DeadlineStatus.COMPLIANT
    assert evaluate("CAP-002", event, due + timedelta(days=1), definitions=[definition]) == DeadlineStatus.VIOLATION


def test_missing_filing_is_not_automatically_a_violation():
    assert evaluate(
        "CAP-002", date(2026, 1, 1), None,
        definitions=[row()], evaluation_timestamp=date(2026, 2, 1),
    ) == DeadlineStatus.INSUFFICIENT_DATA


def test_verified_nonfiling_after_due_date_is_violation():
    assert evaluate(
        "CAP-002", date(2026, 1, 1), None,
        definitions=[row()], evaluation_timestamp=date(2026, 1, 23),
        filing_absence_verified=True,
    ) == DeadlineStatus.VIOLATION


def test_dhaka_calendar_date_changes_the_deadline_result_from_utc_date():
    # Dhaka sees an event on 2 January and a filing on 23 January: exactly
    # 21 calendar days, so it is compliant. UTC-date arithmetic would instead
    # see 1 January to 23 January (22 days) and incorrectly report a violation.
    event = datetime(2026, 1, 1, 18, 0, tzinfo=timezone.utc)
    filed = datetime(2026, 1, 23, 1, 0, tzinfo=timezone.utc)
    assert evaluate("CAP-002", event, filed, definitions=[row()]) == DeadlineStatus.COMPLIANT


def test_missing_definition_and_disabled_definition_fail_closed():
    assert evaluate("CAP-002", date(2026, 1, 1), date(2026, 1, 2), definitions=[]) == DeadlineStatus.INSUFFICIENT_DATA
    assert evaluate("CAP-002", date(2026, 1, 1), date(2026, 1, 2), definitions=[row(enabled=False)]) == DeadlineStatus.INSUFFICIENT_DATA


def test_registry_completeness_requires_a_row_but_allows_disabled_until_counsel_release():
    with pytest.raises(RuntimeError, match="missing"):
        validate_deadline_registry([], in_scope_deadline_rule_ids=["CAP-002"])
    validate_deadline_registry([row(enabled=False)], in_scope_deadline_rule_ids=["CAP-002"])


def test_deadline_hash_is_order_independent_and_content_sensitive():
    first = row(21)
    second = DeadlineDefinition(
        rule_id="DIR-001", form="FORM_XII", anchor_event="director_appointment_date",
        deadline_days=14, statutory_section="Section 115",
        source_url="https://bdlaws.minlaw.gov.bd/act-788.html",
        scope="DISABLED", definition_version="candidate-1",
    )
    assert deadline_table_hash([first, second]) == deadline_table_hash([second, first])
    assert deadline_table_hash([first]) != deadline_table_hash([row(22)])


@pytest.mark.asyncio
async def test_deadline_registry_bindings_are_isolated_between_tasks():
    event = date(2026, 1, 1)
    filed = event + timedelta(days=22)
    startup, first, second = row(30), row(21), row(28)
    configure_deadline_registry((startup,))

    async def read_snapshot(definition, expected_status):
        with use_deadline_registry((definition,)):
            await asyncio.sleep(0)  # Both contexts are bound before either reads.
            assert get_deadline_definition("CAP-002") == definition
            assert get_deadline_definition("CAP-002", event) == definition
            assert deadline_due_date_for_rule("CAP-002", event) == deadline_due_date(
                definition, event,
            )
            assert evaluate("CAP-002", event, filed) == expected_status
            assert active_deadline_table_hash() == deadline_table_hash((definition,))
            with pytest.raises(RuntimeError, match="reset the binding"):
                with use_deadline_registry(()):
                    assert get_deadline_definition("CAP-002") is None
                    assert evaluate("CAP-002", event, filed, definitions=(startup,)) == (
                        DeadlineStatus.COMPLIANT
                    )
                    raise RuntimeError("reset the binding")
            assert get_deadline_definition("CAP-002", event) == definition
        assert get_deadline_definition("CAP-002", event) == startup

    await asyncio.gather(
        read_snapshot(first, DeadlineStatus.VIOLATION),
        read_snapshot(second, DeadlineStatus.COMPLIANT),
    )
    assert active_deadline_table_hash() == deadline_table_hash((startup,))



def test_randomized_deadline_property_for_event_dates_and_all_supported_periods():
    import random
    from datetime import timedelta

    rng = random.Random(20261211)
    base = date(1995, 1, 1)
    for days in (14, 15, 21, 28, 30, 60, 90):
        definition = row(days)
        for _ in range(100):
            event = base + timedelta(days=rng.randrange(0, 12000))
            on_time = event + timedelta(days=days)
            late = on_time + timedelta(days=1)
            assert evaluate("CAP-002", event, on_time, definitions=[definition]) == DeadlineStatus.COMPLIANT
            assert evaluate("CAP-002", event, late, definitions=[definition]) == DeadlineStatus.VIOLATION


def test_unresolved_deadline_days_remain_insufficient_data():
    unresolved = DeadlineDefinition(
        rule_id="CAP-002",
        form="FORM_XVIII",
        anchor_event="charge_creation_date",
        deadline_days=None,
        statutory_section="Section 159(1)",
        source_url="https://bdlaws.minlaw.gov.bd/act-788.html",
        scope="RJSC_ONLY",
        definition_version="unresolved",
        enabled=False,
    )
    assert evaluate(
        "CAP-002", date(2026, 1, 1), date(2026, 1, 2),
        definitions=[unresolved],
    ) == DeadlineStatus.INSUFFICIENT_DATA



def test_enabled_deadline_requires_primary_source_hash():
    with pytest.raises(ValueError, match="source SHA-256"):
        DeadlineDefinition(
            rule_id="CAP-002",
            form="FORM_XVIII",
            anchor_event="charge_creation_date",
            deadline_days=21,
            statutory_section="Section 159(1)",
            source_url="https://bdlaws.minlaw.gov.bd/act-788.html",
            scope="RJSC_ONLY",
            definition_version="candidate-1",
            enabled=True,
            exclude_trigger_day=True,
        )


def test_calendar_month_deadline_handles_month_end_without_day_approximation():
    definition = DeadlineDefinition(
        rule_id="AGM-001", form="AGM_RECORD", anchor_event="incorporation_date",
        deadline_days=None, statutory_section="Section 81(1)",
        source_url="https://bdlaws.minlaw.gov.bd/act-788.html",
        scope="RJSC_PRIVATE_LTD", definition_version="candidate-months",
        enabled=True, source_sha256="b" * 64,
        exclude_trigger_day=True,
        deadline_unit="MONTH", deadline_value=18,
    )
    assert deadline_due_date(definition, date(2026, 8, 31)) == date(2028, 2, 29)


def test_pre_event_deadline_uses_negative_measurement_direction():
    definition = DeadlineDefinition(
        rule_id="AGM-003", form="NOTICE", anchor_event="agm_date",
        deadline_days=21, statutory_section="Section 84",
        source_url="https://bdlaws.minlaw.gov.bd/act-788.html",
        scope="RJSC_PRIVATE_LTD", definition_version="candidate-before-event",
        enabled=True, source_sha256="c" * 64,
        exclude_trigger_day=True,
        deadline_direction="BEFORE_EVENT", counting_convention="CLEAR_DAYS",
    )
    agm_date = date(2026, 2, 1)
    assert deadline_due_date(definition, agm_date) == date(2026, 1, 10)
    assert evaluate("AGM-003", agm_date, date(2026, 1, 10), definitions=[definition]) == DeadlineStatus.COMPLIANT
    assert evaluate("AGM-003", agm_date, date(2026, 1, 11), definitions=[definition]) == DeadlineStatus.VIOLATION


def test_partial_and_disabled_deadline_scopes_never_evaluate():
    partial = DeadlineDefinition(
        rule_id="ACC-003", form="INTERNAL", anchor_event="none",
        deadline_days=30, statutory_section="Part V",
        source_url="https://bdlaws.minlaw.gov.bd/act-788.html",
        scope="PARTIAL", definition_version="partial", enabled=False,
    )
    disabled = DeadlineDefinition(
        rule_id="BSEC-001", form="NONE", anchor_event="none",
        deadline_days=30, statutory_section="BSEC",
        source_url="https://sec.gov.bd", scope="DISABLED",
        definition_version="disabled", enabled=False,
    )
    event = date(2026, 1, 1)
    filed = date(2026, 1, 2)
    assert evaluate("ACC-003", event, filed, definitions=[partial]) == DeadlineStatus.INSUFFICIENT_DATA
    assert evaluate("BSEC-001", event, filed, definitions=[disabled]) == DeadlineStatus.INSUFFICIENT_DATA


def test_deadline_table_hash_binds_direction_and_holiday_payload():
    base = row()
    before = replace(base, deadline_direction="BEFORE_EVENT")
    holiday = replace(base, holiday_data_hash="e" * 64)
    assert deadline_table_hash([base]) != deadline_table_hash([before])
    assert deadline_table_hash([base]) != deadline_table_hash([holiday])


def test_deadline_rejects_unsupported_adjustment():
    with pytest.raises(ValueError, match="^unsupported deadline adjustment: NEXT_BUSINESS_DAY$"):
        replace(row(), adjustment="NEXT_BUSINESS_DAY")


def test_enabled_business_day_adjustment_requires_cited_calendar():
    with pytest.raises(ValueError, match="complete, date-bounded, cited holiday calendar"):
        replace(row(), adjustment="FOLLOWING")


def rule_definition(rule_id: str, days: int, form: str, anchor: str, direction: str = "AFTER_EVENT"):
    return DeadlineDefinition(
        rule_id=rule_id,
        form=form,
        anchor_event=anchor,
        deadline_days=days,
        statutory_section="Candidate statutory provision pending counsel confirmation",
        source_url="https://bdlaws.minlaw.gov.bd/act-788.html",
        scope="RJSC_PRIVATE_LTD",
        definition_version="tracker-vector-candidate",
        enabled=True,
        source_sha256="f" * 64,
        exclude_trigger_day=True,
        deadline_direction=direction,
    )


@pytest.mark.parametrize(
    "rule_id,days,form,anchor,filed_on_time,filed_late",
    [
        ("DIR-001", 14, "Form XII", "appointment_date", date(2026, 1, 15), date(2026, 1, 16)),
        ("STR-001", 15, "Form VIII", "meeting_date", date(2026, 1, 16), date(2026, 1, 17)),
        ("AR-001", 21, "Schedule X", "agm_date", date(2026, 1, 22), date(2026, 1, 23)),
        ("OFF-001", 28, "Form VI", "change_date", date(2026, 1, 29), date(2026, 1, 30)),
        ("DIR-007", 30, "Form IX", "appointment_date", date(2026, 1, 31), date(2026, 2, 1)),
        ("SH-001", 60, "Form XV", "allotment_date", date(2026, 3, 2), date(2026, 3, 3)),
        ("SH-003", 15, "Form IV", "capital_increase_date", date(2026, 1, 16), date(2026, 1, 17)),
        ("CAP-002", 21, "Form XVIII", "charge_creation_date", date(2026, 1, 22), date(2026, 1, 23)),
        ("CHG-001", 21, "Form XXVIII", "satisfaction_date", date(2026, 1, 22), date(2026, 1, 23)),
    ],
)
def test_rule_specific_tracker_boundary_vectors(rule_id, days, form, anchor, filed_on_time, filed_late):
    definition = rule_definition(rule_id, days, form, anchor)
    event = date(2026, 1, 1)
    assert evaluate(rule_id, event, filed_on_time, definitions=[definition]) == DeadlineStatus.COMPLIANT
    assert evaluate(rule_id, event, filed_late, definitions=[definition]) == DeadlineStatus.VIOLATION


def test_calendar_day_count_does_not_silently_shift_weekends():
    definition = rule_definition("DIR-001", 14, "Form XII", "appointment_date")
    event = date(2026, 1, 2)  # Friday
    assert deadline_due_date(definition, event) == date(2026, 1, 16)


def test_future_event_or_filing_date_is_insufficient_data():
    definition = row(14)
    evaluated_on = date(2026, 1, 10)
    assert evaluate(
        "CAP-002", date(2026, 1, 11), date(2026, 1, 12),
        definitions=[definition], evaluation_timestamp=evaluated_on,
    ) == DeadlineStatus.INSUFFICIENT_DATA
    assert evaluate(
        "CAP-002", date(2026, 1, 1), date(2026, 1, 11),
        definitions=[definition], evaluation_timestamp=evaluated_on,
    ) == DeadlineStatus.INSUFFICIENT_DATA


def test_aud001_anchor_is_selected_from_persisted_definition_not_assumed():
    from app.rule_engine.deadlines import (
        configure_deadline_registry,
        get_deadline_definition,
        deadline_due_date_for_rule,
    )

    definition = DeadlineDefinition(
        rule_id="AUD-001", form="Form 23B",
        anchor_event="appointment_info_received_date",
        deadline_days=None, statutory_section="Section 210",
        source_url="https://bdlaws.minlaw.gov.bd/act-788.html",
        scope="RJSC_PRIVATE_LTD", definition_version="aud001-anchor-candidate",
        enabled=True, source_sha256="9" * 64,
        exclude_trigger_day=True,
        deadline_unit="MONTH", deadline_value=1,
    )
    configure_deadline_registry([definition])
    try:
        assert get_deadline_definition("AUD-001").anchor_event == "appointment_info_received_date"
        assert deadline_due_date_for_rule("AUD-001", date(2026, 1, 31)) == date(2026, 2, 28)
    finally:
        configure_deadline_registry([])


def test_future_scheduled_event_is_valid_for_pre_event_notice_deadline():
    definition = DeadlineDefinition(
        rule_id="AGM-003", form="Notice", anchor_event="agm_scheduled_date",
        deadline_days=21, statutory_section="Section 84",
        source_url="https://bdlaws.minlaw.gov.bd/act-788.html",
        scope="RJSC_PRIVATE_LTD", definition_version="scheduled-event",
        enabled=True, source_sha256="8" * 64,
        exclude_trigger_day=True,
        deadline_direction="BEFORE_EVENT", counting_convention="CLEAR_DAYS",
    )
    assert evaluate(
        "AGM-003", date(2026, 2, 1), date(2026, 1, 10),
        definitions=[definition], evaluation_timestamp=date(2026, 1, 10),
    ) == DeadlineStatus.COMPLIANT


@pytest.mark.parametrize(
    "rule_id,days,form,anchor",
    [
        ("DIR-002", 14, "Form XII", "director_cessation_date"),
        ("DIR-003", 14, "Form XII", "director_appointment_date"),
        ("DIR-004", 14, "Form XII", "director_cessation_date"),
        ("INC-003", 14, "Form XII", "director_appointment_date"),
        ("STR-002", 15, "Form VIII", "meeting_date"),
        ("STR-003", 15, "Form VIII", "meeting_date"),
        ("CAP-004", 15, "Form VIII", "meeting_date"),
        ("AR-002", 21, "Schedule X", "relevant_agm_date"),
        ("AR-003", 21, "Schedule X", "relevant_agm_date"),
        ("AR-004", 21, "Schedule X", "agm_date"),
        ("ACC-001", 30, "Balance Sheet", "agm_date"),
        ("ACC-002", 30, "Profit & Loss Account", "agm_date"),
    ],
)
def test_remaining_tracker_rule_day_periods_have_distinct_rule_rows(rule_id, days, form, anchor):
    definition = rule_definition(rule_id, days, form, anchor)
    event = date(2026, 1, 1)
    due = event + timedelta(days=days)
    assert evaluate(rule_id, event, due, definitions=[definition]) == DeadlineStatus.COMPLIANT
    assert evaluate(rule_id, event, due + timedelta(days=1), definitions=[definition]) == DeadlineStatus.VIOLATION


def test_agm_notice_tracker_rules_are_21_clear_days_before_agm():
    for rule_id in ("AGM-003", "AGM-004"):
        definition = DeadlineDefinition(
            rule_id=rule_id, form="Notice", anchor_event="agm_date",
            deadline_days=21, statutory_section="Section 84",
            source_url="https://bdlaws.minlaw.gov.bd/act-788.html",
            scope="RJSC_PRIVATE_LTD", definition_version="tracker-clear-day-vector",
            enabled=True, source_sha256="d" * 64,
            exclude_trigger_day=True,
            deadline_direction="BEFORE_EVENT", counting_convention="CLEAR_DAYS",
        )
        agm = date(2026, 2, 1)
        assert deadline_due_date(definition, agm) == date(2026, 1, 10)
        assert evaluate(rule_id, agm, date(2026, 1, 10), definitions=[definition]) == DeadlineStatus.COMPLIANT
        assert evaluate(rule_id, agm, date(2026, 1, 11), definitions=[definition]) == DeadlineStatus.VIOLATION


def test_agm_001_eighteen_calendar_months_is_not_a_day_default():
    definition = DeadlineDefinition(
        rule_id="AGM-001", form="AGM record", anchor_event="incorporation_date",
        deadline_days=None, statutory_section="Section 81(1)",
        source_url="https://bdlaws.minlaw.gov.bd/act-788.html",
        scope="RJSC_PRIVATE_LTD", definition_version="agm-18-month-vector",
        enabled=True, source_sha256="e" * 64,
        exclude_trigger_day=True,
        deadline_unit="MONTH", deadline_value=18,
    )
    incorporation = date(2026, 8, 31)
    due = date(2028, 2, 29)
    assert deadline_due_date(definition, incorporation) == due
    assert evaluate("AGM-001", incorporation, due, definitions=[definition]) == DeadlineStatus.COMPLIANT
    assert evaluate("AGM-001", incorporation, date(2028, 3, 1), definitions=[definition]) == DeadlineStatus.VIOLATION


def _scenario_definition(
    rule_id: str,
    form: str,
    anchor_event: str,
    days: int | None,
    section: str,
    *,
    scope: str = "RJSC_PRIVATE_LTD",
    enabled: bool = True,
    unit: str = "DAY",
    value: int | None = None,
    direction: str = "AFTER_EVENT",
    convention: str = "CALENDAR_DAYS",
):
    return DeadlineDefinition(
        rule_id=rule_id,
        form=form,
        anchor_event=anchor_event,
        deadline_days=days,
        statutory_section=section,
        source_url="https://bdlaws.minlaw.gov.bd/act-788.html",
        scope=scope,
        definition_version="scenario-fixture-not-legal-approval",
        enabled=enabled,
        source_sha256=("f" * 64) if enabled else None,
        exclude_trigger_day=True if enabled else None,
        deadline_unit=unit,
        deadline_value=value,
        deadline_direction=direction,
        counting_convention=convention,
    )


@pytest.mark.parametrize(
    ("rule_id", "form", "anchor", "days", "section", "due"),
    [
        ("DIR-001", "FORM_XII", "director_appointment_date", 14, "Section 115(2)", date(2026, 1, 15)),
        ("DIR-002", "FORM_XII", "director_cessation_date", 14, "Section 115(2)", date(2026, 1, 15)),
        ("STR-001", "FORM_VIII", "resolution_meeting_date", 15, "Section 88(1)", date(2026, 1, 16)),
        ("AR-001", "SCHEDULE_X", "agm_date", 21, "Section 36", date(2026, 1, 22)),
        ("CAP-002", "FORM_XVIII", "charge_creation_date", 21, "Section 159(1)", date(2026, 1, 22)),
        ("CHG-001", "FORM_XXVIII", "charge_satisfaction_date", 21, "Section 172(1)", date(2026, 1, 22)),
        ("OFF-001", "FORM_VI", "registered_office_change_date", 28, "Section 77", date(2026, 1, 29)),
        ("SH-001", "FORM_XV", "share_allotment_date", 60, "Section 151", date(2026, 3, 2)),
    ],
)
def test_companies_act_scenario_deadline_boundaries(rule_id, form, anchor, days, section, due):
    definition = _scenario_definition(rule_id, form, anchor, days, section)
    event = date(2026, 1, 1)
    assert evaluate(rule_id, event, due, definitions=[definition]) == DeadlineStatus.COMPLIANT
    assert evaluate(rule_id, event, due + timedelta(days=1), definitions=[definition]) == DeadlineStatus.VIOLATION
    assert definition.form == form
    assert definition.anchor_event == anchor
    assert definition.statutory_section == section


def test_director_fourteen_day_count_excludes_the_event_day():
    definition = _scenario_definition(
        "DIR-001", "FORM_XII", "director_appointment_date", 14, "Section 115(2)"
    )
    event = date(2026, 1, 1)
    # Jan 2 is day 1; Jan 15 is day 14. The tracker example that treats
    # Jan 14 as the last day is one day shorter than its stated convention.
    assert evaluate("DIR-001", event, date(2026, 1, 14), definitions=[definition]) == DeadlineStatus.COMPLIANT
    assert evaluate("DIR-001", event, date(2026, 1, 15), definitions=[definition]) == DeadlineStatus.COMPLIANT
    assert evaluate("DIR-001", event, date(2026, 1, 16), definitions=[definition]) == DeadlineStatus.VIOLATION


def test_creation_and_satisfaction_are_distinct_charge_anchors():
    creation = date(2026, 1, 1)
    satisfaction = date(2026, 3, 1)
    cap = _scenario_definition(
        "CAP-002", "FORM_XVIII", "charge_creation_date", 21, "Section 159(1)"
    )
    chg = _scenario_definition(
        "CHG-001", "FORM_XXVIII", "charge_satisfaction_date", 21, "Section 172(1)"
    )
    assert evaluate("CAP-002", creation, date(2026, 1, 22), definitions=[cap]) == DeadlineStatus.COMPLIANT
    assert evaluate("CHG-001", satisfaction, date(2026, 3, 22), definitions=[chg]) == DeadlineStatus.COMPLIANT
    assert cap.anchor_event != chg.anchor_event


def test_aud001_receipt_anchor_conflict_stays_unresolved_without_counsel_row():
    candidate = _scenario_definition(
        "AUD-001", "FORM_23B", "appointment_info_received_date", 30,
        "Section 210(2)", enabled=False,
    )
    assert evaluate(
        "AUD-001", date(2026, 1, 1), date(2026, 1, 20),
        definitions=[candidate],
    ) == DeadlineStatus.INSUFFICIENT_DATA


def test_partial_ninety_day_share_certificate_candidate_is_not_scored():
    candidate = _scenario_definition(
        "SH-002", "INTERNAL_SHARE_CERTIFICATE_REGISTER", "share_allotment_date",
        90, "Section 149", scope="PARTIAL", enabled=False,
    )
    assert evaluate(
        "SH-002", date(2026, 1, 1), date(2026, 3, 1),
        definitions=[candidate],
    ) == DeadlineStatus.INSUFFICIENT_DATA


def test_annual_agm_rule_without_resolved_dual_period_definition_is_not_compliant():
    # AGM-002 has both a calendar-year duty and the maximum inter-AGM interval.
    # A missing/ambiguous definition cannot be converted into a positive result.
    assert evaluate(
        "AGM-002", date(2025, 6, 1), date(2026, 6, 1), definitions=[]
    ) == DeadlineStatus.INSUFFICIENT_DATA


def test_no_deadline_rule_is_prohibited_from_deadline_evaluation():
    with pytest.raises(ValueError, match="no-deadline"):
        evaluate("MEM-001", date(2026, 1, 1), date(2026, 1, 2), definitions=[])


@pytest.mark.parametrize(
    ("event", "filed", "evaluation"),
    [
        (None, date(2026, 1, 10), date(2026, 2, 1)),
        (date(2026, 2, 1), None, date(2026, 1, 15)),
        (date(2026, 1, 1), date(2026, 1, 20), date(2026, 1, 15)),
        (date(2026, 1, 1), date(2025, 12, 31), date(2026, 2, 1)),
    ],
)
def test_incomplete_future_or_contradictory_facts_never_become_compliant(event, filed, evaluation):
    definition = _scenario_definition(
        "CAP-002", "FORM_XVIII", "charge_creation_date", 21, "Section 159(1)"
    )
    assert evaluate(
        "CAP-002", event, filed, definitions=[definition],
        evaluation_timestamp=evaluation,
    ) == DeadlineStatus.INSUFFICIENT_DATA



def test_historical_event_selects_the_definition_effective_on_its_event_date():
    old = replace(
        row(21), effective_from=date(2025, 1, 1),
        effective_to=date(2026, 1, 10), definition_version="old-version",
    )
    new = replace(
        row(10), effective_from=date(2026, 1, 11),
        definition_version="new-version",
    )
    assert evaluate(
        "CAP-002", date(2026, 1, 5), date(2026, 1, 26),
        definitions=[old, new],
    ) == DeadlineStatus.COMPLIANT
    assert evaluate(
        "CAP-002", date(2026, 1, 12), date(2026, 1, 26),
        definitions=[old, new],
    ) == DeadlineStatus.VIOLATION


def test_definition_and_source_effective_to_dates_are_inclusive():
    definition = replace(
        row(21), effective_from=date(2026, 1, 1),
        effective_to=date(2026, 1, 10),
        source_effective_from=date(2025, 1, 1),
        source_effective_to=date(2026, 1, 10),
    )
    assert evaluate(
        "CAP-002", date(2026, 1, 10), date(2026, 1, 31),
        definitions=[definition],
    ) == DeadlineStatus.COMPLIANT
    assert evaluate(
        "CAP-002", date(2026, 1, 11), date(2026, 2, 1),
        definitions=[definition],
    ) == DeadlineStatus.INSUFFICIENT_DATA


def test_same_event_versions_fail_closed_only_on_shared_inclusive_boundary():
    old = replace(
        row(2), event_type="OTHER", effective_from=date(2026, 1, 1),
        source_effective_to=date(2026, 1, 10), definition_version="synthetic-old",
    )
    new = replace(
        row(3), event_type="OTHER", effective_from=date(2026, 1, 10),
        definition_version="synthetic-new",
    )
    with use_deadline_registry((old, new)):
        assert deadline_due_date_for_rule("CAP-002", date(2026, 1, 9), event_type="OTHER") == date(2026, 1, 11)
        assert deadline_due_date_for_rule("CAP-002", date(2026, 1, 10), event_type="OTHER") is None
        assert deadline_due_date_for_rule("CAP-002", date(2026, 1, 11), event_type="OTHER") == date(2026, 1, 14)


def test_multiple_event_definitions_are_selected_by_explicit_event_type():
    appointment = replace(row(14), event_type="APPOINTMENT", definition_version="appointment")
    cessation = replace(row(21), event_type="CESSATION", definition_version="cessation")
    event = date(2026, 1, 1)
    filed = date(2026, 1, 20)
    assert evaluate(
        "CAP-002", event, filed, definitions=[appointment, cessation],
        event_type="APPOINTMENT",
    ) == DeadlineStatus.VIOLATION
    assert evaluate(
        "CAP-002", event, filed, definitions=[appointment, cessation],
        event_type="CESSATION",
    ) == DeadlineStatus.COMPLIANT
    assert evaluate(
        "CAP-002", event, filed, definitions=[appointment, cessation],
    ) == DeadlineStatus.INSUFFICIENT_DATA


def test_registry_allows_distinct_event_definitions_but_rejects_duplicate_identity():
    appointment = replace(row(), event_type="APPOINTMENT", definition_version="appointment")
    cessation = replace(row(), event_type="CESSATION", definition_version="cessation")
    validate_deadline_registry(
        [appointment, cessation], in_scope_deadline_rule_ids=["CAP-002"],
        require_complete=False,
    )
    with pytest.raises(RuntimeError, match="duplicate_definition_identities"):
        validate_deadline_registry(
            [appointment, appointment], in_scope_deadline_rule_ids=["CAP-002"],
            require_complete=False,
        )



def test_following_adjustment_uses_explicit_weekends_and_cited_holidays():
    definition = DeadlineDefinition(
        rule_id="CAP-002", form="FORM_XVIII", anchor_event="charge_creation_date",
        deadline_days=1, statutory_section="Section 159(1)",
        source_url="https://bdlaws.minlaw.gov.bd/act-788.html",
        scope="RJSC_ONLY", definition_version="business-day-calendar",
        enabled=True, source_sha256="a" * 64, exclude_trigger_day=True, adjustment="FOLLOWING",
        holiday_calendar_version="BD-RJSC-2026-v1",
        holiday_source_citation="Published Bangladesh holiday calendar, version v1",
        holiday_calendar_complete=True,
        holiday_calendar_start=date(2026, 1, 1),
        holiday_calendar_end=date(2026, 12, 31),
        holiday_dates=frozenset({date(2026, 1, 4)}),
        holiday_dates_present=True, weekend_days=frozenset({4, 5}),
    )
    # 2 January is Friday, 3 January Saturday, and 4 January is a cited holiday.
    assert deadline_due_date(definition, date(2026, 1, 1)) == date(2026, 1, 5)


@pytest.mark.parametrize(
    ("exclude_trigger_day", "due_date"),
    [(False, date(2026, 1, 1)), (True, date(2026, 1, 2))],
)
def test_trigger_day_counting_changes_the_calendar_day_filing_boundary(exclude_trigger_day, due_date):
    definition = replace(row(1), exclude_trigger_day=exclude_trigger_day)
    event = date(2026, 1, 1)
    assert deadline_due_date(definition, event) == due_date
    assert evaluate("CAP-002", event, due_date, definitions=[definition]) == DeadlineStatus.COMPLIANT
    assert evaluate(
        "CAP-002", event, due_date + timedelta(days=1), definitions=[definition],
    ) == DeadlineStatus.VIOLATION


def test_enabled_deadline_requires_explicit_trigger_day_convention():
    with pytest.raises(ValueError, match="explicit trigger-day convention"):
        replace(row(), exclude_trigger_day=None)


def test_clear_day_deadline_must_exclude_the_trigger_day():
    with pytest.raises(ValueError, match="CLEAR_DAYS"):
        replace(
            row(),
            deadline_direction="BEFORE_EVENT",
            counting_convention="CLEAR_DAYS",
            exclude_trigger_day=False,
        )


def test_holiday_adjusted_deadline_requires_complete_date_bounded_calendar():
    with pytest.raises(ValueError, match="complete, date-bounded, cited holiday calendar"):
        replace(
            row(),
            adjustment="FOLLOWING",
            holiday_calendar_version="BD-2026-v1",
            holiday_source_citation="Official holiday calendar",
            holiday_dates=frozenset({date(2026, 1, 1)}),
            holiday_dates_present=True,
            weekend_days=frozenset({4, 5}),
        )


def test_holiday_adjustment_fails_when_due_date_is_outside_calendar_coverage():
    definition = replace(
        row(1),
        adjustment="FOLLOWING",
        holiday_calendar_version="BD-2026-v1",
        holiday_source_citation="Official holiday calendar",
        holiday_calendar_complete=True,
        holiday_calendar_start=date(2026, 1, 1),
        holiday_calendar_end=date(2026, 12, 31),
        holiday_dates=frozenset({date(2026, 1, 1)}),
        holiday_dates_present=True,
        weekend_days=frozenset({4, 5}),
    )
    assert evaluate(
        "CAP-002", date(2026, 12, 31), date(2027, 1, 1),
        definitions=[definition],
    ) == DeadlineStatus.INSUFFICIENT_DATA


def test_no_deadline_rule_rows_are_rejected_by_registry_validation():
    no_deadline = DeadlineDefinition(
        rule_id="MEM-001",
        form="NONE",
        anchor_event="none",
        deadline_days=None,
        statutory_section="No deadline rule",
        source_url="https://bdlaws.minlaw.gov.bd/act-788.html",
        scope="DISABLED",
        definition_version="no-deadline-candidate",
        enabled=False,
    )
    with pytest.raises(RuntimeError, match="no deadline"):
        validate_deadline_registry(
            [no_deadline],
            in_scope_deadline_rule_ids=["CAP-002"],
            require_complete=False,
        )


def test_acc002_has_no_hard_coded_thirty_day_candidate_deadline():
    source = (ROOT / "app/rule_engine/engine.py").read_text(encoding="utf-8")
    assert 'deadline_due_date_for_rule("ACC-002", trigger_date)' in source
    assert "trigger_date + timedelta(days=30)" not in source
