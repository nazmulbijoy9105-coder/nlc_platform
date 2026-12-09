from __future__ import annotations

from canonical_architecture.legal_rule_metadata import (
    EXPECTED_RULE_COUNT,
    LEGAL_RULE_METADATA_REGISTRY,
    serialize_rule_metadata,
    validate_information_submission,
)
from canonical_architecture.statutory_rules import STATUTORY_RULE_REGISTRY


def test_all_85_rules_have_structured_legal_metadata_and_information_inputs() -> None:
    assert len(LEGAL_RULE_METADATA_REGISTRY) == EXPECTED_RULE_COUNT == 85
    assert set(LEGAL_RULE_METADATA_REGISTRY) == set(STATUTORY_RULE_REGISTRY)

    for rule_id, metadata in LEGAL_RULE_METADATA_REGISTRY.items():
        assert metadata.rule_id == rule_id
        assert metadata.legal_source.jurisdiction == "Bangladesh"
        assert metadata.legal_source.candidate_citation
        assert metadata.legal_source.source_status == "UNVERIFIED_CANDIDATE"
        assert metadata.legal_source.official_source_uri is None
        assert metadata.legal_validation_status == "UNVERIFIED_CANDIDATE_REQUIRES_SOURCE_VALIDATION"
        assert metadata.information_inputs
        assert metadata.file_upload_required is False
        assert metadata.scoring_release_eligible is False
        assert all(item.key and item.collection_prompt for item in metadata.information_inputs)
        assert all(item.provenance_fields for item in metadata.information_inputs)


def test_missing_required_information_is_not_evaluated_and_never_requires_files() -> None:
    rule_id = next(
        rule_id
        for rule_id, metadata in LEGAL_RULE_METADATA_REGISTRY.items()
        if any(item.required_for_assessment for item in metadata.information_inputs)
    )
    result = validate_information_submission(rule_id, {})

    assert result["status"] == "NOT_EVALUATED"
    assert result["missing_required_inputs"]
    assert result["file_upload_required"] is False
    assert result["scoring_release_eligible"] is False


def test_metadata_serialization_keeps_source_dates_explicitly_unset_until_verified() -> None:
    rule_id = sorted(LEGAL_RULE_METADATA_REGISTRY)[0]
    record = serialize_rule_metadata(rule_id)

    assert record["rule_id"] == rule_id
    assert record["legal_source"]["publication_date"] is None
    assert record["legal_source"]["commencement_date"] is None
    assert record["legal_source"]["effective_from"] is None
    assert record["file_upload_required"] is False
    assert record["scoring_release_eligible"] is False
