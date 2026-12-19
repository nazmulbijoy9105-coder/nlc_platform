"""Integration proof for the one-time AGM legacy-default quarantine migration."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import uuid

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.models.filings import AGM


@pytest.mark.asyncio
async def test_0055_preserves_legacy_defaults_and_quarantines_unverified_values(
    migration_owner_db, migration_owner_company, migration_owner_user
):
    now = datetime.now(timezone.utc)
    unverified_id = uuid.uuid4()
    verified_id = uuid.uuid4()

    unverified = AGM(
        id=unverified_id,
        company_id=migration_owner_company.id,
        financial_year=2025,
        quorum_required=2,
        quorum_met=True,
        auditor_reappointed=True,
    )
    verified = AGM(
        id=verified_id,
        company_id=migration_owner_company.id,
        financial_year=2026,
        members_present=1,
        members_present_verified=True,
        members_present_evidence_ref="AGM-MINUTES-VERIFIED",
        members_present_verified_at=now,
        members_present_verified_by=migration_owner_user.id,
        quorum_required=3,
        quorum_required_verified=True,
        quorum_evidence_ref="AOA-QUORUM-VERIFIED",
        quorum_verified_at=now,
        quorum_verified_by=migration_owner_user.id,
        quorum_met=False,
        auditor_reappointed=False,
        auditor_reappointment_verified=True,
        auditor_reappointment_evidence_ref="AGM-MINUTES-AUDITOR-VERIFIED",
        auditor_reappointment_verified_at=now,
        auditor_reappointment_verified_by=migration_owner_user.id,
    )
    db.add_all([unverified, verified])
    # The migration is run through the dedicated migration login, so the
    # fixture rows must be visible to that separate connection.
    await db.commit()

    migration_url = os.environ["DATABASE_URL_TEST_MIGRATION"]
    migration_engine = create_async_engine(migration_url, poolclass=NullPool)
    migration_owner_db.add_all([unverified, verified])
    await migration_owner_db.flush()

    # The migration has already run in the integration database. Re-execute
    # its idempotent upgrade body against controlled rows to prove the actual
    # SQL preserves legacy values and leaves provenance-backed values intact.
    migration_path = (
        Path(__file__).resolve().parents[2]
        / "alembic"
        / "versions"
        / "0055_quarantine_unverified_agm_defaults.py"
    )
    spec = importlib.util.spec_from_file_location("nlc_migration_0055", migration_path)
    assert spec is not None and spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    try:
        async with migration_engine.begin() as owner_connection:
            identity = (
                await owner_connection.execute(
                    text("SELECT session_user, current_user")
                )
            ).one()
            assert identity == ("nlc_migration_user", "nlc_migration_user")
            await owner_connection.execute(text("SET LOCAL ROLE nlc_migration_owner"))
            owner_identity = (
                await owner_connection.execute(
                    text("SELECT session_user, current_user")
                )
            ).one()
            assert owner_identity == ("nlc_migration_user", "nlc_migration_owner")
    async_connection = await migration_owner_db.connection()

            def run_upgrade(sync_connection):
                context = MigrationContext.configure(sync_connection)
                with Operations.context(context):
                    migration.upgrade()

            await owner_connection.run_sync(run_upgrade)
            rows = await owner_connection.execute(
                text(
                    "SELECT id, quorum_required, quorum_met, auditor_reappointed, "
                    "quorum_required_legacy, quorum_met_legacy, "
                    "auditor_reappointed_legacy FROM public.agms "
                    "WHERE id IN (:unverified_id, :verified_id)"
                ),
                {
                    "unverified_id": unverified_id,
                    "verified_id": verified_id,
                },
            )
            by_id = {row.id: row for row in rows}
            legacy = by_id[unverified_id]
            verified_after = by_id[verified_id]
    await async_connection.run_sync(run_upgrade)
    await migration_owner_db.refresh(unverified)
    await migration_owner_db.refresh(verified)

            assert legacy.quorum_required is None
            assert legacy.quorum_met is None
            assert legacy.auditor_reappointed is None
            assert (
                legacy.quorum_required_legacy,
                legacy.quorum_met_legacy,
                legacy.auditor_reappointed_legacy,
            ) == (2, True, True)

            assert verified_after.quorum_required == 3
            assert verified_after.quorum_met is False
            assert verified_after.auditor_reappointed is False
    finally:
        # These committed fixtures exist only to cross the connection boundary
        # between the application and migration principals. Remove them using
        # the same narrowly scoped migration owner, even if an assertion fails.
        async with migration_engine.begin() as owner_connection:
            await owner_connection.execute(text("SET LOCAL ROLE nlc_migration_owner"))
            await owner_connection.execute(
                text("DELETE FROM public.agms WHERE id IN (:unverified_id, :verified_id)"),
                {"unverified_id": unverified_id, "verified_id": verified_id},
            )
            await owner_connection.execute(
                text("DELETE FROM public.companies WHERE id = :company_id"),
                {"company_id": db_company.id},
            )
            await owner_connection.execute(
                text("DELETE FROM public.users WHERE id = :user_id"),
                {"user_id": db_user.id},
            )
        await migration_engine.dispose()
    assert verified.quorum_required == 3
    assert verified.quorum_met is False
    assert verified.auditor_reappointed is False

    legacy = await migration_owner_db.execute(
        text(
            "SELECT quorum_required_legacy, quorum_met_legacy, "
            "auditor_reappointed_legacy FROM agms WHERE id = :agm_id"
        ),
        {"agm_id": unverified_id},
    )
    assert legacy.one() == (2, True, True)
