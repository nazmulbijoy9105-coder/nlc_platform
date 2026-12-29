"""Real PostgreSQL dashboard tenant-isolation regressions."""
from __future__ import annotations

import pytest

from app.models.database import set_admin_context, set_rls_context
from app.services.company_service import CompanyService


@pytest.mark.asyncio
async def test_risk_distribution_aggregates_only_the_authenticated_users_membership(
    db, db_company, db_other_company, db_client_user
):
    """A real client sees only its membership and only a current completed band."""
    import uuid
    from datetime import datetime, timezone

    from app.models.compliance import ComplianceEvaluationRun
    from app.models.enums import RiskBand
    from app.rule_engine.engine import RULE_ENGINE_VERSION, SCORING_SPEC_VERSION

    await set_admin_context(db)
    # The database compatibility trigger requires the same transaction-local
    # proposition snapshot barrier used by the production evaluation service.
    from sqlalchemy import text
    await db.execute(text("SELECT public.nlc_lock_runtime_legal_propositions()"))
    evaluated_at = datetime.now(timezone.utc)
    db_company.current_compliance_score = 85
    db_company.current_risk_band = RiskBand.GREEN
    db_company.last_evaluated_at = evaluated_at
    db_company.updated_at = evaluated_at
    db.add(ComplianceEvaluationRun(
        id=uuid.uuid4(), company_id=db_company.id, score=85,
        risk_band=RiskBand.GREEN, calculated_at=evaluated_at,
        engine_version=RULE_ENGINE_VERSION, score_hash="d" * 64,
        evaluation_status="COMPLETED", trigger_source="TEST",
        active_flags_count=0, black_flags_count=0,
        score_breakdown_snapshot={
            "scoring_spec_version": SCORING_SPEC_VERSION,
            "score_reconciles": True,
            "final_score": 85,
        },
        flags_snapshot=[], fact_provenance_snapshot=[],
    ))
    await db.flush()
    await set_rls_context(db, str(db_client_user.id))

    rows = await CompanyService(db).get_risk_distribution(db_client_user.id)

    assert sum(int(row["company_count"]) for row in rows) == 1
    assert len(rows) == 1
    assert str(rows[0]["risk_band"]) == "GREEN"
    assert float(rows[0]["percentage"]) == 100.0


@pytest.mark.asyncio
async def test_upcoming_deadlines_requires_authenticated_membership_scope(
    db, db_client_user
):
    """The user-scoped service must reject an omitted identity before querying."""
    await set_rls_context(db, str(db_client_user.id))

    with pytest.raises(ValueError, match="user_id is required"):
        await CompanyService(db).get_upcoming_deadlines()

@pytest.mark.asyncio
async def test_legal_staff_dashboard_includes_only_assigned_company_risk_and_deadlines(
    db, db_company, db_other_company
):
    import uuid
    from datetime import date, timedelta

    from app.models.filings import AGM
    from app.models.enums import UserRole
    from app.models.user import User

    await set_admin_context(db)
    legal_user = User(
        id=uuid.uuid4(),
        email=f"dashboard-legal-{uuid.uuid4().hex[:8]}@nlctest.com",
        full_name="Assigned Dashboard Legal Staff",
        password_hash="!test-no-login",
        role=UserRole.LEGAL_STAFF,
        is_active=True,
        totp_enabled=False,
    )
    db.add(legal_user)
    await db.flush()
    db_company.assigned_staff_id = legal_user.id
    due_date = date.today() + timedelta(days=10)
    db.add_all([
        AGM(
            company_id=db_company.id,
            financial_year=date.today().year - 1,
            agm_deadline=due_date,
            agm_held=False,
        ),
        AGM(
            company_id=db_other_company.id,
            financial_year=date.today().year - 1,
            agm_deadline=due_date,
            agm_held=False,
        ),
    ])
    await db.flush()

    await set_rls_context(db, str(legal_user.id))
    service = CompanyService(db)
    risk_rows = await service.get_risk_distribution(
        legal_user.id, include_assigned_staff=True
    )
    assert sum(int(row["company_count"]) for row in risk_rows) == 1

    deadlines = await service.get_upcoming_deadlines(
        days_ahead=30,
        user_id=legal_user.id,
        include_assigned_staff=True,
    )
    assert deadlines
    assert {row["company_id"] for row in deadlines} == {db_company.id}




