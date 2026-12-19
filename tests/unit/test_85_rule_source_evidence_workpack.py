from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
WORKPACK = ROOT / "docs" / "legal" / "85_rule_source_and_evidence_workpack_v1.json"


def test_85_rule_source_evidence_workpack_is_complete_as_an_inventory_and_fail_closed() -> None:
    data = json.loads(WORKPACK.read_text(encoding="utf-8"))

    assert data["jurisdiction"] == "BD"
    assert data["rule_count"] == 85
    assert data["release_effect"] == "NONE"
    assert data["coverage"]["rules"] == 85
    assert len(data["rules"]) == 85
    agm001 = next(item for item in data["rules"] if item["rule_id"] == "AGM-001")
    assert agm001["source_validation"]["candidate_exact_provisions"] == ["81(1)"]
    assert agm001["source_validation"]["canonical_engine_basis"] == (
        "Section 81(1), Companies Act 1994 (Bangladesh)"
    )
    assert agm001["source_validation"]["legacy_seed_basis"] == (
        "Section 81, Companies Act 1994 (Bangladesh)"
    )
    assert agm001["source_validation"]["migration_reconciliation_status"] == (
        "ENGINE_AND_CURRENT_SEED_RECONCILED; HISTORICAL_SOURCE_CLAIM_RETAINED"
    )
    assert agm001["source_validation"]["legal_confirmation_status"] == (
        "NOT_COUNSEL_APPROVED"
    )
    rule_ids = [item["rule_id"] for item in data["rules"]]
    assert len(set(rule_ids)) == 85
    assert rule_ids == sorted(rule_ids)

    missing_capture_ids = []
    captured_rule_ids = []
    for rule in data["rules"]:
        source = rule["source_validation"]
        assert source["jurisdiction"] == "BD"
        assert "candidate_exact_provisions" in source
        assert source["confirmed_exact_provisions"] == []
        assert "primary_source_url" in source
        assert isinstance(source["related_official_instruments"], list)
        assert "commencement_or_effective_from" in source
        assert "effective_to" in source
        assert source["operative_interval_status"] == "NOT_VALIDATED"
        assert source["legal_review_status"] == "NOT_VALIDATED"
        assert source["reviewer"] is None
        assert source["reviewer_qualification"] is None
        assert source["reviewed_at"] is None
        assert source["reviewer_decision_reference"] is None
        if rule["rule_id"] == "INC-006":
            assert source.get("source_capture_sha256") == (
                "42c32fef5107f89305faf55d4f7b84840bc9c4a1271b49bf521eda5b69e6543c"
            )
            assert source["source_capture_status"] == "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED"
            assert source["source_capture_source_id"] == "BD_BIDA_PROCEDURE_2023_29_MAY"
            captured_rule_ids.append(rule["rule_id"])
        else:
            capture_hash = source.get("source_capture_sha256")
            assert isinstance(capture_hash, str) and len(capture_hash) == 64
            assert all(character in "0123456789abcdef" for character in capture_hash)
            assert source["source_capture_status"] == "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED"
            captured_rule_ids.append(rule["rule_id"])
        assert source["historical_version_mapping_status"] == "NOT_VALIDATED"
        assert rule["statutory_chain"]["primary_instrument"]
        assert rule["statutory_chain"]["operative_interval"]["status"] == (
            "UNRESOLVED_RULE_SPECIFIC_INTERVAL"
        )
        assert rule["seed_rule_claim"]["seed_fact_inputs"]
        assert rule["evidence_contract"]["evidence_roles"]
        assert rule["evidence_contract"]["evidence_role_status"] == (
            "CANDIDATE_EVIDENCE_ROLES_PRESENT_ISSUER_VERIFICATION_REQUIRED"
        )
        assert rule["applicability"]["required_facts"]
        assert all(
            fact["candidate_evidence_contract"]
            and fact["candidate_evidence_contract"]["collection_procedure"]
            and fact["candidate_evidence_contract"]["verification_standard"]
            for fact in rule["applicability"]["required_facts"]
        )
        assert rule["release"]["legal_review"] == "REVIEW_REQUIRED"
        assert rule["release"]["product_decision"] == "NOT_REVIEWED"
        assert rule["release"]["score_eligible"] is False

        for role in rule["evidence_contract"]["evidence_roles"]:
            assert role["issuer_status"] in {
                "NOT_INDEPENDENTLY_VERIFIED",
                "ISSUER_UNRESOLVED",
            }
            assert role["collection_procedure"]
            assert role["verification_standard"]

    assert missing_capture_ids == []
    assert len(captured_rule_ids) == 85

    # The archived Companies Act HTML is pinned to its checked-in SHA256SUMS.
    checksum_text = (ROOT / "capture/companies_act_1994/SHA256SUMS.txt").read_text(
        encoding="utf-8"
    )
    act_capture_hash = checksum_text.split()[0]
    act_capture_rules = [
        rule for rule in data["rules"]
        if rule["source_validation"].get("source_capture_source_id")
        == "SRC-618b6f0bce839c6c"
    ]
    assert len(act_capture_rules) == 66
    for rule in act_capture_rules:
        source = rule["source_validation"]
        assert source["source_capture_sha256"] == act_capture_hash
        assert rule["source_document_hash"] == act_capture_hash
        assert source["source_capture_status"] == "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED"
    source_hash_register = json.loads(
        (ROOT / "docs/legal/85_rule_source_hash_register_v1.json").read_text(encoding="utf-8")
    )
    captured_source = next(
        item for item in source_hash_register["sources"]
        if item["source_id"] == "SRC-618b6f0bce839c6c"
    )
    assert captured_source["sha256"] == act_capture_hash
    assert captured_source["retrieved_at_utc"] == "2026-12-14T01:51:45Z"
    assert captured_source["artifact_path"] == "capture/companies_act_1994/act-print-788.html"

    authority_register = json.loads(
        (ROOT / "docs/legal/85_rule_consolidated_authority_register_v1.json").read_text(encoding="utf-8")
    )
    authority_by_id = {item["rule_id"]: item for item in authority_register["rules"]}
    for rule in act_capture_rules:
        authority_rule = authority_by_id[rule["rule_id"]]
        assert authority_rule["source_hash"] == act_capture_hash
        assert authority_rule["source_hash_source_id"] == "SRC-618b6f0bce839c6c"
        assert authority_rule["source_hash_status"] == "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED"

    # The October 2026 Bangladesh Bank circular supersedes GFET-2018 Vol.1
    # except monthly reporting in Vol.2; the exact FX-001 mapping stays open.
    fx001 = next(item for item in data["rules"] if item["rule_id"] == "FX-001")
    fx_events = fx001["statutory_chain"]["amendment_events"]
    assert any(
        event["instrument"].startswith("Bangladesh Bank FEPD-2 Circular No. 09")
        and event["effective_from"] == "2026-10-29"
        and "GFET-2018 Vol.1" in event["scope"]
        for event in fx_events
    )
    assert fx001["source_validation"]["legal_review_status"] == "NOT_VALIDATED"

    # Preserve the known historical/canonical citation conflict; do not erase it.
    agm005 = next(item for item in data["rules"] if item["rule_id"] == "AGM-005")
    assert "Section 89" in agm005["recorded_statutory_basis"]
    assert "Section 85(2)(b)" in agm005["current_canonical_source_claim"]["law"]
    agm005_fact_keys = {
        fact["fact_key"] for fact in agm005["applicability"]["required_facts"]
    }
    assert {
        "company_type",
        "agm_held_this_cycle",
        "member_count",
        "members_present_at_agm",
        "agm_attendance_verified",
        "agm_attendance_evidence_ref",
        "agm_quorum_basis_verified",
        "agm_quorum_evidence_ref",
        "agm_quorum_required",
    } <= agm005_fact_keys
    assert all(
        fact["mapping_status"]
        in {
            "CANDIDATE_MAPPING_REQUIRES_ISSUER_AUTHENTICATION",
            "UNRESOLVED_EVIDENCE_TYPE_REQUIRES_COUNSEL",
        }
        for fact in agm005["applicability"]["required_facts"]
    )


    # The formerly generic evidence placeholders now have rule-specific candidate contracts.
    unresolved = [
        (rule["rule_id"], fact["fact_key"])
        for rule in data["rules"]
        for fact in rule["applicability"]["required_facts"]
        if fact["mapping_status"] == "UNRESOLVED_EVIDENCE_TYPE_REQUIRES_COUNSEL"
    ]
    assert unresolved == []
    resolved_fact_keys = {
        (rule["rule_id"], fact["fact_key"])
        for rule in data["rules"]
        for fact in rule["applicability"]["required_facts"]
    }
    assert ("AGM-003", "short_notice_consent_evidence_ref") in resolved_fact_keys
    assert ("AUD-001", "first_auditor_appointed") in resolved_fact_keys
    assert ("BOD-002", "board_meeting_notice_given") in resolved_fact_keys
    assert ("CAP-002", "registrar_extension_evidence_ref") in resolved_fact_keys
    assert ("DIR-001", "appointment_delay_days") in resolved_fact_keys
    assert ("TAX-002", "annual_turnover_bdt") in resolved_fact_keys
    assert ("TR-003", "aoa_transfer_restriction") in resolved_fact_keys
    assert ("BOD-003", "board_minutes_prepared") in resolved_fact_keys
    assert ("CAP-001", "articles_authority_evidence_ref") in resolved_fact_keys
    assert ("DEF-001", "evidence_ref") in resolved_fact_keys
    assert all(
        fact["candidate_evidence_contract"]["evidence_type"]
        != "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED"
        for rule in data["rules"]
        for fact in rule["applicability"]["required_facts"]
    )

    # No workpack entry can silently become a legal or product approval.
    assert data["coverage"]["independently_verified_issuers"] == 0
    assert data["coverage"]["complete_fact_to_evidence_mappings"] == 0
    assert data["coverage"]["approved_rules"] == 0
    assert data["coverage"]["rules_with_primary_source_hash"] == 85
    assert data["coverage"]["rules_without_primary_source_hash"] == 0
    assert data["coverage"]["seed_rule_claims"] == 85
    assert data["coverage"]["seed_fact_candidate_rules"] == 85
    assert data["coverage"]["fact_inventory_rules"] == 85
    assert data["coverage"]["rules_with_candidate_evidence_roles"] == 85
    assert data["coverage"]["fact_records_with_candidate_evidence_contract"] == 292
    assert data["coverage"]["fact_records_unresolved_evidence_type"] == 0
    assert sum(len(rule["evidence_contract"]["evidence_roles"]) for rule in data["rules"]) == 304
    assert data["coverage"]["complete_fact_to_evidence_mappings"] == 0
