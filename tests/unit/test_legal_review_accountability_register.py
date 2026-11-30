"""Governance guard for the named legal reviewer and rule-by-rule decision queue."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REGISTER = ROOT / "docs/legal/legal_review_accountability_register_2026-12-01.json"


def test_named_legal_reviewer_is_designated_without_fabricating_approval():
    data = json.loads(REGISTER.read_text(encoding="utf-8"))
    reviewer = data["accountable_legal_reviewer"]
    assert reviewer["name"] == "Md. Nazmul Islam"
    assert reviewer["professional_capacity"] == "Advocate, Supreme Court of Bangladesh"
    assert reviewer["designation_status"] == "USER_DESIGNATED_FOR_LEGAL_REVIEW"
    assert reviewer["signature_or_opinion_recorded"] is False
    assert reviewer["formal_legal_opinion_recorded"] is False


def test_internal_reviewer_is_not_misrepresented_as_independent_external_counsel():
    data = json.loads(REGISTER.read_text(encoding="utf-8"))
    disclosure = data["independence_and_conflict_disclosure"]
    assert disclosure["reviewer_is_also_affiliated_with_product_owner_or_operator"] is True
    assert disclosure["independent_external_counsel_register_remains_separate"] is True
    assert disclosure["external_independent_review_status"] == "NOT_RECORDED"


def test_all_85_catalogue_rules_have_explicit_unapproved_review_slots():
    data = json.loads(REGISTER.read_text(encoding="utf-8"))
    rows = data["catalogue"]
    ids = [row["rule_id"] for row in rows]
    assert len(rows) == 85
    assert len(set(ids)) == 85
    assert all(row["review_status"] == "REVIEW_REQUIRED" for row in rows)
    assert all(row["legal_decision"] is None for row in rows)
    assert all(row["source_artifact_sha256"] is None for row in rows)
    assert all(row["reviewed_at"] is None for row in rows)
    assert all(row["reviewer_signature_reference"] is None for row in rows)


def test_legal_review_register_has_no_automatic_production_or_scoring_effect():
    data = json.loads(REGISTER.read_text(encoding="utf-8"))
    controls = data["decision_controls"]
    assert controls["default_status"] == "REVIEW_REQUIRED"
    assert controls["production_effect"] == "NONE"
    assert controls["scoring_effect"] == "NONE"
    assert controls["migration_effect"] == "NONE"
    assert "No approval may be inferred from code, tests, CI" in controls["prohibitions"][0]


def test_identity_and_historical_attribution_are_not_resolved_by_identifier_only():
    data = json.loads(REGISTER.read_text(encoding="utf-8"))
    for row in data["catalogue"]:
        identity = row["identity_review"]
        assert identity["engine_identity_candidate"] == "PRESENT_NOT_LEGALLY_RESOLVED"
        assert identity["legacy_alias_resolution"] == "UNRESOLVED"
        assert identity["historical_finding_attribution"] == "UNATTRIBUTED"
        assert identity["effective_dated_legal_revision"] == "NOT_CREATED"
        assert identity["legal_equivalence_decision"] == "NOT_RECORDED"

    legacy = {row["historical_rule_id"]: row for row in data["legacy_identity_cases"]}
    assert set(legacy) == {"INC-001", "INC-002"}
    assert legacy["INC-001"]["alias_resolution"] == "UNRESOLVED"
    assert legacy["INC-001"]["historical_finding_attribution"] == "UNATTRIBUTED"
    assert legacy["INC-002"]["case_status"] == "SEPARATE_LEGACY_IDENTITY_OUTSIDE_CANONICAL_85"
