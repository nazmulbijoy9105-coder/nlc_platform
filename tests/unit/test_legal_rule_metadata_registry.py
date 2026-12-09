from __future__ import annotations

from canonical_architecture.legal_rule_metadata import (
    EXPECTED_RULE_COUNT,
    LEGAL_RULE_METADATA_REGISTRY,
    RULE_SPECIFIC_FACTS,
    serialize_rule_metadata,
    validate_information_submission,
)
from canonical_architecture.statutory_rules import STATUTORY_RULE_REGISTRY


def test_all_85_rules_have_structured_metadata_and_information_inputs() -> None:
    assert len(LEGAL_RULE_METADATA_REGISTRY) == EXPECTED_RULE_COUNT == 85
    assert set(LEGAL_RULE_METADATA_REGISTRY) == set(STATUTORY_RULE_REGISTRY)

    for rule_id, metadata in LEGAL_RULE_METADATA_REGISTRY.items():
        assert metadata.rule_id == rule_id
        assert metadata.legal_source.jurisdiction == "Bangladesh"
        assert metadata.legal_source.instrument_title
        assert metadata.legal_source.candidate_citation
        assert metadata.legal_source.source_status == "UNVERIFIED_CANDIDATE"
        assert metadata.legal_validation_status == "UNVERIFIED_CANDIDATE_REQUIRES_PRIMARY_SOURCE_AND_TEMPORAL_VALIDATION"
        assert metadata.information_inputs
        assert metadata.information_contract_status == "STRUCTURED_FIELDS_DEFINED_PENDING_RULE_SEMANTIC_VALIDATION"
        assert metadata.file_upload_required is False
        assert metadata.scoring_release_eligible is False
        assert all(item.key and item.collection_prompt for item in metadata.information_inputs)
        assert all(item.file_upload_required is False for item in metadata.information_inputs)
        assert not any(item.key == "documentary_evidence" for item in metadata.information_inputs)


def test_all_44_missing_applicability_rules_have_rule_specific_fact_contracts() -> None:
    metadata_ids_without_applicability = {
        rule_id for rule_id, metadata in LEGAL_RULE_METADATA_REGISTRY.items()
        if metadata.applicability_mapping_status == "RULE_SPECIFIC_SCOPE_INPUTS_DECLARED_PENDING_LEGAL_VALIDATION"
    }
    assert len(RULE_SPECIFIC_FACTS) == 44
    assert metadata_ids_without_applicability == set(RULE_SPECIFIC_FACTS)
    for rule_id in metadata_ids_without_applicability:
        assert LEGAL_RULE_METADATA_REGISTRY[rule_id].information_inputs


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


def test_wrong_primitive_types_are_rejected_without_legal_pass() -> None:
    rule_id = "AGM-001"
    result = validate_information_submission(
        rule_id,
        {
            "is_active": "yes",
            "incorporation_date": "not-a-date",
        },
    )
    assert result["status"] == "NOT_EVALUATED"
    assert result["validation_errors"]
    assert result["scoring_release_eligible"] is False


def test_reported_evidence_status_requires_structured_provenance_not_a_file() -> None:
    rule_id = "AGM-001"
    metadata = LEGAL_RULE_METADATA_REGISTRY[rule_id]
    evidence_status = next(
        item for item in metadata.information_inputs
        if item.kind == "EVIDENCE_STATUS"
    )
    result = validate_information_submission(
        rule_id,
        {
            "is_active": True,
            evidence_status.key: "PRESENT_REPORTED",
        },
    )
    assert result["status"] == "NOT_EVALUATED"
    assert any(key.endswith("_reference") for key in result["missing_required_inputs"])
    assert result["file_upload_required"] is False


def test_metadata_serialization_keeps_source_dates_unset_until_authenticated() -> None:
    rule_id = sorted(LEGAL_RULE_METADATA_REGISTRY)[0]
    record = serialize_rule_metadata(rule_id)

    assert record["rule_id"] == rule_id
    assert record["legal_source"]["publication_date"] is None
    assert record["legal_source"]["effective_from"] is None
    assert record["file_upload_required"] is False
    assert record["scoring_release_eligible"] is False



def test_official_source_urls_are_stored_without_auto_approving_legal_rules() -> None:
    companies = LEGAL_RULE_METADATA_REGISTRY["AGM-001"].legal_source
    assert companies.official_source_uri == "https://bdlaws.minlaw.gov.bd/act-788.html"
    assert "COMPANIES_ACT_1994" in companies.source_record_ids
    assert companies.commencement_date.isoformat() == "1994-12-01"
    assert companies.source_status == "UNVERIFIED_CANDIDATE"


def test_vat_section_64_uses_the_current_2026_act_113_revision_metadata() -> None:
    vat = LEGAL_RULE_METADATA_REGISTRY["VAT-002"].legal_source
    revision = next(
        item for item in vat.source_revisions
        if item.source_id == "VAT_AMENDMENT_ACT_2026_113"
    )
    assert revision.official_uri == "https://bdlaws.minlaw.gov.bd/upload/act/2026-11-26-10-27-01-Act-No.-113-of-2026.pdf"
    assert revision.commencement_date.isoformat() == "2026-10-01"
    assert vat.source_status == "UNVERIFIED_CANDIDATE"



def test_information_facts_require_typed_structured_provenance() -> None:
    result = validate_information_submission(
        "AGM-001",
        {"is_active": True},
    )
    assert result["status"] == "NOT_EVALUATED"
    assert any(field.startswith("is_active.") for field in result["missing_provenance_fields"])
    assert result["file_upload_required"] is False


def test_unverified_reported_information_cannot_become_a_legal_pass() -> None:
    result = validate_information_submission(
        "AGM-001",
        {
            "is_active": True,
            "_provenance": {
                "is_active": {
                    "source_type": "COMPANY_DECLARATION",
                    "source_reference": "BOARD_PROFILE",
                    "source_date": "2026-12-09",
                    "reported_by": "company_secretary",
                    "reported_at": "2026-12-09T10:00:00+06:00",
                    "verification_status": "UNVERIFIED",
                }
            },
        },
    )
    assert result["status"] == "NOT_EVALUATED"
    assert "is_active" in result["unverified_provenance_fields"]
    assert result["scoring_release_eligible"] is False
    assert result["file_upload_required"] is False
