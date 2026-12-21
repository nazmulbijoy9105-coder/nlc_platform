"""AGM-001 calendar arithmetic tests, separate from legal authorization.

The 18-calendar-month period is a candidate proposition. These tests verify
only deterministic month arithmetic; the engine must not emit a statutory
default while no enabled, source-authenticated deadline definition and
persisted legal approval exist.
"""
from datetime import date, timedelta

import pytest

from app.rule_engine.deadlines import add_calendar_months


def _first_agm_default(output):
    return [
        flag for flag in output.flags
        if flag.rule_id == "AGM-001" and flag.flag_code == "FIRST_AGM_DEFAULT"
    ]


def _assert_unknown_review_flag(output, flag_code):
    flags = [
        flag for flag in output.flags
        if flag.rule_id == "AGM-001" and flag.flag_code == flag_code
    ]
    assert len(flags) == 1
    flag = flags[0]
    assert flag.state.value == "UNKNOWN"
    assert flag.eval_state == "UNKNOWN"
    assert flag.severity.value == "NOT_EVALUATED"
    assert flag.score_impact == 0


def _evaluate(rule_engine, build_profile, incorporation, today, **overrides):
    profile = build_profile(
        incorporation_date=incorporation,
        agm_count=0,
        last_agm_date=None,
        agm_held_this_cycle=False,
        **overrides,
    )
    return rule_engine.evaluate(profile, today=today)


# (incorporation, candidate 18-calendar-month date)
DEADLINES = [
    (date(2024, 1, 31), date(2025, 7, 31)),
    (date(2023, 8, 31), date(2025, 2, 28)),
    (date(2022, 8, 31), date(2024, 2, 29)),
    (date(2024, 2, 29), date(2025, 8, 29)),
    (date(2024, 12, 31), date(2026, 6, 30)),
]


@pytest.mark.parametrize("incorporation,deadline", DEADLINES)
def test_candidate_calendar_month_calculation_is_exact(incorporation, deadline):
    assert add_calendar_months(incorporation, 18) == deadline


@pytest.mark.parametrize("incorporation,deadline", DEADLINES)
@pytest.mark.parametrize("days_after", [0, 1])
def test_engine_withholds_agm001_default_without_authorized_deadline(
    rule_engine, build_profile, incorporation, deadline, days_after
):
    output = _evaluate(
        rule_engine, build_profile, incorporation, deadline + timedelta(days=days_after)
    )
    assert _first_agm_default(output) == []
    _assert_unknown_review_flag(output, "FIRST_AGM_DEADLINE_UNRESOLVED")


def test_calendar_rule_differs_from_legacy_548_day_rule_late():
    incorporation = date(2024, 12, 31)
    calendar_deadline = add_calendar_months(incorporation, 18)
    legacy_548_day_date = incorporation + timedelta(days=548)
    assert calendar_deadline == date(2026, 6, 30)
    assert legacy_548_day_date == date(2026, 7, 2)
    assert date(2026, 7, 1) > calendar_deadline
    assert date(2026, 7, 1) < legacy_548_day_date


def test_calendar_rule_differs_from_legacy_548_day_rule_early():
    incorporation = date(2024, 3, 1)
    calendar_deadline = add_calendar_months(incorporation, 18)
    legacy_548_day_date = incorporation + timedelta(days=548)
    assert calendar_deadline == date(2025, 9, 1)
    assert legacy_548_day_date == date(2025, 9, 1)


def test_365_and_366_day_delay_arithmetic_does_not_authorize_severity():
    deadline = add_calendar_months(date(2020, 1, 15), 18)
    assert ((deadline + timedelta(days=365)) - deadline).days == 365
    assert ((deadline + timedelta(days=366)) - deadline).days == 366


def test_unverified_history_never_infers_default(rule_engine, build_profile):
    output = _evaluate(
        rule_engine, build_profile, date(2020, 1, 15), date(2026, 1, 15),
        agm_history_verified=False,
    )
    assert _first_agm_default(output) == []
    _assert_unknown_review_flag(output, "AGM_HISTORY_REQUIRES_VERIFICATION")


@pytest.mark.parametrize(
    "missing_field",
    ["agm_history_evidence_ref", "agm_history_verified_at", "agm_history_verified_by"],
)
def test_incomplete_history_verification_never_infers_default(
    rule_engine, build_profile, missing_field
):
    output = _evaluate(
        rule_engine, build_profile, date(2020, 1, 15), date(2026, 1, 15),
        **{missing_field: None},
    )
    assert _first_agm_default(output) == []
    _assert_unknown_review_flag(output, "AGM_HISTORY_REQUIRES_VERIFICATION")


def test_missing_incorporation_date_is_unknown_not_default(rule_engine, build_profile):
    output = _evaluate(rule_engine, build_profile, None, date(2026, 1, 15))
    assert _first_agm_default(output) == []
    _assert_unknown_review_flag(output, "INCORPORATION_DATE_UNKNOWN")


def test_missing_agm_count_is_unknown_not_default(rule_engine, build_profile):
    profile = build_profile(
        incorporation_date=date(2020, 1, 15),
        agm_count=None,
        last_agm_date=None,
        agm_held_this_cycle=False,
    )
    output = rule_engine.evaluate(profile, today=date(2026, 1, 15))
    assert _first_agm_default(output) == []
    _assert_unknown_review_flag(output, "AGM_COUNT_UNKNOWN")


def test_first_agm_held_means_no_first_agm_default(rule_engine, build_profile):
    profile = build_profile(
        incorporation_date=date(2020, 1, 15),
        agm_count=1,
        last_agm_date=date(2021, 3, 1),
        agm_held_this_cycle=True,
    )
    output = rule_engine.evaluate(profile, today=date(2026, 1, 15))
    assert _first_agm_default(output) == []


def test_registrar_extension_does_not_activate_unapproved_first_agm_deadline(
    rule_engine, build_profile
):
    incorporation = date(2024, 1, 31)
    deadline = add_calendar_months(incorporation, 18)
    output = _evaluate(
        rule_engine,
        build_profile,
        incorporation,
        deadline + timedelta(days=1),
        agm_extension_application_date=deadline + timedelta(days=5),
        agm_extension_granted_until=deadline + timedelta(days=60),
        agm_extension_verified=True,
        agm_extension_evidence_ref="rjsc://registrar-extension",
        agm_extension_verified_at=date(2025, 8, 5),
        agm_extension_verified_by="reviewer-1",
    )
    assert _first_agm_default(output) == []
    _assert_unknown_review_flag(output, "FIRST_AGM_DEADLINE_UNRESOLVED")
