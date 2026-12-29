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


def test_all_85_ids_reconcile_across_runtime_scope_applicability_evidence_and_release():
    from canonical_architecture.applicability_model import APPLICABILITY_REGISTRY
    from canonical_architecture.evidence_model import RULE_EVIDENCE_PREREQUISITES
    from canonical_architecture.private_limited_applicability import (
        PRIVATE_LIMITED_RULE_APPLICABILITY,
    )
    from canonical_architecture.rjsc_scope import RJSC_RULE_SCOPE
    from canonical_architecture.statutory_rescue import STATUTORY_RESCUE_REGISTRY
    from canonical_architecture.statutory_rules import STATUTORY_RULE_REGISTRY
    from scripts.seed_rules import ILRMF_RULES

    register = load("85_rule_consolidated_authority_register_v1.json")
    workpack = load("85_rule_source_and_evidence_workpack_v1.json")
    checklist = load("85_rule_per_rule_checklist_v1.json")
    source_hashes = load("85_rule_source_hash_register_v1.json")
    canonical_ids = {row["rule_id"] for row in ILRMF_RULES}

    layers = {
        "authority_register": {row["rule_id"] for row in register["rules"]},
        "source_workpack": {row["rule_id"] for row in workpack["rules"]},
        "checklist": {row["rule_id"] for row in checklist["rules"]},
        "source_hash_register": {pair[0] for pair in source_hashes["rules"]},
        "evidence_prerequisites": set(RULE_EVIDENCE_PREREQUISITES),
        "statutory_registry": set(STATUTORY_RULE_REGISTRY),
        "rescue_registry": set(STATUTORY_RESCUE_REGISTRY),
        "applicability_model": set(APPLICABILITY_REGISTRY),
        "private_limited_applicability": set(PRIVATE_LIMITED_RULE_APPLICABILITY),
        "rjsc_scope": set(RJSC_RULE_SCOPE),
    }
    assert len(canonical_ids) == 85
    assert all(ids == canonical_ids for ids in layers.values()), {
        name: {
            "missing": sorted(canonical_ids - ids),
            "orphaned": sorted(ids - canonical_ids),
        }
        for name, ids in layers.items()
        if ids != canonical_ids
    }

    assert register["legal_verification_status"] == "NOT_ESTABLISHED"
    assert register["legal_release_authorized"] is False
    assert register["scoring_release_authorized"] is False
    for row in register["rules"]:
        assert row["record_status"] == "UNRESOLVED", row["rule_id"]
        assert row["release"]["score_eligible"] is False, row["rule_id"]
        assert row["authority"]["source_validation"]["legal_review_status"] != "VERIFIED", row["rule_id"]
    for row in PRIVATE_LIMITED_RULE_APPLICABILITY.values():
        assert row["assessment_eligible"] is False, row["rule_id"]



def test_candidate_evidence_prerequisites_cover_all_85_without_legal_promotion():
    from canonical_architecture.evidence_model import RULE_EVIDENCE_PREREQUISITES

    register = load("85_rule_consolidated_authority_register_v1.json")
    canonical_ids = {row["rule_id"] for row in register["rules"]}
    assert set(RULE_EVIDENCE_PREREQUISITES) == canonical_ids
    assert len(RULE_EVIDENCE_PREREQUISITES) == 85

    for rule_id, row in RULE_EVIDENCE_PREREQUISITES.items():
        assert row["required_facts"], rule_id
        assert row["evidence_types"], rule_id
        assert row["mapping_status"] == "CANDIDATE_ONLY_NOT_AUTHENTICATED", rule_id
        assert row["legal_approval"] is False, rule_id
        assert row["score_eligible"] is False, rule_id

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


def test_scope_register_contains_28_core_39_conditional_and_18_excluded_rules():
    from canonical_architecture.rjsc_scope import RJSC_IN_SCOPE_RULE_IDS, RJSC_PARTIAL_RULE_IDS, RJSC_OUT_OF_SCOPE_RULE_IDS

    register = load("85_rule_consolidated_authority_register_v1.json")
    assert len(RJSC_IN_SCOPE_RULE_IDS) == 28
    assert len(RJSC_PARTIAL_RULE_IDS) == 39
    assert len(RJSC_OUT_OF_SCOPE_RULE_IDS) == 18
    assert register["scope_boundary"]["expected_out_of_scope_rule_count"] == 18
    assert register["scope_boundary"]["expected_in_scope_rule_count"] == 28
    assert register["scope_boundary"]["expected_conditional_rule_count"] == 39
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


