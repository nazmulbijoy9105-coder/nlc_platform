from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from app.api import rescue
from app.models.company_fact import CompanyFact
from app.rule_engine.engine import NLCRuleEngine
from app.api import rescue as rescue_api


ROOT = Path(__file__).resolve().parents[2]
RESCUE_API = ROOT / "app/api/rescue.py"


def test_rescue_evaluation_loads_persisted_legal_approvals_before_engine():
    source = RESCUE_API.read_text(encoding="utf-8")
    loader = source.index("load_runtime_legal_propositions(db)")
    engine = source.index("engine = NLCRuleEngine()", loader)
    assert loader < engine
    # The overlay reaches the profile as dynamic attributes (the engine reads
    # them defensively via getattr), so the contract follows the setattr form.
    overlay = source.index('setattr(profile, "legal_proposition_registry"', loader)
    assert overlay < engine
    assert 'setattr(profile, "qualified_legal_reviewer_ids"' in source
    assert "statutory rescue findings remain unauthorized" in source


@pytest.mark.asyncio
@pytest.mark.parametrize("age_days", [1, 31])
async def test_direct_rescue_retains_verified_court_order_with_unverified_successor(
    monkeypatch, age_days,
):
    today = date(2026, 12, 11)
    company_id, reviewer_id = uuid4(), uuid4()
    observed_on = today - timedelta(days=age_days)
    verified_at = datetime(2026, 10, 31, tzinfo=UTC)
    order = {
        "court_name": "Test Court",
        "case_number": "TEST-1",
        "order_date": "2026-10-30",
        "operative_paragraphs": "Synthetic order affecting the first AGM timetable.",
        "affected_event": "FIRST_AGM_2026",
        "statutory_power_claimed": "Test reference",
        "evidence_ref": "test:verified-order",
        "authenticated": True,
        "verified_by": str(reviewer_id),
        "verified_at": verified_at.isoformat(),
        "order_status": "IN_FORCE",
    }
    verified = CompanyFact(
        id=uuid4(), company_id=company_id, fact_key="agm_court_order_evidence",
        fact_value=order, trust_level="AUTHORIZED_REFERENCE_BACKED", asserted_by=uuid4(),
        source_reference=order["evidence_ref"], source_type="COURT_ORDER",
        source_date=date(2026, 10, 30), source_issuer="Test Court", observed_on=observed_on,
        verification_status="VERIFIED", verified_by=reviewer_id, verified_at=verified_at,
    )
    successor = CompanyFact(
        id=uuid4(), company_id=company_id, fact_key=verified.fact_key,
        fact_value={**order, "order_status": "UNKNOWN"}, trust_level="USER_ASSERTED",
        asserted_by=uuid4(), observed_on=today, verification_status="UNVERIFIED",
        supersedes_fact_id=verified.id,
    )
    facts_result = MagicMock()
    facts_result.scalars.return_value.all.return_value = [verified, successor]
    from canonical_architecture.statutory_rules import STATUTORY_RULE_REGISTRY

    catalogue_result = MagicMock()
    # The evaluator is run with catalogue binding enabled. Supply the complete
    # canonical identity set so unrelated missing rows cannot mask the intended
    # verified-court-order hold assertion.
    catalogue_result.all.return_value = [
        SimpleNamespace(
            rule_id=rule_id,
            rule_version="test-v1",
            is_active=True,
            statutory_basis=getattr(rule, "law", None),
        )
        for rule_id, rule in STATUTORY_RULE_REGISTRY.items()
    ]
    db = MagicMock(execute=AsyncMock(side_effect=[MagicMock(), facts_result, catalogue_result]))
    company_service = SimpleNamespace(
        get_by_id_or_404=AsyncMock(return_value=SimpleNamespace(id=company_id)),
        build_company_profile=AsyncMock(return_value={
            "company_id": str(company_id), "company_name": "Test Company", "agm_count": 0,
            "incorporation_date": date(2020, 1, 1),
            "agm_history_verified": True,
            "agm_history_evidence_ref": "test:agm-history",
            "agm_history_verified_at": today,
            "agm_history_verified_by": str(reviewer_id),
        }),
    )
    rescue_service = SimpleNamespace(
        get_active_plan=AsyncMock(return_value=None), generate_rescue_plan=AsyncMock(),
    )
    monkeypatch.setattr(rescue, "CompanyService", lambda session: company_service)
    monkeypatch.setattr(rescue, "RescueService", lambda session: rescue_service)
    monkeypatch.setattr(rescue, "business_date_today", lambda: today)
    monkeypatch.setattr(
        "app.services.compliance_service._catalogue_identity_conflicts", lambda rows: {},
    assert "profile.legal_proposition_registry" in source
    assert "profile.qualified_legal_reviewer_ids" in source
    assert "No candidate-registry fallback is permitted." in source
    assert "resolve_current_fact_versions(fact_rows)" in source
    assert '"preserved_verified_hold": bool(' in source

def test_rescue_step_actions_recheck_approval_and_court_order_holds():
    source = RESCUE_API.read_text(encoding="utf-8")
    action = source.index("async def update_rescue_step")
    end = source.index("# POST /rescue/plans/{plan_id}/engagement", action)
    body = source[action:end]
    assert "load_runtime_legal_propositions(db)" in body
    assert "proposition_authorization_status(" in body
    assert "require_persisted=True" in body
    assert "agm_court_order_evidence" in body
    assert "resolve_current_fact_versions(fact_rows)" in body
    company_lock = body.index("with_for_update()")
    fact_read = body.index("select(CompanyFact)")
    step_update = body.index("rescue_svc.update_step(")
    assert company_lock < fact_read < step_update
    assert "Rescue action blocked by a verified court-order review hold." in body


@pytest.mark.asyncio
async def test_verified_court_hold_blocks_step_update_after_company_lock(monkeypatch):
    company_id = uuid.uuid4()
    plan_id = uuid.uuid4()
    step = SimpleNamespace(step_number=1, id=uuid.uuid4())
    plan = SimpleNamespace(
        id=plan_id,
        company_id=company_id,
        assigned_staff_id=None,
        source_rule_ids=["AGM-001"],
        steps=[step],
        is_active=True,
    )

    class FakeRescueService:
        def __init__(self, db):
            self.get_by_id_or_404 = AsyncMock(return_value=plan)
            self.update_step = AsyncMock()

    class _Rows:
        def scalars(self):
            return self

        def all(self):
            return [SimpleNamespace(
                fact_key="agm_court_order_evidence",
                verification_status="VERIFIED",
                effective_verification_status="VERIFIED",
            )]

    lock_result = MagicMock()
    lock_result.scalar_one_or_none.return_value = company_id
    db = MagicMock()
    locked_plan_result = MagicMock()
    locked_plan_result.scalar_one_or_none.return_value = plan
    db.execute = AsyncMock(side_effect=[lock_result, locked_plan_result, _Rows()])

    monkeypatch.setattr(rescue_api, "RescueService", FakeRescueService)
    monkeypatch.setattr(
        rescue_api, "ensure_staff_company_scope", AsyncMock()
    )
    monkeypatch.setattr(
        rescue_api, "_assert_rescue_entitlement", AsyncMock()
    )
    monkeypatch.setattr(
        "app.services.legal_proposition_runtime.load_runtime_legal_propositions",
        AsyncMock(return_value=({}, frozenset())),
    )
    evaluate = NLCRuleEngine.evaluate
    captured = {}

    def capture_evaluation(engine, profile):
        output = evaluate(engine, profile, today=today)
        captured.update(profile=profile, flags=output.flags)
        return output

    monkeypatch.setattr(NLCRuleEngine, "evaluate", capture_evaluation)

    with pytest.raises(HTTPException) as exc:
        await rescue.create_rescue_plan(
            rescue.RescuePlanCreateRequest(company_id=company_id),
            MagicMock(), current_user=SimpleNamespace(role="ADMIN_STAFF"), db=db,
        )

    assert exc.value.status_code == 422
    profile = captured["profile"]
    assert profile.agm_court_order_evidence == order
    context = profile.verified_fact_context[verified.fact_key]
    assert context["preserved_verified_hold"] is True
    assert context["effective_verification_status"] == "VERIFIED"
    findings = [flag for flag in captured["flags"] if flag.rule_id == "AGM-001"]
    assert len(findings) == 1
    assert findings[0].flag_code == "AGM_COURT_ORDER_REQUIRES_REVIEW"
    assert findings[0].detail["publication_hold"] is True
    assert findings[0].detail["status_refresh_required"] is (age_days > 30)
    rescue_service.generate_rescue_plan.assert_not_awaited()
    monkeypatch.setattr(
        "canonical_architecture.legal_proposition.proposition_authorization_status",
        lambda *args, **kwargs: {"authorized": True},
    )
    monkeypatch.setattr(
        rescue_api, "resolve_current_fact_versions",
        lambda rows: (list(rows), []),
    )

    with pytest.raises(HTTPException) as raised:
        await rescue_api.update_rescue_step(
            plan_id=plan_id,
            step_number=1,
            body=rescue_api.RescueStepUpdateRequest(status="IN_PROGRESS"),
            request=MagicMock(),
            current_user=SimpleNamespace(id=uuid.uuid4(), role="LEGAL_STAFF"),
            db=db,
        )

    assert raised.value.status_code == 409
    assert raised.value.detail == (
        "Rescue action blocked by a verified court-order review hold."
    )
    executed_sql = [str(call.args[0]) for call in db.execute.await_args_list]
    assert "FOR UPDATE" in executed_sql[0].upper()
    assert "FOR UPDATE" in executed_sql[1].upper()
    assert "company_facts" in executed_sql[2].lower()
