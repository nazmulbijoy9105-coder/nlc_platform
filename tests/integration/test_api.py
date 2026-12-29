"""
tests/integration/test_api.py — API Endpoint Integration Tests
NEUM LEX COUNSEL

Tests hit FastAPI via AsyncClient with DB transactions rolled back after each test.
Celery tasks are mocked (no worker required). AI calls are mocked.

Coverage:
  - Auth flow: login → 2FA → token → /me → change-password → logout
  - Companies: CRUD, compliance evaluation, flags, score history
  - Filings: AGM, Audit, Annual Return create + status updates
  - Rescue: plan creation, step updates, engagement creation
  - Documents: generate (async), approve, release, PDF URL
  - Commercial: pipeline, engagements, quotations, tasks
  - Rules: list, get, update (Super Admin only)
  - Admin: users, notifications, activity logs, maintenance
  - Health: /health, /health/live, /health/ready
  - Auth RBAC: endpoints reject wrong roles, unauthenticated requests

Test conventions:
  - 2xx tests named test_<endpoint>_<happy_path>
  - Error tests named test_<endpoint>_<error_condition>
  - RBAC tests named test_<endpoint>_requires_<role>
"""

from __future__ import annotations

import uuid
from datetime import date

import pytest

pytestmark = [pytest.mark.integration]


# =============================================================================
# HELPERS
# =============================================================================

def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _create_released_document(
    api_client, db, admin_token, *, company_id, document_type, title, s3_key=None
):
    """Use the signed staff workflow so the approval records a real test actor."""
    from app.models.documents import Document

    document = Document(
        id=uuid.uuid4(), company_id=company_id, document_type=document_type,
        title=title, s3_key=s3_key, auto_sent_blocked=True,
    )
    db.add(document)
    await db.flush()

    for action in ("approve", "release"):
        response = await api_client.post(
            f"/api/v1/documents/detail/{document.id}/{action}",
            headers=_auth(admin_token),
            json={"notify_client": False} if action == "release" else {},
        )
        assert response.status_code == 200, response.text
    return document


# =============================================================================
# HEALTH ENDPOINTS
# =============================================================================

class TestHealth:

    @pytest.mark.asyncio
    async def test_health_live_returns_200(self, api_client):
        resp = await api_client.get("/api/v1/health/live")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "alive"

    @pytest.mark.asyncio
    async def test_health_ready_returns_200_or_503(self, api_client):
        """Ready check returns 200 if DB+Redis ok, 503 otherwise. Either is valid in test env."""
        resp = await api_client.get("/api/v1/health/ready")
        assert resp.status_code in (200, 503)
        data = resp.json()
        assert "ready" in data

    @pytest.mark.asyncio
    async def test_health_full_returns_status(self, api_client):
        resp = await api_client.get("/api/v1/health")
        assert resp.status_code in (200, 503)
        data = resp.json()
        assert "status" in data
        assert "components" in data
        assert "database" in data["components"]

    @pytest.mark.asyncio
    async def test_health_no_auth_required(self, api_client):
        """Health endpoints are public — no Authorization header needed."""
        resp = await api_client.get("/api/v1/health/live")
        assert resp.status_code == 200


# =============================================================================
# CRON EVALUATION AUTHENTICATION
# =============================================================================

class TestCronEvaluation:

    @pytest.mark.asyncio
    async def test_cron_evaluation_fails_closed_when_secret_missing(
        self, api_client, monkeypatch
    ):
        monkeypatch.delenv("CRON_SECRET", raising=False)
        resp = await api_client.post("/api/v1/admin/cron/evaluate-all")
        assert resp.status_code == 403
        assert "CRON_SECRET is not configured" in resp.json()["detail"]

    @pytest.mark.asyncio
    async def test_cron_evaluation_disables_weak_secret(
        self, api_client, monkeypatch
    ):
        monkeypatch.setenv("CRON_SECRET", "too-short")
        resp = await api_client.post(
            "/api/v1/admin/cron/evaluate-all",
            headers={"X-Cron-Secret": "too-short"},
        )
        assert resp.status_code == 503
        assert "at least 32 characters" in resp.json()["detail"]

    @pytest.mark.asyncio
    async def test_cron_evaluation_rejects_wrong_secret(
        self, api_client, monkeypatch
    ):
        monkeypatch.setenv(
            "CRON_SECRET", "expected-test-only-cron-secret-with-32-plus-characters"
        )
        resp = await api_client.post(
            "/api/v1/admin/cron/evaluate-all",
            headers={"X-Cron-Secret": "wrong-test-secret"},
        )
        assert resp.status_code == 403
        assert resp.json()["detail"] == "Invalid cron secret"

    @pytest.mark.asyncio
    async def test_cron_health_is_public_and_reports_ok(self, api_client):
        resp = await api_client.get("/api/v1/admin/cron/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"


# =============================================================================
# AUTH ENDPOINTS
# =============================================================================

class TestAuth:

    @pytest.mark.asyncio
    async def test_login_wrong_password_returns_401(self, api_client, db):
        """Non-existent email → 401 (generic, does not reveal email existence)."""
        resp = await api_client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@nlctest.com", "password": "WrongPassword123"}
        )
        assert resp.status_code == 401
        data = resp.json()
        assert data["error"] is True
        assert "credentials" in data["detail"].lower()

    @pytest.mark.asyncio
    async def test_login_short_password_returns_422(self, api_client):
        """Password < 8 chars fails Pydantic validation."""
        resp = await api_client.post(
            "/api/v1/auth/login",
            json={"email": "test@nlctest.com", "password": "short"}
        )
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_login_invalid_email_returns_422(self, api_client):
        resp = await api_client.post(
            "/api/v1/auth/login",
            json={"email": "not-an-email", "password": "ValidPassword123"}
        )
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_2fa_invalid_temp_token_returns_401(self, api_client):
        resp = await api_client.post(
            "/api/v1/auth/verify-2fa",
            json={"temp_token": "not.a.real.token", "totp_code": "123456"}
        )
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_get_me_requires_auth(self, api_client):
        resp = await api_client.get("/api/v1/auth/me")
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_get_me_with_valid_token(self, api_client, admin_token, db, db_user):
        """Inject a user that matches the token's user_id."""
        # Build a token that matches the db_user
        from app.core.security import create_access_token
        token = create_access_token({
            "sub": str(db_user.id),
            "type": "access",
            "role": db_user.role,
            "email": db_user.email,
            "company_ids": [],
        })
        resp = await api_client.get("/api/v1/auth/me", headers=_auth(token))
        assert resp.status_code == 200
        data = resp.json()
        assert data["email"] == db_user.email
        assert "password" not in data  # NEVER return password

    @pytest.mark.asyncio
    async def test_logout_requires_auth(self, api_client):
        resp = await api_client.post("/api/v1/auth/logout")
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_change_password_requires_auth(self, api_client):
        resp = await api_client.post(
            "/api/v1/auth/change-password",
            json={"current_password": "OldPass123!", "new_password": "NewPass456!"}
        )
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_refresh_with_invalid_token_returns_401(self, api_client):
        resp = await api_client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": "invalid.refresh.token"}
        )
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_refresh_with_wrong_token_type_returns_401(self, api_client, admin_token):
        """Providing an access token where refresh is expected → 401."""
        resp = await api_client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": admin_token}
        )
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_setup_2fa_requires_auth(self, api_client):
        resp = await api_client.post("/api/v1/auth/2fa/setup")
        assert resp.status_code == 401


