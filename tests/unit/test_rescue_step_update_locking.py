"""Rescue step updates lock the plan before refreshing steps and calculating progress."""

import ast
import hashlib
import inspect
import json
import textwrap
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.dialects import postgresql

from app.compliance.rule_outcome_ledger import hash_rule_outcomes_snapshot
from app.models.enums import RescueStepStatus
from app.services.rescue_service import RescueService


def _fixture_lineage(company_id):
    """A plan bound to the exact persisted evaluation run that created it.

    Mirrors the immutable-lineage contract enforced by
    ``assert_plan_evaluation_lineage``: the plan's four lineage fields must
    match the originating run's hashes, the run's rule-outcome snapshot must
    be self-consistent, and the plan's rule ids must be covered by that
    snapshot's findings.
    """
    outcomes = [
        {"rule_id": rule_id, "findings": [{"outcome_state": "VIOLATION"}]}
        for rule_id in ("BOD-001", "AGM-001", "AGM-002")
    ]
    proposition_trace = {
        "record_type": "LEGAL_TEMPORAL_SELECTION_AUDIT",
        "rule_id": "AGM-001",
        "status": "SELECTED",
        "event_date": "2020-01-01",
    }
    evidence = [
        {"fact_key": "incorporation_date", "value": "2020-01-01"},
        proposition_trace,
    ]
    proposition_hash = hashlib.sha256(json.dumps(
        [proposition_trace], sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, default=str,
    ).encode("utf-8")).hexdigest()
    evidence_hash = hashlib.sha256(
        json.dumps(evidence, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()
    run = SimpleNamespace(
        id=uuid.uuid4(),
        company_id=company_id,
        score_hash="b" * 64,
        fact_provenance_snapshot=evidence,
        legal_proposition_release_version=proposition_hash,
        rule_outcomes_snapshot=outcomes,
        rule_outcomes_hash=hash_rule_outcomes_snapshot(outcomes),
    )
    return run, evidence_hash, proposition_hash


@pytest.fixture
def workflow(monkeypatch):
    events = []
    statements = {}
    plan_id = uuid.uuid4()
    step = SimpleNamespace(
        id=uuid.uuid4(), rescue_plan_id=plan_id, company_id=uuid.uuid4(),
        step_status=RescueStepStatus.PENDING, updated_by=None,
        completed_at=None, completion_notes=None,
    )
    company_id = step.company_id
    run, evidence_hash, proposition_hash = _fixture_lineage(company_id)
    plan = SimpleNamespace(
        id=plan_id, company_id=company_id, source_rule_ids=["BOD-001"],
        is_active=True,
        evaluation_run_id=run.id,
        evaluation_outcome_hash=run.score_hash,
        evidence_snapshot_hash=evidence_hash,
        legal_proposition_release_version=f"proposition-trace-sha256:{proposition_hash}",
    )
    # The persisted-run integrity check is a DB/production concern; this
    # fixture supplies a run that satisfies it by construction.
    monkeypatch.setattr(
        "app.compliance.evaluation_integrity.evaluation_run_integrity_problems",
        lambda _run: [],
    )
    state = SimpleNamespace(
        plan_id=plan_id, company_id=company_id, plan=plan, run=run,
        company_lock_id=(company_id, "PRIVATE_LIMITED"), step_identity=(plan_id, company_id),
        step=step, steps=[step], facts=[], events=events, statements=statements,
    )

    async def execute(stmt):
        sql = str(stmt.compile(dialect=postgresql.dialect()))
        result = MagicMock()
        if sql.startswith("SELECT rescue_steps.rescue_plan_id, rescue_steps.company_id") and len(stmt.selected_columns) == 2:
            label = "step plan lookup"
            result.one_or_none.return_value = state.step_identity
        elif sql.startswith("SELECT companies.id"):
            label = "company lock"
            assert "FOR UPDATE" in sql and "companies" in sql
            result.one_or_none.return_value = state.company_lock_id
        elif "pg_advisory_xact_lock(918273646)" in sql:
            label = "rescue fence lock"
        elif "FROM rescue_plans" in sql and "FOR UPDATE" in sql:
            label = "plan lock"
            assert "FOR UPDATE" in sql and "rescue_plans" in sql
            result.scalar_one_or_none.return_value = state.plan
        elif "FROM company_facts" in sql:
            label = "fact hold check"
            result.scalars.return_value.all.return_value = state.facts
        elif sql.startswith("UPDATE rescue_plans"):
            label = "plan UPDATE"
        elif "FROM rescue_steps" in sql and "rescue_steps.id =" in sql:
            label = "step reload"
            result.scalar_one_or_none.return_value = step
        elif "WHERE rescue_steps.rescue_plan_id =" in sql:
            label = "progress select"
            result.scalars.return_value.all.return_value = state.steps
        else:
            raise AssertionError(f"Unexpected statement: {sql}")
        events.append(label)
        statements[label] = (stmt, stmt.get_execution_options())
        return result

    async def scalar(stmt):
        sql = str(stmt.compile(dialect=postgresql.dialect()))
        assert "nlc_acquire_rescue_write_fence" in sql
        events.append("rescue fence lock")
        statements["rescue fence lock"] = (stmt, stmt.get_execution_options())
        return True

    async def flush():
        events.append("flush")

    state.db = MagicMock()
    state.db.execute = AsyncMock(side_effect=execute)
    state.db.scalar = AsyncMock(side_effect=scalar)
    state.db.flush = AsyncMock(side_effect=flush)
    # assert_plan_evaluation_lineage verifies the originating run via db.get.
    state.db.get = AsyncMock(return_value=state.run)
    state.service = RescueService(state.db)
    return state


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("completed", "remaining_status", "percentage", "blocked"),
    [(8, RescueStepStatus.COMPLETE, 100, 0),
     (7, RescueStepStatus.PENDING, 87, 0),
     (7, RescueStepStatus.BLOCKED, 87, 1)],
)
async def test_update_locks_before_refresh_and_progress(
    workflow, completed, remaining_status, percentage, blocked,
):
    workflow.steps = [workflow.step] + [
        SimpleNamespace(step_status=RescueStepStatus.COMPLETE) for _ in range(6)
    ] + [SimpleNamespace(step_status=remaining_status)]
    actor_id = uuid.uuid4()

    result = await workflow.service.update_step(
        workflow.step.id, status=RescueStepStatus.COMPLETE,
        completion_notes="Done", updated_by=actor_id,
    )

    assert result is workflow.step
    assert result.step_status == RescueStepStatus.COMPLETE
    assert result.updated_by == actor_id
    assert result.completion_notes == "Done"
    assert result.completed_at is not None
    workflow.db.add.assert_called_once_with(workflow.step)
    assert workflow.events == [
        "step plan lookup", "company lock", "rescue fence lock", "plan lock", "step reload", "flush",
        "progress select", "plan UPDATE", "flush",
    ]
    for label in ("step reload", "progress select"):
        assert workflow.statements[label][1].get("populate_existing") is True
    params = workflow.statements["plan UPDATE"][0].compile(
        dialect=postgresql.dialect(),
    ).params
    assert params["completed_steps"] == completed
    assert params["blocked_steps"] == blocked
    assert params["completion_percentage"] == percentage
    assert (params["completed_at"] is not None) is (completed == 8)


@pytest.mark.asyncio
async def test_unknown_step_does_not_lock_or_flush(workflow):
    workflow.step_identity = None

    result = await workflow.service.update_step(
        workflow.step.id, status=RescueStepStatus.COMPLETE,
    )

    assert result is None
    assert workflow.events == ["step plan lookup"]
    workflow.db.add.assert_not_called()
    workflow.db.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_inaccessible_plan_does_not_reload_or_modify_step(workflow):
    workflow.company_lock_id = None

    result = await workflow.service.update_step(
        workflow.step.id, status=RescueStepStatus.COMPLETE,
    )

    assert result is None
    assert workflow.events == ["step plan lookup", "company lock"]
    assert workflow.step.step_status == RescueStepStatus.PENDING
    workflow.db.add.assert_not_called()
    workflow.db.flush.assert_not_awaited()


def test_plan_lock_precedes_step_mutation_in_update_step():
    tree = ast.parse(textwrap.dedent(inspect.getsource(RescueService.update_step)))
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
    lock_lines = [
        node.lineno for node in calls
        if isinstance(node.func, ast.Attribute) and node.func.attr == "with_for_update"
    ]
    mutation_lines = [
        node.lineno for node in calls
        if (isinstance(node.func, ast.Name) and node.func.id == "setattr")
        or (isinstance(node.func, ast.Attribute)
            and ast.unparse(node.func) == "self.db.add")
    ]
    assert lock_lines and mutation_lines
    assert min(lock_lines) < min(mutation_lines)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fact_key",
    ["agm_court_order_evidence", "agm_court_order_lawyer_decision"],
)
async def test_agm_court_order_and_counsel_facts_block_rescue_step_updates(
    workflow, monkeypatch, fact_key,
):
    import app.compliance.fact_provenance as fact_service

    workflow.plan.source_rule_ids = ["AGM-001"]
    workflow.facts = [SimpleNamespace(fact_key=fact_key)]
    monkeypatch.setattr(
        fact_service,
        "resolve_current_fact_versions",
        lambda facts: (facts, []),
    )

    with pytest.raises(PermissionError, match="court-order or counsel-review hold"):
        await workflow.service.update_step(
            workflow.step.id, status=RescueStepStatus.COMPLETE,
        )

    assert workflow.events == [
        "step plan lookup", "company lock", "rescue fence lock", "plan lock", "fact hold check",
    ]
    assert workflow.step.step_status == RescueStepStatus.PENDING
    workflow.db.add.assert_not_called()
    workflow.db.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_ambiguous_fact_chain_blocks_agm_rescue_step_update(workflow, monkeypatch):
    import app.compliance.fact_provenance as fact_service

    workflow.plan.source_rule_ids = ["AGM-002"]
    workflow.facts = [SimpleNamespace(fact_key="agm_court_order_evidence")]

    def ambiguous(_facts):
        raise ValueError("ambiguous successor")

    monkeypatch.setattr(fact_service, "resolve_current_fact_versions", ambiguous)
    with pytest.raises(PermissionError, match="ambiguous company-fact chain"):
        await workflow.service.update_step(
            workflow.step.id, status=RescueStepStatus.COMPLETE,
        )
    assert workflow.step.step_status == RescueStepStatus.PENDING
    workflow.db.add.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("source_rule_ids", [None, [], ["AGM-001", None]])
