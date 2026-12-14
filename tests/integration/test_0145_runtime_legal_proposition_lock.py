"""Behavioral PostgreSQL checks for runtime legal-authority serialization."""

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.database import set_admin_context

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_runtime_snapshot_holds_shared_barrier_against_writer(test_engine):
    async with test_engine.connect() as reader_connection:
        await reader_connection.begin()
        reader = AsyncSession(
            bind=reader_connection, expire_on_commit=False,
            join_transaction_mode="control_fully",
        )
        try:
            await set_admin_context(reader)
            await reader.execute(
                text("SELECT public.nlc_lock_runtime_legal_propositions()")
            )

            async with test_engine.connect() as writer_connection:
                await writer_connection.begin()
                writer = AsyncSession(
                    bind=writer_connection, expire_on_commit=False,
                    join_transaction_mode="control_fully",
                )
                try:
                    await set_admin_context(writer)
                    can_write = await writer.scalar(
                        text("SELECT pg_try_advisory_xact_lock(918273645)")
                    )
                    assert can_write is False

                    await reader.commit()

                    can_write_after_reader_finishes = await writer.scalar(
                        text("SELECT pg_try_advisory_xact_lock(918273645)")
                    )
                    assert can_write_after_reader_finishes is True
                finally:
                    await writer.rollback()
                    await writer.close()
        finally:
            await reader.close()
            if reader.in_transaction():
                await reader.rollback()


@pytest.mark.asyncio
async def test_source_and_reviewer_mutation_triggers_share_runtime_barrier(db):
    expected = {
        "legal_sources": "legal_sources_runtime_authority_barrier",
        "legal_reviewer_qualification_registry":
            "legal_reviewer_qualification_runtime_authority_barrier",
    }
    for table, trigger in expected.items():
        result = await db.execute(
            text(
                "SELECT EXISTS ("
                " SELECT 1 FROM pg_trigger t "
                " JOIN pg_class c ON c.oid = t.tgrelid "
                " JOIN pg_namespace n ON n.oid = c.relnamespace "
                " WHERE n.nspname = 'public' AND c.relname = :table "
                " AND t.tgname = :trigger AND NOT t.tgisinternal"
                ")"
            ),
            {"table": table, "trigger": trigger},
        )
        assert result.scalar_one() is True
