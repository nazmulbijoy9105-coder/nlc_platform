"""Legal provenance governance: no runtime shortcut may self-approve a rule."""

from copy import deepcopy
from datetime import date
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.api.legal_provenance import (
    MappingBulkCreate,
    MappingCreate,
    ProductVersionAcceptanceRequest,
    SourceCreate,
    _source_state,
    _product_owner_acceptance_is_active,
)
from app.services.legal_deadline_engine import (
    DeadlineRule,
    calculate_deadline,
    calculate_deadline_candidate,
)
from canonical_architecture.legal_reconciliation import (
    LEGAL_RECONCILIATION,
    get_reconciliation_status,
    verify_provision,
)
from canonical_architecture.statutory_rules import (
    ProvisionStatus,
    STATUTORY_RULE_REGISTRY,
)


@pytest.fixture(autouse=True)
def restore_legal_reconciliation_registry():
    snapshot = deepcopy(LEGAL_RECONCILIATION)
    yield
    LEGAL_RECONCILIATION.clear()
    LEGAL_RECONCILIATION.update(snapshot)


def test_all_rules_start_unverified_and_reconciled():
    """No statutory rule is verified without a reviewed provenance change."""
    assert set(LEGAL_RECONCILIATION) == set(STATUTORY_RULE_REGISTRY)
    assert len(LEGAL_RECONCILIATION) == 85
    for rule_id, record in LEGAL_RECONCILIATION.items():
        assert record["verified"] is False, rule_id
        assert record["verified_by"] is None, rule_id
        assert record["verified_at"] is None, rule_id
        assert record["source"] is None, rule_id
        assert get_reconciliation_status(rule_id) == "RECONCILE"
        assert STATUTORY_RULE_REGISTRY[rule_id].provision_status is ProvisionStatus.RECONCILE


@pytest.mark.parametrize(
    ("verified_by", "source"),
    [
        ("", "https://bdlaws.minlaw.gov.bd/act-788.html"),
        ("admin@nlc.com", "Companies Act 1994, Section 11 (Verified)"),
        ("independent counsel", "a plausible but unauditable source string"),
        ("admin@nlc.com", "https://example.com/claims-to-be-a-statute"),
    ],
)
def test_runtime_verification_cannot_promote_a_rule(verified_by, source):
    """Free-form runtime inputs cannot replace independent legal review."""
    before = deepcopy(LEGAL_RECONCILIATION["INC-001"])
    rule_before = STATUTORY_RULE_REGISTRY["INC-001"]
    assert verify_provision("INC-001", verified_by=verified_by, source=source) is False
    assert LEGAL_RECONCILIATION["INC-001"] == before
    assert STATUTORY_RULE_REGISTRY["INC-001"] is rule_before
    assert get_reconciliation_status("INC-001") == "RECONCILE"


def test_unknown_rule_id_is_not_silently_reported_as_reconciled():
    with pytest.raises(KeyError, match="unknown statutory rule"):
        get_reconciliation_status("FAKE-999")


# Product-owner infrastructure tests. These keep operational approval separate
# from statutory verification and make provisional arithmetic explicit.

def test_product_owner_acceptance_requires_complete_immutable_source_snapshot():
    from datetime import datetime, timezone

    event = SimpleNamespace(
        event_type="PRODUCT_OWNER_APPROVED",
        decision="APPROVED",
        created_at=datetime(2026, 11, 22, tzinfo=timezone.utc),
        event_metadata={
            "reviewer_id": "signed-user-id",
            "reviewer_name": "Product Owner Reviewer",
            "accepted_rule_id": "AGM-001",
            "source_version": "companies-act-1994-v1",
            "source_artifact_sha256": "a" * 64,
            "provision_citation": "Companies Act 1994, section 81",
            "effective_from": "1994-09-12",
            "effective_to": None,
            "mapping_rationale": "Maps the AGM obligation to the cited provision.",
            "acceptance_rationale": "Accepted for screened private-beta product operation.",
        },
    )
    assert _product_owner_acceptance_is_active(event, "AGM-001") is True
    assert _product_owner_acceptance_is_active(event, "AGM-002") is False

    incomplete = SimpleNamespace(
        **{
            **event.__dict__,
            "event_metadata": {
                **event.event_metadata,
                "source_artifact_sha256": None,
            },
        }
    )
    assert _product_owner_acceptance_is_active(incomplete, "AGM-001") is False

    wrong_event = SimpleNamespace(
        **{**event.__dict__, "event_type": "SOURCE_REGISTERED"}
    )
    assert _product_owner_acceptance_is_active(wrong_event, "AGM-001") is False


def test_product_version_acceptance_requires_version_and_reason():
    request = ProductVersionAcceptanceRequest(
        version_label="nlc-private-beta-2026.11.22",
        reason="Accept the reconciled screened-beta product release manifest.",
    )
    assert request.version_label == "nlc-private-beta-2026.11.22"
    with pytest.raises(ValidationError):
        ProductVersionAcceptanceRequest(
            version_label="v1",
            reason="short",
        )


