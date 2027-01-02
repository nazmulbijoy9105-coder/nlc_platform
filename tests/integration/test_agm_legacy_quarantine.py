"""Integration proof for the one-time AGM legacy-default quarantine migration."""
from datetime import date, datetime, timezone
import importlib.util
from pathlib import Path
import uuid

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import text

from app.models.company import Company
from app.models.enums import CompanyStatus, RiskBand, UserRole
from app.models.filings import AGM
from app.models.user import User


@pytest.mark.asyncio
async def test_0055_preserves_legacy_defaults_and_quarantines_unverified_values(migration_db):
async def test_0055_preserves_legacy_defaults_and_quarantines_unverified_values(
    migration_owner_db, migration_owner_company, migration_owner_user
):
    now = datetime.now(timezone.utc)
    company_id, user_id = uuid.uuid4(), uuid.uuid4()
    company = Company(
        id=company_id, company_name=f"AGM Legacy {company_id.hex[:8]} Ltd",
        registration_number=f"AGM-Q-{company_id.hex[:12].upper()}",
        incorporation_date=date(2020, 1, 1),
        registered_address="Test address, Dhaka, Bangladesh",
        company_type="PRIVATE_LIMITED", member_count=5,
        financial_year_end=date(2025, 12, 31), current_compliance_score=85,
        current_risk_band=RiskBand.GREEN, company_status=CompanyStatus.ACTIVE,
        is_active=True, is_dormant=False, is_fdi_registered=False,
    )
    user = User(
        id=user_id, email=f"agm-quarantine-{user_id.hex}@nlctest.com",
        full_name="AGM Migration Owner Test", password_hash="!test-no-login",
        role=UserRole.ADMIN_STAFF, is_active=True, totp_enabled=False,
    )
    migration_db.add_all([company, user])
    await migration_db.flush()

    unverified_id, verified_id = uuid.uuid4(), uuid.uuid4()
    unverified = AGM(
        id=unverified_id, company_id=company_id, financial_year=2025,
        quorum_required=2, quorum_met=True, auditor_reappointed=True,
    )
    verified = AGM(
        id=verified_id, company_id=company_id, financial_year=2026,
        members_present=1, members_present_verified=True,
        members_present_evidence_ref="AGM-MINUTES-VERIFIED",
        members_present_verified_at=now, members_present_verified_by=user_id,
        quorum_required=3, quorum_required_verified=True,
        quorum_evidence_ref="AOA-QUORUM-VERIFIED",
        quorum_verified_at=now, quorum_verified_by=user_id,
        quorum_met=False, auditor_reappointed=False,
        auditor_reappointment_verified=True,
        auditor_reappointment_evidence_ref="AGM-MINUTES-AUDITOR-VERIFIED",
        auditor_reappointment_verified_at=now,
        auditor_reappointment_verified_by=user_id,
    )
    migration_db.add_all([unverified, verified])
    await migration_db.flush()

    owner = await migration_db.execute(text("""
        SELECT current_user = pg_get_userbyid(c.relowner)
          FROM pg_class c WHERE c.oid = 'public.agms'::regclass
    """))
    assert owner.scalar_one(), "0055 must execute as the actual agms migration owner"

    migration_path = Path(__file__).resolve().parents[2] / "alembic" / "versions" / "0055_quarantine_unverified_agm_defaults.py"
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
    async_connection = await migration_db.connection()

    async_connection = await migration_owner_db.connection()

    def run_upgrade(sync_connection):
        with Operations.context(MigrationContext.configure(sync_connection)):
            migration.upgrade()

    await async_connection.run_sync(run_upgrade)
    await migration_db.refresh(unverified)
    await migration_db.refresh(verified)
    await migration_owner_db.refresh(unverified)
    await migration_owner_db.refresh(verified)

    assert unverified.quorum_required is None
    assert unverified.quorum_met is None
    assert unverified.auditor_reappointed is None
    assert verified.quorum_required == 3
    assert verified.quorum_met is False
    assert verified.auditor_reappointed is False
    legacy = await migration_db.execute(
        text("SELECT quorum_required_legacy, quorum_met_legacy, auditor_reappointed_legacy FROM agms WHERE id=:id"),
        {"id": unverified_id},

    legacy = await migration_owner_db.execute(
        text(
            "SELECT quorum_required_legacy, quorum_met_legacy, "
            "auditor_reappointed_legacy FROM agms WHERE id = :agm_id"
        ),
        {"agm_id": unverified_id},
    )
    assert legacy.one() == (2, True, True)
