"""Least-privilege audit view for the full legal-rule catalogue.

This integration test verifies inventory visibility and separation from legal
verification authority. Full seed/database metadata parity is audited by
tools/audit_rule_parity.py and its dedicated unit tests; it is intentionally
not a prerequisite for proving that this read-only view exposes the catalogue.
"""

import os

import pytest
from sqlalchemy import text

from tools.audit_rule_parity import get_seed_rules

async def _open_audit_role_session(db_session):
    """Open a separate connection authenticated as nlc_ci_audit_role.

    The 0050 role-membership invariant forbids nlc_app_role from being a
    member of nlc_ci_audit_role, so SET LOCAL ROLE from an app-role session
    is not allowed. Connect as the audit role directly instead.
    """
    import os
    from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
    from sqlalchemy.pool import NullPool

    base_url = (
        os.environ.get("APP_DATABASE_URL")
        or os.environ.get("DATABASE_URL")
    )
    if not base_url:
        raise RuntimeError("APP_DATABASE_URL or DATABASE_URL must be set")
    # Rewrite the user segment to nlc_ci_audit_role
    import re as _re
    audit_url = _re.sub(
        r"//[^:@/]+(:[^@]*)?@", "//nlc_ci_audit_role@", base_url, count=1
    )
    engine = create_async_engine(audit_url, echo=False, poolclass=NullPool)
    return engine, async_sessionmaker(engine, expire_on_commit=False)



pytestmark = [pytest.mark.integration]

@pytest.mark.asyncio
async def test_ci_audit_role_can_read_full_catalogue_without_legal_verification_claims(db, audit_engine):
    role_exists = await db.execute(
        text("SELECT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'nlc_ci_audit_role')")
    )
    if not role_exists.scalar():
        if os.getenv("CI", "").lower() == "true":
            pytest.fail("CI must provision nlc_ci_audit_role before migration/integration tests")
        pytest.skip("nlc_ci_audit_role is provisioned by the CI integration database setup")

    seed_ids = get_seed_rules()

    async with audit_engine.connect() as audit_connection:
        identity = (
            await audit_connection.execute(text("SELECT session_user, current_user"))
        ).one()
        assert identity == ("nlc_ci_audit_role", "nlc_ci_audit_role")
        rows = (
            await audit_connection.execute(
                text(
                    """
                    SELECT
                        rule_id, rule_name, rule_type, statutory_basis, description,
                        rule_condition, default_severity, score_impact, revenue_tier,
                        is_black_override, rule_version, is_active, verification_status
                    FROM audit.legal_rule_registry_inventory
                    ORDER BY rule_id
                    """
                )
            )
        ).mappings().all()
        verified_ids = (
            await audit_connection.execute(
                text("SELECT rule_id FROM audit.active_legal_rule_ids")
            )
        ).scalars().all()
    audit_engine, audit_session_factory = await _open_audit_role_session(db)
    try:
        async with audit_session_factory() as audit_db:
            rows = (
                await audit_db.execute(
                    text(
                        """
                        SELECT
                            rule_id, rule_name, rule_type, statutory_basis, description,
                            rule_condition, default_severity, score_impact, revenue_tier,
                            is_black_override, rule_version, is_active, verification_status
                        FROM audit.legal_rule_registry_inventory
                        ORDER BY rule_id
                        """
                    )
                )
            ).mappings().all()
            # Both audit-schema reads must use the dedicated read-only audit
            # connection. The ordinary application role intentionally has no
            # USAGE privilege on schema audit.
            verified_ids = (
                await audit_db.execute(
                    text("SELECT rule_id FROM audit.active_legal_rule_ids")
                )
            ).scalars().all()
    finally:
        await audit_engine.dispose()

    inventory = {row["rule_id"]: dict(row) for row in rows}
    active_ids = {row["rule_id"] for row in rows if row["is_active"] is True}
    inactive_ids = {row["rule_id"] for row in rows if row["is_active"] is not True}

    # Inventory completeness is an identity assertion, not a legal conclusion.
    # Migration 0124 restores all 85 catalogue IDs while preserving
    # PENDING/NOT_EVALUATED and score-zero fail-closed controls.
    assert len(inventory) == len(rows) == 86
    assert active_ids == seed_ids
    assert inactive_ids == {"INC-002"}
    assert all(row["verification_status"] == "PENDING" for row in rows)
    assert verified_ids == []

    # The audit role must see the view, not read the underlying legal table.
    direct_select = await db.execute(
        text(
            "SELECT has_table_privilege("
            "'nlc_ci_audit_role', 'public.legal_rules', 'SELECT')"
        )
    )
    assert direct_select.scalar() is False

    columns = (
        await db.execute(
            text(
                """
                SELECT column_name
                FROM information_schema.columns
                WHERE table_schema = 'audit'
                  AND table_name = 'legal_rule_registry_inventory'
                """
            )
        )
    ).scalars().all()
    assert not {
        "verified_at",
        "verified_by",
        "verification_notes",
        "statutory_effective_date",
    }.intersection(columns)
