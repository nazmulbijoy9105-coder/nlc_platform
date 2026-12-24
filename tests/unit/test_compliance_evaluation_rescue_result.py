"""Evaluation results expose rescue actions only after release and authorization."""

import ast
from datetime import UTC, date, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from canonical_architecture.statutory_rules import STATUTORY_RULE_REGISTRY
from scripts.seed_rules import ILRMF_RULES

from app.models.company_fact import CompanyFact
from app.rule_engine import CompanyProfile
from app.rule_engine import CompanyProfile, NLCRuleEngine
from app.rule_engine.engine import Severity
from app.services.compliance_service import ComplianceService, RescueWorkflowOutcome


def _catalogue_rows():
    canonical_agm001 = next(
        rule for rule in ILRMF_RULES if rule["rule_id"] == "AGM-001"
    )
    return [
        SimpleNamespace(
            rule_id=rule_id,
            statutory_basis=rule.law,
            is_active=True,
            rule_version="test-v1",
            verification_status="UNVERIFIED",
            **(
                {
                    "rule_name": canonical_agm001["rule_name"],
                    "rule_type": canonical_agm001["rule_type"],
                    "description": canonical_agm001["description"],
                    "rule_condition": canonical_agm001["rule_condition"],
                }
                if rule_id == "AGM-001"
                else {}
            ),
        )
        for rule_id, rule in STATUTORY_RULE_REGISTRY.items()
    ]


@pytest.fixture
def evaluation(monkeypatch):
    company_id = uuid4()
    db = MagicMock()
    facts_result = MagicMock()
    facts_result.scalars.return_value.all.return_value = []
    proposition_result = MagicMock()
    proposition_result.mappings.return_value.all.return_value = []
    catalogue_result = MagicMock()
    catalogue_result.scalars.return_value.all.return_value = _catalogue_rows()
    db.execute = AsyncMock(side_effect=[MagicMock(), facts_result, catalogue_result])
    # The persisted proposition loader is a database-dependent overlay; supply
    # an empty unauthorized catalogue so the mocked flow stays deterministic.
    monkeypatch.setattr(
        "app.services.legal_proposition_runtime.load_runtime_legal_propositions",
        AsyncMock(return_value=(dict(), frozenset())),
    )
    # Applicability is evidence-driven and independently tested; this mocked
    # service contract resolves every active rule so the open-release variant
    # observes the exposure path rather than the applicability gate.
    monkeypatch.setattr(
        "app.compliance.rule_applicability.build_rule_applicability_results",
        lambda rule_ids, verified_facts: {
            rule_id: {"status": "APPLICABLE", "basis": "TEST_CONTRACT_STUB"}
            for rule_id in rule_ids
        },
    )
    db.execute = AsyncMock(
        side_effect=[MagicMock(), facts_result, MagicMock(), proposition_result, catalogue_result]
    )
    build_profile = AsyncMock(return_value={
        "company_id": str(company_id), "company_name": "Rescue Company",
    })

    class FakeCompanyService:
        def __init__(self, session):
            assert session is db
            self.build_company_profile = build_profile

    monkeypatch.setattr("app.services.company_service.CompanyService", FakeCompanyService)
    monkeypatch.setattr(
        "app.services.legal_proposition_runtime.acquire_runtime_legal_proposition_snapshot",
        AsyncMock(),
    )
    class _CatalogSavepoint:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, traceback):
            return False

    class _CatalogSession:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, traceback):
            return False

        def begin_nested(self):
            return _CatalogSavepoint()

    monkeypatch.setattr(
        "app.models.database.AsyncSessionLocal",
        lambda: _CatalogSession(),
    )
    monkeypatch.setattr(
        "app.models.database.set_catalog_context",
        AsyncMock(),
    )
    monkeypatch.setattr(
        "app.rule_engine.deadline_repository.load_deadline_registry",
        AsyncMock(),
    )
    from canonical_architecture.legal_proposition import (
        QUALIFIED_LEGAL_PROPOSITION_REGISTRY,
    )
    monkeypatch.setattr(
        "app.services.legal_proposition_runtime.load_runtime_legal_propositions",
        AsyncMock(return_value=(dict(QUALIFIED_LEGAL_PROPOSITION_REGISTRY), frozenset())),
    )
    breakdown = SimpleNamespace(
        risk_band="GREEN", final_score=100, raw_total=100, category_deductions={},
        exposure_band="LOW", coverage={}, active_flag_count=0, black_flag_count=0,
        red_flag_count=0, yellow_flag_count=0, override_applied=False, override_reason=None,
        **{f"{category}_score": 0 for category in (
            "agm", "audit", "return", "director", "shareholding", "capital", "office",
            "register", "tax", "bankruptcy", "labour", "bsec", "fx", "escalation",
        )},
    )
    sequence = [{"title": "Remediate AGM", "related_rules": ["AGM-001"]}]
    output = SimpleNamespace(
        flags=[], rescue_sequence=sequence, score_breakdown=breakdown,
        engine_version="test-engine", ilrmf_version="test-ilrmf",
    )
    engine = SimpleNamespace(
        evaluate=MagicMock(return_value=output),
        _calculate_score=MagicMock(return_value=breakdown),
        _generate_rescue_sequence=MagicMock(return_value=sequence),
        _build_rescue_dispositions=MagicMock(return_value=[]),
    )
    run = SimpleNamespace(
        id=uuid4(), score_hash="h", evaluation_status="COMPLETED",
        calculated_at=datetime.now(UTC),
    )
    persist = AsyncMock(return_value=(run, RescueWorkflowOutcome("PLAN_CREATED")))
    monkeypatch.setattr(ComplianceService, "_persist_evaluation", persist)
    return SimpleNamespace(
        service=ComplianceService(db), company_id=company_id, engine=engine,
        persist=persist, run=run, sequence=sequence, build_profile=build_profile,
        facts_result=facts_result,
    )


