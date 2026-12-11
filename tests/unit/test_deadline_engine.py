from datetime import date, datetime, timezone

import pytest

from app.rule_engine.deadlines import (
    DeadlineDefinition,
    DeadlineStatus,
    deadline_table_hash,
    evaluate,
    validate_deadline_registry,
)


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
    )


@pytest.mark.parametrize("days", [14, 15, 21, 28, 30, 60, 90])
def test_deadline_boundary_is_inclusive_and_next_day_is_late(days):
    definition = row(days)
    event = date(2026, 1, 1)
    due = date(2026, 1, 1 + days) if days < 28 else None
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


def test_dhaka_utc_midnight_boundary_uses_dhaka_calendar_date():
    event = datetime(2026, 1, 1, 18, 30, tzinfo=timezone.utc)
    filed = datetime(2026, 1, 22, 18, 0, tzinfo=timezone.utc)
    assert evaluate("CAP-002", event, filed, definitions=[row()]) == DeadlineStatus.COMPLIANT


def test_missing_definition_and_disabled_definition_fail_closed():
    assert evaluate("CAP-002", date(2026, 1, 1), date(2026, 1, 2), definitions=[]) == DeadlineStatus.INSUFFICIENT_DATA
    assert evaluate("CAP-002", date(2026, 1, 1), date(2026, 1, 2), definitions=[row(enabled=False)]) == DeadlineStatus.INSUFFICIENT_DATA


def test_registry_completeness_rejects_missing_and_disabled_in_scope_rows():
    with pytest.raises(RuntimeError, match="missing"):
        validate_deadline_registry([], in_scope_deadline_rule_ids=["CAP-002"])
    with pytest.raises(RuntimeError, match="disabled_or_out_of_scope"):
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
