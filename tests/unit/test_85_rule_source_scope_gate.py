from __future__ import annotations

import pytest

from tools.validate_85_rule_source_scope_gate import validate_source_scope_gate


def fixture_data():
    ids = [f"R-{index:03d}" for index in range(1, 86)]
    core_ids = set(ids[:28])
    scope = {
        "rules": [
            {
                "rule_id": rule_id,
                "scope_class": (
                    "IN_SCOPE_RJSC" if rule_id in core_ids
                    else "PARTIAL" if rule_id == "INC-006"
                    else "OUT_OF_SCOPE"
                ),
            }
            for rule_id in ids
        ]
    }
    # Replace one non-core ID with the actual conditional INC-006 identity.
    scope["rules"][28]["rule_id"] = "INC-006"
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
    }
    return manifest, report, scope


def test_84_of_85_hashes_pass_when_only_conditional_inc006_is_unmapped():
    manifest, report, scope = fixture_data()
    result = validate_source_scope_gate(manifest, report, scope)
    assert result["total_primary_source_hash_mappings"] == 84
    assert result["missing_rule_ids"] == ["INC-006"]
    assert result["rjsc_core_rule_count"] == 28
    assert result["rjsc_core_rules_with_primary_source_hash"] == 28
    assert result["rjsc_core_source_capture_status"] == "COMPLETE"
    assert result["legal_verification_established"] is False
    assert result["scoring_release_authorized"] is False


def test_missing_core_rule_hash_blocks_even_when_total_is_84():
    manifest, report, scope = fixture_data()
    report["rules_with_primary_source_hash"].remove("R-001")
    report["rules_missing_primary_source_hash"] = ["INC-006", "R-001"]
    report["rules_with_primary_source_hash_count"] = 83
    report["rules_missing_primary_source_hash_count"] = 2
    with pytest.raises(ValueError, match="core RJSC rules without primary-source hashes"):
        validate_source_scope_gate(manifest, report, scope)


def test_unexpected_non_core_gap_blocks():
    manifest, report, scope = fixture_data()
    report["rules_with_primary_source_hash"].remove("R-030")
    report["rules_missing_primary_source_hash"] = ["INC-006", "R-030"]
    report["rules_with_primary_source_hash_count"] = 83
    report["rules_missing_primary_source_hash_count"] = 2
    with pytest.raises(ValueError, match="unexpected unmapped rule IDs"):
        validate_source_scope_gate(manifest, report, scope)


def test_failed_core_source_acquisition_blocks():
    manifest, report, scope = fixture_data()
    manifest["failed_or_rejected_product_scope_source_urls"] = 1
    with pytest.raises(ValueError, match="failed/rejected RJSC source URLs"):
        validate_source_scope_gate(manifest, report, scope)


def test_inc006_cannot_become_an_allowed_missing_core_rule():
    manifest, report, scope = fixture_data()
    scope["rules"][28]["scope_class"] = "IN_SCOPE_RJSC"
    with pytest.raises(ValueError, match="core RJSC rules without primary-source hashes"):
        validate_source_scope_gate(manifest, report, scope)
