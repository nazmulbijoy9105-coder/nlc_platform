"""NLC's company intake boundary is private-limited only."""

import asyncio
from datetime import date

import pytest
from pydantic import ValidationError

from app.api.companies import CompanyCreateRequest
from app.models.enums import CompanyType
from app.services.company_service import CompanyService


def _payload(**overrides):
    values = {
        "company_name": "Example Private Limited",
        "registration_number": "C-12345",
        "incorporation_date": date(2020, 1, 1),
        "registered_address": "Dhaka, Bangladesh",
    }
    values.update(overrides)
    return values


@pytest.mark.parametrize(
    "company_type",
    [
        CompanyType.PUBLIC_LIMITED.value,
        CompanyType.ONE_PERSON.value,
        CompanyType.FOREIGN_BRANCH.value,
        None,
    ],
)
def test_api_schema_rejects_every_explicit_non_private_company_type(company_type):
    with pytest.raises(ValidationError):
        CompanyCreateRequest(**_payload(company_type=company_type))


def test_api_schema_defaults_omitted_company_type_to_private_limited():
    request = CompanyCreateRequest(**_payload())
    assert request.company_type is CompanyType.PRIVATE_LIMITED


def test_api_schema_accepts_explicit_private_limited_type():
    request = CompanyCreateRequest(**_payload(company_type="PRIVATE_LIMITED"))
    assert request.company_type is CompanyType.PRIVATE_LIMITED


@pytest.mark.parametrize(
    "company_type",
    [
        CompanyType.PUBLIC_LIMITED,
        CompanyType.ONE_PERSON,
        CompanyType.FOREIGN_BRANCH,
    ],
)
def test_service_layer_rejects_non_private_company_creation(company_type):
    service = object.__new__(CompanyService)
    with pytest.raises(ValueError, match="only PRIVATE_LIMITED"):
        asyncio.run(
            service.create_company(
                registration_number="C-12345",
                company_name="Example Company",
                company_type=company_type,
                incorporation_date=date(2020, 1, 1),
                financial_year_end=date(2020, 12, 31),
            )
        )
