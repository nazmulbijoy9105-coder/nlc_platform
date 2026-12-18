"""Behavioral PostgreSQL checks for runtime legal-authority serialization."""

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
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
        "legal_source_authentications":
            "legal_source_authentications_runtime_authority_barrier",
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

    auth_guard = await db.execute(
        text(
            "SELECT EXISTS (SELECT 1 FROM pg_trigger t "
            " JOIN pg_class c ON c.oid = t.tgrelid "
            " JOIN pg_namespace n ON n.oid = c.relnamespace "
            " WHERE n.nspname = 'public' "
            " AND c.relname = 'legal_source_authentications' "
            " AND t.tgname = 'legal_source_authentications_validate' "
            " AND NOT t.tgisinternal)"
        )
    )
    assert auth_guard.scalar_one() is True
    auth_function = await db.execute(
        text(
            "SELECT p.prosecdef, "
            "has_function_privilege('nlc_app_role', p.oid, 'EXECUTE') AS app_can_execute, "
            "p.proconfig "
            "FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
            "WHERE n.nspname = 'public' "
            "AND p.proname = 'nlc_is_legal_source_artifact_authenticated'"
        )
    )
    auth_function_row = auth_function.mappings().one()
    assert auth_function_row["prosecdef"] is True
    assert auth_function_row["app_can_execute"] is True
    assert "row_security=off" in auth_function_row["proconfig"]
    approval_constraint = await db.execute(
        text(
            "SELECT convalidated, pg_get_constraintdef(oid) AS definition "
            "FROM pg_constraint "
            "WHERE conrelid = 'public.legal_proposition_versions'::regclass "
            "AND conname = 'ck_legal_proposition_approval_binding'"
        )
    )
    approval_constraint_row = approval_constraint.mappings().one()
    assert approval_constraint_row["convalidated"] is False
    assert "approved_rule_id" in approval_constraint_row["definition"]
    assert "approved_source_sha256" in approval_constraint_row["definition"]
    assert "approved_effective_from" in approval_constraint_row["definition"]

@pytest.mark.asyncio
async def test_legacy_evaluation_insert_is_rejected_and_locked_runtime_insert_is_allowed(
    db, db_company,
):
    async def insert_evaluation_run():
        await db.execute(
            text(
                "INSERT INTO public.compliance_evaluation_runs "
                "(id, company_id, score, risk_band, calculated_at, engine_version, "
                "score_hash, evaluation_status, trigger_source, active_flags_count, "
                "black_flags_count, flags_snapshot) "
                "VALUES (:id, :company_id, NULL, 'NOT_EVALUATED', now(), "
                "'compatibility-test', :score_hash, 'NOT_RELEASED', 'TEST', 0, 0, "
                "'[]'::jsonb)"
            ),
            {
                "id": uuid.uuid4(),
                "company_id": db_company.id,
                "score_hash": "a" * 64,
            },
        )

    # This is the old-binary path: no snapshot-lock function was called.
    with pytest.raises(DBAPIError, match="database-verified runtime fence"):
        async with db.begin_nested():
            await insert_evaluation_run()

    # A caller can set arbitrary custom GUC values. The database must reject
    # a spoofed marker and manually acquired global/per-rule advisory and relation
    # locks still fail unless the protected helper registered this transaction.
    with pytest.raises(DBAPIError):
        async with db.begin_nested():
            await db.execute(
                text("SET LOCAL app.nlc_legal_proposition_runtime = '0145'")
            )
            await db.execute(text("SELECT pg_advisory_xact_lock_shared(918273645)"))
            rule_ids = (
                await db.execute(
                    text("SELECT rule_id FROM public.legal_rules ORDER BY rule_id")
                )
            ).scalars().all()
            for rule_id in rule_ids:
                await db.execute(
                    text("SELECT pg_advisory_xact_lock_shared(hashtextextended(:rule_id, 0))"),
                    {"rule_id": rule_id},
                )
            await db.execute(
                text(
                    "LOCK TABLE public.legal_proposition_versions, "
                    "public.legal_reviewer_qualification_registry, "
                    "public.legal_sources, public.legal_source_authentications "
                    "IN SHARE MODE"
                )
            )
            await insert_evaluation_run()

    # A privileged or compromised caller can also obtain the relation locks
    # directly. Those locks plus a caller-controlled GUC are not the global
    # runtime barrier: the advisory lock must independently be held.
    with pytest.raises(DBAPIError):
        async with db.begin_nested():
            await db.execute(
                text("SET LOCAL app.nlc_legal_proposition_runtime = '0145'")
            )
            await db.execute(
                text("SELECT pg_advisory_xact_lock_shared(918273645)")
            )
            await db.execute(text(
                "LOCK TABLE public.legal_proposition_versions, "
                "public.legal_reviewer_qualification_registry, "
                "public.legal_sources, "
                "public.legal_source_authentications IN SHARE MODE"
            ))
            await insert_evaluation_run()

    # This is the upgraded path: the database lock function sets the marker
    # and holds the verified relation locks consumed by the trigger.
    async with db.begin_nested():
        await db.execute(
            text("SELECT public.nlc_lock_runtime_legal_propositions()")
        )
        await insert_evaluation_run()


