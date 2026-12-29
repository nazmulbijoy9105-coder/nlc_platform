"""PostgreSQL-backed tests for validated legal-proposition database guards."""

import json
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "db_for_user",
    [str(uuid.uuid5(uuid.NAMESPACE_DNS, "nlc-test-user-SUPER_ADMIN"))],
    indirect=True,
)
async def test_database_rejects_validated_proposition_without_qualified_reviewer(
    db_for_user,
):
    """The BEFORE INSERT trigger, not only a Python validator, rejects it."""
    db = db_for_user
    rule_id = "AGM-001"

    rule_exists = await db.execute(
        text("SELECT 1 FROM public.legal_rules WHERE rule_id = :rule_id"),
        {"rule_id": rule_id},
    )
    assert rule_exists.scalar_one_or_none() == 1

    creator_id = await db.execute(text("SELECT public.nlc_current_user_id()"))
    created_by = creator_id.scalar_one()
    assert created_by is not None

    previous = await db.execute(
        text(
            "SELECT id, revision FROM public.legal_proposition_versions "
            "WHERE rule_id = :rule_id ORDER BY revision DESC LIMIT 1"
        ),
        {"rule_id": rule_id},
    )
    prior = previous.mappings().one_or_none()
    revision = int(prior["revision"]) + 1 if prior else 1
    supersedes_id = prior["id"] if prior else None
    reviewer_id = str(uuid.uuid4())
    assert reviewer_id != str(created_by)

    authority = {
        "official_uri": "https://example.invalid/test-only-authority",
        "source_sha256": "a" * 64,
    }
    adjudication = {
        "status": "APPROVED",
        "reviewer_id": reviewer_id,
        "reviewer_qualification_evidence_ref": "TEST-UNREGISTERED-QUALIFICATION",
        "rationale": "Test-only invalid approval; reviewer is intentionally unqualified.",
    }

    with pytest.raises(DBAPIError, match="independently verified active qualification"):
        await db.execute(
            text(
                "INSERT INTO public.legal_proposition_versions ("
                "rule_id, revision, schema_version, proposition_text, validation_state, "
                "authority, applicability, conditions, dependencies, dependency_mapping_status, "
                "temporal, exceptions, interpretive_uncertainty, uncertainty_assessment_status, "
                "evidence_links, contradictory_evidence, contradiction_assessment_status, "
                "adjudication, supersedes_id, created_by, required_fact_keys, "
                "required_evidence_roles, temporal_versions"
                ") VALUES ("
                ":rule_id, :revision, '1.0', 'Test-only proposition', 'VALIDATED', "
                "CAST(:authority AS jsonb), '{}'::jsonb, '[]'::jsonb, '[]'::jsonb, 'RESOLVED', "
                "'{}'::jsonb, '[]'::jsonb, '[]'::jsonb, 'RESOLVED', "
                "'[]'::jsonb, '[]'::jsonb, 'ASSESSED', "
                "CAST(:adjudication AS jsonb), :supersedes_id, :created_by, "
                "'[]'::jsonb, '[]'::jsonb, '[]'::jsonb"
                ")"
            ),
            {
                "rule_id": rule_id,
                "revision": revision,
                "authority": json.dumps(authority),
                "adjudication": json.dumps(adjudication),
                "supersedes_id": supersedes_id,
                "created_by": created_by,
            },
        )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("failure_case", "expected_error"),
    [
        (
            "author_is_reviewer",
            "Proposition author, legal reviewer and qualification verifier must be independent",
        ),
        (
            "author_is_qualification_verifier",
            "Proposition author, legal reviewer and qualification verifier must be independent",
        ),
        ("missing_evidence_role", "missing verified evidence role: PRIMARY_SOURCE"),
        (
            "unauthenticated_temporal_version",
            "unresolved or unauthenticated temporal provision version",
        ),
    ],
)
async def test_database_rejects_other_invalid_validated_proposition_bindings(
    migration_owner_db, failure_case, expected_error
):
    """Exercise the PostgreSQL qualification, independence and evidence guards."""
    from datetime import datetime, timezone

    from app.models.enums import UserRole
    from app.models.user import User

    db = migration_owner_db
    creator = User(
        id=uuid.uuid4(),
        email=f"legal-prop-creator-{uuid.uuid4().hex}@example.invalid",
        full_name="Test proposition creator",
        password_hash="!seeded-no-login",
        role=UserRole.SUPER_ADMIN,
        is_active=True,
        totp_enabled=False,
    )
    reviewer = User(
        id=uuid.uuid4(),
        email=f"legal-prop-reviewer-{uuid.uuid4().hex}@example.invalid",
        full_name="Test proposition reviewer",
        password_hash="!seeded-no-login",
        role=UserRole.LEGAL_STAFF,
        is_active=True,
        totp_enabled=False,
    )
    verifier = User(
        id=uuid.uuid4(),
        email=f"legal-prop-verifier-{uuid.uuid4().hex}@example.invalid",
        full_name="Test qualification verifier",
        password_hash="!seeded-no-login",
        role=UserRole.SUPER_ADMIN,
        is_active=True,
        totp_enabled=False,
    )
    db.add_all([creator, reviewer, verifier])
    await db.flush()

    created_by = creator.id
    reviewer_id = reviewer.id
    verified_by = verifier.id
    if failure_case == "author_is_reviewer":
        reviewer_id = creator.id
    elif failure_case == "author_is_qualification_verifier":
        verified_by = creator.id

    qualification_reference = f"TEST-QUAL-{uuid.uuid4()}"
    qualification_sha256 = "b" * 64
    verified_at = datetime.now(timezone.utc)
    await db.execute(
        text(
            "INSERT INTO public.legal_reviewer_qualification_registry ("
            "reviewer_id, qualification_reference, qualification_source_sha256, "
            "verification_status, verified_by, verified_at"
            ") VALUES ("
            ":reviewer_id, :qualification_reference, :qualification_sha256, "
            "'VERIFIED', :verified_by, :verified_at)"
        ),
        {
            "reviewer_id": reviewer_id,
            "qualification_reference": qualification_reference,
            "qualification_sha256": qualification_sha256,
            "verified_by": verified_by,
            "verified_at": verified_at,
        },
    )

    previous = await db.execute(
        text(
            "SELECT id, revision FROM public.legal_proposition_versions "
            "WHERE rule_id = 'AGM-001' ORDER BY revision DESC LIMIT 1"
        )
    )
    prior = previous.mappings().one_or_none()
    revision = int(prior["revision"]) + 1 if prior else 1
    supersedes_id = prior["id"] if prior else None

    adjudication = {
        "status": "APPROVED",
        "reviewer_id": str(reviewer_id),
        "reviewer_qualification_evidence_ref": qualification_reference,
        "reviewer_qualification_verified": True,
        "reviewer_qualification_verified_by": str(verified_by),
        "reviewer_qualification_source_sha256": qualification_sha256,
        "reviewer_qualification_verified_at": verified_at.isoformat(),
        "rationale": "Test-only invalid approval binding.",
    }
    required_evidence_roles = (
        ["PRIMARY_SOURCE"] if failure_case == "missing_evidence_role" else []
    )
    evidence_links = []
    temporal_versions = []
    if failure_case == "unauthenticated_temporal_version":
        temporal_versions = [{
            "version_id": "test-version-1",
            "official_uri": "https://example.invalid/test-only-authority",
            "source_sha256": "c" * 64,
            "transitional_status": "RESOLVED",
            "legal_effect_status": "CONFIRMED_APPLIES",
            "source_authentication_status": "UNAUTHENTICATED",
            "effective_from": "1994-12-01",
        }]

    with pytest.raises(DBAPIError, match=expected_error):
        await db.execute(
            text(
                "INSERT INTO public.legal_proposition_versions ("
                "rule_id, revision, schema_version, proposition_text, validation_state, "
                "authority, applicability, conditions, dependencies, dependency_mapping_status, "
                "temporal, exceptions, interpretive_uncertainty, uncertainty_assessment_status, "
                "evidence_links, contradictory_evidence, contradiction_assessment_status, "
                "adjudication, supersedes_id, created_by, required_fact_keys, "
                "required_evidence_roles, temporal_versions"
                ") VALUES ("
                "'AGM-001', :revision, '1.0', 'Test-only proposition', 'VALIDATED', "
                "CAST(:authority AS jsonb), '{}'::jsonb, '[]'::jsonb, '[]'::jsonb, 'RESOLVED', "
                "'{}'::jsonb, '[]'::jsonb, '[]'::jsonb, 'RESOLVED', "
                "CAST(:evidence_links AS jsonb), '[]'::jsonb, 'ASSESSED', "
                "CAST(:adjudication AS jsonb), :supersedes_id, :created_by, "
                "'[]'::jsonb, CAST(:required_evidence_roles AS jsonb), "
                "CAST(:temporal_versions AS jsonb)"
                ")"
            ),
            {
                "revision": revision,
                "authority": json.dumps({
                    "official_uri": "https://example.invalid/test-only-authority",
                    "source_sha256": "a" * 64,
                }),
                "evidence_links": json.dumps(evidence_links),
                "adjudication": json.dumps(adjudication),
                "supersedes_id": supersedes_id,
                "created_by": created_by,
                "required_evidence_roles": json.dumps(required_evidence_roles),
                "temporal_versions": json.dumps(temporal_versions),
            },
        )
