"""Authenticated tenant-A versus tenant-B CRUD isolation regressions."""

from __future__ import annotations

import uuid
from datetime import date

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.models.database import set_admin_context, set_rls_context

pytestmark = [pytest.mark.integration]


async def _lock_legal_proposition_snapshot(session):
    """Lock the persisted authority snapshot before inserting evaluation fixtures."""
    await session.execute(text("SELECT public.nlc_lock_runtime_legal_propositions()"))


@pytest.mark.asyncio
async def test_signed_app_role_blocks_cross_tenant_select_insert_update_delete(
    db, db_client_user, db_company, db_other_company
):
    """Exercise all four CRUD paths under the real non-BYPASSRLS app role."""
    from app.models.enums import UserRole
    from app.models.user import User

    other_user = User(
        id=uuid.uuid4(),
        email=f"tenant-b-{uuid.uuid4().hex[:10]}@nlctest.com",
        full_name="Tenant B Owner",
        password_hash="!test-no-login",
        role=UserRole.CLIENT_DIRECTOR,
        is_active=True,
        totp_enabled=False,
    )
    await set_admin_context(db)
    db.add(other_user)
    await db.flush()

    endpoint_id = uuid.uuid4()
    await db.execute(
        text(
            """
            INSERT INTO webhook_endpoints
                (id, user_id, url, secret, events, is_active, created_at, updated_at)
            VALUES
                (:id, :user_id, 'https://tenant-b.invalid/webhook', 'test-secret',
                 ARRAY['company.updated']::varchar[], TRUE, NOW(), NOW())
            """
        ),
        {"id": endpoint_id, "user_id": other_user.id},
    )

    await set_rls_context(db, str(db_client_user.id))
    identity = await db.execute(text("SELECT current_user, session_user"))
    current_user, _session_user = identity.one()
    assert current_user == "nlc_app_role"

    # SELECT: Tenant A cannot see Tenant B's company or webhook endpoint.
    foreign_company = await db.execute(
        text("SELECT id FROM companies WHERE id = :company_id"),
        {"company_id": db_other_company.id},
    )
    assert foreign_company.scalar_one_or_none() is None
    foreign_endpoint = await db.execute(
        text("SELECT id FROM webhook_endpoints WHERE id = :endpoint_id"),
        {"endpoint_id": endpoint_id},
    )
    assert foreign_endpoint.scalar_one_or_none() is None

    # INSERT: a Tenant A actor cannot write an activity row against Tenant B.
    with pytest.raises(DBAPIError):
        async with db.begin_nested():
            await db.execute(
                text(
                    """
                    INSERT INTO user_activity_logs
                        (id, user_id, company_id, action, logged_at)
                    VALUES (:id, :user_id, :company_id, 'CROSS_TENANT_INSERT', NOW())
                    """
                ),
                {
                    "id": uuid.uuid4(),
                    "user_id": db_client_user.id,
                    "company_id": db_other_company.id,
                },
            )

    # UPDATE: RLS filters the foreign row; no row is changed.
    update_result = await db.execute(
        text(
            "UPDATE companies SET company_name = 'TENANT_A_FORGED_WRITE' "
            "WHERE id = :company_id"
        ),
        {"company_id": db_other_company.id},
    )
    assert update_result.rowcount == 0

    # DELETE: webhook_endpoints grants DELETE to the app role, so this tests
    # row-level tenant filtering rather than a table-level privilege denial.
    delete_result = await db.execute(
        text("DELETE FROM webhook_endpoints WHERE id = :endpoint_id"),
        {"endpoint_id": endpoint_id},
    )
    assert delete_result.rowcount == 0

    # Verify both target records remain unchanged under the signed admin
    # principal; the test transaction is rolled back by the db fixture.
    await set_admin_context(db)
    company_name = await db.execute(
        text("SELECT company_name FROM companies WHERE id = :company_id"),
        {"company_id": db_other_company.id},
    )
    assert company_name.scalar_one() == db_other_company.company_name
    endpoint_exists = await db.execute(
        text("SELECT count(*) FROM webhook_endpoints WHERE id = :endpoint_id"),
        {"endpoint_id": endpoint_id},
    )
    assert endpoint_exists.scalar_one() == 1