@pytest.mark.asyncio
async def test_source_authentication_registry_is_forced_rls_and_append_only(db):
    result = await db.execute(
        text(
            "SELECT c.relrowsecurity, c.relforcerowsecurity, "
            "EXISTS (SELECT 1 FROM pg_trigger t "
            " WHERE t.tgrelid = c.oid "
            " AND t.tgname = 'legal_source_authentications_append_only' "
            " AND NOT t.tgisinternal) AS append_only "
            "FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE n.nspname = 'public' "
            "AND c.relname = 'legal_source_authentications'"
        )
    )
    row = result.mappings().one()
    assert row["relrowsecurity"] is True
    assert row["relforcerowsecurity"] is True
    assert row["append_only"] is True

@pytest.mark.asyncio
async def test_rescue_tables_require_database_runtime_fence(db, db_company):
    expected = {
        "rescue_plans": "rescue_plans_require_runtime_fence",
        "rescue_steps": "rescue_steps_require_runtime_fence",
    }
    for table, trigger in expected.items():
        present = await db.scalar(
            text(
                "SELECT EXISTS (SELECT 1 FROM pg_trigger t "
                "JOIN pg_class c ON c.oid = t.tgrelid "
                "JOIN pg_namespace n ON n.oid = c.relnamespace "
                "WHERE n.nspname = 'public' AND c.relname = :table "
                "AND t.tgname = :trigger AND NOT t.tgisinternal)"
            ),
            {"table": table, "trigger": trigger},
        )
        assert present is True

    # A caller-controlled marker is not authorization. A direct SQL write
    # without the transaction-held advisory lock must be rejected.
    await db.execute(
        text("SELECT set_config('app.nlc_rescue_runtime', '0145', true)")
    )
    with pytest.raises(DBAPIError):
        async with db.begin_nested():
            await db.execute(
                text(
                    "INSERT INTO public.rescue_plans "
                    "(company_id, plan_name, revenue_tier, initial_risk_band, "
                    "workflow_mode, source_rule_ids, years_in_default, is_active, "
                    "total_steps, completed_steps, blocked_steps, completion_percentage) "
                    "VALUES (:company_id, 'fence regression', 'CORPORATE_RESCUE', "
                    "'NOT_EVALUATED', 'STATUTORY_ACTION_AUTHORIZED', "
                    "'[]'::jsonb, 0, false, 0, 0, 0, 0)"
                ),
                {"company_id": db_company.id},
            )


@pytest.mark.asyncio
async def test_legal_authority_revocation_triggers_global_score_invalidation(db):
    expected = {
        "legal_proposition_versions",
        "legal_sources",
        "legal_reviewer_qualification_registry",
        "legal_source_authentications",
    }
    rows = await db.execute(
        text(
            "SELECT c.relname, t.tgname "
            "FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid "
            "JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE n.nspname = 'public' AND NOT t.tgisinternal "
            "AND t.tgname = c.relname || '_invalidate_company_scores'"
        )
    )
    installed = {row[0] for row in rows.all()}
    assert installed == expected

    function_definition = await db.scalar(
        text(
            "SELECT pg_get_functiondef(p.oid) FROM pg_proc p "
            "JOIN pg_namespace n ON n.oid = p.pronamespace "
            "WHERE n.nspname = 'public' "
            "AND p.proname = 'nlc_invalidate_scores_after_legal_authority_change'"
        )
    )
    assert "UPDATE public.companies" in function_definition
    assert "SET updated_at = clock_timestamp()" in function_definition
"""Behavioral PostgreSQL checks for runtime legal-authority serialization."""

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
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
        "legal_source_authentications":
            "legal_source_authentications_runtime_authority_barrier",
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

    auth_guard = await db.execute(
        text(
            "SELECT EXISTS (SELECT 1 FROM pg_trigger t "
            " JOIN pg_class c ON c.oid = t.tgrelid "
            " JOIN pg_namespace n ON n.oid = c.relnamespace "
            " WHERE n.nspname = 'public' "
            " AND c.relname = 'legal_source_authentications' "
            " AND t.tgname = 'legal_source_authentications_validate' "
            " AND NOT t.tgisinternal)"
        )
    )
    assert auth_guard.scalar_one() is True
    auth_function = await db.execute(
        text(
            "SELECT p.prosecdef, "
            "has_function_privilege('nlc_app_role', p.oid, 'EXECUTE') AS app_can_execute, "
            "p.proconfig "
            "FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
            "WHERE n.nspname = 'public' "
            "AND p.proname = 'nlc_is_legal_source_artifact_authenticated'"
        )
    )
    auth_function_row = auth_function.mappings().one()
    assert auth_function_row["prosecdef"] is True
    assert auth_function_row["app_can_execute"] is True
    assert "row_security=off" in auth_function_row["proconfig"]
    approval_constraint = await db.execute(
        text(
            "SELECT convalidated, pg_get_constraintdef(oid) AS definition "
            "FROM pg_constraint "
            "WHERE conrelid = 'public.legal_proposition_versions'::regclass "
            "AND conname = 'ck_legal_proposition_approval_binding'"
        )
    )
    approval_constraint_row = approval_constraint.mappings().one()
    assert approval_constraint_row["convalidated"] is False
    assert "approved_rule_id" in approval_constraint_row["definition"]
    assert "approved_source_sha256" in approval_constraint_row["definition"]
    assert "approved_effective_from" in approval_constraint_row["definition"]