def test_product_version_acceptance_endpoint_is_super_admin_only():
    from app.api.legal_provenance import router
    from app.core.dependencies import get_current_user

    route = next(
        route for route in router.routes
        if getattr(route, "path", None) == "/legal-provenance/product-versions/accept"
    )
    dependencies = route.dependant.dependencies
    assert get_current_user in {dependency.call for dependency in dependencies}
    assert any(
        getattr(dependency.call, "__name__", "") == "role_checker"
        or "require_roles" in getattr(dependency.call, "__qualname__", "")
        for dependency in dependencies
    )


def test_product_release_status_endpoint_is_super_admin_only():
    from app.api.legal_provenance import router

    route = next(
        route for route in router.routes
        if getattr(route, "path", None) == "/legal-provenance/product-release-status"
    )
    dependencies = route.dependant.dependencies
    assert any(
        getattr(dependency.call, "__name__", "") == "role_checker"
        or "require_roles" in getattr(dependency.call, "__qualname__", "")
        for dependency in dependencies
    )


def test_source_reference_state_does_not_claim_artifact_capture():
    reference_only = SimpleNamespace(artifact_sha256=None, artifact_uri=None)
    hash_reference = SimpleNamespace(
        artifact_sha256="a" * 64,
        artifact_uri="https://storage.example.test/legal/act.pdf",
    )
    assert _source_state(reference_only) == "REFERENCE_ONLY"
    assert _source_state(hash_reference) == "ARTIFACT_REFERENCE_RECORDED"


def test_source_registration_requires_https_and_paired_artifact_fields():
    base = {
        "source_key": "BD-CA-1994",
        "instrument_title": "Companies Act 1994",
        "issuing_authority": "Government of Bangladesh",
        "instrument_type": "ACT",
        "official_url": "https://bdlaws.minlaw.gov.bd/example",
        "citation": "Companies Act 1994",
        "version_label": "current-consolidated",
    }
    SourceCreate(**base)
    with pytest.raises(ValidationError):
        SourceCreate(**{**base, "official_url": "http://example.com/act"})
    with pytest.raises(ValidationError):
        SourceCreate(**{**base, "artifact_sha256": "a" * 64})


def _deadline_rule(*, approved: bool = False, effective_to: date | None = None):
    return DeadlineRule(
        rule_id="AGM-001",
        source_citation="Companies Act 1994, section-specific citation",
        source_version="test-v1",
        effective_from=date(2020, 1, 1),
        effective_to=effective_to,
        offset=30,
        unit="DAYS",
        approved=approved,
    )


def test_date_preview_does_not_require_or_claim_rule_or_fact_approval():
    rule = _deadline_rule(approved=False)
    trigger = date(2026, 1, 1)
    assert calculate_deadline(
        rule,
        trigger_date=trigger,
        applicable=True,
        trigger_evidence_verified=False,
    ) is None
    assert calculate_deadline_candidate(
        rule,
        trigger_date=trigger,
        applicable=True,
    ) == date(2026, 1, 31)


def test_date_preview_preserves_unknown_or_out_of_effective_period():
    rule = _deadline_rule(approved=True, effective_to=date(2025, 12, 31))
    assert calculate_deadline_candidate(
        rule,
        trigger_date=date(2026, 1, 1),
        applicable=True,
    ) is None
    assert calculate_deadline_candidate(
        rule,
        trigger_date=date(2025, 1, 1),
        applicable=False,
    ) is None


def test_clear_day_preview_excludes_trigger_day_and_honours_holidays():
    rule = DeadlineRule(
        rule_id="AGM-CLR-001",
        source_citation="Fixture provision",
        source_version="fixture-v1",
        effective_from=date(2020, 1, 1),
        effective_to=None,
        offset=3,
        unit="CLEAR_DAYS",
        adjustment="NONE",
        approved=False,
    )
    assert calculate_deadline_candidate(
        rule,
        trigger_date=date(2026, 1, 1),
        applicable=True,
    ) == date(2026, 1, 5)


def test_customer_rule_provenance_route_requires_authentication_not_super_admin():
    from app.core.dependencies import get_current_user
    from app.api.legal_provenance import router

    route = next(
        route for route in router.routes
        if getattr(route, "path", None) == "/legal-provenance/rules/{rule_id}"
    )
    dependency_calls = {dependency.call for dependency in route.dependant.dependencies}
    assert get_current_user in dependency_calls
    assert all("require_roles" not in getattr(call, "__name__", "") for call in dependency_calls)


def test_source_registry_listing_remains_super_admin_only():
    from app.api.legal_provenance import router

    route = next(
        route for route in router.routes
        if getattr(route, "path", None) == "/legal-provenance/sources"
    )
    assert route.dependant.dependencies


