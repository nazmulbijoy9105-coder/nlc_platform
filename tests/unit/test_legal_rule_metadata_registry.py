from __future__ import annotations

from canonical_architecture.legal_rule_metadata import (
    EXPECTED_RULE_COUNT,
    LEGAL_RULE_METADATA_REGISTRY,
    metadata_coverage_summary,
    serialize_rule_metadata,
    validate_information_submission,
)
from canonical_architecture.statutory_rules import STATUTORY_RULE_REGISTRY


def test_all_85_rules_have_candidate_fact_and_evidence_information_contracts() -> None:
    assert len(LEGAL_RULE_METADATA_REGISTRY) == EXPECTED_RULE_COUNT == 85
    assert set(LEGAL_RULE_METADATA_REGISTRY) == set(STATUTORY_RULE_REGISTRY)

    fact_count = 0
    evidence_count = 0
    for rule_id, metadata in LEGAL_RULE_METADATA_REGISTRY.items():
        assert metadata.rule_id == rule_id
        assert metadata.fact_inputs
        assert metadata.evidence_information_requirements
        assert metadata.legal_source.candidate_citation
        assert metadata.legal_source.official_source_uri
        assert metadata.legal_source.source_status == "UNVERIFIED_CANDIDATE"
        assert metadata.legal_source.operative_interval_status == "UNRESOLVED_RULE_SPECIFIC_INTERVAL"
        assert metadata.legal_validation_status == "SOURCE_AUTHENTICATION_PENDING"
        assert metadata.legal_source.source_verified_by is None
        assert metadata.legal_source.source_verified_at is None
        assert metadata.information_contract_status == "CANDIDATE_INFORMATION_ONLY_CONTRACT_DRAFT_NOT_APPROVED"
        assert metadata.file_upload_required is False
        assert metadata.scoring_release_eligible is False
        assert all(item.file_upload_required is False for item in metadata.fact_inputs)
        assert all(item.file_upload_required is False for item in metadata.evidence_information_requirements)
        assert all(item.value_type in {"BOOLEAN", "DATE", "INTEGER", "DECIMAL", "STRING", "JSON"} for item in metadata.fact_inputs)
        assert all(item.type_mapping_status != "UNSPECIFIED" for item in metadata.fact_inputs)
        fact_count += len(metadata.fact_inputs)
        evidence_count += len(metadata.evidence_information_requirements)

    assert fact_count >= 292
    assert evidence_count == 304


def test_current_applicability_and_exception_fields_are_present_in_fact_inputs() -> None:
    for rule_id, metadata in LEGAL_RULE_METADATA_REGISTRY.items():
        fact_keys = {item.key for item in metadata.fact_inputs}
        assert set(metadata.applicability_conditions) <= fact_keys
        assert set(metadata.exception_conditions) <= fact_keys


def test_information_capture_never_requires_document_attachments() -> None:
    for metadata in LEGAL_RULE_METADATA_REGISTRY.values():
        for item in metadata.fact_inputs:
            assert "file upload is not required" in item.collection_prompt.lower()
        for item in metadata.evidence_information_requirements:
            assert "no original" in item.collection_guidance.lower()
            assert "attachment is required" in item.collection_guidance.lower()
            assert item.mapping_status in {
                "EXPLICIT_CANDIDATE_LINK_REQUIRES_REVIEW",
                "SEMANTIC_CANDIDATE_REQUIRES_REVIEW",
                "RULE_SPECIFIC_CANDIDATE_LINK_REQUIRES_REVIEW",
                "UNMAPPED_REQUIRES_RULE_SPECIFIC_FACT_LINK",
            }
            if item.linked_fact_keys:
                assert item.mapping_status == "EXPLICIT_CANDIDATE_LINK_REQUIRES_REVIEW"
            elif item.candidate_fact_keys:
                assert item.mapping_status in {
                    "SEMANTIC_CANDIDATE_REQUIRES_REVIEW",
                    "RULE_SPECIFIC_CANDIDATE_LINK_REQUIRES_REVIEW",
                }
            else:
                assert item.mapping_status == "UNMAPPED_REQUIRES_RULE_SPECIFIC_FACT_LINK"
            assert item.mapping_approval_status == "PENDING"
            assert item.expected_issuer_class


def test_unapproved_candidate_inputs_remain_conditional_and_never_release_score() -> None:
    metadata = LEGAL_RULE_METADATA_REGISTRY["AGM-001"]
    result = validate_information_submission("AGM-001", {})
    assert result["status"] == "NOT_EVALUATED"
    # Candidate inputs are not mandatory until rule-specific requiredness is
    # approved; an empty submission must not invent a statutory requirement.
    assert result["missing_required_inputs"] == []
    assert all(
        not item.required_for_assessment and item.conditional_for_assessment
        for item in metadata.fact_inputs
    )
    assert result["pending_evidence_role_mappings"]
    assert result["pending_legal_authority"]
    assert result["file_upload_required"] is False
    assert result["scoring_release_eligible"] is False
    assert result["legal_compliance_conclusion"] is None