def test_private_limited_applicability_registry_reconciles_all_85_scope_classes():
    from canonical_architecture.private_limited_applicability import (
        PRIVATE_LIMITED_RULE_APPLICABILITY,
    )
    from canonical_architecture.rjsc_scope import (
        RJSC_IN_SCOPE_RULE_IDS,
        RJSC_PARTIAL_RULE_IDS,
        RJSC_OUT_OF_SCOPE_RULE_IDS,
    )

    assert set(PRIVATE_LIMITED_RULE_APPLICABILITY) == (
        set(RJSC_IN_SCOPE_RULE_IDS)
        | set(RJSC_PARTIAL_RULE_IDS)
        | set(RJSC_OUT_OF_SCOPE_RULE_IDS)
    )
    assert len(PRIVATE_LIMITED_RULE_APPLICABILITY) == 85

    for rule_id in RJSC_IN_SCOPE_RULE_IDS:
        row = PRIVATE_LIMITED_RULE_APPLICABILITY[rule_id]
        assert row["scope_class"] == "IN_SCOPE_RJSC"
        assert row["private_limited_applicability_status"] == "UNASSESSED"
        assert row["assessment_eligible"] is False

    for rule_id in RJSC_PARTIAL_RULE_IDS:
        row = PRIVATE_LIMITED_RULE_APPLICABILITY[rule_id]
        assert row["scope_class"] == "PARTIAL"
        assert row["private_limited_applicability_status"] == "CONDITIONAL_CANDIDATE_UNVERIFIED"
        assert row["assessment_eligible"] is False
        assert row["applicability_conditions"]
        assert row["evidence_requirements"]

    for rule_id in RJSC_OUT_OF_SCOPE_RULE_IDS:
        row = PRIVATE_LIMITED_RULE_APPLICABILITY[rule_id]
        assert row["scope_class"] == "OUT_OF_SCOPE"
        assert row["private_limited_applicability_status"] == "OUT_OF_RJSC_SCOPE"
        assert row["assessment_eligible"] is False



def test_26_unresolved_applicability_policies_expose_candidate_inputs_without_promotion():
    from canonical_architecture.applicability_model import (
        APPLICABILITY_REGISTRY,
        UNRESOLVED_APPLICABILITY_RULE_IDS,
        applicability_assessment_for,
    )

    expected = {
        "AGM-001", "AR-002", "AR-003", "AR-004", "AUD-001", "AUD-002",
        "AUD-003", "AUD-004", "AUD-005", "BNK-001", "BNK-002", "BNK-003",
        "BSEC-001", "DIR-005", "DIR-006", "ESC-003", "ESC-004", "ESC-005",
        "FX-001", "INC-006", "SH-002", "SH-003", "TAX-001", "TR-004",
        "TR-005", "TR-006",
    }
    assert UNRESOLVED_APPLICABILITY_RULE_IDS == expected
    for rule_id in expected:
        policy = APPLICABILITY_REGISTRY[rule_id]
        result = applicability_assessment_for(rule_id)
        assert policy.conditions == (), rule_id
        assert policy.required_facts, rule_id
        assert policy.evidence_requirements, rule_id
        assert result["status"] == "CONDITIONAL_CANDIDATE_UNVERIFIED", rule_id
        assert result["applicability_verified"] is False, rule_id
        assert result["assessment_eligible"] is False, rule_id
        assert set(result["candidate_fact_inputs"]) == set(policy.required_facts), rule_id
        assert set(result["candidate_evidence_requirements"]) == set(policy.evidence_requirements), rule_id


def test_unknown_applicability_rule_fails_closed():
    from canonical_architecture.applicability_model import applicability_assessment_for

    result = applicability_assessment_for("UNKNOWN-999")
    assert result["status"] == "UNASSESSED"
    assert result["applicability_verified"] is False
    assert result["assessment_eligible"] is False
