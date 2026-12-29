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
