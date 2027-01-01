from __future__ import annotations

import copy
import json
from pathlib import Path

from canonical_architecture.legal_acceptance import CRITERIA, validate

ROOT = Path(__file__).resolve().parents[2]


def load(name):
    return json.loads((ROOT / "docs/legal" / name).read_text(encoding="utf-8"))


def test_all_85_rules_have_all_15_acceptance_requirements_and_remain_blocked():
    register = load("85_rule_consolidated_authority_register_v1.json")
    matrix = load("85_rule_15_point_acceptance_matrix_v1.json")
    errors, report = validate(register, matrix)
    assert errors == [], errors
    assert report["canonical_rule_count"] == 85
    assert report["acceptance_requirement_count"] == 15
    assert report["requirement_record_count"] == 1275
    assert report["fully_verified_rule_count"] == 0
    assert report["blocked_rule_count"] == 85
    assert report["scoring_release_authorized"] is False
    assert not report["strict_release_ready"]
    for row in matrix["rules"]:
        assert row["score_eligible"] is False
        assert row["disposition"] == "BLOCKED"
        assert [item["criterion_id"] for item in row["requirements"]] == list(CRITERIA)


def test_matrix_preserves_existing_rule_ids_and_uuid_values_without_inventing_them():
    register = load("85_rule_consolidated_authority_register_v1.json")
    matrix = load("85_rule_15_point_acceptance_matrix_v1.json")
    by_id = {row["rule_id"]: row for row in register["rules"]}
    assert {row["rule_id"] for row in matrix["rules"]} == set(by_id)
    for row in matrix["rules"]:
        assert row["canonical_rule_uuid"] == by_id[row["rule_id"]]["canonical_identity"]["canonical_rule_uuid"]


def test_verified_requirement_without_evidence_and_reviewer_is_rejected():
    register = load("85_rule_consolidated_authority_register_v1.json")
    matrix = load("85_rule_15_point_acceptance_matrix_v1.json")
    broken = copy.deepcopy(matrix)
    requirement = broken["rules"][0]["requirements"][0]
    requirement["status"] = "VERIFIED"
    errors, _ = validate(register, broken)
    assert any("VERIFIED requires traceable evidence refs" in error for error in errors)
    assert any("VERIFIED requires reviewer identity" in error for error in errors)


def test_contradictory_evidence_cannot_be_marked_verified():
    register = load("85_rule_consolidated_authority_register_v1.json")
    matrix = load("85_rule_15_point_acceptance_matrix_v1.json")
    broken = copy.deepcopy(matrix)
    requirement = broken["rules"][0]["requirements"][0]
    requirement["status"] = "VERIFIED"
    requirement["contradiction_refs"] = [{
        "source_id": "TEST-CONFLICT",
        "locator": "test://conflicting-version",
        "evidence_type": "SYNTHETIC_UNIT_TEST_FIXTURE",
        "sha256": "c" * 64,
        "captured_at": "2027-01-01T00:00:00+00:00",
    }]
    errors, _ = validate(register, broken)
    assert any("contradictory evidence cannot be VERIFIED" in error for error in errors)


def test_rule_uuid_mutation_is_rejected():
    register = load("85_rule_consolidated_authority_register_v1.json")
    matrix = load("85_rule_15_point_acceptance_matrix_v1.json")
    broken = copy.deepcopy(matrix)
    broken["rules"][0]["canonical_rule_uuid"] = "fabricated-uuid"
    errors, _ = validate(register, broken)
    assert any("UUID differs from canonical register" in error for error in errors)


def test_missing_acceptance_requirement_is_rejected():
    register = load("85_rule_consolidated_authority_register_v1.json")
    matrix = load("85_rule_15_point_acceptance_matrix_v1.json")
    broken = copy.deepcopy(matrix)
    broken["rules"][0]["requirements"].pop()
    errors, _ = validate(register, broken)
    assert any("exactly 15 requirement records" in error for error in errors)


def test_legal_review_requirement_also_requires_authorized_product_owner_disposition():
    register = load("85_rule_consolidated_authority_register_v1.json")
    matrix = load("85_rule_15_point_acceptance_matrix_v1.json")
    broken = copy.deepcopy(matrix)
    requirement = broken["rules"][0]["requirements"][12]
    requirement["status"] = "VERIFIED"
    requirement["evidence_refs"] = [{
        "source_id": "TEST-LEGAL-REVIEW",
        "locator": "test://review-record",
        "evidence_type": "SYNTHETIC_UNIT_TEST_FIXTURE",
        "sha256": "a" * 64,
        "captured_at": "2027-01-01T00:00:00+00:00",
    }]
    requirement["reviewer"] = {
        "reviewer_id": "synthetic-test-reviewer",
        "reviewer_qualification": "synthetic unit-test fixture; not a real approval",
        "reviewed_at": "2027-01-01T00:00:00+00:00",
        "reviewed_payload_sha256": "b" * 64,
        "decision": "ACCEPTED",
    }
    errors, _ = validate(register, broken)
    assert any("requires traceable authorized product-owner disposition" in error for error in errors)



def test_unavailable_source_cannot_be_marked_verified():
    register = load("85_rule_consolidated_authority_register_v1.json")
    matrix = load("85_rule_15_point_acceptance_matrix_v1.json")
    broken = copy.deepcopy(matrix)
    requirement = broken["rules"][0]["requirements"][1]
    requirement["status"] = "VERIFIED"
    requirement["evidence_refs"] = [{
        "source_id": "TEST-AVAILABLE",
        "locator": "test://captured-source",
        "evidence_type": "SYNTHETIC_UNIT_TEST_FIXTURE",
        "sha256": "d" * 64,
        "captured_at": "2027-01-01T00:00:00+00:00",
    }]
    requirement["unavailable_refs"] = [{
        "source_id": "TEST-UNAVAILABLE",
        "locator": "test://missing-gazette",
        "source_url": "https://example.test/missing-gazette",
        "failure_reason": "Synthetic unavailable source fixture",
        "attempted_at": "2027-01-01T00:00:00+00:00",
    }]
    errors, _ = validate(register, broken)
    assert any("unavailable evidence cannot be VERIFIED" in error for error in errors)
