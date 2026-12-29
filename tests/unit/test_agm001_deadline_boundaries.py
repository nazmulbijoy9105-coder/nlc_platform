"""Deterministic boundary tests for AGM-001 (Companies Act 1994 s.81(1), first proviso).

The statutory source and product interpretation remain subject to the
rule-level qualified-practitioner review and product-owner disposition gates.
These tests verify the configured 18-calendar-month calculation, including
end-of-month clamping; they do not certify legal release approval.
"""
from datetime import date, timedelta

import pytest

from app.rule_engine.deadlines import DeadlineDefinition, use_deadline_registry


def _first_agm_definition():
    # Test-only runtime definition: this exercises date arithmetic without
    # claiming that the source is legally authenticated or product-approved.
    return DeadlineDefinition(
        rule_id="AGM-001",
        form="AGM",
        anchor_event="incorporation_date",
        deadline_days=None,
        statutory_section="Section 81(1), Companies Act 1994 (Bangladesh)",
        source_url="https://example.invalid/test-only/companies-act-1994",
        scope="RJSC_PRIVATE_LTD",
        definition_version="TEST_ONLY_AGM001_18_MONTHS",
        enabled=True,
        source_sha256="a" * 64,
        deadline_unit="MONTHS",
        deadline_value=18,
        event_type="FIRST_AGM",
    )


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
    with use_deadline_registry((_first_agm_definition(),)):
        return rule_engine.evaluate(profile, today=today)


# (incorporation, expected deadline)
DEADLINES = [
    (date(2024, 1, 31), date(2025, 7, 31)),    # ordinary
    (date(2023, 8, 31), date(2025, 2, 28)),    # clamp to 28 Feb (non-leap)
    (date(2022, 8, 31), date(2024, 2, 29)),    # clamp to 29 Feb (leap)
    (date(2024, 2, 29), date(2025, 8, 29)),    # incorporated on leap day
    (date(2024, 12, 31), date(2026, 6, 30)),   # clamp to 30 Jun
]


@pytest.mark.parametrize("incorporation,deadline", DEADLINES)
def test_no_default_on_deadline_day(rule_engine, build_profile, incorporation, deadline):
    output = _evaluate(rule_engine, build_profile, incorporation, deadline)
    assert _first_agm_default(output) == []


@pytest.mark.parametrize("incorporation,deadline", DEADLINES)
def test_default_starts_day_after_deadline(rule_engine, build_profile, incorporation, deadline):
    output = _evaluate(
        rule_engine, build_profile, incorporation, deadline + timedelta(days=1)
    )
    flags = _first_agm_default(output)
    assert len(flags) == 1
    detail = flags[0].detail
    assert detail["deadline"] == deadline.isoformat()
    assert detail["delay_days"] == 1
    assert detail["deadline_basis"] == "18_CALENDAR_MONTHS_FROM_INCORPORATION"
    assert detail["statutory_period_months"] == 18


def test_calendar_rule_differs_from_legacy_548_day_rule_late(rule_engine, build_profile):
    # Inc 2024-12-31: calendar deadline 2026-06-30; legacy 548-day date 2026-07-02.
    # On 2026-07-01 the calendar rule has expired; the legacy rule had not.
    output = _evaluate(
        rule_engine, build_profile, date(2024, 12, 31), date(2026, 7, 1)
    )
    assert len(_first_agm_default(output)) == 1


def test_calendar_rule_differs_from_legacy_548_day_rule_early(rule_engine, build_profile):
    # Inc 2024-03-01: calendar deadline 2025-09-01; legacy 548-day trigger fired
    # on 2025-09-01. The calendar rule must NOT flag on 2025-09-01.
    output = _evaluate(
        rule_engine, build_profile, date(2024, 3, 1), date(2025, 9, 1)
    )
    assert _first_agm_default(output) == []


def test_black_threshold_is_365_vs_366_days_late(rule_engine, build_profile):
    incorporation, deadline = date(2020, 1, 15), date(2021, 7, 15)
    red = _first_agm_default(
        _evaluate(
            rule_engine, build_profile, incorporation, deadline + timedelta(days=365)
        )
    )
    black = _first_agm_default(
        _evaluate(
            rule_engine, build_profile, incorporation, deadline + timedelta(days=366)
        )
    )
    assert len(red) == len(black) == 1
    # These pure-engine fixtures have no persisted legal approval snapshot.
    # Preserve the arithmetic candidate for testing, but do not publish it as
    # an adverse statutory finding.
    assert red[0].severity.value == "NOT_EVALUATED"
    assert black[0].severity.value == "NOT_EVALUATED"
    assert red[0].detail["candidate_severity"] == "RED"
    assert black[0].detail["candidate_severity"] == "BLACK"
    assert red[0].state.value == black[0].state.value == "UNKNOWN"


