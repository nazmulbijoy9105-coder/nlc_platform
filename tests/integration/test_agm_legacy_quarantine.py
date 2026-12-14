"""Integration proof for the one-time AGM legacy-default quarantine migration.

The migration is exercised against a transaction-local table using the isolated
CI bootstrap identity. Ordinary application sessions must not own or alter
schema objects merely to make a migration test pass.
"""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

import pytest

pytestmark = pytest.mark.integration


def test_0055_preserves_legacy_defaults_and_quarantines_unverified_values():
    database_url = make_url(os.environ["DATABASE_URL_TEST"]).set(
        drivername="postgresql+psycopg"
    )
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

    with create_engine(database_url).begin() as connection:
        connection.execute(text("""
            CREATE TEMP TABLE agms (
                id UUID PRIMARY KEY,
                company_id UUID NOT NULL,
                financial_year INTEGER NOT NULL,
                quorum_required INTEGER,
                quorum_met BOOLEAN,
                auditor_reappointed BOOLEAN,
                quorum_required_verified BOOLEAN,
                quorum_evidence_ref TEXT,
                quorum_verified_at TIMESTAMPTZ,
                quorum_verified_by UUID,
                members_present_verified BOOLEAN,
                members_present_evidence_ref TEXT,
                members_present_verified_at TIMESTAMPTZ,
                members_present_verified_by UUID,
                auditor_reappointment_verified BOOLEAN,
                auditor_reappointment_evidence_ref TEXT,
                auditor_reappointment_verified_at TIMESTAMPTZ,
                auditor_reappointment_verified_by UUID
            ) ON COMMIT DROP
        """))
        connection.execute(text("""
            INSERT INTO agms (
                id, company_id, financial_year,
                quorum_required, quorum_met, auditor_reappointed
            ) VALUES (
                '00000000-0000-0000-0000-000000000055',
                '00000000-0000-0000-0000-000000000001',
                2025, 2, TRUE, TRUE
            )
        """))
        connection.execute(text("""
            INSERT INTO agms (
                id, company_id, financial_year,
                members_present_verified, members_present_evidence_ref,
                members_present_verified_at, members_present_verified_by,
                quorum_required, quorum_required_verified, quorum_evidence_ref,
                quorum_verified_at, quorum_verified_by, quorum_met,
                auditor_reappointed, auditor_reappointment_verified,
                auditor_reappointment_evidence_ref, auditor_reappointment_verified_at,
                auditor_reappointment_verified_by
            ) VALUES (
                '00000000-0000-0000-0000-000000000056',
                '00000000-0000-0000-0000-000000000001',
                2026,
                TRUE, 'AGM-MINUTES-VERIFIED', now(),
                '00000000-0000-0000-0000-000000000002',
                3, TRUE, 'AOA-QUORUM-VERIFIED', now(),
                '00000000-0000-0000-0000-000000000002', FALSE,
                FALSE, TRUE, 'AGM-MINUTES-AUDITOR-VERIFIED', now(),
                '00000000-0000-0000-0000-000000000002'
            )
        """))
    async_connection = await migration_owner_db.connection()

        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()

        unverified = connection.execute(text("""
            SELECT quorum_required, quorum_met, auditor_reappointed,
                   quorum_required_legacy, quorum_met_legacy,
                   auditor_reappointed_legacy
              FROM agms
             WHERE financial_year = 2025
        """)).one()
        assert unverified == (None, None, None, 2, True, True)

        verified = connection.execute(text("""
            SELECT quorum_required, quorum_met, auditor_reappointed,
                   quorum_required_legacy, quorum_met_legacy,
                   auditor_reappointed_legacy
              FROM agms
             WHERE financial_year = 2026
        """)).one()
        assert verified == (3, False, False, 3, False, False)
    await async_connection.run_sync(run_upgrade)
    await migration_owner_db.refresh(unverified)
    await migration_owner_db.refresh(verified)

    assert unverified.quorum_required is None
    assert unverified.quorum_met is None
    assert unverified.auditor_reappointed is None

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
