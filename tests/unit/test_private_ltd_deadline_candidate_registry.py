"""Fail-closed contract for the provisional Bangladesh private-company deadline register.

These tests validate staging metadata only. They do not authenticate legal sources
or authorize runtime deadline evaluation.
"""
import json
from pathlib import Path


REGISTRY = (
    Path(__file__).resolve().parents[2]
    / "docs"
    / "legal"
    / "private_ltd_deadline_registry_candidate_v1.json"
)


def load_registry():
    return json.loads(REGISTRY.read_text(encoding="utf-8"))


def test_candidate_registry_is_explicitly_non_executable():
    payload = load_registry()
    assert payload["status"] == "ENGINEERING_CANDIDATE_ONLY"
    assert payload["runtime_policy"]["enable_any_record"] is False
    assert payload["runtime_policy"]["missing_or_conflicting_authority_result"] == "UNRESOLVED_ANCHOR"
    assert payload["source_policy"]["source_bytes_sha256"] is None
    assert payload["records"]
    for row in payload["records"]:
        assert row["runtime_enabled"] is False
        assert row["release_state"].startswith("BLOCKED_")
        assert row.get("source_artifact_sha256") is None


def test_agm_maximum_interval_is_not_a_fixed_periodic_due_date():
    payload = load_registry()
    row = next(x for x in payload["records"] if x["candidate_id"] == "AGM-SUBSEQUENT-15M")
    assert row["calculation_kind"] == "MAXIMUM_INTERVAL_MONITOR"
    assert row["trigger"] == "verified_previous_agm_date"
    assert row["period"] == 15
    assert row["unit"] == "CALENDAR_MONTHS"


def test_agm_notice_candidate_does_not_reintroduce_14_day_claim():
    payload = load_registry()
    row = next(x for x in payload["records"] if x["candidate_id"] == "AGM-NOTICE")
    assert row["period"] == 21
    assert row["unit"] == "CLEAR_DAYS"
    assert row["direction"] == "BEFORE_EVENT"
    assert row["runtime_enabled"] is False


def test_form_23b_is_not_misbound_to_dir_007():
    payload = load_registry()
    row = next(x for x in payload["records"] if x["candidate_id"] == "FORM-23B-AUDITOR-NOTICE")
    assert row["canonical_rule_id"] is None
    assert "Do not map this to DIR-007" in row["open_issue"]


def test_opc_and_penalty_rules_are_separate_from_private_limited_deadlines():
    payload = load_registry()
    assert payload["entity_scope"] == "ORDINARY_PRIVATE_LIMITED_COMPANY"
    assert payload["separate_scopes"]["opc"]["runtime_in_ordinary_private_ltd_registry"] is False
    assert payload["separate_scopes"]["penalties"]["runtime_in_deadline_registry"] is False