# =============================================================================
# COMPANY ENDPOINTS
# =============================================================================

class TestCompanies:

    @pytest.mark.asyncio
    async def test_list_companies_requires_auth(self, api_client):
        resp = await api_client.get("/api/v1/companies")
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_list_companies_returns_list(self, api_client, admin_token):
        resp = await api_client.get("/api/v1/companies", headers=_auth(admin_token))
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    @pytest.mark.asyncio
    async def test_create_company_as_admin(self, api_client, admin_token, db_user):
        # Build token matching db_user for dependency override
        from app.core.security import create_access_token
        token = create_access_token({
            "sub": str(db_user.id),
            "type": "access",
            "role": "ADMIN_STAFF",
            "email": db_user.email,
            "company_ids": [],
        })
        resp = await api_client.post(
            "/api/v1/companies",
            headers=_auth(token),
            json={
                "company_name": "API Test Co Ltd",
                "registration_number": f"C-API-{uuid.uuid4().hex[:8].upper()}",
                "incorporation_date": "2022-01-01",
                "registered_address": "1 API Street, Dhaka",
                "company_type": "PRIVATE_LIMITED",
                "financial_year_end": "2025-12-31",
            }
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "API Test Co Ltd"
        assert "id" in data
        assert "password" not in data

    @pytest.mark.asyncio
    async def test_create_company_requires_admin_role(self, api_client, legal_token):
        """A persisted LEGAL_STAFF identity cannot create companies."""
        token = legal_token
        resp = await api_client.post(
            "/api/v1/companies",
            headers=_auth(token),
            json={
                "company_name": "Should Fail Co",
                "registration_number": "C-FAIL-001",
                "incorporation_date": "2022-01-01",
                "registered_address": "Nowhere",
            }
        )
        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_create_company_missing_fields_returns_422(self, api_client, admin_token):
        resp = await api_client.post(
            "/api/v1/companies",
            headers=_auth(admin_token),
            json={"company_name": "Incomplete Co"}  # missing required fields
        )
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_get_company_returns_404_for_unknown(self, api_client, admin_token):
        fake_id = str(uuid.uuid4())
        resp = await api_client.get(f"/api/v1/companies/{fake_id}", headers=_auth(admin_token))
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_get_dashboard_kpis_exposes_evidence_review_while_score_release_is_paused(
        self, api_client, admin_token, monkeypatch
    ):
        import app.rule_engine.engine as engine_module

        monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", False)
        resp = await api_client.get(
            "/api/v1/companies/dashboard/kpis",
            headers=_auth(admin_token),
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["dashboard_mode"] == "EVIDENCE_REVIEW"
        assert data["statutory_score_release_status"] == "NOT_RELEASED"
        assert data["statutory_risk_aggregates_available"] is False
        assert data["green_count"] is None
        assert data["yellow_count"] is None
        assert data["red_black_count"] is None
        assert data["upcoming_deadlines"] is None

    @pytest.mark.asyncio
    async def test_manual_evaluation_and_customer_views_withhold_unreleased_score(
        self, api_client, admin_token, db_company, db, monkeypatch
    ):
        import app.rule_engine.engine as engine_module

        monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", False)
        from sqlalchemy import select
        from app.models.compliance import ComplianceEvaluationRun, ComplianceScoreHistory

        evaluated = await api_client.post(
            f"/api/v1/companies/{db_company.id}/evaluate",
            headers=_auth(admin_token),
        )
        assert evaluated.status_code == 200, evaluated.text
        evaluation = evaluated.json()
        assert evaluation["current_score"] is None
        assert evaluation["risk_band"] == "NOT_EVALUATED"
        assert evaluation["active_flags"] == 0
        assert evaluation["black_flags"] == 0
        assert evaluation["red_flags"] == 0
        assert evaluation["yellow_flags"] == 0
        assert evaluation["evaluation_run_status"] == "NOT_RELEASED"

        customer_view = await api_client.get(
            f"/api/v1/companies/{db_company.id}/compliance",
            headers=_auth(admin_token),
        )
        assert customer_view.status_code == 200, customer_view.text
        state = customer_view.json()
        assert state["current_score"] is None
        assert state["risk_band"] == "NOT_EVALUATED"
        assert state["active_flags"] == 0
        assert state["black_flags"] == 0
        assert state["red_flags"] == 0
        assert state["yellow_flags"] == 0

        flags_response = await api_client.get(
            f"/api/v1/companies/{db_company.id}/flags",
            headers=_auth(admin_token),
        )
        assert flags_response.status_code == 200, flags_response.text
        for flag in flags_response.json():
            assert flag["severity"] == "NOT_EVALUATED"
            assert flag["score_impact"] == 0
            assert flag["legal_review_status"] == "NOT_LEGALLY_VERIFIED"
            assert "pending source verification and product-owner legal disposition" in flag["rule_name"].lower()
            assert "No legal conclusion" in flag["rule_name"]

        history_response = await api_client.get(
            f"/api/v1/companies/{db_company.id}/score-history",
            headers=_auth(admin_token),
        )
        assert history_response.status_code == 200, history_response.text
        for entry in history_response.json():
            assert entry["score"] is None
            assert entry["risk_band"] == "NOT_EVALUATED"
            assert entry["active_flags"] == 0

        run_result = await db.execute(
            select(ComplianceEvaluationRun)
            .where(ComplianceEvaluationRun.company_id == db_company.id)
            .order_by(ComplianceEvaluationRun.calculated_at.desc())
            .limit(1)
        )
        run = run_result.scalar_one()
        assert run.score is None
        assert run.risk_band == "NOT_EVALUATED"
        assert run.score_breakdown_snapshot == {
            "snapshot_schema_version": 2,
            "status": "NOT_RELEASED",
            "reason": "LEGAL_SCORE_RELEASE_GATE_CLOSED",
            "score": None,
            "risk_band": "NOT_EVALUATED",
            "scoring_data": "WITHHELD",
            "engine_version": run.engine_version,
            "rjsc_scope_version": "RJSC_PRIVATE_LIMITED_SCOPE_2026-12-19.2",
            "legal_evaluation_status": "NOT_EVALUATED_PRODUCT_SCORING_DISABLED",
            "scoring_spec_version": "2.0.0",
            "ilrmf_version": "2.3",
        }

        # A legacy completed snapshot must not make the customer API appear
        # released after the product/legal release gate has been closed.
        from datetime import timedelta
        from app.models.enums import RiskBand

        legacy_run = ComplianceEvaluationRun(
            id=uuid.uuid4(),
            company_id=db_company.id,
            score=88,
            risk_band=RiskBand.GREEN,
            calculated_at=run.calculated_at + timedelta(seconds=1),
            engine_version=run.engine_version,
            score_hash="a" * 64,
            previous_hash=run.score_hash,
            evaluation_status="COMPLETED",
            trigger_source="LEGACY_TEST",
            active_flags_count=0,
            black_flags_count=0,
            flags_snapshot=[],
            fact_provenance_snapshot=[],
            score_breakdown_snapshot={},
        )
        db.add(legacy_run)
        db_company.current_compliance_score = 88
        db_company.current_risk_band = RiskBand.GREEN
        await db.flush()

        stale_state_response = await api_client.get(
            f"/api/v1/companies/{db_company.id}/compliance",
            headers=_auth(admin_token),
        )
        assert stale_state_response.status_code == 200, stale_state_response.text
        stale_state = stale_state_response.json()
        assert stale_state["current_score"] is None
        assert stale_state["risk_band"] == "NOT_EVALUATED"
        assert stale_state["evaluation_run_status"] == "NOT_RELEASED"

        history_result = await db.execute(
            select(ComplianceScoreHistory)
            .where(ComplianceScoreHistory.company_id == db_company.id)
            .order_by(ComplianceScoreHistory.calculated_at.desc())
            .limit(1)
        )
        history = history_result.scalar_one()
        assert history.score is None
        assert str(history.risk_band.value if hasattr(history.risk_band, "value") else history.risk_band) == "NOT_EVALUATED"

    @pytest.mark.asyncio
    async def test_company_compliance_pdf_returns_409_while_release_is_paused(
        self, api_client, admin_token, db_company
    ):
        response = await api_client.get(
            f"/api/v1/companies/{db_company.id}/compliance-pdf",
            headers=_auth(admin_token),
        )
        assert response.status_code == 409, response.text
        assert "PDF withheld" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_get_compliance_returns_summary(self, api_client, admin_token, db_company):
        # api_client seeds the persisted ADMIN_STAFF identity used by admin_token.
        token = admin_token
        resp = await api_client.get(
            f"/api/v1/companies/{db_company.id}/compliance",
            headers=_auth(token),
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "company_id" in data
        assert "active_flags" in data
        assert "risk_band" in data

    @pytest.mark.asyncio
    async def test_get_score_history(self, api_client, admin_token, db_company):
        # api_client seeds the persisted ADMIN_STAFF identity used by admin_token.
        token = admin_token
        resp = await api_client.get(
            f"/api/v1/companies/{db_company.id}/score-history?months=6",
            headers=_auth(token),
        )
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    @pytest.mark.asyncio
    async def test_delete_company_requires_super_admin(self, api_client, admin_token, db_company):
        """ADMIN_STAFF cannot delete companies."""
        resp = await api_client.delete(
            f"/api/v1/companies/{db_company.id}",
            headers=_auth(admin_token),
        )
        assert resp.status_code == 403


# =============================================================================
# FILING ENDPOINTS
# =============================================================================

class TestFilings:

    @pytest.fixture
    def staff_token(self, db_user):
        from app.core.security import create_access_token
        return create_access_token({
            "sub": str(db_user.id), "user_id": str(db_user.id), "type": "access",
            "role": "ADMIN_STAFF", "email": db_user.email, "company_ids": [],
        })

    @pytest.mark.asyncio
    async def test_create_agm(self, api_client, staff_token, db_company):
        resp = await api_client.post(
            "/api/v1/filings/agm",
            headers=_auth(staff_token),
            json={
                "company_id": str(db_company.id),
                "financial_year": 2020,
                "agm_due_date": "2021-06-30",
            }
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["financial_year"] == 2020
        assert data["company_id"] == str(db_company.id)
        assert "agm_id" in data

    @pytest.mark.asyncio
    async def test_create_agm_missing_company_id(self, api_client, staff_token):
        resp = await api_client.post(
            "/api/v1/filings/agm",
            headers=_auth(staff_token),
            json={"financial_year": 2020, "agm_due_date": "2021-06-30"}
        )
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_mark_agm_held_contract(self, api_client, staff_token, db_company, db):
        from app.services.filing_service import AGMService

        agm = await AGMService(db).create_agm(
            company_id=db_company.id,
            financial_year=2028,
        )
        response = await api_client.patch(
            f"/api/v1/filings/agm/{agm.id}/held",
            headers=_auth(staff_token),
            json={
                "held_date": "2022-05-15",
                "venue": "Registered Office",
                "members_present": 2,
                "quorum_met": False,
                "auditor_reappointed": True,
                "accounts_adopted": True,
                "agm_held_without_audit": False,
            },
        )
        assert response.status_code == 200, response.text
        result = response.json()
        # Client-provided quorum is not a legal verification. Without
        # attendance and Articles evidence reviewed by an authorized reviewer,
        # all derived legal conclusions remain unknown.
        assert result["quorum_met"] is None
        assert result["quorum_required"] is None
        assert result["quorum_basis"] is None
        assert result["members_present"] is None
        assert result["venue"] == "Registered Office"
        assert result["accounts_adopted"] is None
        assert result["agm_held_without_audit"] is None
        assert result["auditor_reappointed"] is None
        assert result["minutes_prepared"] is None

    @pytest.mark.asyncio
    async def test_list_agms_for_company(self, api_client, staff_token, db_company):
        resp = await api_client.get(
            f"/api/v1/filings/agm/{db_company.id}",
            headers=_auth(staff_token),
        )
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    @pytest.mark.asyncio
    async def test_create_audit(self, api_client, staff_token, db_company):
        resp = await api_client.post(
            "/api/v1/filings/audit",
            headers=_auth(staff_token),
            json={
                "company_id": str(db_company.id),
                "financial_year": 2023,
                "auditor_firm": "Test Audit LLP",
                "auditor_icab_number": "ICAB-99999",
            }
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["is_complete"] is False
        assert data["financial_year"] == 2023

    @pytest.mark.asyncio
    async def test_create_annual_return(self, api_client, staff_token, db_company):
        resp = await api_client.post(
            "/api/v1/filings/annual-return",
            headers=_auth(staff_token),
            json={
                "company_id": str(db_company.id),
                "financial_year": 2023,
                "agm_date": "2024-02-15",
            }
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["is_filed"] is False

    @pytest.mark.asyncio
    async def test_mark_annual_return_filed(self, api_client, staff_token, db_company, db):
        from app.services.filing_service import AnnualReturnService

        ret = await AnnualReturnService(db).create_return(
            company_id=db_company.id, financial_year=2022
        )
        resp = await api_client.patch(
            f"/api/v1/filings/annual-return/{ret.id}/filed",
            headers=_auth(staff_token),
            json={"filed_date": "2023-03-01", "rjsc_acknowledgment_number": "RJSC-TEST-1"},
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["is_filed"] is True
        assert data["rjsc_acknowledgment_number"] == "RJSC-TEST-1"

    @pytest.mark.asyncio
    async def test_filings_require_auth(self, api_client, db_company):
        resp = await api_client.get(f"/api/v1/filings/agm/{db_company.id}")
        assert resp.status_code == 401


# =============================================================================
# RESCUE ENDPOINTS
# =============================================================================

class TestRescue:

    @pytest.fixture
    def super_admin_tok(self, db_super_admin):
        from app.core.security import create_access_token
        return create_access_token({
            "sub": str(db_super_admin.id), "user_id": str(db_super_admin.id), "type": "access",
            "role": "SUPER_ADMIN", "email": db_super_admin.email, "company_ids": [],
        })

    @pytest.mark.asyncio
    async def test_create_rescue_plan_fails_closed_on_catalogue_identity_conflicts(
        self, api_client, super_admin_tok, db_company, monkeypatch
    ):
        """An explicitly injected identity conflict must fail closed before later validation."""
        from app.services import compliance_service

        monkeypatch.setattr(
            compliance_service,
            "_score_blocking_catalogue_conflicts",
            lambda _conflicts: {"AGM-001"},
        )
        resp = await api_client.post(
            "/api/v1/rescue/plans",
            headers=_auth(super_admin_tok),
            json={"company_id": str(db_company.id)}
        )
        assert resp.status_code == 409
        detail = resp.json()["detail"]
        assert "catalogue/evaluator identity conflicts" in detail["message"]
        assert detail["conflicted_rule_ids"]

    @pytest.mark.asyncio
    async def test_create_rescue_plan_for_red_company(
        self, api_client, super_admin_tok, db, db_company
    ):
        """Force company to RED band then create rescue plan."""
        from sqlalchemy import update

        from app.models.company import Company

        # The product release gate is open. Rescue generation must proceed to
        # engine validation rather than fail on an independent-counsel gate.
        await db.execute(
            update(Company)
            .where(Company.id == db_company.id)
            .values(
                current_risk_band="RED", current_compliance_score=40,
                any_director_disqualified=True,
                disqualification_details=["Test director disqualified"],
            )
        )
        await db.flush()

        resp = await api_client.post(
            "/api/v1/rescue/plans",
            headers=_auth(super_admin_tok),
            json={"company_id": str(db_company.id)}
        )
        assert resp.status_code in (201, 402, 403, 409, 422), resp.text
        assert "independently approved" not in resp.text

    @pytest.mark.asyncio
    async def test_get_active_plan_not_found(self, api_client, super_admin_tok, db_company):
        resp = await api_client.get(
            f"/api/v1/rescue/plans/{db_company.id}/active",
            headers=_auth(super_admin_tok),
        )
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_client_active_rescue_plan_requires_entitlement(
        self, api_client, db_client_user, db_company
    ):
        """A valid tenant membership does not imply a paid rescue entitlement."""
        from app.core.security import create_access_token

        client_tok = create_access_token({
            "sub": str(db_client_user.id),
            "user_id": str(db_client_user.id),
            "type": "access",
            "role": "CLIENT_DIRECTOR",
            "email": db_client_user.email,
            "company_ids": [str(db_company.id)],
        })
        resp = await api_client.get(
            f"/api/v1/rescue/plans/{db_company.id}/active",
            headers=_auth(client_tok),
        )
        assert resp.status_code == 402

    @pytest.mark.asyncio
    async def test_client_cannot_use_rescue_entitlement_for_foreign_company(
        self, api_client, db_client_user, db_other_company
    ):
        """Company membership denial remains effective before entitlement checks."""
        from app.core.security import create_access_token

        client_tok = create_access_token({
            "sub": str(db_client_user.id),
            "user_id": str(db_client_user.id),
            "type": "access",
            "role": "CLIENT_DIRECTOR",
            "email": db_client_user.email,
            "company_ids": [],
        })
        resp = await api_client.get(
            f"/api/v1/rescue/plans/{db_other_company.id}/active",
            headers=_auth(client_tok),
        )
        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_list_rescue_plans(self, api_client, super_admin_tok):
        resp = await api_client.get(
            "/api/v1/rescue/plans",
            headers=_auth(super_admin_tok),
        )
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_missing_rescue_record_is_not_found_and_engagement_is_withheld_while_release_closed(
        self, api_client, super_admin_tok
    ):
        """Missing records return 404; commercial engagement stays withheld while release is closed."""
        plan_id = "00000000-0000-4000-8000-000000000001"
        headers = _auth(super_admin_tok)

        detail = await api_client.get(
            f"/api/v1/rescue/plans/detail/{plan_id}",
            headers=headers,
        )
        assert detail.status_code == 404

        update_step = await api_client.patch(
            f"/api/v1/rescue/plans/{plan_id}/steps/1",
            headers=headers,
            json={"status": "IN_PROGRESS"},
        )
        # The fixture has no legacy rescue plan; the score-release gate is not opened.
        assert update_step.status_code == 404

        engagement = await api_client.post(
            f"/api/v1/rescue/plans/{plan_id}/engagement",
            headers=headers,
            json={"confirmed_fee_bdt": 1000},
        )
        # Commercial engagement remains unavailable while score publication
        # is closed, even when the referenced plan is absent.
        assert engagement.status_code == 503

    @pytest.mark.asyncio
    async def test_rescue_requires_auth(self, api_client):
        resp = await api_client.get("/api/v1/rescue/plans")
        assert resp.status_code == 401


    @pytest.mark.asyncio
    async def test_legal_staff_cannot_create_commercial_engagement_from_rescue(
        self, api_client, legal_token
    ):
        """Commercial engagement creation is an explicit admin-only operation."""
        plan_id = "00000000-0000-4000-8000-000000000001"
        response = await api_client.post(
            f"/api/v1/rescue/plans/{plan_id}/engagement",
            headers=_auth(legal_token),
            json={"confirmed_fee_bdt": 1000, "payment_terms": "Test terms"},
        )
        assert response.status_code == 403, response.text

    @pytest.mark.asyncio
    async def test_admin_engagement_creation_reaches_plan_lookup_after_product_release(
        self, api_client, super_admin_tok, monkeypatch
    ):
        """A released product reaches plan lookup; a missing plan returns 404."""
        import app.rule_engine.engine as engine_module

        monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
        monkeypatch.setattr(
            engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"})
        )
        monkeypatch.setattr(
            engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"})
        )
        plan_id = "00000000-0000-4000-8000-000000000001"
        response = await api_client.post(
            f"/api/v1/rescue/plans/{plan_id}/engagement",
            headers=_auth(super_admin_tok),
            json={"confirmed_fee_bdt": 1000, "payment_terms": "Test terms"},
        )
        assert response.status_code == 404, response.text


# =============================================================================
# DOCUMENT ENDPOINTS
# =============================================================================

class TestDocuments:

    @pytest.fixture
    def legal_tok(self, legal_token):
        # Use the persisted LEGAL_STAFF identity seeded by api_client.
        return legal_token

    @pytest.mark.asyncio
    async def test_list_templates(self, api_client, legal_tok):
        resp = await api_client.get(
            "/api/v1/documents/templates",
            headers=_auth(legal_tok),
        )
        assert resp.status_code == 200
        templates = resp.json()
        assert isinstance(templates, list)

    @pytest.mark.asyncio
    async def test_generate_document_invalid_template(self, api_client, admin_token, db_company):
        resp = await api_client.post(
            "/api/v1/documents/generate",
            headers=_auth(admin_token),
            json={
                "company_id": str(db_company.id),
                "document_type": "AGM_MINUTES",
                "template_name": "NONEXISTENT_TEMPLATE",
                "template_params": {},
            }
        )
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_get_document_not_found(self, api_client, legal_tok):
        fake_id = str(uuid.uuid4())
        resp = await api_client.get(
            f"/api/v1/documents/detail/{fake_id}",
            headers=_auth(legal_tok),
        )
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_list_documents_for_company(self, api_client, admin_token, db_company):
        resp = await api_client.get(
            f"/api/v1/documents/{db_company.id}",
            headers=_auth(admin_token),
        )
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    @pytest.mark.asyncio
    async def test_client_calendar_and_rjsc_views_require_entitlement(
        self, api_client, db_client_user, db_company
    ):
        from app.core.security import create_access_token

        client_tok = create_access_token({
            "sub": str(db_client_user.id), "user_id": str(db_client_user.id),
            "type": "access", "role": "CLIENT_DIRECTOR",
            "email": db_client_user.email, "company_ids": [str(db_company.id)],
        })
        headers = _auth(client_tok)
        paths = [
            f"/api/v1/calendar/companies/{db_company.id}",
            f"/api/v1/rjsc-forms/{db_company.id}",
            f"/api/v1/rjsc-forms/{db_company.id}/pending",
            f"/api/v1/rjsc-forms/{db_company.id}/overdue",
        ]
        for path in paths:
            resp = await api_client.get(path, headers=headers)
            assert resp.status_code == 402, (path, resp.status_code, resp.text)
            calendar_resp = await api_client.post(
            f"/api/v1/calendar/companies/{db_company.id}/generate",
            headers=headers,
        )
        assert calendar_resp.status_code == 402

    @pytest.mark.asyncio
    async def test_client_compliance_endpoints_require_entitlement(
        self, api_client, db_client_user, db_company
    ):
        """Tenant membership alone must not grant paid compliance package access."""
        from app.core.security import create_access_token

        client_tok = create_access_token({
            "sub": str(db_client_user.id), "user_id": str(db_client_user.id),
            "type": "access", "role": "CLIENT_DIRECTOR",
            "email": db_client_user.email, "company_ids": [str(db_company.id)],
        })
        headers = _auth(client_tok)
        paths = [
            f"/api/v1/companies/{db_company.id}/compliance",
            f"/api/v1/companies/{db_company.id}/flags",
            f"/api/v1/companies/{db_company.id}/compliance-pdf",
            f"/api/v1/companies/{db_company.id}/score-history",
        ]
        for path in paths:
            resp = await api_client.get(path, headers=headers)
            assert resp.status_code == 402, (path, resp.status_code, resp.text)
    
    @pytest.mark.asyncio
    async def test_client_document_templates_require_entitlement(
        self, api_client, db_client_user
    ):
        from app.core.security import create_access_token

        client_tok = create_access_token({
            "sub": str(db_client_user.id), "user_id": str(db_client_user.id),
            "type": "access", "role": "CLIENT_DIRECTOR",
            "email": db_client_user.email, "company_ids": [],
        })
        resp = await api_client.get(
            "/api/v1/documents/templates", headers=_auth(client_tok)
        )
        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_client_document_portfolio_requires_entitlement(
        self, api_client, db_client_user
    ):
        from app.core.security import create_access_token

        client_tok = create_access_token({
            "sub": str(db_client_user.id), "user_id": str(db_client_user.id),
            "type": "access", "role": "CLIENT_DIRECTOR",
            "email": db_client_user.email, "company_ids": [],
        })
        resp = await api_client.get(
            "/api/v1/documents", headers=_auth(client_tok)
        )
        assert resp.status_code == 402

    @pytest.mark.asyncio
    async def test_client_document_list_requires_entitlement(
        self, api_client, db_client_user, db_company
    ):
        """An active company membership does not bypass paid document entitlement."""
        from app.core.security import create_access_token

        client_tok = create_access_token({
            "sub": str(db_client_user.id),
            "user_id": str(db_client_user.id),
            "type": "access",
            "role": "CLIENT_DIRECTOR",
            "email": db_client_user.email,
            "company_ids": [str(db_company.id)],
        })
        resp = await api_client.get(
            f"/api/v1/documents/{db_company.id}",
            headers=_auth(client_tok),
        )
        assert resp.status_code == 402

    @pytest.mark.asyncio
    async def test_client_document_list_rejects_foreign_company(
        self, api_client, db_client_user, db_other_company
    ):
        """Entitlement checks must not weaken the live tenant membership check."""
        from app.core.security import create_access_token

        client_tok = create_access_token({
            "sub": str(db_client_user.id),
            "user_id": str(db_client_user.id),
            "type": "access",
            "role": "CLIENT_DIRECTOR",
            "email": db_client_user.email,
            "company_ids": [],
        })
        resp = await api_client.get(
            f"/api/v1/documents/{db_other_company.id}",
            headers=_auth(client_tok),
        )
        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_client_document_detail_requires_entitlement(
        self, api_client, admin_token, db_client_user, db_company, db
    ):
        from app.core.security import create_access_token
        from app.models.enums import DocumentType

        doc = await _create_released_document(
            api_client, db, admin_token, company_id=db_company.id,
            document_type=DocumentType.AGM_MINUTES, title="Client-visible document",
        )
        client_tok = create_access_token({
            "sub": str(db_client_user.id), "user_id": str(db_client_user.id),
            "type": "access", "role": "CLIENT_DIRECTOR",
            "email": db_client_user.email, "company_ids": [str(db_company.id)],
        })
        resp = await api_client.get(
            f"/api/v1/documents/detail/{doc.id}", headers=_auth(client_tok)
        )
        assert resp.status_code == 402

    @pytest.mark.asyncio
    async def test_client_document_pdf_requires_entitlement(
        self, api_client, admin_token, db_client_user, db_company, db
    ):
        from app.core.security import create_access_token
        from app.models.enums import DocumentType

        doc = await _create_released_document(
            api_client, db, admin_token, company_id=db_company.id,
            document_type=DocumentType.AGM_MINUTES, title="Client-visible PDF",
        )
        client_tok = create_access_token({
            "sub": str(db_client_user.id), "user_id": str(db_client_user.id),
            "type": "access", "role": "CLIENT_DIRECTOR",
            "email": db_client_user.email, "company_ids": [str(db_company.id)],
        })
        resp = await api_client.get(
            f"/api/v1/documents/detail/{doc.id}/pdf", headers=_auth(client_tok)
        )
        assert resp.status_code == 402

    @pytest.mark.asyncio
    async def test_release_requires_approval_first(self, api_client, admin_token, db, db_company):
        """Cannot release an unapproved document."""
        from app.models.documents import Document
        from app.models.enums import DocumentType

        # Create an unapproved document directly
        doc = Document(
            id=uuid.uuid4(),
            company_id=db_company.id,
            document_type=DocumentType.AGM_MINUTES,
            title="Test Minutes",
            notes="Draft content...",
            human_approved=False,
            in_review_queue=True,
            auto_sent_blocked=True,
            is_client_visible=False,
        )
        db.add(doc)
        await db.flush()

        resp = await api_client.post(
            f"/api/v1/documents/detail/{doc.id}/release",
            headers=_auth(admin_token),
            json={"release_note": "Attempting to release unapproved doc"}
        )
        assert resp.status_code == 422
        assert "approved" in resp.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_ai_constitution_article3_enforced(self, api_client, db, admin_token, db_company):
        """
        AI Constitution Article 3: Documents must never be auto-sent.
        auto_sent_blocked must always be True on generated documents.
        """
        from app.models.documents import Document
        from app.models.enums import DocumentType

        doc = Document(
            id=uuid.uuid4(),
            company_id=db_company.id,
            document_type=DocumentType.AGM_MINUTES,
            title="Governance Test Doc",
            notes="Content...",
            human_approved=False,
            in_review_queue=True,
            auto_sent_blocked=True,  # This must NEVER be False on new docs
            is_client_visible=False,
        )
        db.add(doc)
        await db.flush()

        # Verify via API
        resp = await api_client.get(
            f"/api/v1/documents/detail/{doc.id}",
            headers=_auth(admin_token),
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["auto_sent_blocked"] is True
        assert data["human_approved"] is False
        assert data["is_client_visible"] is False


# =============================================================================
# COMMERCIAL ENDPOINTS
# =============================================================================

class TestCommercial:

    @pytest.fixture
    def admin_tok(self, db_user):
        from app.core.security import create_access_token
        return create_access_token({
            "sub": str(db_user.id), "user_id": str(db_user.id), "type": "access",
            "role": "ADMIN_STAFF", "email": db_user.email, "company_ids": [],
        })

    @pytest.mark.asyncio
    async def test_get_pipeline_requires_admin(self, api_client, admin_tok):
        resp = await api_client.get("/api/v1/commercial/pipeline", headers=_auth(admin_tok))
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_get_pipeline_forbidden_for_client(self, api_client, client_token):
        # The fixture seeds a persisted CLIENT_DIRECTOR identity before issuing this token.
        client_tok = client_token
        resp = await api_client.get(
            "/api/v1/commercial/pipeline",
            headers=_auth(client_tok),
        )
        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_get_funnel(self, api_client, admin_tok):
        resp = await api_client.get("/api/v1/commercial/funnel", headers=_auth(admin_tok))
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_create_engagement(self, api_client, admin_tok, db_company):
        resp = await api_client.post(
            "/api/v1/commercial/engagements",
            headers=_auth(admin_tok),
            json={
                "company_id": str(db_company.id),
                "engagement_type": "COMPLIANCE_PACKAGE",
                "revenue_tier": "COMPLIANCE_PACKAGE",
                "description": "API test engagement",
                "estimated_fee_bdt": 150000.0,
            }
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["engagement_type"] == "COMPLIANCE_PACKAGE"
        assert data["status"] == "IDENTIFIED"

    @pytest.mark.asyncio
    async def test_list_engagements(self, api_client, admin_tok, db_company):
        resp = await api_client.get(
            f"/api/v1/commercial/engagements/{db_company.id}",
            headers=_auth(admin_tok),
        )
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    @pytest.mark.asyncio
    async def test_create_task(self, api_client, admin_tok, db_company):
        resp = await api_client.post(
            "/api/v1/commercial/tasks",
            headers=_auth(admin_tok),
            json={
                "company_id": str(db_company.id),
                "title": "File AGM forms with RJSC",
                "description": "Submit Form 12 and related documents",
                "priority": "HIGH",
            }
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["title"] == "File AGM forms with RJSC"
        assert data["status"] == "PENDING"

    @pytest.mark.asyncio
    async def test_list_tasks(self, api_client, admin_tok, db_company):
        resp = await api_client.get(
            f"/api/v1/commercial/tasks/{db_company.id}",
            headers=_auth(admin_tok),
        )
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)


# =============================================================================
# RULES ENDPOINTS
# =============================================================================

class TestRules:

    @pytest.mark.asyncio
    async def test_list_rules_authenticated(self, api_client, super_admin_token):
        resp = await api_client.get("/api/v1/rules", headers=_auth(super_admin_token))
        assert resp.status_code == 200
        rules = resp.json()
        assert isinstance(rules, list)

    @pytest.mark.asyncio
    async def test_get_rule_not_found(self, api_client, super_admin_token):
        resp = await api_client.get("/api/v1/rules/FAKE-999", headers=_auth(super_admin_token))
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_get_black_overrides(self, api_client, super_admin_token):
        resp = await api_client.get(
            "/api/v1/rules/black-overrides", headers=_auth(super_admin_token)
        )
        assert resp.status_code == 200
        rules = resp.json()
        assert isinstance(rules, list)
        # The global publication gate is closed, so no BLACK override is
        # exposed as active even though the catalogue contains candidates.
        assert rules == []

    @pytest.mark.asyncio
    async def test_get_rule_summary(self, api_client, super_admin_token):
        resp = await api_client.get("/api/v1/rules/summary", headers=_auth(super_admin_token))
        assert resp.status_code == 200
        data = resp.json()
        assert "total_rules" in data
        assert "black_override_rules" in data

    @pytest.mark.asyncio
    async def test_update_rule_requires_super_admin(self, api_client, admin_token):
        """ADMIN_STAFF cannot update rules — SUPER_ADMIN only."""
        resp = await api_client.patch(
            "/api/v1/rules/AGM-001",
            headers=_auth(admin_token),
            json={
                "description": "Attempted update by non-super-admin",
                "change_reason": "Testing RBAC enforcement",
            }
        )
        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_update_rule_requires_change_reason(self, api_client, db_super_admin):
        from app.core.security import create_access_token
        sa_token = create_access_token({
            "sub": str(db_super_admin.id), "user_id": str(db_super_admin.id), "type": "access",
            "role": "SUPER_ADMIN", "email": db_super_admin.email, "company_ids": [],
        })
        resp = await api_client.patch(
            "/api/v1/rules/AGM-001",
            headers=_auth(sa_token),
            json={"description": "No reason given"}  # missing change_reason
        )
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_seeded_non_override_rule_can_update_catalogue_severity(self, api_client, db_super_admin):
        """AUD-003 is not a product BLACK override; its catalogue row remains editable."""
        from app.core.security import create_access_token
        sa_token = create_access_token({
            "sub": str(db_super_admin.id), "user_id": str(db_super_admin.id), "type": "access",
            "role": "SUPER_ADMIN", "email": db_super_admin.email, "company_ids": [],
        })
        current = await api_client.get(
            "/api/v1/rules/AUD-003",
            headers=_auth(sa_token),
        )
        assert current.status_code == 200, current.text
        expected_version = current.json()["version"]

        resp = await api_client.patch(
            "/api/v1/rules/AUD-003",
            headers=_auth(sa_token),
            json={
                "default_severity": "RED",  # Catalogue edit; not a BLACK override
                "expected_version": expected_version,
                "change_reason": "Testing versioned catalogue severity update",
            }
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["rule_id"] == "AUD-003"
        # Admin edits remain versioned, but the public rule API withholds
        # statutory severity until this rule has qualified legal review and authorised product-owner disposition.
        assert resp.json()["default_severity"] is None
        assert resp.json()["score_impact"] == 0
        assert resp.json()["is_black_override"] is False



    @pytest.mark.asyncio
    @pytest.mark.parametrize("rule_id", ["SH-001", "SH-002"])
    async def test_rule_list_and_detail_keep_same_identity_without_unapproved_conclusions(
        self, api_client, super_admin_token, rule_id
    ):
        listed = await api_client.get("/api/v1/rules")
        assert listed.status_code == 200
        list_rows = {item["rule_id"]: item for item in listed.json()}
        assert rule_id in list_rows

        detail = await api_client.get(
            f"/api/v1/rules/{rule_id}",
            headers=_auth(super_admin_token),
        )
        assert detail.status_code == 200
        detail_row = detail.json()
        list_row = list_rows[rule_id]

        assert detail_row["rule_id"] == list_row["rule_id"] == rule_id
        assert detail_row["rule_name"] == list_row["rule_name"]
        assert detail_row["statutory_basis"] == list_row["statutory_basis"]
        assert detail_row["description"] == list_row["description"]

        # Product scoring eligibility is independent of the legal-verification
        # metadata. SH-001 is score-bearing; SH-002 is informational only.
        for item in (list_row, detail_row):
            assert item["verification_status"] == "PENDING"
            assert item["verified_at"] is None
            assert item["statutory_effective_date"] is None
            assert item["is_black_override"] is False
            if rule_id == "SH-001":
                assert not item["statutory_basis"].startswith("NOT VALIDATED")
                assert "Review prompt only" not in item["description"]
                # Migration 0090 quarantines registry severity metadata.
                # The storage sentinel is not a default severity or legal
                # conclusion, so expose null and a separate product switch.
                assert item["default_severity"] is None
                assert item["product_scoring_enabled"] is False
                assert item["score_impact"] == 0
                assert item["is_active"] is True
            else:
                # SH-002 is an in-scope catalogue candidate, but the global
                # publication gate remains closed until source verification.
                assert item["statutory_basis"] == (
                    "Section 158, Companies Act 1994 (Bangladesh)"
                )
                assert "Section 158" in item["description"]
                assert item["default_severity"] is None
                assert item["product_scoring_enabled"] is False
                assert item["score_impact"] == 0
                assert item["is_active"] is True


# =============================================================================
# ADMIN ENDPOINTS
# =============================================================================

class TestAdmin:

    @pytest.fixture
    def super_admin_tok(self, db_super_admin):
        from app.core.security import create_access_token
        return create_access_token({
            "sub": str(db_super_admin.id), "user_id": str(db_super_admin.id), "type": "access",
            "role": "SUPER_ADMIN", "email": db_super_admin.email, "company_ids": [],
        })

    @pytest.fixture
    def admin_tok(self, db_user):
        from app.core.security import create_access_token
        return create_access_token({
            "sub": str(db_user.id), "user_id": str(db_user.id), "type": "access",
            "role": "ADMIN_STAFF", "email": db_user.email, "company_ids": [],
        })

    @pytest.mark.asyncio
    async def test_list_users(self, api_client, admin_tok):
        resp = await api_client.get("/api/v1/admin/users", headers=_auth(admin_tok))
        assert resp.status_code == 200
        users = resp.json()
        assert isinstance(users, list)

    @pytest.mark.asyncio
    async def test_list_users_no_passwords_exposed(self, api_client, admin_tok):
        resp = await api_client.get("/api/v1/admin/users", headers=_auth(admin_tok))
        assert resp.status_code == 200
        for user in resp.json():
            assert "password" not in user
            assert "password_hash" not in user
            assert "totp_secret" not in user

    @pytest.mark.asyncio
    async def test_create_user_requires_super_admin(self, api_client, admin_tok):
        """ADMIN_STAFF cannot create users."""
        resp = await api_client.post(
            "/api/v1/admin/users",
            headers=_auth(admin_tok),
            json={
                "email": "newuser@nlctest.com",
                "full_name": "New User",
                "role": "ADMIN_STAFF",
                "password": "SecurePass123!",
            }
        )
        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_create_user_as_super_admin(self, api_client, super_admin_tok):
        resp = await api_client.post(
            "/api/v1/admin/users",
            headers=_auth(super_admin_tok),
            json={
                "email": f"newuser_{uuid.uuid4().hex[:6]}@nlctest.com",
                "full_name": "New Staff Member",
                "role": "LEGAL_STAFF",
                "password": "SecurePass123!",
            }
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["role"] == "LEGAL_STAFF"
        assert "password" not in data
        assert "password_hash" not in data

    @pytest.mark.asyncio
    async def test_get_user_by_id(self, api_client, admin_tok, db_user):
        resp = await api_client.get(
            f"/api/v1/admin/users/{db_user.id}",
            headers=_auth(admin_tok),
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["email"] == db_user.email

    @pytest.mark.asyncio
    async def test_get_user_not_found(self, api_client, admin_tok):
        resp = await api_client.get(
            f"/api/v1/admin/users/{uuid.uuid4()}",
            headers=_auth(admin_tok),
        )
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_get_recent_logs(self, api_client, admin_tok):
        resp = await api_client.get("/api/v1/admin/logs/recent", headers=_auth(admin_tok))
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    @pytest.mark.asyncio
    async def test_get_company_logs(self, api_client, admin_tok, db_company):
        resp = await api_client.get(
            f"/api/v1/admin/logs/company/{db_company.id}",
            headers=_auth(admin_tok),
        )
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    @pytest.mark.asyncio
    async def test_worker_health_check(self, api_client, admin_tok):
        resp = await api_client.get(
            "/api/v1/admin/maintenance/worker-health",
            headers=_auth(admin_tok),
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "status" in data
        assert "timestamp" in data

    @pytest.mark.asyncio
    async def test_trigger_backup_requires_super_admin(self, api_client, admin_tok):
        resp = await api_client.post(
            "/api/v1/admin/maintenance/backup",
            headers=_auth(admin_tok),
        )
        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_trigger_evaluate_all_requires_super_admin(self, api_client, admin_tok):
        resp = await api_client.post(
            "/api/v1/admin/maintenance/evaluate-all",
            headers=_auth(admin_tok),
        )
        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_grant_company_access(self, api_client, admin_tok, db_user, db_company):
        resp = await api_client.post(
            f"/api/v1/admin/users/{db_user.id}/company-access",
            headers=_auth(admin_tok),
            json={"company_id": str(db_company.id), "access_level": "FULL"}
        )
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_admin_endpoints_require_auth(self, api_client):
        endpoints = [
            ("/api/v1/admin/users", "GET"),
            ("/api/v1/admin/logs/recent", "GET"),
        ]
        for path, method in endpoints:
            resp = await api_client.request(method, path)
            assert resp.status_code == 401, f"{method} {path} should require auth"


# =============================================================================
# RBAC ENFORCEMENT — Cross-cutting tests
# =============================================================================

class TestRBAC:
    """Verify that every protected endpoint enforces its role requirement."""

    @pytest.mark.asyncio
    async def test_unauthenticated_request_returns_401(self, api_client):
        """Protected endpoints require auth; read-only legal catalogue is public."""
        protected_endpoints = [
            ("/api/v1/auth/me", "GET"),
            ("/api/v1/companies", "GET"),
            ("/api/v1/filings/agm", "POST"),
            ("/api/v1/rescue/plans", "GET"),
            ("/api/v1/documents/templates", "GET"),
            ("/api/v1/commercial/pipeline", "GET"),
            ("/api/v1/admin/users", "GET"),
        ]
        for path, method in protected_endpoints:
            resp = await api_client.request(method, path)
            assert resp.status_code == 401, (
                f"Expected 401 for unauthenticated {method} {path}, got {resp.status_code}"
            )

    @pytest.mark.asyncio
    async def test_public_legal_rule_catalogue_is_read_only(self, api_client):
        resp = await api_client.get("/api/v1/rules")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    @pytest.mark.asyncio
    async def test_expired_token_returns_401(self, api_client):
        """Manually crafted expired token should be rejected."""

        # We can't easily create truly expired tokens without mocking time,
        # so we test with a clearly invalid token structure
        resp = await api_client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Bearer eyJhbGciOiJIUzI1NiJ9.invalid.payload"}
        )
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_malformed_bearer_returns_401(self, api_client):
        resp = await api_client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "NotBearer something"}
        )
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_wrong_role_returns_403_not_404(self, api_client, client_token):
        """
        RBAC failures must return 403 Forbidden, not 404 Not Found.
        Returning 404 would hide the existence of the endpoint.
        """
        # Use the persisted CLIENT_DIRECTOR identity seeded by api_client.
        client_tok = client_token
        resp = await api_client.get(
            "/api/v1/admin/users",
            headers=_auth(client_tok),
        )
        assert resp.status_code == 403, (
            f"Wrong role should get 403, got {resp.status_code}. "
            "Endpoint may not be enforcing RBAC."
        )


# =============================================================================
# ERROR HANDLING — Response envelope format
# =============================================================================

class TestErrorFormat:
    """All errors must return the standard NLC error envelope."""

    @pytest.mark.asyncio
    async def test_404_has_error_envelope(self, api_client, admin_token):
        resp = await api_client.get(
            f"/api/v1/companies/{uuid.uuid4()}",
            headers=_auth(admin_token),
        )
        assert resp.status_code == 404
        data = resp.json()
        assert data.get("error") is True
        assert "detail" in data
        assert "status_code" in data

    @pytest.mark.asyncio
    async def test_422_has_errors_list(self, api_client, admin_token):
        resp = await api_client.post(
            "/api/v1/companies",
            headers=_auth(admin_token),
            json={}  # All fields missing
        )
        assert resp.status_code == 422
        data = resp.json()
        assert data.get("error") is True
        assert "errors" in data
        assert isinstance(data["errors"], list)

    @pytest.mark.asyncio
    async def test_401_has_error_envelope(self, api_client):
        resp = await api_client.get("/api/v1/companies")
        assert resp.status_code == 401
        data = resp.json()
        assert data.get("error") is True

    @pytest.mark.asyncio
    async def test_request_id_present_on_all_responses(self, api_client):
        """Every response must include X-Request-ID header."""
        resp = await api_client.get("/api/v1/health/live")
        assert "x-request-id" in resp.headers or "X-Request-ID" in resp.headers



class TestSubscriptionEntitlementRouteGates:
    """Customer membership alone must not unlock paid company features."""

    @pytest.mark.asyncio
    async def test_client_compliance_endpoints_require_paid_entitlement(
        self, api_client, db_client_user, db_company
    ):
        from app.core.security import create_access_token

        token = create_access_token({
            "sub": str(db_client_user.id),
            "user_id": str(db_client_user.id),
            "type": "access",
            "role": "CLIENT_DIRECTOR",
            "email": db_client_user.email,
            "company_ids": [str(db_company.id)],
        })
        for path in (
            f"/api/v1/companies/{db_company.id}/compliance",
            f"/api/v1/companies/{db_company.id}/flags",
            f"/api/v1/companies/{db_company.id}/compliance-pdf",
            f"/api/v1/companies/{db_company.id}/score-history",
        ):
            response = await api_client.get(path, headers=_auth(token))
            assert response.status_code == 402, (path, response.status_code, response.text)

    @pytest.mark.asyncio
    async def test_client_calendar_and_rjsc_routes_require_paid_entitlement(
        self, api_client, db_client_user, db_company
    ):
        from app.core.security import create_access_token

        token = create_access_token({
            "sub": str(db_client_user.id),
            "user_id": str(db_client_user.id),
            "type": "access",
            "role": "CLIENT_DIRECTOR",
            "email": db_client_user.email,
            "company_ids": [str(db_company.id)],
        })
        headers = _auth(token)
        for path in (
            f"/api/v1/calendar/companies/{db_company.id}",
            f"/api/v1/rjsc-forms/{db_company.id}",
            f"/api/v1/rjsc-forms/{db_company.id}/pending",
            f"/api/v1/rjsc-forms/{db_company.id}/overdue",
        ):
            response = await api_client.get(path, headers=headers)
            assert response.status_code == 402, (path, response.status_code, response.text)
        response = await api_client.post(
            f"/api/v1/calendar/companies/{db_company.id}/generate",
            headers=headers,
        )
        assert response.status_code == 402

    @pytest.mark.asyncio
    async def test_client_rescue_route_requires_paid_entitlement(
        self, api_client, db_client_user, db_company
    ):
        from app.core.security import create_access_token

        token = create_access_token({
            "sub": str(db_client_user.id),
            "user_id": str(db_client_user.id),
            "type": "access",
            "role": "CLIENT_DIRECTOR",
            "email": db_client_user.email,
            "company_ids": [str(db_company.id)],
        })
        response = await api_client.get(
            f"/api/v1/rescue/plans/{db_company.id}/active",
            headers=_auth(token),
        )
        assert response.status_code == 402

    @pytest.mark.asyncio
    async def test_client_cannot_use_entitlement_for_foreign_company(
        self, api_client, db_client_user, db_other_company
    ):
        from app.core.security import create_access_token

        token = create_access_token({
            "sub": str(db_client_user.id),
            "user_id": str(db_client_user.id),
            "type": "access",
            "role": "CLIENT_DIRECTOR",
            "email": db_client_user.email,
            "company_ids": [],
        })
        response = await api_client.get(
            f"/api/v1/documents/{db_other_company.id}",
            headers=_auth(token),
        )
        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_assigned_legal_staff_can_access_company_compliance_without_customer_subscription(
        self, api_client, legal_token, db_company, legal_staff_company_scope
    ):
        response = await api_client.get(
            f"/api/v1/companies/{db_company.id}/compliance",
            headers=_auth(legal_token),
        )
        assert response.status_code == 200, response.text

    @pytest.mark.asyncio
    async def test_client_document_pdf_requires_paid_entitlement(
        self, api_client, admin_token, db_client_user, db_company, db
    ):
        from app.core.security import create_access_token
        from app.models.enums import DocumentType

        document = await _create_released_document(
            api_client, db, admin_token, company_id=db_company.id,
            document_type=DocumentType.OTHER, title="Entitlement gate regression",
            s3_key="private/entitlement-gate-regression.pdf",
        )
        token = create_access_token({
            "sub": str(db_client_user.id),
            "user_id": str(db_client_user.id),
            "type": "access",
            "role": "CLIENT_DIRECTOR",
            "email": db_client_user.email,
            "company_ids": [str(db_company.id)],
        })
        response = await api_client.get(
            f"/api/v1/documents/detail/{document.id}/pdf",
            headers=_auth(token),
        )
        assert response.status_code == 402, (response.status_code, response.text)

    @pytest.mark.asyncio
    async def test_client_filing_routes_require_paid_entitlement(
        self, api_client, db_client_user, db_company
    ):
        from app.core.security import create_access_token

        token = create_access_token({
            "sub": str(db_client_user.id),
            "user_id": str(db_client_user.id),
            "type": "access",
            "role": "CLIENT_DIRECTOR",
            "email": db_client_user.email,
            "company_ids": [str(db_company.id)],
        })
        headers = _auth(token)
        for path in (
            "/api/v1/filings",
            f"/api/v1/filings/agm/{db_company.id}",
            f"/api/v1/filings/audit/{db_company.id}",
            f"/api/v1/filings/annual-return/{db_company.id}",
            f"/api/v1/filings/statutory-register/{db_company.id}",
        ):
            response = await api_client.get(path, headers=headers)
            assert response.status_code == 402, (path, response.status_code, response.text)

    @pytest.mark.asyncio
    async def test_legal_staff_cannot_create_agm_for_unassigned_company(
        self, api_client, legal_token, legal_staff_company_scope, db_other_company
    ):
        response = await api_client.post(
            "/api/v1/filings/agm",
            headers=_auth(legal_token),
            json={
                "company_id": str(db_other_company.id),
                "financial_year": 2025,
                "agm_due_date": "2026-06-30",
            },
        )
        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_legal_staff_cannot_update_agm_for_unassigned_company(
        self,
        api_client,
        legal_token,
        legal_staff_company_scope,
        db_other_company,
        db,
    ):
        from app.services.filing_service import AGMService

        agm = await AGMService(db).create_agm(
            company_id=db_other_company.id,
            financial_year=2025,
            agm_deadline=date(2026, 6, 30),
        )
        response = await api_client.patch(
            f"/api/v1/filings/agm/{agm.id}/held",
            headers=_auth(legal_token),
            json={"held_date": "2026-06-30"},
        )
        assert response.status_code in {403, 404}

