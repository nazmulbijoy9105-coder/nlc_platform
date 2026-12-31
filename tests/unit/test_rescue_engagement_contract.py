"""RES-011: Contract test for rescue→engagement function call.

Verifies that:
1. generate_rescue_plan accepts engagement_id parameter
2. RescuePlan model has engagement_id field
3. engagement_id column is nullable
4. RescueAuditLog model exists (RES-017)
5. When engagement_id is passed, the plan preserves it
"""
from __future__ import annotations

import inspect
import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest


def _db_result(value):
    result = MagicMock()
    result.scalar_one_or_none.return_value = value
    result.scalar_one.return_value = value
    result.one_or_none.return_value = value
    result.scalars.return_value.all.return_value = value
    return result


def _authorized_proposition_detail():
    """Rescue authorization requires an adjudicated, proposition-authorized finding."""
    return {
        "legal_proposition_status": "AUTHORIZED",
        "statutory_finding_authorized": True,
        "legal_temporal_resolution": {
            "status": "SELECTED",
            "event_date_verification_status": "VERIFIED",
            "unresolved_temporal_issues": [],
        },
    }


def _allow_test_lineage(monkeypatch, rule_id="REG-002"):
    """Bypass legal adjudication only for these persistence-contract tests."""
    import app.services.rescue_service as rescue_module

    monkeypatch.setattr(
        rescue_module,
        "validate_rescue_engine_output",
        lambda *args, **kwargs: frozenset({rule_id}),
    )


def _persisted_evaluation_run(company_id):
    """Minimal persisted evaluation run that satisfies the lineage contract.

    ``generate_rescue_plan`` refuses to persist a plan without the exact
    persisted run that produced its findings: same company, a 64-character
    outcome hash, a fact-provenance snapshot and a 64-character legal
    proposition release version.
    """
    from types import SimpleNamespace

    return SimpleNamespace(
        id=uuid.uuid4(),
        company_id=company_id,
        score_hash="b" * 64,
        fact_provenance_snapshot=[{"fact_key": "incorporation_date", "value": "2020-01-01"}],
        legal_proposition_release_version="c" * 64,
    )


def test_generate_rescue_plan_accepts_engagement_id_parameter():
    """RES-011: generate_rescue_plan must accept engagement_id as a parameter."""
    from app.services.rescue_service import RescueService
    sig = inspect.signature(RescueService.generate_rescue_plan)
    params = sig.parameters
    assert "engagement_id" in params, (
        "generate_rescue_plan must accept engagement_id parameter (RES-010/RES-011). "
        f"Found parameters: {list(params.keys())}"
    )
    assert params["engagement_id"].default is None, (
        "engagement_id default should be None (optional parameter)"
    )


def test_rescue_plan_has_engagement_id_field():
    """RES-011: RescuePlan model must have engagement_id field."""
    from app.models.rescue import RescuePlan
    assert hasattr(RescuePlan, "engagement_id"), (
        "RescuePlan model must have engagement_id field (RES-010)"
    )


def test_rescue_plan_engagement_id_is_nullable():
    """RES-011: engagement_id column should be nullable."""
    from app.models.rescue import RescuePlan
    col = RescuePlan.__table__.columns.get("engagement_id")
    assert col is not None, "RescuePlan.engagement_id column must exist"
    assert col.nullable is True, "engagement_id must be nullable"


def test_rescue_audit_log_model_exists():
    """RES-017: RescueAuditLog model must exist for audit trail."""
    from app.models.rescue_audit_log import RescueAuditLog
    assert RescueAuditLog.__tablename__ == "rescue_audit_log"