@pytest.mark.asyncio
async def test_legacy_evaluation_insert_is_rejected_and_locked_runtime_insert_is_allowed(
    db, db_company,
):
    async def insert_evaluation_run():
        await db.execute(
            text(
                "INSERT INTO public.compliance_evaluation_runs "
                "(id, company_id, score, risk_band, calculated_at, engine_version, "
                "score_hash, evaluation_status, trigger_source, active_flags_count, "
                "black_flags_count, flags_snapshot) "
                "VALUES (:id, :company_id, NULL, 'NOT_EVALUATED', now(), "
                "'compatibility-test', :score_hash, 'NOT_RELEASED', 'TEST', 0, 0, "
                "'[]'::jsonb)"
            ),
            {
                "id": uuid.uuid4(),
                "company_id": db_company.id,
                "score_hash": "a" * 64,
            },
        )

    # This is the old-binary path: no snapshot-lock function was called.
    with pytest.raises(DBAPIError):
        async with db.begin_nested():
            await insert_evaluation_run()

    # A caller can set arbitrary custom GUC values. The database must reject
    # a spoofed marker unless the SECURITY DEFINER snapshot function also holds
    # every required relation lock in this transaction.
    with pytest.raises(DBAPIError):
        async with db.begin_nested():
            await db.execute(
                text("SET LOCAL app.nlc_legal_proposition_runtime = '0145'")
            )
            await insert_evaluation_run()

    # This is the upgraded path: the database lock function sets the marker
    # and holds the verified relation locks consumed by the trigger.
    async with db.begin_nested():
        await db.execute(
            text("SELECT public.nlc_lock_runtime_legal_propositions()")
        )
        await insert_evaluation_run()


@pytest.mark.asyncio
async def test_source_authentication_registry_is_forced_rls_and_append_only(db):
    result = await db.execute(
        text(
            "SELECT c.relrowsecurity, c.relforcerowsecurity, "
            "EXISTS (SELECT 1 FROM pg_trigger t "
            " WHERE t.tgrelid = c.oid "
            " AND t.tgname = 'legal_source_authentications_append_only' "
            " AND NOT t.tgisinternal) AS append_only "
            "FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE n.nspname = 'public' "
            "AND c.relname = 'legal_source_authentications'"
        )
    )
    row = result.mappings().one()
    assert row["relrowsecurity"] is True
    assert row["relforcerowsecurity"] is True
    assert row["append_only"] is True



@pytest.mark.asyncio
async def test_app_role_cannot_forge_transaction_guards(db):
    privileges = await db.execute(
        text(
            "SELECT has_table_privilege('nlc_app_role', "
            "'nlc_internal.nlc_runtime_snapshot_guards', 'SELECT') AS can_select, "
            "has_table_privilege('nlc_app_role', "
            "'nlc_internal.nlc_runtime_snapshot_guards', 'INSERT') AS can_insert, "
            "has_table_privilege('nlc_app_role', "
            "'nlc_internal.nlc_runtime_snapshot_guards', 'UPDATE') AS can_update, "
            "has_table_privilege('nlc_app_role', "
            "'nlc_internal.nlc_runtime_snapshot_guards', 'DELETE') AS can_delete, "
            "has_function_privilege('nlc_app_role', "
            "'public.nlc_acquire_rescue_write_fence()', 'EXECUTE') AS can_acquire_rescue"
        )
    )
    row = privileges.mappings().one()
    assert row["can_select"] is True
    assert row["can_insert"] is False
    assert row["can_update"] is False
    assert row["can_delete"] is False
    assert row["can_acquire_rescue"] is True

    helper = await db.execute(
        text(
            "SELECT p.prosecdef FROM pg_proc p "
            "JOIN pg_namespace n ON n.oid = p.pronamespace "
            "WHERE n.nspname = 'public' "
            "AND p.proname = 'nlc_acquire_rescue_write_fence'"
        )
    )
    assert helper.scalar_one() is True
