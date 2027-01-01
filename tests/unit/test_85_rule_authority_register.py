from __future__ import annotations

import copy
import json
from pathlib import Path

from scripts.validate_85_rule_authority_register import assess_captured_source_bytes, assess_rule, validate

ROOT = Path(__file__).resolve().parents[2]


def load(name):
    return json.loads((ROOT / "docs/legal" / name).read_text(encoding="utf-8"))


def test_consolidated_register_has_exact_85_rule_identity_parity():
    register = load("85_rule_consolidated_authority_register_v1.json")
    workpack = load("85_rule_source_and_evidence_workpack_v1.json")
    manifest = load("85_rule_provenance_manifest.json")
    errors, assessments = validate(register, workpack, manifest)
    assert not errors, errors
    assert len(assessments) == 85
    assert len({item["rule_id"] for item in assessments}) == 85


def test_candidates_are_not_misreported_as_verified_or_score_eligible():
    register = load("85_rule_consolidated_authority_register_v1.json")
    assert register["legal_release_authorized"] is False
    assert register["scoring_release_authorized"] is False
    assert all(row["record_status"] == "UNRESOLVED" for row in register["rules"])
    assert all(row["release"]["score_eligible"] is False for row in register["rules"])
    assert sum(assess_rule(row)["ready"] for row in register["rules"]) == 0


def test_agm_first_and_subsequent_rules_remain_distinct():
    register = load("85_rule_consolidated_authority_register_v1.json")
    first = next(row for row in register["rules"] if row["rule_id"] == "AGM-001")
    subsequent = next(row for row in register["rules"] if row["rule_id"] == "AGM-002")
    assert "18 calendar months" in first["runtime_mapping"]["seed_rule_claim"]["description"]
    assert "15 months" in subsequent["runtime_mapping"]["seed_rule_claim"]["description"]
    assert first["rule_id"] != subsequent["rule_id"]


def test_missing_original_source_hash_blocks_authority_gate():
    register = load("85_rule_consolidated_authority_register_v1.json")
    row = copy.deepcopy(register["rules"][0])
    row["canonical_identity"] = {
        "canonical_rule_uuid": "rule-uuid",
        "source_namespace": "BD-COMPANIES-ACT",
        "alias_resolution_status": "RESOLVED",
        "identity_rationale": "Authenticated identity mapping",
    }
    row["authority"]["source_validation"].update(
        {
            "confirmed_exact_provisions": ["183"],
            "exact_provision_verification_status": "VERIFIED",
            "source_capture_sha256": None,
        }
    )
    row["authority"]["primary_instrument"] = {
        "title": "Example Act",
        "url": "https://example.invalid/act",
    }
    assert assess_rule(row)["gates"]["primary_authority_and_artifact"] is False


def test_partial_score_eligibility_is_rejected_even_when_one_rule_is_complete():
    register = load("85_rule_consolidated_authority_register_v1.json")
    register["rules"][0]["release"]["score_eligible"] = True
    workpack = load("85_rule_source_and_evidence_workpack_v1.json")
    manifest = load("85_rule_provenance_manifest.json")
    errors, _ = validate(register, workpack, manifest)
    assert any("partial score eligibility is forbidden" in error for error in errors)


def test_scope_register_contains_28_core_41_conditional_and_16_excluded_rules():
    from canonical_architecture.rjsc_scope import RJSC_IN_SCOPE_RULE_IDS, RJSC_PARTIAL_RULE_IDS, RJSC_OUT_OF_SCOPE_RULE_IDS

    register = load("85_rule_consolidated_authority_register_v1.json")
    assert len(RJSC_IN_SCOPE_RULE_IDS) == 28
    assert len(RJSC_PARTIAL_RULE_IDS) == 41
    assert len(RJSC_OUT_OF_SCOPE_RULE_IDS) == 16
    assert register["scope_boundary"]["expected_out_of_scope_rule_count"] == 16
    assert register["scope_boundary"]["expected_in_scope_rule_count"] == 28
    assert register["scope_boundary"]["expected_conditional_rule_count"] == 41
    assert register["scope_boundary"]["out_of_scope_rule_ids"] == sorted(RJSC_OUT_OF_SCOPE_RULE_IDS)
    assert register["scope_boundary"]["conditional_rule_ids"] == sorted(RJSC_PARTIAL_RULE_IDS)
    assert register["scope_boundary"]["in_scope_rule_ids"] == sorted(RJSC_IN_SCOPE_RULE_IDS)
    test_file = ROOT / "tests/unit/test_rjsc_scope_registry.py"
    assert register["scope_boundary"]["runtime_invariance_test_name"] in (
        test_file.read_text(encoding="utf-8")
    )


def test_source_snapshot_discrepancy_prevents_legal_completeness():
    register = load("85_rule_consolidated_authority_register_v1.json")
    assert register["source_reconciliation"]["discrepancy_status"] == "UNRESOLVED"
    assert register["source_reconciliation"]["discrepancy_resolved"] is False
    assert register["legal_release_authorized"] is False
    assert register["scoring_release_authorized"] is False


def test_scope_source_completeness_does_not_require_individual_legal_approval_records():
    from scripts.validate_85_rule_authority_register import assess_scope_source_completeness

    register = load("85_rule_consolidated_authority_register_v1.json")
    workpack = load("85_rule_source_and_evidence_workpack_v1.json")
    hashes = load("85_rule_source_hash_register_v1.json")
    for row in register["rules"]:
        row["legal_review"] = {"status": "REVIEW_REQUIRED", "reviewer_id": None}
        row["product_decision"] = {"status": "NOT_REVIEWED", "decision_owner": None}
    result = assess_scope_source_completeness(register, workpack, hashes)
    assert result["expected_rule_count"] == 28
    assert result["complete"] is True
    assert result["legal_approval_records_required"] is False
    assert result["provision_text_locator_checks_required"] is True
    assert result["legal_authenticity_established"] is False
    assert result["scoring_release_authorized"] is False


