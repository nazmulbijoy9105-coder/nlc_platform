"""Exercise dashboard KPI role scope against PostgreSQL RLS, not mocked services."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import func, select

import app.rule_engine.engine as engine_module
from app.models.company import Company
from app.models.database import set_rls_context
from app.models.enums import UserRole
from app.models.user import User
from app.services.compliance_service import ComplianceService


pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_super_admin_kpis_include_the_authorized_portfolio(
    db, db_company, db_other_company, db_super_admin, monkeypatch
):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", False)
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset())
    await set_rls_context(db, str(db_super_admin.id))

    result = await ComplianceService(db).get_dashboard_kpis()

    expected_total = (await db.execute(select(func.count(Company.id)))).scalar_one()
    assert result["total_companies"] == expected_total
    assert result["dashboard_mode"] == "EVIDENCE_REVIEW"
    assert result["statutory_score_release_status"] == "NOT_RELEASED"
    assert result["statutory_risk_aggregates_available"] is False
    assert result["green_count"] is None
    assert result["yellow_count"] is None
    assert result["red_black_count"] is None
    assert result["not_evaluated_count"] == result["total_companies"]
    assert result["upcoming_deadlines"] is None


@pytest.mark.asyncio
async def test_released_risk_kpis_have_deterministic_empty_buckets(
    db, db_company, db_other_company, db_super_admin, monkeypatch
):
    # Exercise the released aggregate SQL branch while PostgreSQL RLS remains
    # active; this is a scope regression test, not a production release toggle.
    monkeypatch.setattr(engine_module, "legal_score_is_released", lambda: True)
    await set_rls_context(db, str(db_super_admin.id))

    result = await ComplianceService(db).get_dashboard_kpis()

    assert result["dashboard_mode"] == "STATUTORY_RISK"
    assert result["statutory_score_release_status"] == "RELEASED"
    assert result["statutory_risk_aggregates_available"] is True
    expected_total = (await db.execute(select(func.count(Company.id)))).scalar_one()
    assert result["total_companies"] == expected_total
    # The disposable integration database may contain other seeded tenants;
    # this test checks portfolio visibility and deterministic empty risk buckets.
    assert result["total_companies"] >= 2
    assert result["green_count"] == 0
    assert result["yellow_count"] == 0
    assert result["red_black_count"] == 0
    assert result["not_evaluated_count"] == result["total_companies"]


@pytest.mark.asyncio
async def test_admin_staff_kpis_include_the_authorized_portfolio(
    db, db_company, db_other_company, db_user, monkeypatch
):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", False)
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset())
    assert db_user.role == UserRole.ADMIN_STAFF
    await set_rls_context(db, str(db_user.id))

    result = await ComplianceService(db).get_dashboard_kpis()

    expected_total = (await db.execute(select(func.count(Company.id)))).scalar_one()
    assert result["total_companies"] == expected_total
    assert result["dashboard_mode"] == "EVIDENCE_REVIEW"
    assert result["statutory_score_release_status"] == "NOT_RELEASED"
    assert result["statutory_risk_aggregates_available"] is False
    assert result["not_evaluated_count"] == result["total_companies"]
    assert result["green_count"] is None
    assert result["red_black_count"] is None


@pytest.mark.asyncio
async def test_legal_staff_kpis_include_only_assigned_companies(
    db, db_company, db_other_company
):
    legal_user = User(
        id=uuid.uuid4(),
        email=f"kpi-legal-{uuid.uuid4().hex[:10]}@nlctest.com",
        full_name="KPI Legal Staff",
        password_hash="!test-no-login",
        role=UserRole.LEGAL_STAFF,
        is_active=True,
        totp_enabled=False,
    )
    db.add(legal_user)
    # Persist the referenced user before updating the company FK; without
    # this flush PostgreSQL may receive the company UPDATE first.
    await db.flush()
    db_company.assigned_staff_id = legal_user.id
    await db.flush()

    await set_rls_context(db, str(legal_user.id))
    result = await ComplianceService(db).get_dashboard_kpis(user_id=legal_user.id)

    visible_company_ids = set((await db.execute(select(Company.id))).scalars().all())
    assert visible_company_ids == {db_company.id}
    assert result["total_companies"] == len(visible_company_ids)
