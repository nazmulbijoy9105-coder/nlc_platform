"""Regression tests for event-date versioned AGM notice deadlines."""

from datetime import date

from app.rule_engine.deadlines import (
    DeadlineDefinition,
    deadline_due_date_for_rule,
    get_deadline_definition,
    use_deadline_registry,
)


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
