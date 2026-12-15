"""Database-backed assertions for the candidate ledger's RLS and append-only guards."""
from __future__ import annotations

import hashlib
import json
import os

import asyncpg
import pytest


def _migration_url() -> str:
    raw = os.environ.get("DATABASE_URL_TEST_MIGRATION", "").strip()
    if not raw:
        if os.environ.get("CI", "").lower() == "true":
            raise RuntimeError("CI must provide DATABASE_URL_TEST_MIGRATION for candidate-ledger guard tests")
        pytest.skip("local candidate-ledger guard test requires DATABASE_URL_TEST_MIGRATION")
    if not raw.startswith("postgresql+asyncpg://"):
        raise RuntimeError("test migration URL must use the postgresql+asyncpg scheme")
    return raw.replace("postgresql+asyncpg://", "postgresql://", 1)


@pytest.mark.asyncio
async def test_candidate_ledger_rejects_mutation_truncate_and_mismatched_hash(db):
    connection = await asyncpg.connect(_migration_url())
    try:
        async with connection.transaction():
            await connection.execute("SET LOCAL ROLE nlc_migration_owner")
            definition = {"name": "database guard fixture", "rule_id": "TEST-LEDGER-001"}
            canonical_text = json.dumps(
                definition, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            )
            digest = hashlib.sha256(canonical_text.encode("utf-8")).hexdigest()
            row_id = await connection.fetchval(
                """
                INSERT INTO public.legal_rule_revision_candidates (
                    jurisdiction, source_namespace, historical_rule_id,
                    source_revision_key, definition_json, definition_canonical_text,
                    definition_sha256, candidate_status, evidence_json, created_by
                ) VALUES (
                    'BD', 'TEST_DB_GUARD', 'TEST-LEDGER-001', 'test:source:1',
                    $1::jsonb, $2, $3, 'SOURCE_CANDIDATE', '{}'::jsonb,
                    'candidate-ledger-db-guard-test'
                )
                RETURNING id
                """,
                json.dumps(definition, ensure_ascii=False),
                canonical_text,
                digest,
            )
            assert row_id is not None

            guarded_statements = (
                (
                    "UPDATE public.legal_rule_revision_candidates "
                    "SET review_notes = 'mutated' WHERE id = $1",
                    (row_id,),
                ),
                (
                    "DELETE FROM public.legal_rule_revision_candidates WHERE id = $1",
                    (row_id,),
                ),
                ("TRUNCATE TABLE public.legal_rule_revision_candidates", ()),
            )
            for statement, parameters in guarded_statements:
                try:
                    async with connection.transaction():
                        await connection.execute(statement, *parameters)
                except asyncpg.PostgresError as exc:
                    assert "append-only" in str(exc).lower()
                else:
                    raise AssertionError(
                        f"candidate ledger unexpectedly allowed mutation: {statement}"
                    )

            try:
                async with connection.transaction():
                    await connection.execute(
                        """
                        INSERT INTO public.legal_rule_revision_candidates (
                            jurisdiction, source_namespace, historical_rule_id,
                            source_revision_key, definition_json,
                            definition_canonical_text, definition_sha256,
                            candidate_status, evidence_json, created_by
                        ) VALUES (
                            'BD', 'TEST_DB_GUARD', 'TEST-LEDGER-BAD-HASH',
                            'test:source:bad-hash', $1::jsonb, $2, $3,
                            'SOURCE_CANDIDATE', '{}'::jsonb,
                            'candidate-ledger-db-guard-test'
                        )
                        """,
                        json.dumps(definition, ensure_ascii=False),
                        canonical_text,
                        "0" * 64,
                    )
            except asyncpg.PostgresError as exc:
                assert "definition text, json and sha-256 do not match" in str(exc).lower()
            else:
                raise AssertionError("candidate ledger accepted a mismatched definition SHA-256")
    finally:
        await connection.close()


@pytest.mark.asyncio
async def test_candidate_ledger_is_not_granted_to_runtime_app_role(db):
    raw = os.environ.get("APP_DATABASE_URL", "").strip()
    if not raw:
        if os.environ.get("CI", "").lower() == "true":
            raise RuntimeError("CI must provide APP_DATABASE_URL for candidate-ledger access tests")
        pytest.skip("local candidate-ledger access test requires APP_DATABASE_URL")
    if raw.startswith("postgresql+asyncpg://"):
        raw = raw.replace("postgresql+asyncpg://", "postgresql://", 1)

    connection = await asyncpg.connect(raw)
    try:
        with pytest.raises(asyncpg.InsufficientPrivilegeError):
            await connection.fetchval(
                "SELECT count(*) FROM public.legal_rule_revision_candidates"
            )
    finally:
        await connection.close()