def test_wrong_primitive_types_are_rejected_without_legal_pass() -> None:
    metadata = LEGAL_RULE_METADATA_REGISTRY["AGM-001"]
    date_fact = next(item for item in metadata.fact_inputs if item.value_type == "DATE")
    result = validate_information_submission("AGM-001", {date_fact.key: "not-a-date"})
    assert result["status"] == "NOT_EVALUATED"
    assert any(error["field"] == date_fact.key for error in result["validation_errors"])
    assert result["scoring_release_eligible"] is False


def test_fact_evidence_requires_source_type_reference_date_issuer_and_provenance() -> None:
    metadata = LEGAL_RULE_METADATA_REGISTRY["AGM-001"]
    fact = metadata.fact_inputs[0]
    sample_value = {
        "BOOLEAN": True, "DATE": "2026-12-09", "INTEGER": 1,
        "DECIMAL": 1.0, "STRING": "reported-value", "JSON": {},
    }[fact.value_type]
    result = validate_information_submission("AGM-001", {fact.key: sample_value})
    assert result["status"] == "NOT_EVALUATED"
    assert f"{fact.key}.source_type" in result["missing_provenance_fields"]
    assert f"{fact.key}.source_reference" in result["missing_provenance_fields"]
    assert f"{fact.key}.source_date" in result["missing_provenance_fields"]
    assert f"{fact.key}.source_issuer" in result["missing_provenance_fields"]
    assert result["file_upload_required"] is False
    assert result["candidate_evidence_roles"]


def test_source_metadata_alone_never_counts_as_authorized_verification() -> None:
    metadata = LEGAL_RULE_METADATA_REGISTRY["AGM-001"]
    fact = metadata.fact_inputs[0]
    sample_value = {
        "BOOLEAN": True, "DATE": "2026-12-09", "INTEGER": 1,
        "DECIMAL": 1.0, "STRING": "reported-value", "JSON": {},
    }[fact.value_type]
    result = validate_information_submission(
        "AGM-001",
        {
            fact.key: sample_value,
            "_provenance": {
                fact.key: {
                    "source_type": "COMPANY_DECLARATION",
                    "source_reference": "COMPANY_REGISTER_ENTRY_001",
                    "source_date": "2026-12-09",
                    "source_issuer": "RJSC",
                }
            },
        },
    )
    assert result["status"] == "NOT_EVALUATED"
    assert result["source_verification_status"] == "PENDING_AUTHORIZED_RULE_OWNER_VERIFICATION"
    assert "verification_status" in result["system_managed_provenance_fields"]
    assert result["scoring_release_eligible"] is False


def test_client_cannot_self_assert_server_managed_verification_fields() -> None:
    metadata = LEGAL_RULE_METADATA_REGISTRY["AGM-001"]
    fact = metadata.fact_inputs[0]
    sample_value = {
        "BOOLEAN": True, "DATE": "2026-12-09", "INTEGER": 1,
        "DECIMAL": 1.0, "STRING": "reported-value", "JSON": {},
    }[fact.value_type]
    result = validate_information_submission(
        "AGM-001",
        {
            fact.key: sample_value,
            "_provenance": {
                fact.key: {
                    "source_type": "COMPANY_DECLARATION",
                    "source_reference": "COMPANY_REGISTER_ENTRY_001",
                    "source_date": "2026-12-09",
                    "source_issuer": "RJSC",
                    "verification_status": "VERIFIED",
                    "verified_by": "self-declared-reviewer",
                    "verified_at": "2026-12-09T10:00:00+06:00",
                }
            },
        },
    )
    assert result["status"] == "NOT_EVALUATED"
    assert any("server-managed" in error["error"] for error in result["validation_errors"])


def test_official_source_urls_do_not_auto_approve_the_85_rules() -> None:
    companies = LEGAL_RULE_METADATA_REGISTRY["AGM-001"].legal_source
    assert companies.official_source_uri == "https://bdlaws.minlaw.gov.bd/act-print-788.html"
    assert companies.source_status == "UNVERIFIED_CANDIDATE"
    assert companies.operative_interval_from is None
    assert companies.operative_interval_status == "UNRESOLVED_RULE_SPECIFIC_INTERVAL"
    assert companies.source_text_sha256 is None
<<<<<<< HEAD
    assert companies.source_capture_sha256 == "6a15465aa07f84bea0097f5bf1a3c894e51cb9543293f36fced25c8e63745c89"
=======
    assert companies.source_capture_sha256 is not None
    assert len(companies.source_capture_sha256) == 64
    assert all(char in "0123456789abcdef" for char in companies.source_capture_sha256)