@pytest.mark.asyncio
async def test_authenticated_api_uses_database_membership_not_jwt_company_claims(
    api_client_as_user, db_for_user, monkeypatch
):
    """A signed-in client may read Tenant A but not Tenant B, even if JWT claims B."""
    import app.api.companies as companies_api
    from app.core.security import create_access_token
    from app.models.company import Company, CompanyUserAccess
    from app.models.compliance import ComplianceEvaluationRun
    from app.models.database import set_admin_context, set_rls_context
    from app.models.enums import RiskBand
    from app.models.user import User
    from app.rule_engine.engine import RULE_ENGINE_VERSION, SCORING_SPEC_VERSION
    from app.services.subscription_service import SubscriptionService
    from canonical_architecture.statutory_rules import STATUTORY_RULE_REGISTRY

    async def allow_test_entitlement(self, *, company_id, feature_code):
        assert feature_code == "compliance_package"
        return True

    # The route still executes its real membership and entitlement dependency;
    # this test isolates the tenant boundary from paid-billing fixture setup.
    monkeypatch.setattr(SubscriptionService, "has_entitlement", allow_test_entitlement)

    user_id = uuid.uuid5(uuid.NAMESPACE_DNS, "nlc-test-user-CLIENT_DIRECTOR")
    user = await db_for_user.get(User, user_id)
    assert user is not None

    company_a = Company(
        id=uuid.uuid4(),
        company_name="Authenticated Tenant A Ltd",
        registration_number=f"AUTH-A-{uuid.uuid4().hex[:8].upper()}",
        company_type="PRIVATE_LIMITED",
        incorporation_date=date(2024, 1, 1),
        financial_year_end=date(2024, 12, 31),
        registered_address="Tenant A, Dhaka",
        member_count=2,
        is_active=True,
        is_dormant=False,
        is_fdi_registered=False,
    )
    company_b = Company(
        id=uuid.uuid4(),
        company_name="Authenticated Tenant B Ltd",
        registration_number=f"AUTH-B-{uuid.uuid4().hex[:8].upper()}",
        company_type="PRIVATE_LIMITED",
        incorporation_date=date(2024, 1, 1),
        financial_year_end=date(2024, 12, 31),
        registered_address="Tenant B, Dhaka",
        member_count=2,
        is_active=True,
        is_dormant=False,
        is_fdi_registered=False,
    )

    await set_admin_context(db_for_user)
    db_for_user.add_all([company_a, company_b])
    await db_for_user.flush()
    db_for_user.add(
        CompanyUserAccess(
            user_id=user_id,
            company_id=company_a.id,
            can_edit=True,
            can_view_financials=True,
            is_active=True,
        )
    )
    await db_for_user.flush()
    from datetime import datetime, timedelta, timezone
    import app.rule_engine.engine as engine_module
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    evaluation_at = datetime.now(timezone.utc)
    await db_for_user.execute(
        text("SELECT public.nlc_lock_runtime_legal_propositions()")
    )
    db_for_user.add(
        ComplianceEvaluationRun(
            id=uuid.uuid4(),
            company_id=company_a.id,
            score=88,
            risk_band=RiskBand.GREEN,
            calculated_at=evaluation_at,
            engine_version=RULE_ENGINE_VERSION,
            score_hash="e" * 64,
            evaluation_status="COMPLETED",
            trigger_source="TEST",
            active_flags_count=0,
            black_flags_count=0,
            flags_snapshot=[],
            fact_provenance_snapshot=[{
                "record_type": "VERIFIED_SOURCE_FACTS",
                "evidence_ref": "test-evidence://source-001",
            }],
            score_breakdown_snapshot={
                "scoring_spec_version": SCORING_SPEC_VERSION,
                "score_reconciles": True,
                "final_score": 88,
            },
            rule_outcomes_snapshot=[
                {
                    "rule_id": rule_id,
                    "applicability_state": "APPLICABLE",
                    "outcome_state": "COMPLIANT",
                    "verification_status": "PENDING",
                }
                for rule_id in sorted(STATUTORY_RULE_REGISTRY)
            ],
            rule_outcomes_hash="f" * 64,
            rule_catalogue_count=85,
        )
    )
    # A legacy run without applicability_state must remain UNKNOWN. The API
    # must not infer applicability from its NOT_EVALUATED outcome.
    await db_for_user.execute(
        text("SELECT public.nlc_lock_runtime_legal_propositions()")
    )
    db_for_user.add(
        ComplianceEvaluationRun(
            id=uuid.uuid4(),
            company_id=company_a.id,
            score=80,
            risk_band=RiskBand.YELLOW,
            calculated_at=evaluation_at - timedelta(days=1),
            engine_version=RULE_ENGINE_VERSION,
            score_hash="g" * 64,
            evaluation_status="COMPLETED",
            trigger_source="TEST_LEGACY",
            active_flags_count=0,
            black_flags_count=0,
            flags_snapshot=[],
            fact_provenance_snapshot=[],
            score_breakdown_snapshot={
                "scoring_spec_version": SCORING_SPEC_VERSION,
                "score_reconciles": True,
                "final_score": 80,
            },
            rule_outcomes_snapshot=[
                {
                    "rule_id": "AUD-001",
                    "outcome_state": "NOT_EVALUATED",
                    "verification_status": "PENDING",
                }
            ],
            rule_outcomes_hash="h" * 64,
            rule_catalogue_count=85,
        )
    )
    await db_for_user.flush()
    await set_rls_context(db_for_user, str(user_id))

    # Deliberately claim access to both tenants. The API must consult the
    # persisted active CompanyUserAccess row, not trust company_ids in the JWT.
    token = create_access_token(
        {
            "sub": str(user_id),
            "user_id": str(user_id),
            "email": user.email,
            "role": "CLIENT_DIRECTOR",
            "company_ids": [str(company_a.id), str(company_b.id)],
        }
    )
    headers = {"Authorization": f"Bearer {token}"}

    own_response = await api_client_as_user.get(
        f"/api/v1/companies/{company_a.id}", headers=headers
    )
    assert own_response.status_code == 200, own_response.text

    foreign_response = await api_client_as_user.get(
        f"/api/v1/companies/{company_b.id}", headers=headers
    )
    assert foreign_response.status_code in (403, 404), foreign_response.text

    foreign_coverage = await api_client_as_user.get(
        f"/api/v1/companies/{company_b.id}/compliance/coverage",
        headers=headers,
    )
    assert foreign_coverage.status_code in (403, 404), foreign_coverage.text

    own_coverage = await api_client_as_user.get(
        f"/api/v1/companies/{company_a.id}/rule-coverage", headers=headers
    )
    assert own_coverage.status_code == 200, own_coverage.text
    coverage_payload = own_coverage.json()
    assert coverage_payload["company_id"] == str(company_a.id)
    assert coverage_payload["report"]["validation_status"] == "PASS"
    assert coverage_payload["report"]["summary"]["registered"] == 85
    assert coverage_payload["report"]["summary"]["implemented"] == 85
    assert coverage_payload["report"]["validation_violations"] == []
    assert (
        coverage_payload["report"]["states"]["registered"]
        == coverage_payload["report"]["states"]["implemented"]
    )

    foreign_coverage = await api_client_as_user.get(
        f"/api/v1/companies/{company_b.id}/rule-coverage", headers=headers
    )
    assert foreign_coverage.status_code in (403, 404), foreign_coverage.text

    own_runs = await api_client_as_user.get(
        f"/api/v1/companies/{company_a.id}/evaluation-runs", headers=headers
    )
    assert own_runs.status_code == 200, own_runs.text
    run_items = own_runs.json()["items"]
    assert len(run_items) == 2
    assert run_items[0]["evaluation_status"] == "COMPLETED"
    assert run_items[0]["score_available"] is True
    assert run_items[0]["score"] == 88
    assert run_items[0]["rule_catalogue_count"] == 85
    assert run_items[0]["catalogue_count_matches_canonical"] is True
    assert run_items[0]["rule_outcomes_count"] == 85
    assert run_items[0]["canonical_rule_count"] == 85
    assert run_items[0]["outcome_rule_ids_count"] == 85
    assert run_items[0]["missing_canonical_rule_ids"] == []
    assert run_items[0]["unmapped_outcome_rule_ids"] == []
    assert run_items[0]["duplicate_outcome_rule_ids"] == []
    assert run_items[0]["outcome_rule_id_parity"] is True
    assert run_items[0]["fact_provenance_count"] == 1
    assert run_items[0]["fact_provenance_record_type_counts"] == {"VERIFIED_SOURCE_FACTS": 1}
    assert run_items[0]["unattributed_profile_record_count"] == 0
    assert run_items[0]["evidence_reference_count"] == 1
    assert run_items[0]["evidence_reference_present"] is True
    assert run_items[0]["applicability_state_counts"] == {"APPLICABLE": 85}
    assert run_items[0]["outcome_state_counts"] == {"COMPLIANT": 85}
    assert run_items[0]["verification_status_counts"] == {"PENDING": 85}
    assert run_items[1]["score_available"] is False
    assert run_items[1]["catalogue_count_matches_canonical"] is True
    assert run_items[1]["score"] is None
    assert run_items[1]["outcome_rule_id_parity"] is False
    assert "canonical registry" in run_items[1]["score_withheld_reason"]
    assert "No evidence references are bound" in run_items[1]["score_withheld_reason"]
    assert run_items[1]["applicability_state_counts"] == {"UNKNOWN": 1}
    assert "rule_outcomes_snapshot" not in run_items[0]
    assert "fact_provenance_snapshot" not in run_items[0]

    foreign_runs = await api_client_as_user.get(
        f"/api/v1/companies/{company_b.id}/evaluation-runs", headers=headers
    )
    assert foreign_runs.status_code in (403, 404), foreign_runs.text

    forged_identity = create_access_token(
        {
            "sub": str(uuid.uuid4()),
            "user_id": str(uuid.uuid4()),
            "email": "forged-admin@nlctest.invalid",
            "role": "SUPER_ADMIN",
            "company_ids": [str(company_a.id), str(company_b.id)],
        }
    )
    forged_response = await api_client_as_user.get(
        f"/api/v1/companies/{company_b.id}",
        headers={"Authorization": f"Bearer {forged_identity}"},
    )
    assert forged_response.status_code == 401, forged_response.text