@pytest.mark.asyncio
async def test_generate_rescue_plan_passes_engagement_id_to_create(monkeypatch):
    """RES-011: the supplied engagement ID must reach plan persistence."""
    _allow_test_lineage(monkeypatch)
    from app.services.rescue_service import RescueService

    db = MagicMock()
    db.scalar = AsyncMock(return_value=True)
    from app.rule_engine import engine as engine_module
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"REG-002"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"REG-002"}))

    db.refresh = AsyncMock()
    db.flush = AsyncMock()

    svc = RescueService(db=db)
    test_engagement_id = uuid.uuid4()
    company_id = uuid.uuid4()

    # Return a minimal plan-like object so this test isolates the create contract.
    created_plan = MagicMock()
    created_plan.id = uuid.uuid4()
    created_plan.engagement_id = test_engagement_id
    svc.create = AsyncMock(return_value=created_plan)
    svc._create_step = AsyncMock(return_value=MagicMock())
    svc._create_tasks_from_steps = AsyncMock()
    svc.create_engagement_from_rescue = AsyncMock()

    # generate_rescue_plan refetches the plan with selectinload() at the end
    # (to avoid MissingGreenlet on lazy-loaded plan.steps / plan.company in
    # the response serializer). Mock db.execute to return created_plan from
    # scalar_one() so the test still validates the create-contract.
    db.execute = AsyncMock(
        side_effect=[
            _db_result((company_id, "PRIVATE_LIMITED")),  # company row lock
            _db_result(None),        # no active plan
            _db_result(None),        # deactivate any stale active plan
            _db_result(created_plan),  # eager reload
        ]
    )

    flag = MagicMock()
    flag.rule_id = "REG-002"
    flag.resolved = False
    flag.conditional_applies = True
    flag.state = "NON_COMPLIANT"
    flag.eval_state = "VIOLATION"
    flag.severity = "RED"
    flag.score_impact = 10
    flag.detail = _authorized_proposition_detail()
    flag.detail = {
        "statutory_finding_authorized": True,
        "legal_temporal_resolution": {
            "status": "SELECTED",
            "event_date_verification_status": "VERIFIED",
            "unresolved_temporal_issues": [],
        },
    }

    engine_output = MagicMock()
    engine_output.company_id = company_id
    engine_output.flags = [flag]
    engine_output.rescue_sequence = [
        {"title": "Test rescue step", "related_rules": ["REG-002"]}
    ]
    engine_output.score_breakdown = MagicMock(
        final_score=50,
        risk_band="RED",
    )

    result = await svc.generate_rescue_plan(
        company_id=company_id,
        engine_output=engine_output,
        evaluation_run=_persisted_evaluation_run(company_id),
        engagement_id=test_engagement_id,
    )

    assert result is created_plan
    svc.create.assert_awaited_once()
    create_kwargs = svc.create.await_args.kwargs
    assert create_kwargs["company_id"] == company_id
    assert create_kwargs["engagement_id"] == test_engagement_id
    svc.create_engagement_from_rescue.assert_not_awaited()