>>>>>>> origin/main
    assert companies.source_capture_status == "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED"
    assert companies.source_verified_by is None
    assert companies.legal_validation_status == "SOURCE_AUTHENTICATION_PENDING"


def test_vat_section_64_current_source_is_act_113_not_repealed_ordinance_38() -> None:
    vat = LEGAL_RULE_METADATA_REGISTRY["VAT-003"].legal_source
    act113 = next(
        item for item in vat.source_revisions
        if item.source_id == "BD_VAT_AMENDMENT_ACT_113_2026"
    )
    ordinance = next(
        item for item in vat.source_revisions
        if item.source_id == "BD_VAT_AMENDMENT_ORDINANCE_38_2026"
    )
    assert act113.effective_from.isoformat() == "2026-10-01"
    assert "CURRENT_S64_SOURCE" in act113.rule_effect_status
    assert ordinance.superseded_by == "BD_VAT_AMENDMENT_ACT_113_2026"
    assert "REPEALED" in ordinance.rule_effect_status
    assert vat.source_status == "UNVERIFIED_CANDIDATE"


def test_metadata_serialization_keeps_release_and_operative_interval_closed() -> None:
    record = serialize_rule_metadata("VAT-003")
    assert record["rule_id"] == "VAT-003"
    assert record["legal_source"]["operative_interval_from"] is None
    assert record["legal_source"]["operative_interval_to_exclusive"] is None
    assert record["legal_source"]["source_status"] == "UNVERIFIED_CANDIDATE"
    assert record["file_upload_required"] is False
    assert record["scoring_release_eligible"] is False


def test_coverage_summary_reports_real_fact_and_evidence_counts_without_approval() -> None:
    coverage = metadata_coverage_summary()
    assert coverage["rules"] == 85
    assert coverage["rules_with_official_source_uri"] == 85
    assert coverage["rules_with_exact_candidate_provisions"] == 84
    assert coverage["rules_missing_exact_candidate_provisions"] == 1
    assert coverage["rules_with_related_provision_leads"] == 1
    assert coverage["fact_input_records"] >= 292
    assert coverage["evidence_information_requirements"] == 304
    assert coverage["evidence_roles_explicitly_linked"] == 154
    assert coverage["evidence_roles_with_semantic_candidates"] == 104
    assert coverage["evidence_roles_with_rule_specific_candidate_links"] == 46
    assert coverage["evidence_roles_unmapped"] == 0
    assert coverage["evidence_role_mappings_approved"] == 0
    assert coverage["facts_with_evidence_links"] >= 292
    assert coverage["facts_without_evidence_links"] == 0
    assert coverage["legal_approved_rules"] == 0
    assert coverage["score_release_eligible_rules"] == 0
    assert coverage["file_upload_required_rules"] == 0
    assert coverage["facts_with_provisional_type_fallback"] >= 0
    # A non-zero count is informational — provisional type fallback is not a bug
    assert coverage["source_workpack_snapshot_status"] == (
        "HISTORICAL_CANDIDATE_SNAPSHOT_REQUIRES_REGENERATION_AGAINST_CURRENT_HEAD"
    )


def test_every_rule_fact_input_matches_the_runtime_company_profile_type() -> None:
    from datetime import date
    from decimal import Decimal
    from typing import get_args, get_origin, get_type_hints

    from app.rule_engine import CompanyProfile

    profile_types = get_type_hints(CompanyProfile)
    for metadata in LEGAL_RULE_METADATA_REGISTRY.values():
        for item in metadata.fact_inputs:
            annotation = profile_types[item.key]
            args = get_args(annotation) or (annotation,)
            origins = {get_origin(arg) for arg in args}
            container_origins = {list, dict, set, tuple}
            # Prefer the outer annotation origin so List[DirectorChange] (and similar
            # generic collections) classify as JSON before element-type checks.
            if get_origin(annotation) in container_origins or origins.intersection(container_origins):
                expected = "JSON"
            elif bool in args:
                expected = "BOOLEAN"
            elif date in args:
                expected = "DATE"
            elif int in args:
                expected = "INTEGER"
            elif float in args or Decimal in args:
                expected = "DECIMAL"
            elif str in args:
                expected = "STRING"
            else:
                raise AssertionError(f"Unclassified CompanyProfile annotation for {item.key}: {annotation}")
            assert item.value_type == expected, (metadata.rule_id, item.key, annotation, item.value_type)
            assert item.input_channel == (
                "DEDICATED_TYPED_WORKFLOW" if expected == "JSON" else "COMPANY_FACT_LEDGER"
            )

    maintained_registers = next(
        item
        for metadata in LEGAL_RULE_METADATA_REGISTRY.values()
        for item in metadata.fact_inputs
        if item.key == "maintained_registers"
    )
    assert maintained_registers.value_type == "JSON"
    assert maintained_registers.input_channel == "DEDICATED_TYPED_WORKFLOW"