@pytest.mark.asyncio
async def test_legal_staff_dashboard_kpis_match_assignment_and_membership_company_list_scope(
    db, db_company, db_other_company, monkeypatch
):
    """Real PostgreSQL KPI totals must match assignment + membership list scope."""
    import uuid

    import app.rule_engine.engine as engine_module
    from app.models.company import CompanyUserAccess
    from app.models.enums import UserRole
    from app.models.user import User
    from app.services.compliance_service import ComplianceService

    monkeypatch.setattr(engine_module, "legal_score_is_released", lambda: False)
    await set_admin_context(db)
    legal_user = User(
        id=uuid.uuid4(),
        email=f"dashboard-membership-{uuid.uuid4().hex[:8]}@nlctest.com",
        full_name="Dashboard Membership Legal Staff",
        password_hash="!test-no-login",
        role=UserRole.LEGAL_STAFF,
        is_active=True,
        totp_enabled=False,
    )
    db.add(legal_user)
    await db.flush()

    db_company.assigned_staff_id = legal_user.id
    db.add(
        CompanyUserAccess(
            company_id=db_other_company.id,
            user_id=legal_user.id,
            can_edit=False,
            can_view_financials=False,
            is_active=True,
        )
    )
    await db.flush()

    await set_rls_context(db, str(legal_user.id))
    company_rows, total = await CompanyService(db).list_companies(
        user_id=legal_user.id,
        include_assigned_staff=True,
        limit=100,
    )
    kpis = await ComplianceService(db).get_dashboard_kpis(user_id=legal_user.id)

    assert total == 2
    assert {row.id for row in company_rows} == {db_company.id, db_other_company.id}
    assert kpis["dashboard_mode"] == "EVIDENCE_REVIEW"
    assert kpis["total_companies"] == total



@pytest.mark.asyncio
async def test_admin_dashboard_deadlines_and_risk_cover_the_authorized_portfolio(
    db, db_company, db_other_company
):
    """Admin dashboard aggregates include both companies, not only own memberships."""
    import uuid
    from datetime import date, timedelta

    from sqlalchemy import text

    from app.models.enums import UserRole
    from app.models.filings import AGM
    from app.models.user import User

    await set_admin_context(db)
    admin_user = User(
        id=uuid.uuid4(),
        email=f"dashboard-admin-{uuid.uuid4().hex[:8]}@nlctest.com",
        full_name="Portfolio Dashboard Admin",
        password_hash="!test-no-login",
        role=UserRole.SUPER_ADMIN,
        is_active=True,
        totp_enabled=False,
    )
    db.add(admin_user)
    due_date = date.today() + timedelta(days=10)
    db.add_all([
        AGM(
            company_id=db_company.id,
            financial_year=date.today().year - 1,
            agm_deadline=due_date,
            agm_held=False,
        ),
        AGM(
            company_id=db_other_company.id,
            financial_year=date.today().year - 1,
            agm_deadline=due_date,
            agm_held=False,
        ),
    ])
    await db.flush()

    await set_rls_context(db, str(admin_user.id))
    service = CompanyService(db)
    portfolio_result = await db.execute(
        text("SELECT COUNT(*) FROM companies WHERE is_active IS TRUE")
    )
    expected_portfolio_count = int(portfolio_result.scalar_one())
    risk_rows = await service.get_risk_distribution(include_all_companies=True)
    assert expected_portfolio_count >= 2
    assert sum(int(row["company_count"]) for row in risk_rows) == expected_portfolio_count

    deadlines = await service.get_upcoming_deadlines(
        days_ahead=30,
        include_all_companies=True,
    )
    assert {row["company_id"] for row in deadlines} == {
        db_company.id,
        db_other_company.id,
    }


