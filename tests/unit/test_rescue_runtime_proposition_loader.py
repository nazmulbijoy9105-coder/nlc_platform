import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from app.api import rescue as rescue_api


ROOT = Path(__file__).resolve().parents[2]
RESCUE_API = ROOT / "app/api/rescue.py"


def test_rescue_evaluation_loads_persisted_legal_approvals_before_engine():
    source = RESCUE_API.read_text(encoding="utf-8")
    loader = source.index("load_runtime_legal_propositions(db)")
    engine = source.index("engine = NLCRuleEngine()", loader)
    assert loader < engine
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
<<<<<<< HEAD
=======
        is_active=True,
>>>>>>> origin/main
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
<<<<<<< HEAD
    db.execute = AsyncMock(side_effect=[lock_result, _Rows()])
=======
    locked_plan_result = MagicMock()
    locked_plan_result.scalar_one_or_none.return_value = plan
    db.execute = AsyncMock(side_effect=[lock_result, locked_plan_result, _Rows()])
>>>>>>> origin/main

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
<<<<<<< HEAD
    assert "company_facts" in executed_sql[1].lower()
=======
    assert "FOR UPDATE" in executed_sql[1].upper()
    assert "company_facts" in executed_sql[2].lower()
>>>>>>> origin/main