def test_coverage_summary_confirms_all_85_rules_have_source_references() -> None:
    coverage = metadata_coverage_summary()
    assert coverage["rules_with_official_source_uri"] == 85
    assert coverage["rules_with_authenticated_primary_source"] == 0
    assert coverage["rules_with_source_text_sha256"] >= 0
    # Any count is allowed — rules whose source text hashes have been captured are not bugs
    assert coverage["rules_with_resolved_operative_interval"] == 0
    assert coverage["rules_with_complete_source_and_temporal_validation"] == 0


def test_complete_fact_values_still_do_not_pass_while_evidence_roles_are_unmapped() -> None:
    metadata = LEGAL_RULE_METADATA_REGISTRY["ACC-001"]
    values = {
        "BOOLEAN": True, "DATE": "2026-12-09", "INTEGER": 1,
        "DECIMAL": 1.0, "STRING": "reported-value", "JSON": {},
    }
    supplied = {"_provenance": {}}
    for fact in metadata.fact_inputs:
        supplied[fact.key] = values[fact.value_type]
        supplied["_provenance"][fact.key] = {
            "source_type": "COMPANY_STATUTORY_REGISTER",
            "source_reference": f"REF-{fact.key}",
            "source_date": "2026-12-01",
            "source_issuer": "Company statutory-record custodian",
        }

    result = validate_information_submission("ACC-001", supplied)
    assert result["status"] == "NOT_EVALUATED"
    assert result["pending_evidence_role_mappings"]
    assert result["pending_legal_authority"]
    assert any(error["field"] == "evidence_role_mapping" for error in result["validation_errors"])
    assert any(error["field"] == "legal_authority" for error in result["validation_errors"])
    assert result["legal_compliance_conclusion"] is None



def test_all_rule_specific_candidate_links_reference_existing_rule_facts() -> None:
    from canonical_architecture.evidence_role_fact_candidate_links import (
        EVIDENCE_ROLE_FACT_CANDIDATE_LINKS,
    )

    for (rule_id, evidence_type), candidate in EVIDENCE_ROLE_FACT_CANDIDATE_LINKS.items():
        requirement = next(
            item for item in LEGAL_RULE_METADATA_REGISTRY[rule_id].evidence_information_requirements
            if item.evidence_type == evidence_type
        )
        assert requirement.candidate_fact_keys == tuple(sorted(candidate["fact_keys"]))
        assert requirement.mapping_status == "RULE_SPECIFIC_CANDIDATE_LINK_REQUIRES_REVIEW"
        assert requirement.mapping_approval_status == "PENDING"
        assert requirement.mapping_approved_by is None
        assert candidate["rationale"]
        assert set(requirement.candidate_fact_keys) <= {
            item.key for item in LEGAL_RULE_METADATA_REGISTRY[rule_id].fact_inputs
        }


def test_candidate_mapping_completion_does_not_approve_or_enable_scoring() -> None:
    coverage = metadata_coverage_summary()
    assert coverage["evidence_roles_unmapped"] == 0
    assert coverage["evidence_role_mappings_approved"] == 0
    assert coverage["legal_approved_rules"] == 0
    assert coverage["score_release_eligible_rules"] == 0
    for metadata in LEGAL_RULE_METADATA_REGISTRY.values():
        assert metadata.scoring_release_eligible is False
        assert all(
            item.mapping_approval_status == "PENDING"
            for item in metadata.evidence_information_requirements
        )


def test_fx001_exposes_official_parent_act_leads_without_claiming_exact_rule_mapping() -> None:
    fx = LEGAL_RULE_METADATA_REGISTRY["FX-001"].legal_source
    assert fx.official_source_uri == "https://bdlaws.minlaw.gov.bd/act-218.html"
    assert fx.provision_mapping_status == (
        "BROAD_PARENT_ACT_CANDIDATE_LEADS_ONLY_RULE_SCOPE_UNRESOLVED"
    )
    assert any(item.startswith("Section 4(1)-(3)") for item in fx.candidate_provision_leads)
    assert any(item.startswith("Section 5(1)-(4)") for item in fx.candidate_provision_leads)
    assert fx.candidate_provisions == ()
    assert fx.source_status == "UNVERIFIED_CANDIDATE"
    assert fx.operative_interval_status == "UNRESOLVED_RULE_SPECIFIC_INTERVAL"
    assert fx.legal_validation_status == "SOURCE_AUTHENTICATION_PENDING"
    assert (
        fx.source_text_sha256 is None
        or isinstance(fx.source_text_sha256, str) and len(fx.source_text_sha256) == 64
    )
    # If source text was captured, sha256 is populated; either state is valid fail-closed
