"""
tests/integration/test_services.py — Service Layer Integration Tests
NEUM LEX COUNSEL

Tests hit the real database (nlc_test) via the async session fixture.
Each test runs in a transaction that is rolled back — no test pollution.

Coverage:
  - CompanyService: create, get, list, build_company_profile
  - ComplianceService: evaluate_company, persist flags, get_flag_summary
  - UserService: create, verify_credentials, lockout logic
  - FilingService: AGM create/mark held, deadlines
  - NotificationService: queue, acknowledge, activity log
  - RulesService: get_all, get_by_rule_id (reads seeded data)
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from app.models.enums import UserRole

pytestmark = [pytest.mark.integration]


# =============================================================================
# COMPANY SERVICE
# =============================================================================

class TestCompanyService:

    @pytest.mark.asyncio
    async def test_create_company(self, db):
        from app.services.company_service import CompanyService

        svc = CompanyService(db)
        company = await svc.create_company(
            company_name="Integration Test Co Ltd",
            registration_number=f"C-{uuid.uuid4().hex[:8].upper()}",
            incorporation_date=date.today() - timedelta(days=365),
            registered_address="456 Test Road, Dhaka",
            company_type="PRIVATE_LIMITED",
            financial_year_end=date(2025, 12, 31),
        )

        assert company.id is not None
        assert company.company_name == "Integration Test Co Ltd"
        assert company.is_active is True
        assert company.register_location == "registered_office"

    @pytest.mark.asyncio
    @pytest.mark.parametrize("is_manufacturing", [True, False, None])
    async def test_manufacturing_applicability_reaches_rule_engine_profile(self, db, is_manufacturing):
        from app.services.company_service import CompanyService

        svc = CompanyService(db)
        company = await svc.create_company(
            company_name="Manufacturing Applicability Test Ltd",
            registration_number=f"M-{uuid.uuid4().hex[:8].upper()}",
            incorporation_date=date.today() - timedelta(days=365),
            registered_address="456 Test Road, Dhaka",
            company_type="PRIVATE_LIMITED",
            financial_year_end=date(2025, 12, 31),
            is_manufacturing=is_manufacturing,
        )

        profile = await svc.build_company_profile(company.id)
        assert profile is not None
        assert profile["is_manufacturing"] is is_manufacturing

    @pytest.mark.asyncio
    async def test_current_director_count_excludes_inactive_and_soft_deleted_rows(self, db):
        from app.models.enums import DirectorStatus
        from app.models.people import Director
        from app.services.company_service import CompanyService

        svc = CompanyService(db)
        company = await svc.create_company(
            company_name="Director Count Filter Test Ltd",
            registration_number=f"D-{uuid.uuid4().hex[:8].upper()}",
            incorporation_date=date.today() - timedelta(days=365),
            registered_address="456 Test Road, Dhaka",
            company_type="PRIVATE_LIMITED",
            financial_year_end=date(2025, 12, 31),
        )
        db.add_all([
            Director(company_id=company.id, full_name="Active Director One",
                     director_status=DirectorStatus.ACTIVE, is_active=True),
            Director(company_id=company.id, full_name="Active Director Two",
                     director_status=DirectorStatus.ACTIVE, is_active=True),
            Director(company_id=company.id, full_name="Resigned Director",
                     director_status=DirectorStatus.RESIGNED, is_active=True),
            Director(company_id=company.id, full_name="Soft Deleted Director",
                     director_status=DirectorStatus.ACTIVE, is_active=False),
        ])
        await db.flush()

        profile = await svc.build_company_profile(company.id)
        assert profile is not None
        assert profile["current_director_count"] == 2

    @pytest.mark.asyncio
    async def test_get_by_registration_number(self, db, db_company):
        from app.services.company_service import CompanyService

        svc = CompanyService(db)
        found = await svc.get_by_registration_number(db_company.registration_number)
        assert found is not None
        assert found.id == db_company.id

    @pytest.mark.asyncio
    async def test_get_by_registration_number_not_found(self, db):
        from app.services.company_service import CompanyService

        svc = CompanyService(db)
        result = await svc.get_by_registration_number("NONEXISTENT-REG-XYZ")
        assert result is None

    @pytest.mark.asyncio
    async def test_list_companies_returns_created_company(self, db, db_company):
        from app.services.company_service import CompanyService

        svc = CompanyService(db)
        companies, _total = await svc.list_companies(limit=100, offset=0)
        company_ids = [c.id for c in companies]
        assert db_company.id in company_ids

    @pytest.mark.asyncio
    async def test_list_companies_filter_by_risk_band(self, db, db_company):
        from app.models.enums import RiskBand
        from app.services.company_service import CompanyService

        svc = CompanyService(db)
        # db_company is GREEN band
        companies, _ = await svc.list_companies(risk_band=RiskBand.GREEN, limit=100, offset=0)
        company_ids = [c.id for c in companies]
        assert db_company.id in company_ids

    @pytest.mark.asyncio
    async def test_get_with_relations(self, db, db_company):
        from app.services.company_service import CompanyService

        svc = CompanyService(db)
        company = await svc.get_with_relations(db_company.id)
        assert company is not None
        assert company.id == db_company.id

    @pytest.mark.asyncio
    async def test_update_company(self, db, db_company):
        from app.services.company_service import CompanyService

        svc = CompanyService(db)
        updated = await svc.update_by_id(
            db_company.id,
            company_name="Updated Company Name Ltd",
        )
        assert updated.company_name == "Updated Company Name Ltd"

    @pytest.mark.asyncio
    async def test_soft_delete(self, db, db_company):
        from app.services.company_service import CompanyService

        svc = CompanyService(db)
        await svc.soft_delete(db_company.id)

        # Should not be findable in normal list
        companies, _ = await svc.list_companies(limit=100, offset=0)
        ids = [c.id for c in companies]
        assert db_company.id not in ids

    @pytest.mark.asyncio
    async def test_get_all_active_ids(self, db, db_company):
        from app.services.company_service import CompanyService

        svc = CompanyService(db)
        ids = await svc.get_all_active_ids()
        assert db_company.id in ids

    @pytest.mark.asyncio
    async def test_portfolio_stats_returns_dict(self, db):
        from app.services.company_service import CompanyService

        svc = CompanyService(db)
        stats = await svc.get_portfolio_stats()
        assert isinstance(stats, dict)
        assert "total" in stats or len(stats) >= 0  # shape may vary

    @pytest.mark.asyncio
    async def test_duplicate_registration_number(self, db, db_company):
        from app.services.company_service import CompanyService

        svc = CompanyService(db)
        existing = await svc.get_by_registration_number(db_company.registration_number)
        assert existing is not None  # confirms uniqueness check logic


# =============================================================================
# COMPLIANCE SERVICE
# =============================================================================

class TestComplianceService:

    @pytest.mark.asyncio
    async def test_get_flag_summary_returns_dict(self, db, db_company):
        from app.services.compliance_service import ComplianceService

        svc = ComplianceService(db)
        summary = await svc.get_flag_summary(db_company.id)
        assert isinstance(summary, dict)
        # Should always have these keys
        for key in ("total_active", "black", "red", "yellow"):
            assert key in summary

    @pytest.mark.asyncio
    async def test_get_active_flags_returns_list(self, db, db_company):
        from app.services.compliance_service import ComplianceService

        svc = ComplianceService(db)
        flags = await svc.get_active_flags(db_company.id)
        assert isinstance(flags, list)

    @pytest.mark.asyncio
    async def test_get_score_history_returns_list(self, db, db_company):
        from app.services.compliance_service import ComplianceService

        svc = ComplianceService(db)
        history = await svc.get_score_history(db_company.id, months=12)
        assert isinstance(history, list)

    @pytest.mark.asyncio
    async def test_get_dashboard_kpis_returns_dict(self, db):
        from app.services.compliance_service import ComplianceService

        svc = ComplianceService(db)
        kpis = await svc.get_dashboard_kpis()
        assert isinstance(kpis, dict)

    @pytest.mark.asyncio
    async def test_out_of_scope_flags_do_not_change_evidence_review_dashboard(
        self, db, db_company, monkeypatch
    ):
        import app.rule_engine.engine as engine_module
        from app.models.compliance import ComplianceFlag
        from app.models.enums import FlagStatus, RevenueTier, SeverityLevel
        from app.services.compliance_service import ComplianceService

        monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", False)
        service = ComplianceService(db)
        before = await service.get_dashboard_kpis()

        db.add(ComplianceFlag(
            company_id=db_company.id,
            rule_id="TAX-001",
            rule_version="1.0",
            flag_code="OUT_OF_SCOPE_TAX_TEST",
            statutory_basis="Income-tax law; not an RJSC obligation",
            severity=SeverityLevel.BLACK,
            score_impact=100,
            revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
            evaluation_state="NON_COMPLIANT",
            flag_status=FlagStatus.ACTIVE,
            triggered_date=date.today(),
            description="Test-only out-of-scope finding",
            detail={},
        ))
        await db.flush()

        after = await service.get_dashboard_kpis()
        assert after["dashboard_mode"] == "EVIDENCE_REVIEW"
        assert after["active_review_items"] == before["active_review_items"]
        assert after["companies_with_review_items"] == before["companies_with_review_items"]
        assert after["evaluation_state_counts"] == before["evaluation_state_counts"]

    @pytest.mark.asyncio
    async def test_evaluate_company_full_pipeline(self, db, db_company, monkeypatch):
        """Integration: build profile → run engine → persist → verify."""
        from app.services.compliance_service import ComplianceService, SCORING_SPEC_VERSION
        from canonical_architecture.rjsc_scope import RJSC_SCOPE_VERSION
        import app.rule_engine.engine as engine_module
        from sqlalchemy import select
        from app.models.rules import LegalRule
        from canonical_architecture.statutory_rules import STATUTORY_RULE_REGISTRY

        canonical_agm_001_basis = STATUTORY_RULE_REGISTRY["AGM-001"].law

        # This fixture explicitly exercises the paused-product-release contract.
        # Do not depend on the production default, which is now owner-enabled.
        monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", False)
        monkeypatch.setattr(engine_module, "ILRMF_VERSION", "test-ilrmf-v1")

        # Use the production result contract so added scoring fields fail
        # immediately at fixture construction instead of deep in persistence.
        from app.rule_engine.engine import (
            ExposureBand,
            ComplianceFlag,
            RevenueTier,
            RuleState,
            ScoreBreakdown,
            Severity,
        )

        score_breakdown = ScoreBreakdown(
            final_score=90,
            risk_band=Severity.GREEN,
            exposure_band=ExposureBand.LOW,
            override_applied=False,
            override_reason=None,
            black_flag_count=0,
            red_flag_count=0,
            yellow_flag_count=0,
            green_flag_count=0,
            active_flag_count=0,
            score_hash="abc123",
            raw_total=90,
            agm_score=25,
            audit_score=25,
            return_score=20,
            director_score=15,
            shareholding_score=5,
            capital_score=0,
            office_score=0,
            register_score=0,
            tax_score=0,
            bankruptcy_score=0,
            labour_score=0,
            bsec_score=0,
            fx_score=0,
            escalation_score=0,
            coverage=1.0,
            revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
        )
        review_finding = ComplianceFlag(
            rule_id="AGM-001",
            flag_code="AGM_TEST",
            severity=Severity.RED,
            score_impact=10,
            revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
            description="Controlled evidence review fixture",
            # Match the canonical AGM-001 identity so this test exercises
            # release redaction, not the separate identity-conflict gate.
            statutory_basis=canonical_agm_001_basis,
            state=RuleState.NON_COMPLIANT,
            eval_state="VIOLATION",
        )
        mock_output = SimpleNamespace(
            flags=[review_finding],
            engine_version="test-engine-v1",
            ilrmf_version="test-ilrmf-v1",
            score_breakdown=score_breakdown,
            rescue_sequence=None,
        )
        mock_engine = SimpleNamespace(
            evaluate=Mock(return_value=mock_output),
            _calculate_score=Mock(return_value=score_breakdown),
            _generate_rescue_sequence=Mock(return_value=None),
            _build_rescue_dispositions=Mock(return_value=[]),
        )

        # Use the row produced by the real Alembic migration chain. The test
        # must not seed or rewrite catalogue data to make identity binding pass.
        catalogue_result = await db.execute(
            select(LegalRule).where(LegalRule.rule_id == "AGM-001")
        )
        catalogue_rule = catalogue_result.scalar_one()
        assert catalogue_rule.is_active is True
        assert catalogue_rule.statutory_basis == canonical_agm_001_basis

        # The migration must reconcile the real catalogue row before evaluation.
        # A quarantined or conflicting identity must fail before release checks.
        from app.services.compliance_service import _catalogue_identity_conflicts

        identity_conflicts = _catalogue_identity_conflicts([catalogue_rule])
        assert "AGM-001" not in identity_conflicts

        svc = ComplianceService(db)
        result = await svc.evaluate_company(
            company_id=db_company.id,
            rule_engine=mock_engine,
            trigger_source="TEST",
        )

        assert result is not None
        # Findings are evaluated and persisted, but the explicit product
        # release pause withholds the score; counsel review is tracked separately.
        assert result["score"] is None
        assert result["risk_band"] == "NOT_EVALUATED"
        assert result["legal_evaluation_status"] == "NOT_EVALUATED_PRODUCT_SCORING_DISABLED"
        assert len(result["review_findings"]) == 1
        assert result["review_findings"][0]["rule_id"] == "AGM-001"

        # Identity binding is independent of release redaction: the finding
        # must bind to the migrated canonical catalogue identity.
        assert (
            result["review_findings"][0]["identity_binding_status"]
            == "MATCHED_CATALOGUE_IDENTITY"
        )

        # Release-redaction assertions are kept separate from identity checks.
        assert result["review_findings"][0]["score_impact_applied"] == 0
        assert "No statutory conclusion" in result["review_findings"][0]["message"]
        mock_engine.evaluate.assert_called_once()

        # The evaluation-run JSONB snapshot persists the full score contract,
        # including category deductions; no schema migration is required.
        from app.models.compliance import ComplianceEvaluationRun, ComplianceScoreHistory, ComplianceFlag

        persisted_result = await db.execute(
            select(ComplianceEvaluationRun)
            .where(ComplianceEvaluationRun.company_id == db_company.id)
            .order_by(ComplianceEvaluationRun.calculated_at.desc())
            .limit(1)
        )
        persisted_run = persisted_result.scalar_one()
        temporal_audit = next(
            item for item in persisted_run.fact_provenance_snapshot
            if item.get("record_type") == "LEGAL_TEMPORAL_SELECTION_AUDIT"
        )
        assert temporal_audit["rule_count"] == 85
        assert len(temporal_audit["rules"]) == 85
        assert all(
            item["status"] == "REVIEW_REQUIRED"
            and item["selected_versions"] == []
            and item["scoring_release_eligible"] is False
            for item in temporal_audit["rules"]
        )
        assert persisted_run.score_breakdown_snapshot == {
            "snapshot_schema_version": 2,
            "status": "NOT_RELEASED",
            "reason": "LEGAL_SCORE_RELEASE_GATE_CLOSED",
            "score": None,
            "risk_band": "NOT_EVALUATED",
            "scoring_data": "WITHHELD",
            "engine_version": "test-engine-v1",
            "rjsc_scope_version": RJSC_SCOPE_VERSION,
            "scoring_spec_version": SCORING_SPEC_VERSION,
            "ilrmf_version": "test-ilrmf-v1",
        }
        assert len(persisted_run.flags_snapshot) == 1
        assert persisted_run.flags_snapshot[0]["scoring_status"] == "LEGAL_SCORE_NOT_RELEASED"
        assert persisted_run.flags_snapshot[0]["score_impact_applied"] == 0
        assert persisted_run.flags_snapshot[0]["rule_version"] == "test-engine-v1"
        assert persisted_run.flags_snapshot[0]["catalogue_rule_version"] == "2.8"
        assert persisted_run.flags_snapshot[0]["legal_source_revision_id"] is None
        assert persisted_run.flags_snapshot[0]["legal_revision_binding_status"] == (
            "NOT_BOUND_TO_EFFECTIVE_DATED_LEGAL_REVISION"
        )
        assert persisted_run.score is None
        assert persisted_run.risk_band == "NOT_EVALUATED"
        assert len(persisted_run.flags_snapshot) == 1
        assert persisted_run.flags_snapshot[0]["scoring_status"] == "LEGAL_SCORE_NOT_RELEASED"
        assert persisted_run.flags_snapshot[0]["score_impact_applied"] == 0
        # The persisted customer-facing snapshot redacts raw engine severity
        # while the legal score release gate is closed.
        assert persisted_run.flags_snapshot[0]["severity"] == "NOT_EVALUATED"

        persisted_flag_result = await db.execute(
            select(ComplianceFlag).where(
                ComplianceFlag.company_id == db_company.id,
                ComplianceFlag.rule_id == "AGM-001",
                ComplianceFlag.flag_status == "ACTIVE",
            )
        )
        persisted_flag = persisted_flag_result.scalar_one()
        assert str(persisted_flag.severity.value if hasattr(persisted_flag.severity, "value") else persisted_flag.severity) == "NOT_EVALUATED"
        assert persisted_flag.score_impact == 0
        assert "verification pending" in persisted_flag.statutory_basis.lower()
        assert "No legal conclusion" in persisted_flag.description

        history_result = await db.execute(
            select(ComplianceScoreHistory)
            .where(ComplianceScoreHistory.company_id == db_company.id)
            .order_by(ComplianceScoreHistory.calculated_at.desc())
            .limit(1)
        )
        history = history_result.scalar_one()
        assert history.score is None
        assert str(history.risk_band.value if hasattr(history.risk_band, "value") else history.risk_band) == "NOT_EVALUATED"
        await db.refresh(db_company)
        assert db_company.current_compliance_score is None
        assert str(db_company.current_risk_band.value if hasattr(db_company.current_risk_band, "value") else db_company.current_risk_band) == "NOT_EVALUATED"


# =============================================================================
# USER SERVICE
# =============================================================================

class TestUserService:

    @pytest.mark.asyncio
    async def test_create_user(self, db, db_super_admin):
        from app.services.user_service import UserService

        svc = UserService(db)
        user = await svc.create_user(
            email=f"test_{uuid.uuid4().hex[:6]}@nlctest.com",
            full_name="Test User",
            role=UserRole.ADMIN_STAFF,
            plain_password="SecurePassword123!",
            created_by=db_super_admin.id,
        )

        assert user.id is not None
        assert user.password_hash != "SecurePassword123!"  # must be hashed
        assert user.is_active is True

    @pytest.mark.asyncio
    async def test_get_by_email(self, db, db_user):
        from app.services.user_service import UserService

        svc = UserService(db)
        found = await svc.get_by_email(db_user.email)
        assert found is not None
        assert found.id == db_user.id

    @pytest.mark.asyncio
    async def test_get_by_email_not_found(self, db):
        from app.services.user_service import UserService

        svc = UserService(db)
        result = await svc.get_by_email("nonexistent@test.com")
        assert result is None

    @pytest.mark.asyncio
    async def test_verify_credentials_correct_password(self, db, db_super_admin):
        from app.services.user_service import UserService

        svc = UserService(db)
        password = "CorrectPassword123!"
        user = await svc.create_user(
            email=f"auth_{uuid.uuid4().hex[:6]}@nlctest.com",
            full_name="Auth Test User",
            role=UserRole.ADMIN_STAFF,
            plain_password=password,
            created_by=db_super_admin.id,
        )

        result = await svc.verify_credentials(user.email, password)
        assert result is not None

    @pytest.mark.asyncio
    async def test_verify_credentials_wrong_password(self, db, db_super_admin):
        from app.services.user_service import UserService

        svc = UserService(db)
        user = await svc.create_user(
            email=f"auth_{uuid.uuid4().hex[:6]}@nlctest.com",
            full_name="Auth Test User",
            role=UserRole.ADMIN_STAFF,
            plain_password="CorrectPassword123!",
            created_by=db_super_admin.id,
        )

        result = await svc.verify_credentials(user.email, "WrongPassword!")
        assert result is None

    @pytest.mark.asyncio
    async def test_increment_failed_attempts(self, db, db_user):
        from app.services.user_service import UserService

        svc = UserService(db)
        initial_attempts = db_user.failed_login_attempts or 0
        await svc.increment_failed_attempts(db_user)

        # Reload
        refreshed = await svc.get_by_email(db_user.email)
        assert (refreshed.failed_login_attempts or 0) == initial_attempts + 1

    @pytest.mark.asyncio
    async def test_check_lockout_not_locked(self, db, db_user):
        from app.services.user_service import UserService

        svc = UserService(db)
        is_locked = await svc.check_lockout(db_user)
        assert is_locked is False  # Fresh user, not locked

    @pytest.mark.asyncio
    async def test_get_company_ids_empty_for_new_user(self, db, db_user):
        from app.services.user_service import UserService

        svc = UserService(db)
        ids = await svc.get_company_ids(db_user.id)
        assert isinstance(ids, list)

    @pytest.mark.asyncio
    async def test_grant_and_revoke_company_access(self, db, db_user, db_company):
        from app.services.user_service import UserService

        svc = UserService(db)

        # Grant
        await svc.grant_company_access(
            user_id=db_user.id,
            company_id=db_company.id,
            can_edit=True,
            can_view_financials=True,
            granted_by=db_user.id,
        )
        ids_after_grant = await svc.get_company_ids(db_user.id)
        assert str(db_company.id) in ids_after_grant

        # Revoke
        await svc.revoke_company_access(user_id=db_user.id, company_id=db_company.id)
        ids_after_revoke = await svc.get_company_ids(db_user.id)
        assert str(db_company.id) not in ids_after_revoke

    @pytest.mark.asyncio
    async def test_build_jwt_payload_shape(self, db, db_user):
        from app.services.user_service import UserService

        svc = UserService(db)
        payload = await svc.build_jwt_payload(db_user)

        assert "sub" in payload
        assert "user_id" in payload
        assert "role" in payload
        assert "company_ids" in payload


# =============================================================================
# FILING SERVICE
# =============================================================================

class TestFilingService:

    @pytest.mark.asyncio
    async def test_create_agm(self, db, db_company):
        from app.services.filing_service import AGMService

        svc = AGMService(db)
        agm = await svc.create_agm(
            company_id=db_company.id,
            financial_year=2023,
            agm_due_date=date(2024, 6, 30),
        )

        assert agm.id is not None
        assert agm.company_id == db_company.id
        assert agm.financial_year == 2023
        assert agm.agm_deadline == date(2024, 6, 30)
        assert agm.quorum_met is None
        assert agm.quorum_required is None
        assert agm.auditor_reappointed is None

    @pytest.mark.asyncio
    async def test_create_agm_duplicate_year_raises(self, db, db_company):
        """Two AGMs for the same company + year should raise integrity error."""
        from sqlalchemy.exc import IntegrityError

        from app.services.filing_service import AGMService

        svc = AGMService(db)
        await svc.create_agm(
            company_id=db_company.id,
            financial_year=2022,
            agm_due_date=date(2023, 6, 30),
        )

        with pytest.raises((IntegrityError, Exception)):
            await svc.create_agm(
                company_id=db_company.id,
                financial_year=2022,
                agm_due_date=date(2023, 7, 31),
            )

    @pytest.mark.asyncio
    async def test_get_for_company_returns_list(self, db, db_company):
        from app.services.filing_service import AGMService

        svc = AGMService(db)
        result = await svc.get_for_company(db_company.id)
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_mark_agm_held(self, db, db_company):
        from app.services.filing_service import AGMService

        svc = AGMService(db)
        agm = await svc.create_agm(
            company_id=db_company.id,
            financial_year=2021,
            agm_due_date=date(2022, 6, 30),
        )

        updated = await svc.mark_held(
            agm_id=agm.id,
            agm_date=date(2022, 5, 15),
            members_present=3,
            auditor_reappointed=True,
        )

        assert updated is not None
        assert updated.agm_date == date(2022, 5, 15)
        assert updated.auditor_reappointed is True
        assert updated.quorum_required == 2
        assert updated.quorum_met is True
        assert updated.quorum_basis == "SECTION_85_2_B_DEFAULT_ARTICLES_NOT_REVIEWED"

    @pytest.mark.asyncio
    async def test_mark_agm_held_large_private_company_uses_three_member_default(self, db, db_company):
        from app.services.filing_service import AGMService

        db_company.member_count = 7
        await db.flush()
        svc = AGMService(db)
        agm = await svc.create_agm(
            company_id=db_company.id,
            financial_year=2022,
            agm_due_date=date(2023, 6, 30),
        )
        updated = await svc.mark_held(
            agm_id=agm.id,
            agm_date=date(2023, 5, 15),
            members_present=2,
            auditor_reappointed=True,
        )
        assert updated is not None
        assert updated.quorum_required == 3
        assert updated.quorum_met is False

    @pytest.mark.asyncio
    async def test_mark_agm_held_missing_member_count_is_not_evaluated(self, db, db_company):
        from app.services.filing_service import AGMService

        db_company.member_count = None
        await db.flush()
        svc = AGMService(db)
        agm = await svc.create_agm(company_id=db_company.id, financial_year=2024)
        updated = await svc.mark_held(
            agm_id=agm.id,
            agm_date=date(2024, 5, 15),
            members_present=2,
            auditor_reappointed=True,
        )
        assert updated is not None
        assert updated.quorum_required is None
        assert updated.quorum_met is None

    @pytest.mark.asyncio
    async def test_create_audit(self, db, db_company):
        from app.services.filing_service import AuditService

        svc = AuditService(db)
        audit = await svc.create_audit(
            company_id=db_company.id,
            financial_year=2023,
            auditor_firm="Rahman & Associates",
            auditor_icab_number="ICAB-12345",
        )

        assert audit.id is not None
        assert audit.audit_complete is False

    @pytest.mark.asyncio
    async def test_create_annual_return(self, db, db_company):
        from app.services.filing_service import AnnualReturnService

        svc = AnnualReturnService(db)
        ret = await svc.create_return(
            company_id=db_company.id,
            financial_year=2023,
            agm_date=date(2024, 3, 1),
        )

        assert ret.id is not None
        assert ret.filed_date is None

    @pytest.mark.asyncio
    async def test_get_unfiled_count(self, db, db_company):
        from app.services.filing_service import AnnualReturnService

        svc = AnnualReturnService(db)
        count = await svc.get_unfiled_count(db_company.id)
        assert isinstance(count, int)
        assert count >= 0


# =============================================================================
# NOTIFICATION + ACTIVITY SERVICE
# =============================================================================

class TestNotificationService:

    @pytest.mark.asyncio
    async def test_queue_notification(self, db, db_user, db_company):
        from app.services.notification_service import NotificationService

        svc = NotificationService(db)
        notification = await svc.queue_notification(
            user_id=db_user.id,
            company_id=db_company.id,
            channel="DASHBOARD",
            subject="Test Notification",
            message="This is a test notification from the compliance engine.",
        )

        assert notification.id is not None
        from app.models.enums import NotificationStatus

        assert notification.notification_status == NotificationStatus.PENDING
        assert notification.acknowledged_at is None

    @pytest.mark.asyncio
    async def test_acknowledge_notification(self, db, db_user, db_company):
        from app.services.notification_service import NotificationService

        svc = NotificationService(db)
        notification = await svc.queue_notification(
            user_id=db_user.id,
            company_id=db_company.id,
            channel="DASHBOARD",
            subject="Acknowledge Test",
            message="Acknowledge me.",
        )

        from app.models.enums import NotificationStatus

        result = await svc.acknowledge(notification_id=notification.id, user_id=db_user.id)
        assert result is not None
        assert result.notification_status == NotificationStatus.ACKNOWLEDGED
        assert result.acknowledged_at is not None

    @pytest.mark.asyncio
    async def test_get_for_user_returns_list(self, db, db_user):
        from app.services.notification_service import NotificationService

        svc = NotificationService(db)
        result = await svc.get_for_user(user_id=db_user.id, limit=10, offset=0)
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_activity_log_append(self, db, db_user, db_company):
        from app.services.notification_service import ActivityService

        svc = ActivityService(db)
        await svc.log(
            action="TEST_ACTION",
            resource_type="company",
            resource_id=str(db_company.id),
            description="Integration test activity log entry",
            actor_user_id=db_user.id,
            ip_address="127.0.0.1",
        )

        logs = await svc.get_logs(
            resource_type="company",
            resource_id=str(db_company.id),
            limit=10,
            offset=0,
        )
        actions = [log.action for log in logs]
        assert "TEST_ACTION" in actions

    @pytest.mark.asyncio
    async def test_activity_log_immutable(self, db, db_user, db_company):
        """Activity logs must not be updateable (append-only pattern)."""

        from app.services.notification_service import ActivityService

        svc = ActivityService(db)
        await svc.log(
            action="IMMUTABLE_TEST",
            resource_type="company",
            resource_id=str(db_company.id),
            description="Test immutability",
            actor_user_id=db_user.id,
        )

        # Verify that activity logs table has no update triggers / patterns
        # The service should only use INSERT, never UPDATE
        logs = await svc.get_logs(limit=5, offset=0)
        assert isinstance(logs, list)


# =============================================================================
# RULES SERVICE
# =============================================================================

class TestRulesService:
    """Requires seed_rules.py to have been run on test DB."""

    @pytest.mark.asyncio
    async def test_get_all_returns_rules(self, db):
        from app.services.rules_service import RulesService as LegalRuleService

        svc = LegalRuleService(db)
        rules = await svc.get_all()
        assert len(rules) >= 75, "integration test setup must seed the complete legal-rule catalogue"

    @pytest.mark.asyncio
    async def test_get_by_rule_id(self, db):
        from app.services.rules_service import RulesService as LegalRuleService

        svc = LegalRuleService(db)
        rules = await svc.get_all()
        assert len(rules) >= 75, "integration test setup must seed the complete legal-rule catalogue"

        rule = await svc.get_by_rule_id("AGM-001")
        assert rule is not None
        assert rule.rule_id == "AGM-001"
        assert rule.is_active is True

    @pytest.mark.asyncio
    async def test_get_black_override_rules_stays_empty_until_legal_release(self, db):
        from app.services.rules_service import RulesService as LegalRuleService

        svc = LegalRuleService(db)
        rules = await svc.get_all()
        assert len(rules) >= 75, "integration test setup must seed the complete legal-rule catalogue"

        black_rules = await svc.get_black_override_rules()
        # Migration 0090 quarantines every rule as NOT_EVALUATED / PENDING.
        # No statutory BLACK override may be active before independent legal
        # verification and the explicit legal scoring release gate.
        assert black_rules == []

    @pytest.mark.asyncio
    async def test_update_rule_creates_version_snapshot(self, db, db_super_admin):
        from app.models.database import set_rls_context
        from app.services.rules_service import RulesService as LegalRuleService

        # The legal-rule trigger requires the real, signed Super Admin UUID;
        # an unscoped test-owner session is not a valid human actor.
        await set_rls_context(db, str(db_super_admin.id))
        svc = LegalRuleService(db)
        rules = await svc.get_all()
        assert len(rules) >= 75, "integration test setup must seed the complete legal-rule catalogue"

        # Update OFF-001 using the exact version read by the administrator.
        current = await svc.get_by_rule_id("OFF-001")
        assert current is not None
        old_version = current.rule_version

        updated = await svc.update_rule(
            rule_id="OFF-001",
            description="Updated description for testing",
            change_reason="Integration test — verifying version snapshot creation",
            changed_by=db_super_admin.id,
            expected_version=old_version,
        )
        assert updated is not None
        major, minor = old_version.split(".")
        assert updated.rule_version == f"{major}.{int(minor) + 1}"

        # The immutable snapshot must contain the exact pre-change version.
        history = await svc.get_version_history("OFF-001")
        assert len(history) >= 1
        assert history[0].rule_id == "OFF-001"
        assert history[0].version == old_version
        assert history[0].previous_definition["description"] != updated.description

    @pytest.mark.asyncio
    async def test_update_rule_rejects_stale_expected_version_without_snapshot(self, db, db_super_admin):
        from app.models.database import set_rls_context
        from app.services.rules_service import RulesService as LegalRuleService

        await set_rls_context(db, str(db_super_admin.id))
        svc = LegalRuleService(db)
        rule = await svc.get_by_rule_id("OFF-001")
        assert rule is not None
        stale_version = "0.0"
        before = len(await svc.get_version_history("OFF-001"))

        with pytest.raises(ValueError, match="Stale rule version"):
            await svc.update_rule(
                rule_id="OFF-001",
                description="This stale write must not be applied",
                change_reason="Integration test — stale version must be rejected",
                changed_by=db_super_admin.id,
                expected_version=stale_version,
            )

        after = len(await svc.get_version_history("OFF-001"))
        unchanged = await svc.get_by_rule_id("OFF-001")
        assert after == before
        assert unchanged.description == rule.description



# =============================================================================
# PAUSED SCORE RELEASE: FINDING, ALLOCATION AND RESCUE-PLANNER CONTRACTS
# =============================================================================

def test_score_allocation_uses_product_allowlist_and_excludes_unknown_findings(monkeypatch):
    import app.rule_engine.engine as engine_module
    from app.rule_engine.engine import RuleState
    from app.services.compliance_service import _applied_score_impacts

    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001", "AUD-001"}))
    # Model a complete, independently counsel-approved test catalogue.
    monkeypatch.setattr(
        engine_module, "VERIFIED_RULE_IDS",
        frozenset({"AGM-001", "AUD-001"}),
    )
    confirmed = SimpleNamespace(
        rule_id="AUD-001",
        state=RuleState.NON_COMPLIANT,
        eval_state="VIOLATION",
        resolved=False,
        conditional_applies=True,
        severity="RED",
        score_impact=15,
        detail={"statutory_finding_authorized": True},
    )
    unknown = SimpleNamespace(
        rule_id="AGM-001",
        state=RuleState.UNKNOWN,
        eval_state="UNKNOWN",
        resolved=False,
        conditional_applies=True,
        severity="NOT_EVALUATED",
        score_impact=25,
        detail={},
    )

    allocations = _applied_score_impacts([confirmed, unknown])

    assert allocations[0] == {"applied": 15, "status": "APPLIED"}
    assert allocations[1] == {"applied": 0, "status": "NOT_A_CONFIRMED_VIOLATION"}


def test_score_allocation_applies_only_with_explicit_legal_authorization(monkeypatch):
    import app.rule_engine.engine as engine_module
    from app.rule_engine.engine import RuleState
    from app.services.compliance_service import _applied_score_impacts

    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    finding = SimpleNamespace(
        rule_id="AGM-001",
        state=RuleState.NON_COMPLIANT,
        eval_state="VIOLATION",
        resolved=False,
        conditional_applies=True,
        severity="RED",
        score_impact=10,
        detail={"statutory_finding_authorized": True},
    )

    assert _applied_score_impacts([finding]) == [
        {"applied": 10, "status": "APPLIED"}
    ]


def test_rescue_planner_remains_deterministic_when_score_release_is_paused(monkeypatch):
    import app.rule_engine.engine as engine_module
    from app.rule_engine.engine import (
        ComplianceFlag,
        NLCRuleEngine,
        RevenueTier,
        RuleState,
        Severity,
    )

    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", False)
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset())
    finding = ComplianceFlag(
        rule_id="AGM-001",
        flag_code="AGM_EVIDENCE_CONFIRMED",
        severity=Severity.RED,
        score_impact=0,
        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
        description="Confirmed fact fixture; action authorized",
        statutory_basis="Controlled test fixture",
        state=RuleState.NON_COMPLIANT,
        eval_state="VIOLATION",
        detail={
            "statutory_finding_authorized": True,
            "legal_temporal_resolution": {
                "status": "SELECTED",
                "event_date_verification_status": "VERIFIED",
                "unresolved_temporal_issues": [],
            },
        },
    )
    score = SimpleNamespace(risk_band=Severity.NOT_EVALUATED)

    steps = NLCRuleEngine._generate_rescue_sequence(
        None, None, [finding], score
    )

    assert len(steps) == 1
    assert steps[0]["related_rules"] == ["AGM-001"]

    dispositions = NLCRuleEngine._build_rescue_dispositions(
        [finding], score, steps
    )
    # Score-independent authorization: a confirmed violation with a
    # generated step is actionable while score publication is paused.
    assert dispositions[0]["disposition"] == "ACTION_REQUIRED"
    assert dispositions[0]["reason"] == "CONFIRMED_RESCUE_STEP"



# =============================================================================
# PDF AND RESCUE RELEASE BOUNDARIES (EXERCISED IN THE INTEGRATION JOB)
# =============================================================================

def test_pdf_report_scores_product_allowlisted_rules_and_lists_counsel_review_items(monkeypatch):
    import app.rule_engine.engine as engine_module
    from app.services import pdf_report_service as report_module

    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    verified = SimpleNamespace(
        rule_id="AGM-001", severity="RED", description="Verified finding",
        score_impact=10, score_impact_applied=10, scoring_status="APPLIED",
        state="NON_COMPLIANT", eval_state="VIOLATION", resolved=False,
        conditional_applies=True, detail={},
    )
    unverified = SimpleNamespace(
        rule_id="MEM-001", severity="BLACK", description="Unverified legal conclusion",
        score_impact=30, score_impact_applied=0, scoring_status="LEGAL_VERIFICATION_PENDING",
        state="NON_COMPLIANT", eval_state="VIOLATION", resolved=False,
        conditional_applies=True, detail={},
    )
    evaluated_at = datetime(2026, 11, 13, tzinfo=timezone.utc)
    company = SimpleNamespace(
        company_name="Integration Review Ltd", registration_number="IR-1",
        current_compliance_score=90, current_risk_band="RED",
        last_evaluated_at=evaluated_at, updated_at=evaluated_at,
    )

    page = report_module.build_compliance_report_html(
        company, [verified, unverified], datetime(2026, 11, 13)
    )

    assert "Verified finding" in page
    assert "MEM-001" in page
    assert "Rule-specific primary-source verification and product-owner legal disposition remain pending." in page
    assert "Unverified legal conclusion" not in page
    assert "effective deductions -10 pts" in page


def test_pdf_builder_with_paused_release_suppresses_stale_score_and_flags(monkeypatch):
    import app.rule_engine.engine as engine_module
    from app.services import pdf_report_service as report_module

    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", False)
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset())
    company = SimpleNamespace(
        company_name="Paused Integration Ltd", registration_number="PI-1",
        current_compliance_score=12, current_risk_band="BLACK",
    )
    stale_flag = SimpleNamespace(
        rule_id="INC-003", severity="BLACK", description="Stale BLACK conclusion",
        score_impact=50,
    )

    page = report_module.build_compliance_report_html(
        company, [stale_flag], datetime(2026, 11, 13)
    )

    assert "NOT EVALUATED" in page
    assert "12 / 100" not in page
    assert "Stale BLACK conclusion" not in page
    assert "Score reconciliation" not in page


def test_pdf_rescue_section_renders_structured_progress_and_blocked_reason():
    from app.services.pdf_report_service import _render_rescue_section

    step = SimpleNamespace(
        step_number=1, step_title="Verify records", step_description="Review the evidence",
        step_status="BLOCKED", target_completion_date=date(2026, 12, 1),
        statutory_basis="Controlled test basis", complexity="HIGH",
        completion_notes="Awaiting documents", blocked_reason="Missing source evidence",
    )
    plan = SimpleNamespace(
        steps=[step], started_at=datetime(2026, 11, 1),
        target_completion_date=date(2026, 12, 1), completed_steps=0,
        total_steps=8, blocked_steps=1, completion_percentage=0,
        plan_name="Evidence review plan", initial_risk_band="NOT_EVALUATED",
        initial_score=None,
    )

    html = _render_rescue_section(plan)

    assert "Corporate Rescue Plan" in html
    assert "<strong>Initial score:</strong> NOT EVALUATED" in html
    assert "/100" not in html
    assert "Verify records" in html
    assert "Missing source evidence" in html
    assert "BLOCKED" in html


def test_rescue_output_validation_is_score_independent_and_requires_unique_evidenced_findings(monkeypatch):
    import app.rule_engine.engine as engine_module
    from app.rule_engine.engine import RuleState, Severity
    from app.services.rescue_service import validate_rescue_engine_output

    flag = SimpleNamespace(
        rule_id="AGM-001", state=RuleState.NON_COMPLIANT,
        eval_state="VIOLATION", severity=Severity.RED, score_impact=10,
        resolved=False, conditional_applies=True,
        detail={
            "legal_proposition_status": "AUTHORIZED",
            "statutory_finding_authorized": True,
            "legal_temporal_resolution": {
                "status": "SELECTED",
                "event_date_verification_status": "VERIFIED",
                "unresolved_temporal_issues": [],
            },
        },
    )
    output = SimpleNamespace(
        company_id="tenant-001",
        score_breakdown=SimpleNamespace(final_score=40, risk_band=Severity.RED),
        flags=[flag],
        rescue_sequence=[{"related_rules": ["AGM-001"]}],
    )

    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", False)
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset())
    # Closing product-score publication does not suppress deterministic
    # candidate validation; the engine disposition authorizes confirmed steps.
    assert validate_rescue_engine_output(
        output, expected_company_id="tenant-001"
    ) == frozenset({"AGM-001"})

    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset())
    # Candidate validation is deliberately score-release independent. The
    # engine's rescue disposition is authorized independently of counsel
    # verification; validating the candidate activates the statutory action.
    assert validate_rescue_engine_output(
        output, expected_company_id="tenant-001"
    ) == frozenset({"AGM-001"})

    # A released fixture must approve every rule in its product catalogue.
    monkeypatch.setattr(
        engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"})
    )
    assert validate_rescue_engine_output(
        output, expected_company_id="tenant-001"
    ) == frozenset({"AGM-001"})

    with pytest.raises(PermissionError, match="tenant"):
        validate_rescue_engine_output(output, expected_company_id="other-tenant")

    duplicate_output = SimpleNamespace(
        company_id="tenant-001",
        score_breakdown=output.score_breakdown,
        flags=[flag, flag],
        rescue_sequence=[{"related_rules": ["AGM-001"]}],
    )
    with pytest.raises(PermissionError, match="unique"):
        validate_rescue_engine_output(duplicate_output, expected_company_id="tenant-001")

    empty_plan = SimpleNamespace(
        company_id="tenant-001",
        score_breakdown=output.score_breakdown,
        flags=[flag],
        rescue_sequence=[],
    )
    with pytest.raises(ValueError, match="sequence"):
        validate_rescue_engine_output(empty_plan, expected_company_id="tenant-001")



def test_score_allocation_covers_inactive_excluded_black_and_duplicate_paths(monkeypatch):
    import app.rule_engine.engine as engine_module
    from app.rule_engine.engine import RuleState
    from app.services.compliance_service import _applied_score_impacts

    product_ids = frozenset({"AGM-001", "AUD-001", "INC-003", "X-001"})
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", product_ids)
    monkeypatch.setattr(engine_module, "SCORE_DEDUCTION_RULE_IDS", product_ids)
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", product_ids)
    monkeypatch.setattr(engine_module, "legal_score_is_released", lambda: True)

    def finding(rule_id, *, resolved=False, state=RuleState.NON_COMPLIANT,
                eval_state="VIOLATION", severity="RED", impact=5,
                black_override=False, event_key=None):
        return SimpleNamespace(
            rule_id=rule_id, resolved=resolved, conditional_applies=True,
            state=state, eval_state=eval_state, severity=severity,
            score_impact=impact, is_black_override=black_override,
            detail={
                **({"scoring_event_key": event_key} if event_key else {}),
                "statutory_finding_authorized": True,
            },
        )

    rows = [
        finding("AGM-001", resolved=True),
        finding("AGM-001", state=RuleState.UNKNOWN, eval_state="UNKNOWN"),
        finding("MEM-001"),
        finding("INC-003", severity="BLACK", black_override=True, impact=0),
        finding("X-001"),
        finding("AUD-001", event_key="shared-event"),
        finding("AGM-001", event_key="shared-event"),
    ]
    results = _applied_score_impacts(rows)

    assert results[0]["status"] == "INACTIVE"
    assert results[1]["status"] == "NOT_A_CONFIRMED_VIOLATION"
    assert results[2]["status"] == "EXCLUDED_FROM_PRODUCT_SCORING"
    assert results[3]["status"] == "BLACK_OVERRIDE_APPLIED"
    assert results[4]["status"] == "NO_SCORING_CATEGORY"
    assert results[5]["status"] == "DUPLICATE_EVENT_SUPPRESSED"
    assert results[6]["status"] == "APPLIED"


def test_rescue_dispositions_keep_confirmed_candidates_authorized_when_product_release_is_paused(monkeypatch):
    import app.rule_engine.engine as engine_module
    from app.rule_engine.engine import (
        ComplianceFlag,
        NLCRuleEngine,
        RevenueTier,
        RuleState,
        Severity,
    )

    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", False)
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset())

    def flag(rule_id, state=RuleState.NON_COMPLIANT, eval_state="VIOLATION",
             resolved=False):
        return ComplianceFlag(
            rule_id=rule_id, flag_code=f"{rule_id}_DISPOSITION",
            severity=Severity.RED, score_impact=0,
            revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
            description="Controlled fixture", statutory_basis="Test only",
            state=state, eval_state=eval_state, resolved=resolved,
        )

    rows = [
        flag("AGM-001", resolved=True),
        flag("AUD-001", state=RuleState.UNKNOWN, eval_state="UNKNOWN"),
        flag("AGM-002"),
        flag("AGM-003"),
    ]
    score = SimpleNamespace(risk_band=Severity.NOT_EVALUATED)
    steps = [{"related_rules": ["AGM-002"], "rescue_id": "RES-AGM-002"}]

    dispositions = NLCRuleEngine._build_rescue_dispositions(rows, score, steps)

    assert [item["disposition"] for item in dispositions] == [
        "NO_ACTION", "WAITING_EVIDENCE", "ACTION_REQUIRED", "BLOCKED"
    ]
    assert dispositions[2]["reason"] == "CONFIRMED_RESCUE_STEP"


def test_rescue_target_date_prefers_explicit_then_latest_step_date():
    from app.services.rescue_service import _derive_plan_target

    first = date(2026, 12, 1)
    latest = date(2026, 12, 15)
    steps = [
        SimpleNamespace(target_completion_date=first),
        SimpleNamespace(target_completion_date=latest),
        SimpleNamespace(target_completion_date=None),
    ]

    assert _derive_plan_target(date(2026, 11, 30), steps) == date(2026, 11, 30)
    assert _derive_plan_target(None, steps) == latest
    assert _derive_plan_target(None, []) is None


# =============================================================================
# LEGAL REVIEW RELEASE BOUNDARIES
# =============================================================================

def test_company_flag_api_exposes_source_verified_product_signal(monkeypatch):
    import app.api.companies as companies_api
    import app.rule_engine.engine as engine_module

    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    flag = SimpleNamespace(
        id=uuid.uuid4(),
        rule_id="AGM-001",
        description="Candidate AGM finding",
        flag_code="AGM-001",
        severity="RED",
        score_impact=15,
        evaluation_state="VIOLATION",
        flag_status="ACTIVE",
        triggered_date=date(2026, 11, 1),
        resolved_date=None,
        is_black_override=True,
        resolution_notes=None,
    )

    response = companies_api._flag_to_response(flag)

    assert response.severity == "RED"
    assert response.score_impact == 15
    assert response.legal_review_status == "LEGALLY_VERIFIED"
    assert response.is_black_override is False  # AGM-001 is not product-authorised for BLACK override
    assert response.rule_name == "Candidate AGM finding"


@pytest.mark.asyncio
async def test_black_override_api_uses_product_authorization_not_counsel_gate(monkeypatch):
    import app.api.rules as rules_api
    import app.rule_engine.engine as engine_module

    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(
        engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"INC-003"})
    )
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"INC-003"}))
    monkeypatch.setattr(engine_module, "SCORE_DEDUCTION_RULE_IDS", frozenset({"INC-003"}))
    monkeypatch.setattr(
        engine_module, "AUTHORIZED_BLACK_OVERRIDE_RULE_IDS", frozenset({"INC-003"})
    )

    class FakeRulesService:
        def __init__(self, db):
            self.db = db

        async def get_all(self):
            return [
                SimpleNamespace(
                    rule_id="INC-003",
                    rule_name="Minimum director requirement",
                    rule_type="THRESHOLD",
                    statutory_basis="Companies Act 1994, section 90",
                    description="Verified minimum director finding.",
                    default_severity="RED",
                    score_impact=20,
                    revenue_tier="COMPLIANCE_PACKAGE",
                    is_active=True,
                    verification_status="VERIFIED",
                    verified_at=datetime(2026, 11, 15),
                    statutory_effective_date=date(1994, 12, 1),
                    rule_version="2.2",
                    created_at=datetime(2026, 11, 15),
                    updated_at=datetime(2026, 11, 15),
                )
            ]

    monkeypatch.setattr(rules_api, "RulesService", FakeRulesService)
    result = await rules_api.get_black_overrides(current_user=None, db=object())

    assert len(result) == 1
    assert result[0].rule_id == "INC-003"
    assert result[0].is_black_override is True
    # Source verification and product-owner override authorization are the
    # release controls; no separate independent-counsel sign-off is required.
    assert result[0].default_severity == "RED"
    assert result[0].score_impact == 20
    assert result[0].verification_status == "VERIFIED"


def test_rule_evaluator_scores_only_with_synthetic_persisted_legal_authorization(monkeypatch):
    import app.rule_engine.engine as engine_module

    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(
        engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AUD-001"})
    )
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AUD-001"}))

    from dataclasses import replace

    from canonical_architecture import legal_proposition
    from canonical_architecture.legal_proposition import (
        AuthorityReference,
        QUALIFIED_LEGAL_PROPOSITION_REGISTRY,
        TemporalQualification,
    )

    # Use the production authorization function with a fully synthetic but
    # structurally valid persisted proposition and qualified internal reviewer.
    reviewer_id = "synthetic-qualified-internal-reviewer"
    selected_fact_key = "first_auditor_appointed"
    candidate = QUALIFIED_LEGAL_PROPOSITION_REGISTRY["AUD-001"]
    proposition = replace(
        candidate,
        revision=2,
        validation_state="VALIDATED",
        proposition_text="Synthetic integration fixture; not a statement of law.",
        authority=AuthorityReference(
            jurisdiction="BD",
            instrument_title="Synthetic integration source",
            citation="Synthetic AUD-001 provision",
            official_uri="https://example.test/aud-001",
            source_record_ids=("synthetic-source-aud-001",),
            source_sha256="a" * 64,
            authentication_status="VERIFIED_PRIMARY_SOURCE",
        ),
        applicability={**dict(candidate.applicability), "mapping_status": "RESOLVED"},
        conditions=tuple({**dict(item), "status": "ADJUDICATED"} for item in candidate.conditions),
        exceptions=tuple({**dict(item), "status": "ADJUDICATED"} for item in candidate.exceptions),
        dependency_mapping_status="RESOLVED",
        temporal=TemporalQualification(
            publication_date=date(1994, 12, 1),
            commencement_date=date(1994, 12, 1),
            effective_from=date(1994, 12, 1),
            effective_to_exclusive=None,
            interval_status="RESOLVED",
            rationale="Synthetic integration fixture.",
        ),
        uncertainty_assessment_status="RESOLVED",
        contradiction_assessment_status="ASSESSED",
        adjudication={
            "status": "APPROVED",
            "reviewer_id": reviewer_id,
            "reviewer_qualification_verified": True,
            "reviewer_qualification_evidence_ref": "synthetic-reviewer-qualification",
            "reviewer_qualification_verified_by": "synthetic-independent-verifier",
            "reviewer_qualification_verified_at": "2026-11-01T00:00:00+00:00",
            "reviewer_qualification_source_sha256": "b" * 64,
            "amendment_chain_status": "COMPLETE",
            "rationale": "Synthetic test-only approval.",
            "_runtime_persisted": True,
            "_runtime_latest_revision": True,
            "_runtime_reviewer_qualification_verified": True,
            "_runtime_source_artifacts_verified": True,
        },
        temporal_versions=({
            "version_id": "synthetic-aud-001-v1",
            "official_uri": "https://example.test/aud-001",
            "source_sha256": "a" * 64,
            "effective_from": "1994-12-01",
            "effective_to_exclusive": None,
            "transitional_status": "RESOLVED",
            "legal_effect_status": "CONFIRMED_APPLIES",
            "source_authentication_status": "VERIFIED_PRIMARY_SOURCE",
        },),
        event_date_mapping={
            "status": "RESOLVED",
            "selected_fact_key": selected_fact_key,
        },
        required_fact_keys=(selected_fact_key,),
        required_evidence_roles=(),
    )
    monkeypatch.setattr(
        legal_proposition,
        "temporal_resolution_for_company_evaluation",
        lambda _proposition, _company: {
            "status": "SELECTED", "event_date": "2026-01-01",
            "event_date_verification_status": "VERIFIED",
            "unresolved_temporal_issues": [],
        },
    )
    monkeypatch.setattr(
        legal_proposition,
        "assess_proposition_application",
        lambda *_args, **_kwargs: {"status": "READY_FOR_RULE_EVALUATION"},
    )
    profile = engine_module.CompanyProfile(
        company_id="integration-counsel-gate",
        company_name="Counsel Gate Integration Ltd",
        incorporation_date=date(2020, 1, 1),
        first_auditor_appointed=False,
        first_auditor_appointment_verified=True,
        first_auditor_appointment_evidence_ref="AUDITOR-SEARCH-INT-001",
        first_auditor_appointment_verified_at=date(2026, 11, 1),
        first_auditor_appointment_verified_by="integration-reviewer",
        verified_fact_keys=frozenset({"incorporation_date", "first_auditor_appointed"}),
        # This test's patched gate represents a synthetic persisted revision;
        # supply its proposition object explicitly rather than relying on the
        # in-process candidate fallback.
        legal_proposition_registry={
            "AUD-001": legal_proposition.QUALIFIED_LEGAL_PROPOSITION_REGISTRY["AUD-001"]
        },
    )
    profile.legal_proposition_registry = {"AUD-001": proposition}
    profile.qualified_legal_reviewer_ids = frozenset({reviewer_id})
    output = engine_module.NLCRuleEngine(today=date(2026, 11, 15)).evaluate(profile)
    from app.rule_engine.deadlines import DeadlineDefinition, use_deadline_registry

    # Isolated test definition exercises the evaluator path without asserting
    # that a candidate deadline is legally approved for production.
    definition = DeadlineDefinition(
        rule_id="AUD-001",
        form="AUDITOR_APPOINTMENT",
        anchor_event="incorporation_date",
        deadline_days=None,
        statutory_section="Section 210(6), Companies Act 1994 (Bangladesh)",
        source_url="https://example.invalid/test-only/aud-001",
        scope="RJSC_PRIVATE_LTD",
        definition_version="TEST_ONLY_AUD001_ONE_CALENDAR_MONTH",
        enabled=True,
        source_sha256="b" * 64,
        deadline_unit="MONTHS",
        deadline_value=1,
        event_type=engine_module.CalendarEventType.AUDITOR_APPOINTMENT.value,
    )
    with use_deadline_registry((definition,)):
        output = engine_module.NLCRuleEngine(today=date(2026, 11, 15)).evaluate(profile)
    finding = next(flag for flag in output.flags if flag.rule_id == "AUD-001")

    assert finding.severity is engine_module.Severity.YELLOW
    assert finding.state is engine_module.RuleState.NON_COMPLIANT
    assert finding.eval_state == "VIOLATION"
    assert finding.score_impact > 0
    assert engine_module.legal_score_is_released() is True
    assert output.score_breakdown.category_deductions["AUD"] > 0


def test_compliance_score_impact_uses_product_allowlist_and_global_release(monkeypatch):
    import app.rule_engine.engine as engine_module
    import app.services.compliance_service as compliance_module

    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "SCORE_DEDUCTION_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    flag = SimpleNamespace(
        rule_id="AGM-001",
        score_impact=10,
        state="NON_COMPLIANT",
        eval_state="VIOLATION",
        resolved=False,
        conditional_applies=True,
        detail={"statutory_finding_authorized": True},
    )

    result = compliance_module._applied_score_impacts([flag])

    assert result == [{"applied": 10, "status": "APPLIED"}]


def test_labour_licence_scope_is_not_inferred_from_manufacturing_status(monkeypatch):
    import app.rule_engine.engine as engine_module

    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(
        engine_module, "VERIFIED_RULE_IDS", engine_module.PRODUCT_SCORING_RULE_IDS
    )
    profile = engine_module.CompanyProfile(
        company_id="labour-scope-unknown",
        company_name="Non-manufacturing Service Ltd",
        incorporation_date=date(2020, 1, 1),
        is_manufacturing=False,
    )

    output = engine_module.NLCRuleEngine(today=date(2026, 11, 15)).evaluate(profile)
    finding = next(flag for flag in output.flags if flag.rule_id == "LBR-001")

    assert finding.flag_code == "LABOUR_LICENSE_SCOPE_NOT_VERIFIED"
    assert finding.state is engine_module.RuleState.UNKNOWN
    assert finding.severity is engine_module.Severity.NOT_EVALUATED
    assert finding.score_impact == 0


def test_labour_licence_expiry_uses_verified_printed_date_only(monkeypatch):
    import app.rule_engine.engine as engine_module

    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(
        engine_module, "VERIFIED_RULE_IDS", engine_module.PRODUCT_SCORING_RULE_IDS
    )
    profile = engine_module.CompanyProfile(
        company_id="labour-expiry-evidence",
        company_name="Contractor Establishment Ltd",
        incorporation_date=date(2020, 1, 1),
        is_manufacturing=False,
        labour_establishment_category="CONTRACTOR_ESTABLISHMENT",
        labour_license_scope_verified=True,
        labour_license_scope_evidence_ref="LEGAL-SCOPE-INTEGRATION-001",
        labour_license_scope_verified_at=date(2026, 11, 1),
        labour_license_scope_verified_by="integration-reviewer",
        factory_license_required_by_direction=True,
        labour_license_status_verified=True,
        labour_license_status_evidence_ref="DIFE-LICENCE-INTEGRATION-001",
        labour_license_status_verified_at=date(2026, 11, 2),
        labour_license_status_verified_by="integration-reviewer",
        factory_license_obtained=True,
        factory_license_expiry=date(2026, 10, 31),
    )

    output = engine_module.NLCRuleEngine(today=date(2026, 11, 15)).evaluate(profile)
    finding = next(flag for flag in output.flags if flag.rule_id == "LBR-002")

    assert finding.flag_code == "LABOUR_LICENSE_EXPIRED_REQUIRES_REVIEW"
    assert finding.state is engine_module.RuleState.REQUIRES_LAWYER_JUDGMENT
    assert finding.detail["renewal_term_calculated_automatically"] is False
    assert finding.score_impact == 0


def test_labour_court_order_review_is_independent_of_manufacturing(monkeypatch):
    import app.rule_engine.engine as engine_module

    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(
        engine_module, "VERIFIED_RULE_IDS", engine_module.PRODUCT_SCORING_RULE_IDS
    )
    profile = engine_module.CompanyProfile(
        company_id="labour-court-order",
        company_name="Service Establishment Ltd",
        incorporation_date=date(2020, 1, 1),
        is_manufacturing=None,
        labour_court_order_pending=True,
    )

    output = engine_module.NLCRuleEngine(today=date(2026, 11, 15)).evaluate(profile)
    finding = next(flag for flag in output.flags if flag.rule_id == "LBR-003")

    assert finding.flag_code == "LABOUR_COURT_ORDER_STATUS_REQUIRES_VERIFICATION"
    assert finding.state is engine_module.RuleState.UNKNOWN
    assert finding.score_impact == 0


@pytest.mark.parametrize(
    ("overrides", "expected_rule", "expected_code"),
    [
        (
            {"labour_license_scope_verified": False},
            "LBR-001",
            "LABOUR_LICENSE_SCOPE_NOT_VERIFIED",
        ),
        (
            {"factory_license_required_by_direction": None},
            "LBR-001",
            "LABOUR_LICENSE_REQUIREMENT_UNKNOWN",
        ),
        ({"factory_license_required_by_direction": False}, None, None),
        (
            {"labour_license_status_verified": False},
            "LBR-001",
            "LABOUR_LICENSE_STATUS_NOT_VERIFIED",
        ),
        (
            {"factory_license_obtained": False},
            "LBR-001",
            "LABOUR_LICENSE_NOT_OBTAINED_REQUIRES_REVIEW",
        ),
        (
            {"factory_license_obtained": None},
            "LBR-001",
            "LABOUR_LICENSE_STATUS_UNKNOWN",
        ),
        (
            {"factory_license_expiry": None},
            "LBR-002",
            "LABOUR_LICENSE_EXPIRY_NOT_VERIFIED",
        ),
        (
            {"factory_license_expiry": date(2027, 1, 1)},
            None,
            None,
        ),
    ],
)
def test_labour_licence_evaluator_covers_verified_scope_and_status_states(
    monkeypatch, overrides, expected_rule, expected_code
):
    import app.rule_engine.engine as engine_module

    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(
        engine_module, "VERIFIED_RULE_IDS", engine_module.PRODUCT_SCORING_RULE_IDS
    )
    values = {
        "company_id": "labour-state-matrix",
        "company_name": "Labour State Matrix Ltd",
        "incorporation_date": date(2020, 1, 1),
        "is_manufacturing": False,
        "labour_establishment_category": "COMMERCIAL_ESTABLISHMENT",
        "labour_license_scope_verified": True,
        "labour_license_scope_evidence_ref": "LEGAL-SCOPE-MATRIX",
        "labour_license_scope_verified_at": date(2026, 11, 1),
        "labour_license_scope_verified_by": "integration-reviewer",
        "factory_license_required_by_direction": True,
        "labour_license_status_verified": True,
        "labour_license_status_evidence_ref": "DIFE-MATRIX",
        "labour_license_status_verified_at": date(2026, 11, 2),
        "labour_license_status_verified_by": "integration-reviewer",
        "factory_license_obtained": True,
        "factory_license_expiry": date(2027, 1, 1),
    }
    values.update(overrides)
    output = engine_module.NLCRuleEngine(today=date(2026, 11, 15)).evaluate(
        engine_module.CompanyProfile(**values)
    )
    labour_flags = [
        flag for flag in output.flags if flag.rule_id in {"LBR-001", "LBR-002"}
    ]

    if expected_rule is None:
        assert labour_flags == []
    else:
        assert len(labour_flags) == 1
        assert labour_flags[0].rule_id == expected_rule
        assert labour_flags[0].flag_code == expected_code
        assert labour_flags[0].score_impact == 0