@pytest.mark.asyncio
async def test_verified_fact_context_uses_boolean_when_no_hold_is_preserved(evaluation):
    evaluation.facts_result.scalars.return_value.all.return_value = [
        CompanyFact(
            id=uuid4(), company_id=evaluation.company_id,
            fact_key="incorporation_date", fact_value="2020-01-01",
            trust_level="USER_ASSERTED", verification_status="UNVERIFIED",
            asserted_by=uuid4(), observed_on=date(2020, 1, 1),
        )
    ]

    await evaluation.service.evaluate_company(evaluation.company_id, rule_engine=evaluation.engine)

    profile = evaluation.engine.evaluate.call_args.args[0]
    assert profile.verified_fact_context["incorporation_date"]["preserved_verified_hold"] is False
    snapshot = evaluation.persist.await_args.kwargs["fact_provenance_snapshot"]
    fact = next(item for item in snapshot if item.get("fact_key") == "incorporation_date")
    assert fact["preserved_verified_hold"] is False


@pytest.mark.asyncio
@pytest.mark.parametrize("outcome", [
    RescueWorkflowOutcome("PLAN_CREATED"),
    RescueWorkflowOutcome("NOT_ENTITLED"),
    RescueWorkflowOutcome("BLOCKED_CATALOGUE_CONFLICTS", "note"),
    RescueWorkflowOutcome("NOT_APPLICABLE"),
])
async def test_closed_score_release_exposes_rescue_workflow(evaluation, monkeypatch, outcome):
    monkeypatch.setattr("app.rule_engine.engine.LEGAL_SCORE_RELEASED", False)
    evaluation.persist.return_value = (evaluation.run, outcome)

    result = await evaluation.service.evaluate_company(
        evaluation.company_id, rule_engine=evaluation.engine,
    )

    assert result["score"] is None
    assert result["rescue_required"] is False
    assert result["rescue_sequence"] == []
    assert result["rescue_workflow_status"] == outcome.status
    assert result["rescue_workflow_note"] == outcome.note
    evaluation.build_profile.assert_awaited_once()
    assert evaluation.build_profile.await_args.kwargs["refresh"] is True
    assert isinstance(evaluation.build_profile.await_args.kwargs["as_of_date"], date)
    evaluation.engine.evaluate.assert_called_once()
    assert isinstance(evaluation.engine.evaluate.call_args.args[0], CompanyProfile)
    evaluation.persist.assert_awaited_once()


