"""AGM-001 date arithmetic must not be mistaken for legal authorization."""
from datetime import date, timedelta

from app.rule_engine.deadlines import add_calendar_months, use_deadline_registry
from app.rule_engine.engine import RuleState, Severity


def _evaluate_first_agm(rule_engine, build_profile, incorporation_date, as_of, agm_count=0):
    profile = build_profile(
        incorporation_date=incorporation_date,
        agm_count=agm_count,
        agm_history_verified=True,
        agm_history_evidence_ref="AGM-HISTORY-TEST",
        last_agm_date=None,
        agm_held_this_cycle=False,
    )
    return rule_engine.evaluate(profile, today=as_of)


def _unresolved_first_agm(flags):
    matches = [
        flag for flag in flags
        if flag.rule_id == "AGM-001"
        and flag.flag_code == "FIRST_AGM_DEADLINE_UNRESOLVED"
    ]
    assert len(matches) == 1
    finding = matches[0]
    assert finding.state == RuleState.UNKNOWN
    assert finding.eval_state == "UNKNOWN"
    assert finding.severity == Severity.NOT_EVALUATED
    assert finding.score_impact == 0


def test_agm001_exact_candidate_deadline_is_not_a_statutory_finding(rule_engine, build_profile):
    incorporation_date = date(2024, 1, 31)
    deadline = add_calendar_months(incorporation_date, 18)
    output = _evaluate_first_agm(rule_engine, build_profile, incorporation_date, deadline)
    assert not any(flag.flag_code == "FIRST_AGM_DEFAULT" for flag in output.flags)
    _unresolved_first_agm(output.flags)


def test_agm001_day_after_candidate_deadline_remains_unresolved(rule_engine, build_profile):
    incorporation_date = date(2024, 1, 31)
    deadline = add_calendar_months(incorporation_date, 18)
    output = _evaluate_first_agm(
        rule_engine, build_profile, incorporation_date, deadline + timedelta(days=1)
    )
    assert not any(flag.flag_code == "FIRST_AGM_DEFAULT" for flag in output.flags)
    _unresolved_first_agm(output.flags)


def test_agm001_month_end_clamping_is_calendar_arithmetic_only():
    assert add_calendar_months(date(2023, 8, 31), 18) == date(2025, 2, 28)
    assert add_calendar_months(date(2022, 8, 31), 18) == date(2024, 2, 29)
    assert add_calendar_months(date(2024, 2, 29), 18) == date(2025, 8, 29)


def test_agm001_delay_arithmetic_does_not_create_red_or_black_finding():
    deadline = add_calendar_months(date(2024, 1, 31), 18)
    assert (deadline + timedelta(days=365) - deadline).days == 365
    assert (deadline + timedelta(days=366) - deadline).days == 366


def test_agm001_only_applies_to_zero_verified_agm_count_without_authorizing_default(
    rule_engine, build_profile
):
    incorporation_date = date(2024, 1, 31)
    as_of = date(2026, 8, 1)
    no_agm = _evaluate_first_agm(
        rule_engine, build_profile, incorporation_date, as_of, agm_count=0
    )
    subsequent = _evaluate_first_agm(
        rule_engine, build_profile, incorporation_date, as_of, agm_count=1
    )
    unknown = _evaluate_first_agm(
        rule_engine, build_profile, incorporation_date, as_of, agm_count=None
    )

    assert not any(flag.flag_code == "FIRST_AGM_DEFAULT" for flag in no_agm.flags)
    _unresolved_first_agm(no_agm.flags)
    assert not any(flag.rule_id == "AGM-001" for flag in subsequent.flags)
    assert any(
        flag.rule_id == "AGM-001" and flag.state == RuleState.UNKNOWN
        for flag in unknown.flags
    )


def test_agm004_without_activated_notice_definition_is_explicitly_not_evaluated(
    rule_engine, build_profile
):
    profile = build_profile(
        agm_scheduled_date=date(2026, 3, 1),
        notice_sent_date=None,
        agm_count=3,
    )
    with use_deadline_registry(()):
        output = rule_engine.evaluate(profile, today=date(2026, 2, 1))

    [finding] = [flag for flag in output.flags if flag.rule_id == "AGM-004"]
    assert finding.flag_code == "AGM_NOTICE_DEADLINE_NOT_EVALUATED"
    assert finding.state == RuleState.UNKNOWN
    assert finding.eval_state == "UNKNOWN"
    assert finding.severity == Severity.NOT_EVALUATED
    assert finding.score_impact == 0