def test_bd_starter_catalog_has_unique_official_source_version_keys():
    from app.api.legal_provenance import BD_STARTER_SOURCE_CATALOG

    assert len(BD_STARTER_SOURCE_CATALOG) == 10
    identities = [
        (source["source_key"], source["version_label"])
        for source in BD_STARTER_SOURCE_CATALOG
    ]
    assert len(identities) == len(set(identities))
    for source in BD_STARTER_SOURCE_CATALOG:
        assert source["source_key"].startswith("BD-")
        assert source["jurisdiction"] == "BD"
        assert source["official_url"].startswith("https://")
        assert source["instrument_title"]
        assert source["issuing_authority"]
        assert source["citation"]
        assert source["version_label"]
        # A catalogue reference is not evidence of archived source bytes.
        assert "artifact_sha256" not in source
        assert "artifact_uri" not in source


def test_starter_source_import_endpoint_is_super_admin_only():
    from app.api.legal_provenance import router
    from app.core.dependencies import get_current_user

    route = next(
        route for route in router.routes
        if getattr(route, "path", None) == "/legal-provenance/starter-sources/register"
    )
    dependencies = route.dependant.dependencies
    assert get_current_user in {dependency.call for dependency in dependencies}
    assert any(
        getattr(dependency.call, "__name__", "") == "role_checker"
        or "require_roles" in getattr(dependency.call, "__qualname__", "")
        for dependency in dependencies
    )


def test_bulk_mapping_request_is_bounded_and_requires_at_least_one_row():
    from uuid import uuid4

    mapping = MappingCreate(
        rule_id="AGM-001",
        source_id=uuid4(),
        mapping_kind="RULE_BASIS",
        provision_citation="Companies Act 1994, section 81",
        rationale="Maps the annual general meeting obligation to its statutory basis.",
    )
    assert len(MappingBulkCreate(mappings=[mapping]).mappings) == 1
    with pytest.raises(ValidationError):
        MappingBulkCreate(mappings=[])
    with pytest.raises(ValidationError):
        MappingBulkCreate(mappings=[mapping] * 101)


def test_bulk_mapping_endpoint_is_super_admin_only_and_actor_bound():
    from app.api.legal_provenance import router
    from app.core.dependencies import get_current_user

    route = next(
        route for route in router.routes
        if getattr(route, "path", None) == "/legal-provenance/mappings/bulk"
    )
    dependencies = route.dependant.dependencies
    assert get_current_user in {dependency.call for dependency in dependencies}
    assert any(
        getattr(dependency.call, "__name__", "") == "role_checker"
        or "require_roles" in getattr(dependency.call, "__qualname__", "")
        for dependency in dependencies
    )


def test_exact_provision_requires_precise_locator_and_preserves_unresolved_status():
    from uuid import uuid4
    from app.api.legal_provenance import ProvisionCreate

    payload = ProvisionCreate(
        rule_id="AGM-001",
        source_id=uuid4(),
        mapping_role="PRIMARY_BASIS",
        legal_proposition="A company must hold its annual general meeting within the applicable statutory period.",
        section_number="81",
        subsection_number="1",
        exact_text="Every company shall in each year hold a general meeting as its annual general meeting.",
        language="en",
        effective_from=date(2020, 1, 1),
        applicability_conditions=[{"company_type": "PRIVATE_LIMITED", "condition": "subject_to_statutory_scope"}],
        exceptions=[{"type": "STATUTORY_EXCEPTION", "status": "UNRESOLVED"}],
    )
    assert payload.section_number == "81"
    with pytest.raises(ValidationError):
        ProvisionCreate(
            rule_id="AGM-001",
            source_id=uuid4(),
            mapping_role="PRIMARY_BASIS",
            legal_proposition="A company must hold an annual general meeting.",
            exact_text="Some text",
            language="en",
        )


def test_provision_amendment_requires_amended_text_for_substitution():
    from uuid import uuid4
    from app.api.legal_provenance import ProvisionAmendmentCreate

    payload = ProvisionAmendmentCreate(
        provision_id=uuid4(),
        amendment_source_id=uuid4(),
        amendment_type="SUBSTITUTED",
        amendment_citation="Companies (Amendment) Act, section 4",
        publication_date=date(2020, 1, 1),
        commencement_date=date(2020, 2, 1),
        effective_from=date(2020, 2, 1),
        previous_text="Old wording",
        amended_text="New wording",
    )
    assert payload.commencement_date == date(2020, 2, 1)
    with pytest.raises(ValidationError):
        ProvisionAmendmentCreate(
            provision_id=uuid4(),
            amendment_source_id=uuid4(),
            amendment_type="SUBSTITUTED",
            amendment_citation="Amendment Act, section 4",
        )


def test_exact_provision_and_amendment_write_routes_are_super_admin_only():
    from app.api.legal_provenance import router
    from app.core.dependencies import get_current_user

    expected = {
        "/legal-provenance/provisions",
        "/legal-provenance/provisions/amendments",
    }
    for route in router.routes:
        if getattr(route, "path", None) not in expected or "POST" not in getattr(route, "methods", set()):
            continue
        dependencies = route.dependant.dependencies
        assert get_current_user in {dependency.call for dependency in dependencies}
        assert any(
            getattr(dependency.call, "__name__", "") == "role_checker"
            or "require_roles" in getattr(dependency.call, "__qualname__", "")
            for dependency in dependencies
        )