async def test_missing_or_malformed_plan_lineage_blocks_rescue_step_update(
    workflow, source_rule_ids,
):
    """A missing/malformed statutory rule lineage now blocks even earlier.

    ``assert_plan_evaluation_lineage`` rejects lineage that is not a list of
    rule ids covered by the originating run's outcome snapshot; an empty list
    is additionally rejected by the statutory-lineage hold check. All three
    malformed shapes must fail closed after the plan lock, before any step
    mutation.
    """
    workflow.plan.source_rule_ids = source_rule_ids
    with pytest.raises(PermissionError, match="Rescue action blocked"):
        await workflow.service.update_step(
            workflow.step.id, status=RescueStepStatus.COMPLETE,
        )
    assert workflow.events == [
        "step plan lookup", "company lock", "rescue fence lock", "plan lock",
    ]
    workflow.db.add.assert_not_called()
    workflow.db.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_non_private_company_cannot_mutate_rjsc_rescue_plan(workflow):
    workflow.company_lock_id = (workflow.company_id, "PUBLIC_LIMITED")
    with pytest.raises(PermissionError, match="limited to private limited companies"):
        await workflow.service.update_step(
            workflow.step.id, status=RescueStepStatus.COMPLETE,
        )
    assert workflow.events == ["step plan lookup", "company lock"]
    workflow.db.add.assert_not_called()
    workflow.db.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_inactive_plan_blocks_step_mutation_after_plan_lock(workflow):
    workflow.plan.is_active = False

    with pytest.raises(PermissionError, match="plan is no longer active"):
        await workflow.service.update_step(
            workflow.step.id, status=RescueStepStatus.COMPLETE,
        )

    assert workflow.events == ["step plan lookup", "company lock", "rescue fence lock", "plan lock"]
    assert workflow.step.step_status == RescueStepStatus.PENDING
    workflow.db.add.assert_not_called()
    workflow.db.flush.assert_not_awaited()
