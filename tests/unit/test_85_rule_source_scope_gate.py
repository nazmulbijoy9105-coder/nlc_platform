from __future__ import annotations

import pytest

from tools.validate_85_rule_source_scope_gate import validate_source_scope_gate


def fixture_data():
    ids = [f"R-{index:03d}" for index in range(1, 85)] + ["INC-006"]
    core_ids = set(ids[:28])
    conditional_ids = set(ids[28:68]) | {"INC-006"}
    scope = {
        "rules": [
            {
                "rule_id": rule_id,
                "scope_class": (
                    "IN_SCOPE_RJSC" if rule_id in core_ids
                    else "PARTIAL" if rule_id in conditional_ids
                    else "OUT_OF_SCOPE"
                ),
            }
            for rule_id in ids
        ]
    }
    mapped = [rule_id for rule_id in ids if rule_id != "INC-006"]
    report = {
        "canonical_rule_count": 85,
        "rules_with_primary_source_hash": mapped,
        "rules_missing_primary_source_hash": ["INC-006"],
        "rules_with_primary_source_hash_count": 84,
        "rules_missing_primary_source_hash_count": 1,
    }
    manifest = {
        "failed_or_rejected_product_scope_source_urls": 0,
        "product_scope_rules_with_missing_source_urls": 0,
        "records": [],
    }
    hash_register = {
        "rules": [[rid, "SRC-PRIMARY" if rid != "INC-006" else None] for rid in ids],
        "sources": [{
            "source_id": "SRC-PRIMARY",
            "sha256": "a" * 64,
            "capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
        }],
        "historical_rule_source_mappings": [],
    }
    return manifest, report, scope, hash_register


def test_84_of_85_current_mappings_pass_when_only_conditional_inc006_is_unmapped():
    manifest, report, scope, hash_register = fixture_data()
    result = validate_source_scope_gate(manifest, report, scope, hash_register)
    assert result["current_run_primary_source_hash_mappings"] == 84
    assert result["current_run_missing_rule_ids"] == ["INC-006"]
    assert result["scope_classification_counts"] == {
        "IN_SCOPE_RJSC": 28, "PARTIAL": 41, "OUT_OF_SCOPE": 16
    }
    assert result["rjsc_core_rules_with_current_run_primary_source_hash"] == 28
    assert result["rjsc_core_source_capture_status"] == "COMPLETE"
    assert result["inc006_status"] == "UNRESOLVED_NO_CURRENT_SOURCE_BYTES"
    assert result["legal_verification_established"] is False
    assert result["scoring_release_authorized"] is False


def test_register_rule_source_pairs_must_match_hash_application_report():
    manifest, report, scope, hash_register = fixture_data()
    hash_register["rules"][0][1] = None
    with pytest.raises(ValueError, match="does not match the source-hash register"):
        validate_source_scope_gate(manifest, report, scope, hash_register)


def test_missing_core_rule_hash_blocks_even_when_total_is_84():
    manifest, report, scope, hash_register = fixture_data()
    report["rules_with_primary_source_hash"].remove("R-001")
    report["rules_missing_primary_source_hash"] = ["INC-006", "R-001"]
    report["rules_with_primary_source_hash_count"] = 83
    report["rules_missing_primary_source_hash_count"] = 2
    hash_register["rules"][0][1] = None
    with pytest.raises(ValueError, match="core RJSC rules without current-run primary-source hashes"):
        validate_source_scope_gate(manifest, report, scope, hash_register)


def test_non_core_capture_gaps_do_not_reclassify_or_block_core_gate():
    manifest, report, scope, hash_register = fixture_data()
    for rule_id in ("R-029", "R-069"):
        report["rules_with_primary_source_hash"].remove(rule_id)
        report["rules_missing_primary_source_hash"].append(rule_id)
        index = next(i for i, row in enumerate(hash_register["rules"]) if row[0] == rule_id)
        hash_register["rules"][index][1] = None
    report["rules_with_primary_source_hash_count"] = 82
    report["rules_missing_primary_source_hash_count"] = 3
    result = validate_source_scope_gate(manifest, report, scope, hash_register)
    assert result["rjsc_core_rules_with_current_run_primary_source_hash"] == 28
    assert result["scope_classification_counts"]["PARTIAL"] == 41
    assert result["scope_classification_counts"]["OUT_OF_SCOPE"] == 16


def test_inc006_cannot_become_an_allowed_missing_core_rule():
    manifest, report, scope, hash_register = fixture_data()
    scope["rules"][-1]["scope_class"] = "IN_SCOPE_RJSC"
    with pytest.raises(ValueError, match="scope classification counts"):
        validate_source_scope_gate(manifest, report, scope, hash_register)


def test_failed_core_source_acquisition_is_reported_individually():
    manifest, report, scope, hash_register = fixture_data()
    manifest["failed_or_rejected_product_scope_source_urls"] = 1
    manifest["records"] = [{
        "url": "https://bdlaws.example/act.pdf",
        "status": "DOWNLOAD_FAILED",
        "product_scope_required": True,
        "attempts": 5,
        "error": "connection reset",
        "rule_ids": ["R-001"],
    }]
    with pytest.raises(ValueError, match="https://bdlaws.example/act.pdf"):
        validate_source_scope_gate(
            manifest, report, scope, hash_register, acquisition_outcome="failure"
        )


def test_historical_source_mappings_are_not_counted_as_current_capture():
    manifest, report, scope, hash_register = fixture_data()
    hash_register["historical_rule_source_mappings"] = [["INC-006", "OLD-SOURCE-ID"]]
    result = validate_source_scope_gate(manifest, report, scope, hash_register)
    assert result["current_run_primary_source_hash_mappings"] == 84
    assert result["historical_rule_source_mapping_count"] == 1
