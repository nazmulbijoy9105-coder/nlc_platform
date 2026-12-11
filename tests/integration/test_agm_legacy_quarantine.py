"""Integration proof for the one-time AGM legacy-default quarantine migration."""
from datetime import datetime, timezone
import importlib.util
from pathlib import Path
import uuid
from datetime import date

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import text

from app.models.filings import AGM
from app.models.company import Company
from app.models.user import User
from app.models.enums import CompanyStatus, RiskBand, UserRole


@pytest.mark.asyncio
async def test_0055_preserves_legacy_defaults_and_quarantines_unverified_values(
    migration_db
):
    now = datetime.now(timezone.utc)
    company = Company(
        id=uuid.uuid4(),
        company_name="Migration Fixture Ltd",
        registration_number=f"MIGRATION-{uuid.uuid4().hex[:10]}",
        incorporation_date=date(2024, 1, 1),
        financial_year_end=date(2025, 12, 31),
        registered_address="Dhaka, Bangladesh",
        company_type="PRIVATE_LIMITED",
        company_status=CompanyStatus.ACTIVE,
        current_risk_band=RiskBand.GREEN,
        is_active=True,
        is_dormant=False,
        is_fdi_registered=False,
    )
    user = User(
        id=uuid.uuid4(),
        email=f"migration-{uuid.uuid4().hex[:8]}@nlctest.com",
        full_name="Migration Test Reviewer",
        password_hash="test-only-not-a-login-hash",
        role=UserRole.ADMIN_STAFF,
        is_active=True,
        totp_enabled=False,
    )
    migration_db.add_all([company, user])
    await migration_db.flush()
    unverified_id = uuid.uuid4()
    verified_id = uuid.uuid4()

    unverified = AGM(
        id=unverified_id,
        company_id=company.id,
        financial_year=2025,
        quorum_required=2,
        quorum_met=True,
        auditor_reappointed=True,
    )
    verified = AGM(
        id=verified_id,
        company_id=db_company.id,
        financial_year=2026,
        members_present=1,
        members_present_verified=True,
        members_present_evidence_ref="AGM-MINUTES-VERIFIED",
        members_present_verified_at=now,
        members_present_verified_by=user.id,
        quorum_required=3,
        quorum_required_verified=True,
        quorum_evidence_ref="AOA-QUORUM-VERIFIED",
        quorum_verified_at=now,
        quorum_verified_by=user.id,
        quorum_met=False,
        auditor_reappointed=False,
        auditor_reappointment_verified=True,
        auditor_reappointment_evidence_ref="AGM-MINUTES-AUDITOR-VERIFIED",
        auditor_reappointment_verified_at=now,
        auditor_reappointment_verified_by=user.id,
    )
    migration_db.add_all([unverified, verified])
    await migration_db.flush()

    # Re-execute the idempotent upgrade body as the controlled migration owner.
    # Runtime nlc_app_role is intentionally not the table owner and must never
    # be granted migration DDL authority.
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

    def run_upgrade(sync_connection):
        context = MigrationContext.configure(sync_connection)
        with Operations.context(context):
            migration.upgrade()

    await async_connection.run_sync(run_upgrade)
    await migration_db.refresh(unverified)
    await migration_db.refresh(verified)

    assert unverified.quorum_required is None
    assert unverified.quorum_met is None
    assert unverified.auditor_reappointed is None

    assert verified.quorum_required == 3
    assert verified.quorum_met is False
    assert verified.auditor_reappointed is False

    legacy = await migration_db.execute(
        text(
            "SELECT quorum_required_legacy, quorum_met_legacy, "
            "auditor_reappointed_legacy FROM agms WHERE id = :agm_id"
        ),
        {"agm_id": unverified_id},
    )
    assert legacy.one() == (2, True, True)
