"""Executable contracts for structured legal rule traceability."""
from datetime import date
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.api.legal_traceability import (
    AmendmentCreate,
    ProvisionCreate,
    router,
)


def _valid_provision(**overrides):
    payload = {
        "rule_id": "AGM-001",
        "source_id": uuid4(),
        "mapping_role": "PRIMARY_BASIS",
        "legal_proposition": "The company must hold its annual general meeting within the statutory period.",
        "section_number": "81",
        "subsection_number": "1",
        "exact_text": "A general meeting of every company shall be held once at least in every calendar year.",
        "language": "en",
        "effective_from": date(1994, 9, 12),
        "applicability_conditions": [{"fact": "company_is_active", "operator": "eq", "value": True}],
        "exceptions": [],
    }
    payload.update(overrides)
    return payload


def test_provision_requires_exact_locator_and_exact_text():
    provision = ProvisionCreate(**_valid_provision())
    assert provision.section_number == "81"
    assert provision.legal_proposition
    assert provision.exact_text

    with pytest.raises(ValidationError):
        ProvisionCreate(**_valid_provision(section_number=None, subsection_number=None))

    with pytest.raises(ValidationError):
        ProvisionCreate(**_valid_provision(exact_text=""))


def test_provision_effective_interval_is_half_open_and_validated():
    ProvisionCreate(**_valid_provision(
        effective_from=date(1994, 9, 12),
        effective_to=date(2020, 1, 1),
    ))
    with pytest.raises(ValidationError):
        ProvisionCreate(**_valid_provision(
            effective_from=date(2020, 1, 1),
            effective_to=date(1994, 9, 12),
        ))
    with pytest.raises(ValidationError):
        ProvisionCreate(**_valid_provision(
            effective_from=None,
            effective_to=date(2020, 1, 1),
        ))


def test_provision_cannot_self_assign_legal_approval():
    provision = ProvisionCreate(**_valid_provision())
    assert "legal_status" not in provision.model_fields
    assert "verified" not in provision.model_fields


def test_amendment_preserves_unknown_commencement_and_effective_dates():
    amendment = AmendmentCreate(
        amendment_source_id=uuid4(),
        amendment_type="SUBSTITUTED",
        amendment_citation="Companies (Amendment) Act, 2020, section 4",
        previous_text="Previous statutory wording.",
        amended_text="Replacement statutory wording.",
    )
    assert amendment.commencement_date is None
    assert amendment.effective_from is None


def test_amendment_rejects_inverted_effective_interval():
    with pytest.raises(ValidationError):
        AmendmentCreate(
            amendment_source_id=uuid4(),
            amendment_type="SUBSTITUTED",
            amendment_citation="Companies (Amendment) Act, 2020, section 4",
            effective_from=date(2021, 1, 1),
            effective_to=date(2020, 1, 1),
        )


def test_traceability_write_routes_are_super_admin_only():
    write_paths = {
        "/legal-traceability/provisions",
        "/legal-traceability/provisions/{provision_id}/amendments",
    }
    for route in router.routes:
        if getattr(route, "path", None) in write_paths:
            assert route.dependant.dependencies
            assert any(
                getattr(dependency.call, "__name__", "") == "role_checker"
                or "require_roles" in getattr(dependency.call, "__qualname__", "")
                for dependency in route.dependant.dependencies
            )


def test_rule_traceability_read_route_requires_authenticated_user():
    from app.core.dependencies import get_current_user

    route = next(
        item for item in router.routes
        if getattr(item, "path", None) == "/legal-traceability/rules/{rule_id}"
    )
    assert get_current_user in {
        dependency.call for dependency in route.dependant.dependencies
    }
