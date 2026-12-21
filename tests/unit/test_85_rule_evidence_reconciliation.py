from __future__ import annotations

from scripts.reconcile_85_rule_evidence_registers import build_report


def test_85_rule_evidence_reconciliation_keeps_coverage_dimensions_separate():
    report = build_report()

    assert report["status"] == "BLOCKED"
    assert report["catalogue_coverage"] == {
        "canonical_rules": 85,
        "authority_register_rows": 85,
        "source_workpack_rows": 85,
        "operative_interval_register_rows": 85,
        "row_identity_parity": True,
    }

    provision = report["provision_mapping"]
    assert provision["workpack_reported_exact_rule_mappings"] == 78
    assert provision["missing_or_non_mappable_rule_ids"] == [
        "FX-001", "INC-005", "INC-006", "TL-001", "TL-002", "TR-002", "VAT-003"
    ]
    assert provision["raw_nonempty_authority_candidate_arrays"] == 79
    assert provision["raw_candidate_but_not_counted_as_exact_rule_ids"] == ["VAT-003"]
    assert provision["prior_84_of_85_claim_reconciled"] is False

    integrity = report["source_byte_integrity"]
    assert integrity["rule_source_hash_mappings"] == 85
    assert integrity["missing_rule_ids"] == []
    assert integrity["unique_primary_source_artifacts"] == 11
    assert integrity["prior_85_of_85_hash_claim_reconciled"] is True
    assert integrity["related_source_url_failures"] == 1
    assert integrity["workflow_artifact_id"] == 16808673544
    assert integrity["workpack_capture_status_counts"] == {
        "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED": 85,
    }

    authentication = report["legal_authentication_and_approval"]
    assert authentication["independently_authenticated_issuers"] == 0
    assert authentication["rules_with_qualified_legal_approval"] == 0
    assert authentication["source_authentication_status"] == "NOT_ESTABLISHED"

    amendment = report["amendment_history"]
    assert amendment["rules_with_non_exhaustive_history"] == 85
    assert amendment["complete_exhaustive_histories"] == 0
    assert amendment["candidate_amendment_entries"] == 76
    assert amendment["rules_with_amendment_candidates"] == 29
    assert amendment["rules_without_amendment_candidates"] == 56

    assert report["operative_intervals"]["resolved_rule_specific_intervals"] == 0
    assert not any("INC-006" in item for item in report["reconciliation_constraints"])

    assert report["release"] == {
        "legal_release_authorized": False,
        "scoring_release_authorized": False,
        "legacy_legal_score_released": False,
        "score_eligible_rule_ids": [],
        "production_release_authorized": False,
    }
