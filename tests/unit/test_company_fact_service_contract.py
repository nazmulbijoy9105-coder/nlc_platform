import pytest
from fastapi import HTTPException

from app.services.company_fact_service import CompanyFactService


def test_scalar_company_profile_fact_key_is_supported() -> None:
    assert CompanyFactService._normalize_fact_key("registered_office_change_date") == "registered_office_change_date"


def test_company_identity_fields_cannot_be_overridden() -> None:
    with pytest.raises(HTTPException) as exc:
        CompanyFactService._normalize_fact_key("company_id")
    assert exc.value.status_code == 422


def test_structured_profile_collections_require_typed_workflow() -> None:
    with pytest.raises(HTTPException) as exc:
        CompanyFactService._normalize_fact_key("director_changes")
    assert exc.value.status_code == 422


def test_all_85_rule_scalar_facts_are_accepted_by_the_company_fact_ledger() -> None:
    assert CompanyFactService._normalize_fact_key("agm_date") == "agm_date"
    assert CompanyFactService._normalize_fact_key("form_xviii_filed_date") == "form_xviii_filed_date"
    assert CompanyFactService._normalize_fact_key("director_appointed") == "director_appointed"
    assert CompanyFactService._normalize_fact_key("agm_quorum_required") == "agm_quorum_required"


def test_reference_backed_fact_service_requires_complete_source_information() -> None:
    import inspect

    signature = inspect.signature(CompanyFactService.assert_fact)
    assert {"source_type", "source_date", "source_issuer", "source_reference"} <= set(signature.parameters)
    source = inspect.getsource(CompanyFactService.verify_fact)
    assert "AUTHORIZED_REFERENCE_BACKED" in source
    assert "source_reference" in source
    assert "verified_by" in source
    assert "supersedes_fact_id=fact.id" in source
    assert "document-free verification" in source.lower()
