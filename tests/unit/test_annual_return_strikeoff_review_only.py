"""Annual-return backlog alone is not proof of an RJSC filing default or strike-off."""
from datetime import date

import pytest

from app.rule_engine.engine import RuleState


pytestmark = [pytest.mark.unit, pytest.mark.rule]


def _information_row(output, rule_id):
    matches = [
        row for row in output.informational_flags if row["rule_id"] == rule_id
    ]
    assert len(matches) == 1
    row = matches[0]
    assert row["scope"] == "PARTIAL"
    assert row["evaluation_state"] == "REQUIRES_LEGAL_REVIEW"
    assert row["reason"] == "PARTIAL_SCOPE_NON_SCORING"
    assert not {"severity", "state", "score_impact", "eval_state"} & set(row)
    return row


def test_two_year_return_backlog_alone_does_not_create_default_finding(
    rule_engine, build_profile
):
    output = rule_engine.evaluate(build_profile(unfiled_returns_count=2))
    assert not any(flag.rule_id in {"AR-002", "AR-003"} for flag in output.flags)
    assert not any(row["rule_id"] == "ESC-002" for row in output.informational_flags)


def test_three_year_return_backlog_creates_only_partial_escalation_prompt(
    rule_engine, build_profile
):
    output = rule_engine.evaluate(build_profile(unfiled_returns_count=3))
    assert not any(flag.rule_id in {"AR-002", "AR-003", "ESC-002"} for flag in output.flags)
    row = _information_row(output, "ESC-002")
    assert "Three or more years" in row["description"]


def test_reported_rjsc_notice_is_an_information_only_prompt_not_strikeoff_conclusion(
    rule_engine, build_profile
):
    output = rule_engine.evaluate(
        build_profile(
            unfiled_returns_count=0,
            rjsc_strike_off_notice_date=date(2026, 11, 1),
            on_rjsc_strike_off_list=False,
        )
    )
    row = _information_row(output, "ESC-002")
    assert "Registrar notice" in row["description"]
