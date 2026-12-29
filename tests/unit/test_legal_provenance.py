"""Legal provenance governance: no runtime shortcut may self-approve a rule."""

import inspect
from pathlib import Path
import uuid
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
    SourceAuthenticationCreate,
    LegalPropositionApprovalCreate,
    LegalPropositionApprovalRevocationCreate,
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

ROOT = Path(__file__).resolve().parents[2]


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

    authenticated_at = datetime(2026, 11, 21, tzinfo=timezone.utc)
    authentication = SimpleNamespace(
        id="auth-1",
        source_id="source-1",
        artifact_sha256="a" * 64,
        authentication_status="VERIFIED_PRIMARY_SOURCE",
        authenticated_by="source-authenticator",
        authenticated_at=authenticated_at,
    )
    event = SimpleNamespace(
        event_type="PRODUCT_OWNER_APPROVED",
        decision="APPROVED",
        actor_id="product-owner",
        source_id="source-1",
        created_at=datetime(2026, 11, 22, tzinfo=timezone.utc),
        event_metadata={
            "reviewer_id": "product-owner",
            "reviewer_name": "Product Owner Reviewer",
            "accepted_rule_id": "AGM-001",
            "source_version": "companies-act-1994-v1",
            "source_artifact_sha256": "a" * 64,
            "source_authentication_id": "auth-1",
            "source_authentication_status": "VERIFIED_PRIMARY_SOURCE",
            "source_authentication_artifact_sha256": "a" * 64,
            "source_authenticated_by": "source-authenticator",
            "source_authenticated_at": authenticated_at.isoformat(),
            "provision_citation": "Companies Act 1994, section 81",
            "effective_from": "1994-09-12",
            "effective_to": None,
            "mapping_rationale": "Maps the AGM obligation to the cited provision.",
            "acceptance_rationale": "Accepted for screened private-beta product operation.",
        },
    )
    assert _product_owner_acceptance_is_active(event, "AGM-001", authentication) is True
    assert _product_owner_acceptance_is_active(event, "AGM-002", authentication) is False

    revoked = SimpleNamespace(**{**authentication.__dict__, "authentication_status": "REVOKED"})
    assert _product_owner_acceptance_is_active(event, "AGM-001", revoked) is False
    changed_hash = SimpleNamespace(**{**authentication.__dict__, "artifact_sha256": "b" * 64})
    assert _product_owner_acceptance_is_active(event, "AGM-001", changed_hash) is False
    incomplete = SimpleNamespace(**{
        **event.__dict__,
        "event_metadata": {**event.event_metadata, "source_artifact_sha256": None},
    })
    assert _product_owner_acceptance_is_active(incomplete, "AGM-001", authentication) is False
    wrong_event = SimpleNamespace(**{**event.__dict__, "event_type": "SOURCE_REGISTERED"})
    assert _product_owner_acceptance_is_active(wrong_event, "AGM-001", authentication) is False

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


def test_source_authentication_requires_primary_source_evidence_and_https():
    valid = SourceAuthenticationCreate(
        artifact_sha256="a" * 64,
        authentication_status="VERIFIED_PRIMARY_SOURCE",
        authentication_method="ORIGINAL_GAZETTE_VISUAL_REVIEW",
        evidence_reference="https://www.dpp.gov.bd/upload_file/gazettes/example.pdf",
    )
    assert valid.authentication_status == "VERIFIED_PRIMARY_SOURCE"
    with pytest.raises(ValidationError):
        SourceAuthenticationCreate(
            artifact_sha256="a" * 64,
            authentication_status="VERIFIED_PRIMARY_SOURCE",
            authentication_method="GAZETTE_REVIEW",
            evidence_reference="http://example.test/source.pdf",
        )
    with pytest.raises(ValidationError):
        SourceAuthenticationCreate(
            artifact_sha256="not-a-sha256",
            authentication_status="VERIFIED_PRIMARY_SOURCE",
            authentication_method="GAZETTE_REVIEW",
            evidence_reference="https://example.test/source.pdf",
        )


def test_source_authentication_endpoint_is_super_admin_only():
    from app.api.legal_provenance import router
    from app.core.dependencies import get_current_user

    route = next(
        route for route in router.routes
        if getattr(route, "path", None) == "/legal-provenance/sources/{source_id}/authentication"
    )
    dependencies = route.dependant.dependencies
    assert get_current_user in {dependency.call for dependency in dependencies}
    assert any(
        getattr(dependency.call, "__name__", "") == "role_checker"
        or "require_roles" in getattr(dependency.call, "__qualname__", "")
        for dependency in dependencies
    )

def test_legal_proposition_approval_requires_qualified_reviewer_reference_and_aware_expiry():
    from datetime import datetime, timedelta, timezone

    approval = LegalPropositionApprovalCreate(
        reviewer_id=uuid.uuid4(),
        approval_reference="signed-legal-review-2026-12-19",
        rationale="Reviewed the authenticated source and exact operative interval.",
        expires_at=datetime.now(timezone.utc) + timedelta(days=90),
    )
    assert approval.reviewer_id
    with pytest.raises(ValidationError):
        LegalPropositionApprovalCreate(
            reviewer_id=uuid.uuid4(),
            approval_reference="review-1",
            rationale="Reviewed the source and interval.",
            expires_at=datetime.now() + timedelta(days=90),
        )


