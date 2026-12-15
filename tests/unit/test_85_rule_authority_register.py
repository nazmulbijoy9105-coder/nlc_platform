from __future__ import annotations

import copy
import json
from pathlib import Path

from scripts.validate_85_rule_authority_register import assess_rule, validate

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


def test_scope_register_contains_26_out_of_scope_rules_and_adversarial_test():
    from canonical_architecture.rjsc_scope import RJSC_OUT_OF_SCOPE_RULE_IDS

    register = load("85_rule_consolidated_authority_register_v1.json")
    assert len(RJSC_OUT_OF_SCOPE_RULE_IDS) == 26
    assert register["scope_boundary"]["expected_out_of_scope_rule_count"] == 26
    assert register["scope_boundary"]["expected_in_scope_rule_count"] == 59
    assert register["scope_boundary"]["out_of_scope_rule_ids"] == sorted(
        RJSC_OUT_OF_SCOPE_RULE_IDS
    )
    test_file = ROOT / "tests/unit/test_rjsc_scope_registry.py"
    assert register["scope_boundary"]["runtime_invariance_test_name"] in (
        test_file.read_text(encoding="utf-8")
    )


def test_source_snapshot_counting_basis_is_reconciled_but_legal_mapping_is_open():
    register = load("85_rule_consolidated_authority_register_v1.json")
    reconciliation = register["source_reconciliation"]
    assert reconciliation["discrepancy_status"] == (
        "RECONCILED_COUNTING_BASIS_LEGAL_MAPPING_OPEN"
    )
    assert reconciliation["discrepancy_resolved"] is True
    assert register["legal_release_authorized"] is False
    assert register["scoring_release_authorized"] is False

    workpack = load("85_rule_source_and_evidence_workpack_v1.json")
    coverage = workpack["coverage"]
    assert coverage["rules_with_candidate_exact_provisions"] == 78
    assert coverage["rules_without_candidate_exact_provisions"] == 7
    assert coverage["approved_rules"] == 0
    assert coverage["rules_with_primary_source_hash"] == 85
    assert coverage["rules_without_primary_source_hash"] == 0

    blockers = load("85_rule_legal_release_completion_blockers_v1.json")
    provision_blocker = next(
        item for item in blockers["blockers"] if item["id"] == "PROVISION_MAPPING"
    )
    assert provision_blocker["status"] == "OPEN"
