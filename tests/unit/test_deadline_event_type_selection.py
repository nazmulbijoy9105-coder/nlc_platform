from datetime import date

import pytest

from app.rule_engine.deadlines import (
    DeadlineDefinition,
    configure_deadline_registry,
    deadline_due_date_for_rule,
    get_deadline_definition,
    validate_deadline_registry,
)


@pytest.fixture(autouse=True)
def reset_deadline_registry():
    configure_deadline_registry(())
    yield
    configure_deadline_registry(())


def _definition(event_type: str, months: int) -> DeadlineDefinition:
    return DeadlineDefinition(
        rule_id="AR-001",
        form="Schedule X",
        anchor_event="SECTION36_EVENT",
        deadline_days=None,
        statutory_section="Companies Act 1994, section 36",
        source_url="https://bdlaws.minlaw.gov.bd/act-788.html",
        scope="RJSC_PRIVATE_LTD",
        definition_version=f"{event_type}-v1",
        enabled=True,
        source_sha256="a" * 64,
        deadline_unit="MONTH",
        deadline_value=months,
        effective_from=date(1994, 12, 1),
        event_type=event_type,
    )


def test_first_annual_list_and_recurring_annual_list_use_separate_definitions():
    first = _definition("FIRST_ANNUAL_LIST", 18)
    recurring = _definition("ANNUAL_RETURN", 21)
    validate_deadline_registry(
        [first, recurring],
        in_scope_deadline_rule_ids={"AR-001"},
    )
    configure_deadline_registry([first, recurring])

    assert get_deadline_definition(
        "AR-001",
        date(2026, 1, 1),
        event_type="FIRST_ANNUAL_LIST",
    ) is first
    assert get_deadline_definition(
        "AR-001",
        date(2026, 1, 1),
        event_type="ANNUAL_RETURN",
    ) is recurring
    assert get_deadline_definition("AR-001", date(2026, 1, 1)) is None

    assert deadline_due_date_for_rule(
        "AR-001",
        date(2025, 1, 15),
        event_type="FIRST_ANNUAL_LIST",
    ) == date(2026, 7, 15)
    assert deadline_due_date_for_rule(
        "AR-001",
        date(2025, 1, 15),
        event_type="ANNUAL_RETURN",
    ) == date(2026, 10, 15)


def test_deadline_registry_rejects_duplicate_same_rule_and_event_type():
    first = _definition("FIRST_ANNUAL_LIST", 18)
    duplicate = _definition("FIRST_ANNUAL_LIST", 24)
    with pytest.raises(RuntimeError, match="ambiguous duplicate rule/event"):
        validate_deadline_registry(
            [first, duplicate],
            in_scope_deadline_rule_ids={"AR-001"},
        )