def test_unverified_history_never_infers_default(rule_engine, build_profile):
    output = _evaluate(
        rule_engine, build_profile, date(2020, 1, 15), date(2026, 1, 15),
        agm_history_verified=False,
    )
    assert _first_agm_default(output) == []
    _assert_unknown_review_flag(output, "AGM_HISTORY_REQUIRES_VERIFICATION")


@pytest.mark.parametrize(
    "missing_field",
    [
        "agm_history_evidence_ref",
        "agm_history_verified_at",
        "agm_history_verified_by",
    ],
)
def test_incomplete_history_verification_never_infers_default(
    rule_engine, build_profile, missing_field
):
    output = _evaluate(
        rule_engine,
        build_profile,
        date(2020, 1, 15),
        date(2026, 1, 15),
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


def test_registrar_extension_does_not_extend_first_agm_deadline(rule_engine, build_profile):
    incorporation = date(2024, 1, 31)
    deadline = date(2025, 7, 31)
    output = _evaluate(
        rule_engine, build_profile, incorporation, deadline + timedelta(days=1),
        agm_extension_application_date=deadline + timedelta(days=5),
        agm_extension_granted_until=deadline + timedelta(days=60),
        agm_extension_verified=True,
        agm_extension_evidence_ref="rjsc://registrar-extension",
        agm_extension_verified_at=date(2025, 8, 5),
        agm_extension_verified_by="reviewer-1",
    )
    flags = _first_agm_default(output)
    assert len(flags) == 1
    assert flags[0].detail["deadline"] == deadline.isoformat()


def test_first_agm_proviso_exempts_incorporation_and_following_calendar_year(
    rule_engine, build_profile
):
    output = _evaluate(
        rule_engine, build_profile, date(2025, 11, 15), date(2028, 1, 1),
        agm_count=1,
        agm_dates=[date(2027, 1, 15)],
        first_agm_date=date(2027, 1, 15),
        first_agm_date_verified=True,
        first_agm_date_evidence_ref="agm://first",
        first_agm_date_verified_at=date(2027, 1, 20),
        first_agm_date_verified_by="reviewer-1",
        last_agm_date=date(2027, 1, 15),
        agm_history_verified=True,
        agm_history_evidence_ref="agm://history",
        agm_history_verified_at=date(2028, 1, 1),
        agm_history_verified_by="reviewer-1",
        verified_fact_keys=frozenset({"incorporation_date", "first_agm_date"}),
        agm_held_this_cycle=False,
    )
    assert not any(
        flag.rule_id == "AGM-002" and flag.flag_code == "AGM_CALENDAR_YEAR_DEFAULT"
        for flag in output.flags
    )


def test_calendar_year_limb_detects_gap_even_when_15_month_interval_is_met(
    rule_engine, build_profile
):
    # 30 Nov 2024 -> 15 Jan 2026 is less than 15 months, but no AGM occurred
    # in calendar year 2025. The first-AGM proviso does not exempt 2025.
    output = _evaluate(
        rule_engine, build_profile, date(2023, 5, 30), date(2026, 1, 16),
        agm_count=2,
        agm_dates=[date(2024, 11, 30), date(2026, 1, 15)],
        first_agm_date=date(2024, 11, 30),
        first_agm_date_verified=True,
        first_agm_date_evidence_ref="agm://first",
        first_agm_date_verified_at=date(2024, 12, 1),
        first_agm_date_verified_by="reviewer-1",
        last_agm_date=date(2026, 1, 15),
        agm_history_verified=True,
        agm_history_evidence_ref="agm://history",
        agm_history_verified_at=date(2026, 1, 16),
        agm_history_verified_by="reviewer-1",
        verified_fact_keys=frozenset({"incorporation_date", "first_agm_date"}),
        agm_held_this_cycle=True,
    )
    gaps = [
        flag for flag in output.flags
        if flag.rule_id == "AGM-002" and flag.flag_code == "AGM_CALENDAR_YEAR_DEFAULT"
    ]
    assert len(gaps) == 1
    assert gaps[0].detail["missing_calendar_years"] == [2025]


def test_calendar_year_limb_requires_complete_verified_date_series(
    rule_engine, build_profile
):
    output = _evaluate(
        rule_engine, build_profile, date(2023, 5, 30), date(2026, 1, 16),
        agm_count=2,
        agm_dates=[date(2024, 11, 30)],
        agm_history_verified=True,
        agm_history_evidence_ref="agm://history",
        agm_history_verified_at=date(2026, 1, 16),
        agm_history_verified_by="reviewer-1",
    )
    assert any(
        flag.rule_id == "AGM-002" and flag.flag_code == "AGM_CALENDAR_YEAR_HISTORY_INCOMPLETE"
        and flag.state.value == "UNKNOWN" and flag.score_impact == 0
        for flag in output.flags
    )

def test_unverified_zero_director_records_do_not_trigger_inc003_and_agm_unknown(
    rule_engine, build_profile
):
    profile = build_profile(
        company_type="PRIVATE_LIMITED",
        current_director_count=0,
        directors_verified=False,
        directors_verification_evidence_ref=None,
        directors_verified_at=None,
        directors_verified_by=None,
        verified_fact_keys=frozenset(),
        incorporation_date=date(2020, 1, 15),
        agm_count=0,
        last_agm_date=None,
        agm_held_this_cycle=False,
        agm_history_verified=False,
        agm_history_evidence_ref=None,
        agm_history_verified_at=None,
        agm_history_verified_by=None,
    )
    output = rule_engine.evaluate(profile, today=date(2026, 1, 15))

    assert not any(flag.rule_id == "INC-003" for flag in output.flags)
    assert _first_agm_default(output) == []
    _assert_unknown_review_flag(output, "AGM_HISTORY_REQUIRES_VERIFICATION")

def test_subsequent_agm_extension_crossing_year_requires_counsel(
    rule_engine, build_profile
):
    profile = build_profile(
        incorporation_date=date(2024, 2, 15),
        agm_count=1,
        agm_dates=[date(2025, 8, 15)],
        first_agm_date=date(2025, 8, 15),
        first_agm_date_verified=True,
        first_agm_date_evidence_ref="agm://first",
        first_agm_date_verified_at=date(2025, 8, 20),
        first_agm_date_verified_by="reviewer-1",
        last_agm_date=date(2025, 8, 15),
        agm_history_verified=True,
        agm_history_evidence_ref="agm://history",
        agm_history_verified_at=date(2026, 1, 1),
        agm_history_verified_by="reviewer-1",
        agm_held_this_cycle=False,
        agm_extension_application_date=date(2026, 11, 20),
        agm_extension_granted_until=date(2027, 2, 13),
        agm_extension_verified=True,
        agm_extension_evidence_ref="rjsc://extension",
        agm_extension_verified_at=date(2026, 11, 25),
        agm_extension_verified_by="reviewer-1",
        verified_fact_keys=frozenset({"incorporation_date", "first_agm_date"}),
    )
    output = rule_engine.evaluate(profile, today=date(2027, 1, 1))
    flags = [
        flag for flag in output.flags
        if flag.rule_id == "AGM-002"
        and flag.flag_code == "AGM_EXTENSION_CALENDAR_YEAR_EFFECT_REQUIRES_COUNSEL"
    ]
    assert len(flags) == 1
    assert flags[0].state.value == "REQUIRES_LAWYER_JUDGMENT"
    assert flags[0].score_impact == 0
    assert flags[0].detail["missing_calendar_years"] == [2026]

def test_historical_15_month_gap_is_not_lost_after_later_agm(
    rule_engine, build_profile
):
    output = _evaluate(
        rule_engine, build_profile, date(2021, 7, 1), date(2025, 1, 1),
        agm_count=2,
        agm_dates=[date(2023, 1, 1), date(2024, 4, 2)],
        first_agm_date=date(2023, 1, 1),
        first_agm_date_verified=True,
        first_agm_date_evidence_ref="agm://first",
        first_agm_date_verified_at=date(2023, 1, 5),
        first_agm_date_verified_by="reviewer-1",
        last_agm_date=date(2024, 4, 2),
        agm_history_verified=True,
        agm_history_evidence_ref="agm://history",
        agm_history_verified_at=date(2025, 1, 1),
        agm_history_verified_by="reviewer-1",
        agm_held_this_cycle=False,
        verified_fact_keys=frozenset({"incorporation_date", "first_agm_date"}),
    )
    flags = [
        flag for flag in output.flags
        if flag.rule_id == "AGM-002"
        and flag.flag_code == "AGM_15_MONTH_INTERVAL_HISTORY_REQUIRES_COUNSEL"
    ]
    assert len(flags) == 1
    assert flags[0].state.value == "REQUIRES_LAWYER_JUDGMENT"
    assert flags[0].score_impact == 0
    assert flags[0].detail["historical_interval_gaps"][0]["15_month_due_date"] == "2024-04-01"