@pytest.mark.asyncio
async def test_release_switch_does_not_bypass_unresolved_applicability_and_exposes_rescue(evaluation, monkeypatch):
    # Stub only the service's release decision for this branch test. The
    # production release flags and persisted legal approvals remain unchanged.
    monkeypatch.setattr(
        "app.rule_engine.engine.legal_score_is_released",
        lambda: True,
    )

    result = await evaluation.service.evaluate_company(
        evaluation.company_id, rule_engine=evaluation.engine,
    )

    assert result["legal_evaluation_status"] == "NOT_EVALUATED_PRODUCT_SCORING_DISABLED"
    assert result["score"] is None
    assert result["risk_band"] == "NOT_EVALUATED"
    assert result["rescue_sequence"] == []
    assert result["rescue_workflow_status"] == "PLAN_CREATED"
    assert result["rescue_workflow_note"] is None


def test_persisted_rescue_outcome_and_public_sequence_contract():
    source = Path(__file__).resolve().parents[2] / "app/services/compliance_service.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    service = next(node for node in tree.body if isinstance(node, ast.ClassDef)
                   and node.name == "ComplianceService")
    methods = {node.name: node for node in service.body
               if isinstance(node, ast.AsyncFunctionDef)}
    persist = methods["_persist_evaluation"]
    assert isinstance(persist.body[-1], ast.Return)
    assert isinstance(persist.body[-1].value, ast.Tuple)
    assert [ast.unparse(item) for item in persist.body[-1].value.elts] == [
        "evaluation_run", "rescue_workflow",
    ]
    assignments = [node for node in ast.walk(persist) if isinstance(node, ast.Assign)]
    assert any(
        any(isinstance(target, ast.Name) and target.id == "rescue_workflow"
            for target in node.targets)
        and isinstance(node.value, ast.Await)
        and isinstance(node.value.value, ast.Call)
        and isinstance(node.value.value.func, ast.Attribute)
        and isinstance(node.value.value.func.value, ast.Name)
        and node.value.value.func.value.id == "self"
        and node.value.value.func.attr == "_start_rescue_workflow"
        for node in assignments
    )
    assert any(
        any(isinstance(target, ast.Subscript)
            and isinstance(target.value, ast.Name) and target.value.id == "company_svc_update"
            and isinstance(target.slice, ast.Constant)
            and target.slice.value == "rescue_generation_error" for target in node.targets)
        and isinstance(node.value, ast.Attribute)
        and isinstance(node.value.value, ast.Name)
        and node.value.value.id == "rescue_workflow" and node.value.attr == "note"
        for node in assignments
    )
    returned_dicts = [node.value for node in ast.walk(methods["evaluate_company"])
                      if isinstance(node, ast.Return) and isinstance(node.value, ast.Dict)]
    assert any(
        isinstance(key, ast.Constant) and key.value == "rescue_sequence"
        and ast.unparse(value).startswith("list(output.rescue_sequence or []) if score_is_released")
        and "ACTIVE_PLAN_RETAINED" in ast.unparse(value)
        for returned in returned_dicts
        for key, value in zip(returned.keys, returned.values, strict=True)
    )


class _Savepoint:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False