@pytest.mark.asyncio
async def test_dashboard_aggregates_withhold_pending_cached_black_band(
    db, db_company, db_other_company, monkeypatch
):
    """A pending latest run must not inherit the company's cached BLACK band."""
    import uuid
    from datetime import datetime, timezone

    from sqlalchemy import text

    import app.rule_engine.engine as engine_module
    from app.models.compliance import ComplianceEvaluationRun
    from app.models.enums import RiskBand
    from app.rule_engine.engine import RULE_ENGINE_VERSION, SCORING_SPEC_VERSION
    from app.services.compliance_service import ComplianceService

    await set_admin_context(db)
    # Mark this synthetic evaluation as written by the current runtime contract;
    # do not weaken the database trigger for legacy application instances.
    await db.execute(text("SELECT public.nlc_lock_runtime_legal_propositions()"))
    now = datetime.now(timezone.utc)
    db_company.current_compliance_score = 85
    db_company.current_risk_band = RiskBand.GREEN
    db_company.last_evaluated_at = now
    db_company.updated_at = now
    db_other_company.current_compliance_score = 10
    db_other_company.current_risk_band = RiskBand.BLACK
    db_other_company.last_evaluated_at = now
    db_other_company.updated_at = now

    db.add_all([
        ComplianceEvaluationRun(
            id=uuid.uuid4(), company_id=db_company.id, score=85,
            risk_band=RiskBand.GREEN, calculated_at=now, engine_version=RULE_ENGINE_VERSION,
            score_hash="a" * 64, evaluation_status="COMPLETED",
            trigger_source="TEST", active_flags_count=0, black_flags_count=0,
            score_breakdown_snapshot={"scoring_spec_version": SCORING_SPEC_VERSION, "score_reconciles": True, "final_score": 85},
            flags_snapshot=[], fact_provenance_snapshot=[],
        ),
        ComplianceEvaluationRun(
            id=uuid.uuid4(), company_id=db_other_company.id, score=None,
            risk_band=RiskBand.NOT_EVALUATED, calculated_at=now, engine_version=RULE_ENGINE_VERSION,
            score_hash="b" * 64, evaluation_status="PENDING",
            trigger_source="TEST", active_flags_count=0, black_flags_count=0,
            flags_snapshot=[], fact_provenance_snapshot=[],
        ),
    ])
    await db.flush()
    await set_admin_context(db)
    monkeypatch.setattr(engine_module, "legal_score_is_released", lambda: True)

    # This is a portfolio-wide aggregate. The shared CI database can contain
    # other active companies from independently committed setup data, so derive
    # the expected denominator from the same authorised admin portfolio rather
    # than assuming these two fixtures are the only active rows.
    portfolio_result = await db.execute(
        text("SELECT COUNT(*) FROM companies WHERE is_active IS TRUE")
    )
    expected_portfolio_count = int(portfolio_result.scalar_one())

    risk_rows = await CompanyService(db).get_risk_distribution(include_all_companies=True)
    by_band = {str(row["risk_band"]): int(row["company_count"]) for row in risk_rows}
    assert by_band.get("GREEN") == 1
    assert by_band.get("BLACK", 0) == 0
    assert by_band.get("NOT_EVALUATED") == expected_portfolio_count - 1
    assert sum(by_band.values()) == expected_portfolio_count

    kpis = await ComplianceService(db).get_dashboard_kpis()
    assert kpis["total_companies"] == expected_portfolio_count
    assert kpis["green_count"] == 1
    assert kpis["red_black_count"] == 0
    assert kpis["not_evaluated_count"] == expected_portfolio_count - 1


@pytest.mark.asyncio
async def test_dashboard_aggregates_withhold_completed_but_stale_profile_band(
    db, db_company, db_other_company, monkeypatch
):
    """A later company/fact update invalidates a formerly completed cached band."""
    import uuid
    from datetime import datetime, timezone

    import app.rule_engine.engine as engine_module
    from app.models.compliance import ComplianceEvaluationRun
    from app.models.enums import RiskBand
    from app.rule_engine.engine import RULE_ENGINE_VERSION, SCORING_SPEC_VERSION
    from app.services.compliance_service import ComplianceService

    await set_admin_context(db)
    # Use the current runtime compatibility barrier before inserting a
    # synthetic evaluation row in this dashboard aggregation test.
    from sqlalchemy import text
    await db.execute(text("SELECT public.nlc_lock_runtime_legal_propositions()"))
    # The run is deliberately older than the row's transaction timestamp.
    # The companies.updated_at trigger uses transaction_timestamp(), so this
    # simulates a later profile change without fighting the database trigger.
    evaluated_at = datetime(2020, 1, 1, tzinfo=timezone.utc)
    db_company.current_compliance_score = 20
    db_company.current_risk_band = RiskBand.RED
    db_company.last_evaluated_at = evaluated_at

    db.add(ComplianceEvaluationRun(
        id=uuid.uuid4(), company_id=db_company.id, score=20,
        risk_band=RiskBand.RED, calculated_at=evaluated_at, engine_version=RULE_ENGINE_VERSION,
        score_hash="c" * 64, evaluation_status="COMPLETED",
        trigger_source="TEST", active_flags_count=1, black_flags_count=0,
        score_breakdown_snapshot={"scoring_spec_version": SCORING_SPEC_VERSION, "score_reconciles": True, "final_score": 20},
        flags_snapshot=[], fact_provenance_snapshot=[],
    ))
    await db.flush()
    await set_admin_context(db)
    monkeypatch.setattr(engine_module, "legal_score_is_released", lambda: True)

    risk_rows = await CompanyService(db).get_risk_distribution(include_all_companies=True)
    by_band = {str(row["risk_band"]): int(row["company_count"]) for row in risk_rows}
    assert by_band.get("RED", 0) == 0
    assert by_band.get("BLACK", 0) == 0
    assert by_band.get("NOT_EVALUATED", 0) >= 1

    kpis = await ComplianceService(db).get_dashboard_kpis()
    assert kpis["red_black_count"] == 0
    assert kpis["not_evaluated_count"] >= 1


