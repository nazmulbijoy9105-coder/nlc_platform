"""PostgreSQL checks for the canonical candidate-ledger serialization contract."""

import re

import pytest
from sqlalchemy import text

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_candidate_ledger_database_canonical_json_is_sorted_and_compact(db):
    result = await db.execute(
        text(
            "SELECT public.canonical_jsonb_text(CAST(:payload AS jsonb))"
        ),
        {"payload": '{"z":1,"a":{"β":true},"items":[3,2]}'},
    )

    assert result.scalar_one() == '{"a":{"β":true},"items":[3,2],"z":1}'


@pytest.mark.asyncio
async def test_postgres_accepts_invalid_evaluator_metadata_as_a_binding_status(db):
    result = await db.execute(
        text(
            "SELECT pg_get_constraintdef(c.oid) "
            "FROM pg_constraint AS c "
            "JOIN pg_class AS t ON t.oid = c.conrelid "
            "JOIN pg_namespace AS n ON n.oid = t.relnamespace "
            "WHERE n.nspname = 'public' "
            "AND t.relname = 'compliance_finding_bindings' "
            "AND c.conname = 'ck_finding_binding_resolution_status'"
        )
    )

    definition = result.scalar_one()
    assert "INVALID_EVALUATOR_METADATA" in definition


@pytest.mark.asyncio
async def test_postgres_keeps_invalid_evaluator_bindings_without_resolved_revision_metadata(
    db,
):
    result = await db.execute(
        text(
            "SELECT pg_get_constraintdef(c.oid) "
            "FROM pg_constraint AS c "
            "JOIN pg_class AS t ON t.oid = c.conrelid "
            "JOIN pg_namespace AS n ON n.oid = t.relnamespace "
            "WHERE n.nspname = 'public' "
            "AND t.relname = 'compliance_finding_bindings' "
            "AND c.conname = 'ck_finding_binding_resolved_metadata'"
        )
    )

    definition = result.scalar_one()
    # PostgreSQL's pg_get_constraintdef renders identifiers with casts
    # and redundant parentheses; assert the constraint's semantic branches,
    # not one version-specific pretty-printed spelling.
    normalized = " ".join(definition.lower().split())
    assert "resolution_status" in normalized
    assert "'resolved'::text" in normalized
    assert "revision_id is null" in normalized
    assert "revision_id IS NULL" in definition
    assert "revision_number IS NULL" in definition
    assert "definition_hash IS NULL" in definition
    # PostgreSQL pg_get_constraintdef includes explicit ::text casts and
    # redundant parentheses. Compare the semantic expression, not its
    # server-version-specific pretty-printing.
    normalized = re.sub(r"::[a-z_ ]+", "", definition, flags=re.IGNORECASE)
    normalized = re.sub(r"[()]+", "", normalized).lower()
    normalized = " ".join(normalized.split())
    normalized_eq = re.sub(r"\s*(<>|=)\s*", r" \1 ", normalized)
    assert "resolution_status = 'resolved'" in normalized_eq
    assert "resolution_status <> 'resolved'" in normalized_eq
    assert "revision_id is null" in normalized_eq
    assert "revision_number is null" in normalized_eq