@pytest.mark.asyncio
async def test_approval_loader_failure_keeps_outer_tenant_transaction_and_fails_closed(
    evaluation, monkeypatch,
):
    from unittest.mock import AsyncMock

    facts_result = MagicMock()
    facts_result.scalars.return_value.all.return_value = []
    catalogue_result = MagicMock()
    catalogue_result.scalars.return_value.all.return_value = _catalogue_rows()
    evaluation.service.db.execute.side_effect = [
        MagicMock(), facts_result, catalogue_result,
    ]
    evaluation.service.db.begin_nested = MagicMock(return_value=_Savepoint())
    monkeypatch.setattr(
        "app.services.legal_proposition_runtime.load_runtime_legal_propositions",
        AsyncMock(side_effect=RuntimeError("approval register unavailable")),
    )
    monkeypatch.setattr("app.rule_engine.engine.LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr("app.rule_engine.engine.legal_score_is_released", lambda: True)
    # The fake engine output represents the fail-closed result expected from
    # the real engine when legal_proposition_load_failed is set.
    evaluation.engine.evaluate.return_value.score_breakdown.risk_band = "NOT_EVALUATED"
    evaluation.engine.evaluate.return_value.score_breakdown.final_score = None
    evaluation.engine.evaluate.return_value.score_breakdown.raw_total = None

    result = await evaluation.service.evaluate_company(
        evaluation.company_id, rule_engine=evaluation.engine,
    )

    profile = evaluation.engine.evaluate.call_args.args[0]
    assert profile.legal_proposition_load_failed is True
    assert profile.qualified_legal_reviewer_ids == frozenset()
    assert result["score"] is None
    evaluation.service.db.begin_nested.assert_called_once()
    evaluation.service.db.rollback.assert_not_called()
    from app.services.legal_proposition_runtime import (
        acquire_runtime_legal_proposition_snapshot,
    )
    acquire_runtime_legal_proposition_snapshot.assert_awaited_once_with(
        evaluation.service.db
    )
    evaluation.persist.assert_awaited_once()




def test_real_rule_engine_withholds_score_when_persisted_approval_load_fails(monkeypatch):
    monkeypatch.setattr(
        "app.rule_engine.engine.legal_score_is_released",
        lambda: True,
    )
    profile = CompanyProfile(
        company_id="approval-loader-failure-real-engine",
        company_name="Approval Loader Failure Ltd",
        legal_proposition_registry={},
        qualified_legal_reviewer_ids=frozenset(),
        legal_proposition_load_failed=True,
    )

    output = NLCRuleEngine(today=date(2026, 12, 19)).evaluate(profile)

    assert output.score_breakdown.final_score is None
    assert output.score_breakdown.risk_band == Severity.NOT_EVALUATED
    assert output.score_breakdown.override_reason == "LEGAL_APPROVAL_SNAPSHOT_INCOMPLETE"
    assert output.rescue_sequence == []


@pytest.mark.asyncio
async def test_evaluation_timestamp_controls_engine_date_and_persisted_run(evaluation):
    from datetime import date

    evaluation.engine.today = date(2026, 1, 1)
    timestamp = datetime(2026, 12, 18, 18, 30, tzinfo=UTC)

    await evaluation.service.evaluate_company(
        evaluation.company_id,
        rule_engine=evaluation.engine,
        evaluation_timestamp=timestamp,
    )

    assert evaluation.engine.today == date(2026, 12, 19)
    assert evaluation.persist.await_args.kwargs["evaluation_timestamp"] == timestamp


@pytest.mark.asyncio
async def test_approval_snapshot_blocker_has_distinct_public_status(evaluation, monkeypatch):
    monkeypatch.setattr(
        "app.rule_engine.engine.legal_score_is_released",
        lambda: True,
    )
    breakdown = evaluation.engine.evaluate.return_value.score_breakdown
    breakdown.risk_band = "NOT_EVALUATED"
    breakdown.final_score = None
    breakdown.override_reason = "LEGAL_APPROVAL_SNAPSHOT_INCOMPLETE"

    result = await evaluation.service.evaluate_company(
        evaluation.company_id,
        rule_engine=evaluation.engine,
    )

    assert result["legal_evaluation_status"] == (
        "NOT_EVALUATED_LEGAL_APPROVAL_SNAPSHOT_INCOMPLETE"
    )
    assert result["score"] is None
    assert result["risk_band"] == "NOT_EVALUATED"


def test_real_engine_with_failed_approval_load_cannot_publish_score(monkeypatch):
    import app.rule_engine.engine as engine_module

    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "legal_score_is_released", lambda: True)

    profile = CompanyProfile(
        company_id="approval-load-failure",
        company_name="Approval Load Failure Ltd",
        legal_proposition_registry={},
        qualified_legal_reviewer_ids=frozenset(),
        legal_proposition_load_failed=True,
    )
    output = NLCRuleEngine(today=date(2026, 12, 19)).evaluate(profile)

    assert output.score_breakdown.final_score is None
    assert output.score_breakdown.raw_total is None
    assert output.score_breakdown.risk_band == "NOT_EVALUATED"
    assert output.score_breakdown.override_reason == "LEGAL_APPROVAL_SNAPSHOT_INCOMPLETE"


@pytest.mark.asyncio
async def test_evaluation_passes_dhaka_local_date_to_rule_engine(evaluation):
    timestamp = datetime(2026, 12, 18, 18, 0, tzinfo=UTC)

    await evaluation.service.evaluate_company(
        evaluation.company_id,
        rule_engine=evaluation.engine,
        evaluation_timestamp=timestamp,
    )

    evaluation.engine.evaluate.assert_called_once()
    assert evaluation.engine.evaluate.call_args.kwargs["today"] == date(2026, 12, 19)