def test_captured_source_byte_verifier_checks_real_bytes_hash_and_length(tmp_path):
    import hashlib

    payload = b"official source bytes for integrity test"
    artifact = tmp_path / "source.bin"
    artifact.write_bytes(payload)
    register = {
        "sources": [{
            "source_id": "TEST-SOURCE-001",
            "artifact_path": "source.bin",
            "sha256": hashlib.sha256(payload).hexdigest(),
            "bytes": len(payload),
            "capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
        }],
        "rules": [[f"TEST-RULE-{index:03d}", "TEST-SOURCE-001"] for index in range(85)],
        "latest_capture": {
            "unique_recorded_source_urls": 1,
            "captured_source_urls": 1,
            "failed_or_rejected_source_urls": 0,
            "failed_source_records": [],
        },
    }
    result = assess_captured_source_bytes(register, root=tmp_path)
    assert result["complete"] is True
    assert result["verified_byte_count"] == 1
    assert result["sources"][0]["byte_integrity_verified"] is True
    assert result["sources"][0]["legal_authenticity_established"] is False


def test_captured_source_byte_verifier_rejects_hash_and_length_mismatch(tmp_path):
    artifact = tmp_path / "source.bin"
    artifact.write_bytes(b"actual source bytes")
    register = {
        "sources": [{
            "source_id": "TEST-SOURCE-002",
            "artifact_path": "source.bin",
            "sha256": "0" * 64,
            "bytes": 999,
            "capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
        }]
    }
    result = assess_captured_source_bytes(register, root=tmp_path)
    assert result["complete"] is False
    assert "CAPTURED_BYTES_SHA256_MISMATCH" in result["sources"][0]["errors"]
    assert "CAPTURED_BYTES_LENGTH_MISMATCH" in result["sources"][0]["errors"]


def test_captured_source_byte_verifier_rejects_missing_and_path_escape(tmp_path):
    register = {
        "sources": [
            {
                "source_id": "TEST-MISSING",
                "artifact_path": "missing.bin",
                "sha256": "1" * 64,
                "bytes": 10,
                "capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
            },
            {
                "source_id": "TEST-ESCAPE",
                "artifact_path": "../outside.bin",
                "sha256": "2" * 64,
                "bytes": 10,
                "capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
            },
        ]
    }
    result = assess_captured_source_bytes(register, root=tmp_path)
    assert result["complete"] is False
    assert "CAPTURED_ARTIFACT_NOT_FOUND_OR_UNREADABLE" in result["sources"][0]["errors"]
    assert "ARTIFACT_PATH_ESCAPES_REPOSITORY" in result["sources"][1]["errors"]


def test_source_inventory_keeps_byte_integrity_separate_from_failed_url_capture(tmp_path):
    import hashlib

    payload = b"captured source artifact"
    (tmp_path / "source.bin").write_bytes(payload)
    mappings = [[f"RULE-{index:03d}", "SRC-001"] for index in range(85)]
    register = {
        "sources": [{
            "source_id": "SRC-001",
            "artifact_path": "source.bin",
            "sha256": hashlib.sha256(payload).hexdigest(),
            "bytes": len(payload),
            "capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
        }],
        "rules": mappings,
        "latest_capture": {
            "unique_recorded_source_urls": 50,
            "captured_source_urls": 49,
            "failed_or_rejected_source_urls": 1,
            "failed_source_records": [{
                "source_id": "INC-006-FAILED-URL",
                "rule_ids": ["INC-006"],
                "status": "DOWNLOAD_FAILED",
            }],
        },
    }
    result = assess_captured_source_bytes(register, root=tmp_path)
    assert result["byte_integrity_complete_for_registered_artifacts"] is True
    assert result["source_url_capture_complete"] is False
    assert result["failed_source_url_count"] == 1
    assert result["complete"] is False
    assert result["rule_source_mapping_errors"] == []
    assert result["policy"] == "BYTE_INTEGRITY_ONLY_NOT_LEGAL_AUTHENTICATION_OR_APPROVAL"


def test_source_inventory_rejects_rule_mapping_to_unknown_source(tmp_path):
    payload = b"captured source artifact"
    (tmp_path / "source.bin").write_bytes(payload)
    import hashlib

    register = {
        "sources": [{
            "source_id": "SRC-001",
            "artifact_path": "source.bin",
            "sha256": hashlib.sha256(payload).hexdigest(),
            "bytes": len(payload),
            "capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
        }],
        "rules": [[f"RULE-{index:03d}", "SRC-MISSING"] for index in range(85)],
        "latest_capture": {
            "unique_recorded_source_urls": 1,
            "captured_source_urls": 1,
            "failed_or_rejected_source_urls": 0,
            "failed_source_records": [],
        },
    }
    result = assess_captured_source_bytes(register, root=tmp_path)
    assert result["byte_integrity_complete_for_registered_artifacts"] is True
    assert result["rule_source_mapping_errors"]
    assert any(
        item.startswith("RULE_SOURCE_REFERENCE_NOT_IN_CAPTURE_INVENTORY:")
        for item in result["rule_source_mapping_errors"]
    )
    assert result["complete"] is False