@pytest.mark.asyncio
async def test_company_profile_update_clears_cached_statutory_score(db, db_company):
    from datetime import datetime, timezone

    from app.models.enums import RiskBand

    await set_admin_context(db)
    db_company.current_compliance_score = 85
    db_company.current_risk_band = RiskBand.GREEN
    db_company.last_evaluated_at = datetime.now(timezone.utc)
    await db.flush()

    updated = await CompanyService(db).update_by_id(
        db_company.id,
        company_name="Updated Test Company Ltd",
    )

    assert updated is not None
    assert updated.current_compliance_score is None
    assert updated.current_risk_band == RiskBand.NOT_EVALUATED
    assert updated.last_evaluated_at is None


@pytest.mark.asyncio
async def test_company_fact_assertion_clears_cached_statutory_score(
    db, db_company, db_client_user
):
    from datetime import date, datetime, timezone

    from app.models.enums import RiskBand
    from app.services.company_fact_service import CompanyFactService

    await set_admin_context(db)
    db_company.current_compliance_score = 85
    db_company.current_risk_band = RiskBand.GREEN
    db_company.last_evaluated_at = datetime.now(timezone.utc)
    await db.flush()
    await set_rls_context(db, str(db_client_user.id))

    await CompanyFactService(db).assert_fact(
        company_id=db_company.id,
        fact_key="registered_office_address",
        fact_value="New asserted company name",
        actor_id=db_client_user.id,
        observed_on=date.today(),
    )
    await db.refresh(db_company)

    assert db_company.current_compliance_score is None
    assert db_company.current_risk_band == RiskBand.NOT_EVALUATED
    assert db_company.last_evaluated_at is None


@pytest.mark.asyncio
async def test_director_change_invalidates_cached_statutory_score(db, db_company):
    from datetime import date, datetime, timezone

    from app.models.enums import RiskBand
    from app.services.people_service import DirectorService

    await set_admin_context(db)
    db_company.current_compliance_score = 85
    db_company.current_risk_band = RiskBand.GREEN
    db_company.last_evaluated_at = datetime.now(timezone.utc)
    await db.flush()

    await DirectorService(db).appoint_director(
        db_company.id,
        full_name="Integration Director",
        appointment_date=date(2024, 1, 1),
    )
    await db.refresh(db_company)

    assert db_company.current_compliance_score is None
    assert db_company.current_risk_band == RiskBand.NOT_EVALUATED
    assert db_company.last_evaluated_at is None


@pytest.mark.asyncio
async def test_agm_change_invalidates_cached_statutory_score(db, db_company):
    from datetime import date, datetime, timezone

    from app.models.enums import RiskBand
    from app.services.filing_service import AGMService

    await set_admin_context(db)
    db_company.current_compliance_score = 85
    db_company.current_risk_band = RiskBand.GREEN
    db_company.last_evaluated_at = datetime.now(timezone.utc)
    await db.flush()

    await AGMService(db).create_agm(
        company_id=db_company.id,
        financial_year=2025,
        agm_held=False,
        created_by=None,
    )
    await db.refresh(db_company)

    assert db_company.current_compliance_score is None
    assert db_company.current_risk_band == RiskBand.NOT_EVALUATED
    assert db_company.last_evaluated_at is None