@pytest.mark.asyncio
async def test_generate_rescue_plan_persists_score_independently_when_product_scoring_is_disabled(
    monkeypatch,
):
    _allow_test_lineage(monkeypatch, "AGM-001")
    from app.rule_engine import engine as engine_module
    from app.services.rescue_service import RescueService

    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", False)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))

    company_id = uuid.uuid4()
    created_plan = MagicMock()
    created_plan.id = uuid.uuid4()
    db = MagicMock()
    db.scalar = AsyncMock(return_value=True)
    db.flush = AsyncMock()
    db.refresh = AsyncMock()
    db.execute = AsyncMock(
        side_effect=[
            _db_result((company_id, "PRIVATE_LIMITED")),  # company row lock
            _db_result([]),  # no active legal-hold facts
            _db_result(None),        # no active plan
            _db_result([]),  # no active legal-hold facts on locked recheck
            _db_result(None),        # deactivate any stale active plan
            _db_result(created_plan),  # eager reload
        ]
    )
    svc = RescueService(db=db)
    svc.create = AsyncMock(return_value=created_plan)
    svc._create_step = AsyncMock(return_value=MagicMock())
    svc._create_tasks_from_steps = AsyncMock()

    flag = MagicMock()
    flag.rule_id = "AGM-001"
    flag.resolved = False
    flag.conditional_applies = True
    flag.state = "NON_COMPLIANT"
    flag.eval_state = "VIOLATION"
    flag.severity = "RED"
    flag.score_impact = 10
    flag.detail = _authorized_proposition_detail()
    flag.detail = {
        "statutory_finding_authorized": True,
        "legal_temporal_resolution": {
            "status": "SELECTED",
            "event_date_verification_status": "VERIFIED",
            "unresolved_temporal_issues": [],
        },
    }

    engine_output = MagicMock()
    engine_output.company_id = company_id
    engine_output.flags = [flag]
    engine_output.rescue_sequence = [
        {"title": "Hold the overdue AGM", "related_rules": ["AGM-001"]}
    ]
    engine_output.score_breakdown = MagicMock(final_score=50, risk_band="RED")

    result = await svc.generate_rescue_plan(
        company_id=company_id,
        engine_output=engine_output,
        evaluation_run=_persisted_evaluation_run(company_id),
    )

    assert result is created_plan
    svc.create.assert_awaited_once()
    create_kwargs = svc.create.await_args.kwargs
    assert create_kwargs["company_id"] == company_id
    assert create_kwargs["initial_score"] is None
    assert create_kwargs["initial_risk_band"] == "NOT_EVALUATED"
    assert create_kwargs["workflow_mode"] == "STATUTORY_ACTION_AUTHORIZED"
    assert create_kwargs["source_rule_ids"] == ["AGM-001"]
    svc._create_step.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("score_withheld", "expected_score", "expected_band"),
    [(True, None, "NOT_EVALUATED"), (False, 50, "RED")],
)
async def test_generate_rescue_plan_stores_score_only_when_evaluation_released_it(
    monkeypatch, score_withheld, expected_score, expected_band,
):
    _allow_test_lineage(monkeypatch, "AGM-001")
    from app.rule_engine import engine as engine_module
    from app.services.rescue_service import RescueService

    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    assert engine_module.legal_score_is_released() is True

    company_id = uuid.uuid4()
    created_plan = MagicMock()
    created_plan.id = uuid.uuid4()
    db = MagicMock()
    db.scalar = AsyncMock(return_value=True)
    db.flush = AsyncMock()
    db.refresh = AsyncMock()
    db.execute = AsyncMock(
        side_effect=[
            _db_result((company_id, "PRIVATE_LIMITED")),  # company row lock
            _db_result([]),  # no active legal-hold facts
            _db_result(None),        # no active plan
            _db_result([]),  # no active legal-hold facts on locked recheck
            _db_result(None),        # deactivate any stale active plan
            _db_result(created_plan),  # eager reload
        ]
    )
    svc = RescueService(db=db)
    svc.create = AsyncMock(return_value=created_plan)
    svc._create_step = AsyncMock(return_value=MagicMock())
    svc._create_tasks_from_steps = AsyncMock()

    flag = MagicMock()
    flag.rule_id = "AGM-001"
    flag.resolved = False
    flag.conditional_applies = True
    flag.state = "NON_COMPLIANT"
    flag.eval_state = "VIOLATION"
    flag.severity = "RED"
    flag.score_impact = 10
    flag.detail = _authorized_proposition_detail()
    flag.detail = {
        "statutory_finding_authorized": True,
        "legal_temporal_resolution": {
            "status": "SELECTED",
            "event_date_verification_status": "VERIFIED",
            "unresolved_temporal_issues": [],
        },
    }

    engine_output = MagicMock()
    engine_output.company_id = company_id
    engine_output.flags = [flag]
    engine_output.rescue_sequence = [
        {"title": "Hold the overdue AGM", "related_rules": ["AGM-001"]}
    ]
    engine_output.score_breakdown = MagicMock(final_score=50, risk_band="RED")

    result = await svc.generate_rescue_plan(
        company_id=company_id,
        engine_output=engine_output,
        evaluation_run=_persisted_evaluation_run(company_id),
        score_withheld=score_withheld,
    )

    assert result is created_plan
    svc.create.assert_awaited_once()
    create_kwargs = svc.create.await_args.kwargs
    assert create_kwargs["initial_score"] == expected_score
    assert create_kwargs["initial_risk_band"] == expected_band
    assert create_kwargs["workflow_mode"] == "STATUTORY_ACTION_AUTHORIZED"
    assert create_kwargs["source_rule_ids"] == ["AGM-001"]


def test_rescue_engagement_service_contract_matches_admin_endpoint():
    """The explicit admin endpoint's fee/payment fields are accepted by the service."""
    from app.services.rescue_service import RescueService

    params = inspect.signature(RescueService.create_engagement_from_rescue).parameters
    assert "rescue_plan" in params
    assert "confirmed_fee_bdt" in params
    assert "payment_terms" in params


def test_rescue_step_status_contract_uses_database_enum_values():
    """The API's documented public status vocabulary matches the persisted enum."""
    from app.models.enums import RescueStepStatus

    assert {item.value for item in RescueStepStatus} == {
        "PENDING", "IN_PROGRESS", "COMPLETE", "BLOCKED"
    }
