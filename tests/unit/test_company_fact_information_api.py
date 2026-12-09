from datetime import date
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.api.documents import CompanyFactAssertionRequest, router


def test_information_fact_request_requires_structured_source_metadata() -> None:
    request = CompanyFactAssertionRequest(
        fact_key="incorporation_date",
        fact_value="2020-01-15",
        observed_on=date(2026, 12, 1),
        source_type="RJSC_PORTAL",
        source_reference="RJSC:INC-CERT:2020-001",
        source_date=date(2020, 1, 15),
        source_issuer="Registrar of Joint Stock Companies and Firms",
    )
    assert request.source_type == "RJSC_PORTAL"
    assert request.source_reference == "RJSC:INC-CERT:2020-001"
    assert request.source_date == date(2020, 1, 15)
    assert request.source_issuer.startswith("Registrar")


def test_information_fact_request_rejects_missing_source_metadata() -> None:
    with pytest.raises(ValidationError):
        CompanyFactAssertionRequest(
            fact_key="incorporation_date",
            fact_value="2020-01-15",
            observed_on=date(2026, 12, 1),
        )


def test_company_fact_information_endpoint_does_not_require_document_management_entitlement() -> None:
    route = next(
        route for route in router.routes
        if getattr(route, "path", None) == "/facts/company/{company_id}"
        and "POST" in getattr(route, "methods", set())
    )
    dependency_names = [
        getattr(dependency.call, "__qualname__", getattr(dependency.call, "__name__", ""))
        for dependency in route.dependant.dependencies
    ]
    assert not any("require_entitlement" in name for name in dependency_names)
    assert "without a document upload" in route.summary.lower()