def test_legal_proposition_approval_endpoint_is_super_admin_only():
    from app.api.legal_provenance import router

    route = next(
        route for route in router.routes
        if getattr(route, "path", None) == "/legal-provenance/propositions/{rule_id}/approval"
    )
    assert any(
        getattr(dependency.call, "__name__", "") == "role_checker"
        or "require_roles" in getattr(dependency.call, "__qualname__", "")
        for dependency in route.dependant.dependencies
    )

def test_qualified_legal_reviewer_adjudication_rejects_revoked_metadata():
    from canonical_architecture.legal_proposition import (
        _qualified_legal_reviewer_adjudication,
    )
    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc)
    adjudication = {
        "reviewer_id": "reviewer-1",
        "reviewer_qualification_verified_by": "verifier-1",
        "reviewer_qualification_verified": True,
        "reviewer_qualification_evidence_ref": "https://example.test/qualification",
        "reviewer_qualification_verified_at": now.isoformat(),
        "reviewer_qualification_source_sha256": "a" * 64,
        "rationale": "Independent review of the source and operative interval.",
        "status": "APPROVED",
        "approval_reference": "review-ref-2026-01",
        "approved_rule_id": "AGM-001",
        "approved_source_sha256": "b" * 64,
        "approved_effective_from": "1994-09-12",
        "approved_effective_to_exclusive": None,
        "approved_temporal_versions": [],
        "approved_at": (now - timedelta(minutes=1)).isoformat(),
        "expires_at": (now + timedelta(days=30)).isoformat(),
    }
    kwargs = dict(
        qualified_legal_reviewer_ids=frozenset({"reviewer-1"}),
        rule_id="AGM-001",
        source_sha256="b" * 64,
        effective_from=date(1994, 9, 12),
        effective_to_exclusive=None,
        temporal_versions=(),
    )
    assert _qualified_legal_reviewer_adjudication(adjudication, **kwargs) is True
    assert _qualified_legal_reviewer_adjudication(
        {**adjudication, "revoked_at": now.isoformat()}, **kwargs
    ) is False
    assert _qualified_legal_reviewer_adjudication(
        {**adjudication, "revocation_status": "REVOKED"}, **kwargs
    ) is False


def test_legal_proposition_approval_revocation_requires_reason():
    assert LegalPropositionApprovalRevocationCreate(
        reason="Revoked after a source authenticity or legal interpretation issue was identified."
    ).reason
    with pytest.raises(ValidationError):
        LegalPropositionApprovalRevocationCreate(reason="revoked")


def test_legal_proposition_approval_revocation_endpoint_is_super_admin_only():
    from app.api.legal_provenance import router

    route = next(
        route for route in router.routes
        if getattr(route, "path", None) == "/legal-provenance/propositions/{rule_id}/approval/revoke"
    )
    assert any(
        getattr(dependency.call, "__name__", "") == "role_checker"
        or "require_roles" in getattr(dependency.call, "__qualname__", "")
        for dependency in route.dependant.dependencies
    )

def test_legal_proposition_approval_writer_takes_exclusive_barrier_first():
    from app.api.legal_provenance import record_legal_proposition_approval

    source = inspect.getsource(record_legal_proposition_approval)
    exclusive_lock = source.index("pg_advisory_xact_lock(918273645)")
    latest_revision_read = source.index("FROM public.legal_proposition_versions")
    assert exclusive_lock < latest_revision_read
    assert "nlc_lock_runtime_legal_propositions()" not in source
    assert "str(primary_source_ref) not in {str(item) for item in source_refs}" in source
    assert "candidate_author_id = payload.get(\"created_by\")" in source
    assert '"created_by": str(candidate_author_id)' in source
    assert '"approved_by": str(body.reviewer_id)' in source


def test_deadline_registration_persists_normalized_source_bound_fields():
    from app.api.legal_provenance import register_deadline_definition

    source = inspect.getsource(register_deadline_definition)
    for field in (
        "form=body.form",
        "anchor_event=body.anchor_event",
        "deadline_days=",
        "deadline_direction=direction",
        "counting_convention=convention",
        "statutory_section=mapping.provision_citation",
        "source_url=source.official_url",
        'scope="RJSC_PRIVATE_LTD"',
        "enabled=False",
    ):
        assert field in source
    assert "Only an explicitly registered RJSC deadline rule" in source


def test_deadline_approval_records_event_without_mutating_definition():
    from app.api.legal_provenance import record_product_owner_decision

    source = inspect.getsource(record_product_owner_decision)
    assert "complete normalized, source-linked definition" in source
    assert "Keep the definition immutable" in source
    assert "PRODUCT_OWNER_APPROVED" in source
    assert "PRODUCT_OWNER_REVOKED" in source
    assert "deadline_definition_id=body.deadline_definition_id" in source
    assert "deadline_definition.enabled = True" not in source
    assert "deadline_definition.enabled = False" not in source


def test_authentication_append_sequence_is_assigned_after_writer_barrier():
    migration = (
        ROOT / "alembic" / "versions"
        / "0145_lock_runtime_legal_proposition_revisions.py"
    ).read_text(encoding="utf-8")
    assert "CREATE TRIGGER legal_source_authentications_runtime_authority_barrier" in migration
    assert "NEW.sequence_no := nextval('public.legal_source_authentications_sequence_no_seq')" in migration
    assert "sequence_no: Mapped[int]" in (
        ROOT / "app" / "models" / "legal_provenance.py"
    ).read_text(encoding="utf-8")

