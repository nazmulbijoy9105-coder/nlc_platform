import hashlib
import json
import uuid
from types import SimpleNamespace

import pytest

from app.compliance.rule_outcome_ledger import hash_rule_outcomes_snapshot
from app.services.rescue_service import RescueService


def _fixture_lineage():
    outcomes = [{"rule_id": "AGM-001", "findings": [{"outcome_state": "VIOLATION"}]}]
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
        company_id=uuid.uuid4(),
        score_hash="b" * 64,
        fact_provenance_snapshot=evidence,
        legal_proposition_release_version=proposition_hash,
        rule_outcomes_snapshot=outcomes,
        rule_outcomes_hash=hash_rule_outcomes_snapshot(outcomes),
    )
    plan = SimpleNamespace(
        company_id=run.company_id,
        evaluation_run_id=run.id,
        evaluation_outcome_hash=run.score_hash,
        evidence_snapshot_hash=evidence_hash,
        legal_proposition_release_version=f"proposition-trace-sha256:{proposition_hash}",
        source_rule_ids=["AGM-001"],
    )
    return run, plan


@pytest.mark.asyncio
async def test_plan_lineage_accepts_exact_immutable_evaluation(monkeypatch):
    run, plan = _fixture_lineage()
    monkeypatch.setattr(
        "app.compliance.evaluation_integrity.evaluation_run_integrity_problems",
        lambda _run: [],
    )

    class DB:
        async def get(self, model, run_id):
            assert run_id == run.id
            return run

    await RescueService(DB()).assert_plan_evaluation_lineage(plan)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "field",
    ["evaluation_outcome_hash", "evidence_snapshot_hash", "legal_proposition_release_version"],
)
async def test_plan_lineage_rejects_changed_snapshot_binding(field, monkeypatch):
    run, plan = _fixture_lineage()
    monkeypatch.setattr(
        "app.compliance.evaluation_integrity.evaluation_run_integrity_problems",
        lambda _run: [],
    )
    setattr(plan, field, "f" * 64)

    class DB:
        async def get(self, model, run_id):
            return run

    with pytest.raises(PermissionError, match="lineage validation failed"):
        await RescueService(DB()).assert_plan_evaluation_lineage(plan)


@pytest.mark.asyncio
async def test_plan_lineage_rejects_rule_ids_not_in_the_originating_run(monkeypatch):
    run, plan = _fixture_lineage()
    monkeypatch.setattr(
        "app.compliance.evaluation_integrity.evaluation_run_integrity_problems",
        lambda _run: [],
    )
    plan.source_rule_ids = ["AUD-001"]

    class DB:
        async def get(self, model, run_id):
            return run

    with pytest.raises(PermissionError, match="lineage validation failed"):
        await RescueService(DB()).assert_plan_evaluation_lineage(plan)
