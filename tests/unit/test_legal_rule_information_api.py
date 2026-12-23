import asyncio
from datetime import date

import pytest
from fastapi import HTTPException

from app.api.legal_provenance import (
    RuleInformationValidationRequest,
    get_rule_information_schema,
    list_rule_information_schema,
    router,
    validate_rule_information,
)


def test_authenticated_rule_information_api_exposes_all_85_schemas_without_uploads() -> None:
    payload = asyncio.run(list_rule_information_schema())
    assert len(payload["rules"]) == 85
    assert payload["file_upload_required"] is False
    assert payload["coverage"]["evidence_role_mappings_approved"] == 0
    assert payload["coverage"]["rules_with_authenticated_primary_source"] == 0
    assert payload["coverage"]["rules_with_complete_source_and_temporal_validation"] == 0
    assert all(rule["file_upload_required"] is False for rule in payload["rules"])
    paths = {route.path for route in router.routes}
    assert "/legal-provenance/rules/information-schema" in paths
    assert "/legal-provenance/rules/{rule_id}/information-schema" in paths
    assert "/legal-provenance/rules/{rule_id}/validate-information" in paths


def test_rule_information_schema_returns_structured_source_and_fact_fields() -> None:
    payload = asyncio.run(get_rule_information_schema("AGM-001"))
    assert payload["rule_id"] == "AGM-001"
    assert payload["legal_source"]["official_source_uri"]
    assert payload["fact_inputs"]
    assert payload["evidence_information_requirements"]
    assert payload["file_upload_required"] is False
    assert payload["scoring_release_eligible"] is False


def test_rule_information_validation_never_issues_legal_pass_or_accepts_client_verification() -> None:
    body = RuleInformationValidationRequest(
        facts={"agm_held": True},
        source_information={
            "agm_held": {
                "source_type": "COMPANY_STATUTORY_REGISTER",
                "source_reference": "AGM-MINUTES-2026-01",
                "source_date": date(2026, 6, 30).isoformat(),
                "source_issuer": "Company statutory-record custodian",
            }
        },
    )
    payload = asyncio.run(validate_rule_information("AGM-001", body))
    assert payload["status"] == "NOT_EVALUATED"
    assert payload["legal_compliance_conclusion"] is None
    assert payload["file_upload_required"] is False
    assert payload["scoring_release_eligible"] is False
    assert payload["source_verification_status"] == "PENDING_AUTHORIZED_RULE_OWNER_VERIFICATION"


def test_rule_information_api_rejects_unknown_rule_id() -> None:
    with pytest.raises(HTTPException) as exc:
        asyncio.run(get_rule_information_schema("UNKNOWN-999"))
    assert exc.value.status_code == 404

def test_candidate_and_conditional_fact_inputs_are_not_mandatory_without_approval() -> None:
    from canonical_architecture.legal_rule_metadata import _fact_input

    candidate = _fact_input("AGM-001", {
        "fact_key": "agm_held",
        "mapping_status": "RULE_SPECIFIC_CANDIDATE_EVIDENCE_LINK_REQUIRES_REVIEW",
    })
    assert candidate.required_for_assessment is False
    assert candidate.conditional_for_assessment is True
    assert candidate.requiredness_status == "CANDIDATE_OR_CONDITIONAL_INPUT_NOT_MANDATORY"

    approved = _fact_input("AGM-001", {
        "fact_key": "agm_held",
        "required_for_assessment": True,
        "requiredness_approval_status": "APPROVED",
    })
    assert approved.required_for_assessment is True
    assert approved.conditional_for_assessment is False
    assert approved.requiredness_status == "APPROVED_RULE_SPECIFIC_MANDATORY_INPUT"
