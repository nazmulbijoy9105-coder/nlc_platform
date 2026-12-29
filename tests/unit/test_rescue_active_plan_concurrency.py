"""Concurrency and database invariant contract for active rescue plans."""

import importlib.util
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.dialects import postgresql

from app.models.rescue import RescuePlan
from app.services.rescue_service import (
    ActiveRescuePlanExistsError,
    RescueService,
)

ROOT = Path(__file__).resolve().parents[2]


def _result(value):
    result = MagicMock()
    result.scalar_one_or_none.return_value = value
    result.one_or_none.return_value = value
    result.scalars.return_value.all.return_value = []
    return result


class _Savepoint:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        return False


def _allow_test_lineage(monkeypatch):
    import app.services.rescue_service as rescue_module
    monkeypatch.setattr(
        rescue_module,
        "validate_rescue_engine_output",
        lambda *args, **kwargs: frozenset({"AGM-001"}),
    )


@pytest.mark.asyncio
async def test_service_locks_company_before_check_and_create(monkeypatch):
    _allow_test_lineage(monkeypatch)
    company_id = uuid.uuid4()
    plan = SimpleNamespace(id=uuid.uuid4())
    db = MagicMock()
    statements = []

    async def execute(statement):
        statements.append(statement)
        return _result((company_id, "PRIVATE_LIMITED") if len(statements) == 1 else None)

    db.execute = AsyncMock(side_effect=execute)
    async def scalar(statement):
        assert "nlc_acquire_rescue_write_fence" in str(statement)
        return True
    db.scalar = AsyncMock(side_effect=scalar)
    db.begin_nested.return_value = _Savepoint()
    service = RescueService(db)
    service._generate_rescue_plan = AsyncMock(return_value=plan)

    result = await service.generate_rescue_plan(
        company_id, engine_output=SimpleNamespace(), score_withheld=True
    )

    assert result is plan
    assert len(statements) == 3
    assert db.scalar.await_count == 1
    lock_sql = str(statements[0].compile(dialect=postgresql.dialect()))
    assert "FROM companies" in lock_sql
    assert "FOR UPDATE" in lock_sql
    service._generate_rescue_plan.assert_awaited_once()
    assert service._generate_rescue_plan.await_args.args[0] == company_id


@pytest.mark.asyncio
async def test_service_rejects_second_active_plan_after_company_lock(monkeypatch):
    _allow_test_lineage(monkeypatch)
    company_id = uuid.uuid4()
    active_plan_id = uuid.uuid4()
    db = MagicMock()
    statements = []
    async def execute(statement):
        statements.append(statement)
        if len(statements) == 1:
            return _result((company_id, "PRIVATE_LIMITED"))
        if len(statements) == 5:
            return _result(active_plan_id)
        return _result(None)

    db.execute = AsyncMock(side_effect=execute)
    async def scalar(statement):
        assert "nlc_acquire_rescue_write_fence" in str(statement)
        return True
    db.scalar = AsyncMock(side_effect=scalar)
    service = RescueService(db)
    service._generate_rescue_plan = AsyncMock()

    with pytest.raises(ActiveRescuePlanExistsError, match=str(active_plan_id)):
        await service.generate_rescue_plan(
            company_id, engine_output=SimpleNamespace(), score_withheld=True
        )

    assert len(statements) == 3
    assert db.scalar.await_count == 1
    assert "FOR UPDATE" in str(statements[0].compile(dialect=postgresql.dialect()))
    active_plan_sql = str(statements[2].compile(dialect=postgresql.dialect()))
    assert "FROM rescue_plans" in active_plan_sql
    service._generate_rescue_plan.assert_not_awaited()


@pytest.mark.asyncio
async def test_evaluation_can_replace_only_after_its_locked_stale_plan_decision(monkeypatch):
    _allow_test_lineage(monkeypatch)
    company_id = uuid.uuid4()
    active_plan_id = uuid.uuid4()
    plan = SimpleNamespace(id=uuid.uuid4())
    db = MagicMock()
    statements = []
    async def execute(statement):
        statements.append(statement)
        if len(statements) == 1:
            return _result((company_id, "PRIVATE_LIMITED"))
        if len(statements) == 5:
            return _result(active_plan_id)
        return _result(None)

    db.execute = AsyncMock(side_effect=execute)
    async def scalar(statement):
        assert "nlc_acquire_rescue_write_fence" in str(statement)
        return True
    db.scalar = AsyncMock(side_effect=scalar)
    db.begin_nested.return_value = _Savepoint()
    service = RescueService(db)
    service._generate_rescue_plan = AsyncMock(return_value=plan)

    result = await service.generate_rescue_plan(
        company_id, engine_output=SimpleNamespace(), score_withheld=True,
        replace_existing=True,
    )

    assert result is plan
    assert len(statements) == 3
    assert db.scalar.await_count == 1
    service._generate_rescue_plan.assert_awaited_once()


def test_migration_creates_partial_unique_active_plan_index():
    migration = (
        ROOT / "alembic" / "versions"
        / "0127_one_active_rescue_plan_per_company.py"
    ).read_text(encoding="utf-8")

    assert 'revision = "0127_one_active_rescue_plan_per_company"' in migration
    assert 'down_revision = "0126_score_independent_rescue_workflow"' in migration
    assert "_INDEX_NAME = \"uq_rescue_plans_one_active_per_company\"" in migration
    assert "unique=True" in migration
    assert 'postgresql_where=sa.text("is_active IS TRUE")' in migration
    assert "HAVING count(*) > 1" in migration
    assert "LOCK TABLE rescue_plans IN SHARE ROW EXCLUSIVE MODE" in migration
    assert "Cannot enforce one active rescue plan per company" in migration


def test_migration_refuses_to_hide_existing_duplicate_active_plans(monkeypatch):
    path = ROOT / "alembic" / "versions" / "0127_one_active_rescue_plan_per_company.py"
    spec = importlib.util.spec_from_file_location("migration_0127", path)
    assert spec is not None and spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    calls = []
    duplicate = (str(uuid.uuid4()), 2)
    def execute(statement):
        calls.append(str(statement))
        return SimpleNamespace(all=lambda: [duplicate])
    bind = SimpleNamespace(execute=execute)
    fake_op = SimpleNamespace(
        get_bind=lambda: bind,
        create_index=lambda *args, **kwargs: calls.append((args, kwargs)),
    )
    monkeypatch.setattr(migration, "op", fake_op)

    with pytest.raises(RuntimeError, match="duplicate active plans"):
        migration.upgrade()
    assert len(calls) == 2
    assert calls[0] == "LOCK TABLE rescue_plans IN SHARE ROW EXCLUSIVE MODE"
    assert "HAVING count(*) > 1" in calls[1]


def test_orm_model_declares_the_same_partial_unique_index():
    indexes = {
        index.name: index for index in RescuePlan.__table__.indexes
    }
    index = indexes["uq_rescue_plans_one_active_per_company"]
    assert index.unique is True
    assert [column.name for column in index.columns] == ["company_id"]
    assert "is_active IS TRUE" in str(index.dialect_options["postgresql"]["where"])
    assert "is_active IS TRUE" in str(index.dialect_options["sqlite"]["where"])


def test_migration_creates_index_after_clean_preflight(monkeypatch):
    path = ROOT / "alembic" / "versions" / "0127_one_active_rescue_plan_per_company.py"
    spec = importlib.util.spec_from_file_location("migration_0127_clean", path)
    assert spec is not None and spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    calls = []
    def execute(statement):
        calls.append(("execute", str(statement)))
        return SimpleNamespace(all=lambda: [])
    bind = SimpleNamespace(execute=execute)
    def create_index(*args, **kwargs):
        calls.append(("create_index", args, kwargs))
    fake_op = SimpleNamespace(
        get_bind=lambda: bind,
        create_index=create_index,
    )
    monkeypatch.setattr(migration, "op", fake_op)

    migration.upgrade()

    assert [call[0] for call in calls] == ["execute", "execute", "create_index"]
    assert calls[0][1] == "LOCK TABLE rescue_plans IN SHARE ROW EXCLUSIVE MODE"
    assert "HAVING count(*) > 1" in calls[1][1]
    _, args, kwargs = calls[2]
    assert args[:3] == (
        "uq_rescue_plans_one_active_per_company",
        "rescue_plans",
        ["company_id"],
    )
    assert kwargs["unique"] is True
    assert "is_active IS TRUE" in str(kwargs["postgresql_where"])


@pytest.mark.asyncio
async def test_service_rejects_rescue_creation_for_non_private_company():
    company_id = uuid.uuid4()
    db = MagicMock()
    statements = []

    async def execute(statement):
        statements.append(statement)
        return _result((company_id, "PUBLIC_LIMITED"))

    db.execute = AsyncMock(side_effect=execute)
    service = RescueService(db)
    service._generate_rescue_plan = AsyncMock()

    with pytest.raises(PermissionError, match="limited to private limited companies"):
        await service.generate_rescue_plan(
            company_id, engine_output=SimpleNamespace(), score_withheld=True
        )

    assert len(statements) == 1
    assert "FOR UPDATE" in str(statements[0].compile(dialect=postgresql.dialect()))
    service._generate_rescue_plan.assert_not_awaited()


@pytest.mark.asyncio
async def test_agm_court_order_or_counsel_hold_blocks_rescue_plan_creation(monkeypatch):
    import app.services.rescue_service as rescue_module

    company_id = uuid.uuid4()
    service = RescueService(MagicMock())
    engine_output = SimpleNamespace(rescue_sequence=[])
    monkeypatch.setattr(
        rescue_module, "validate_rescue_engine_output",
        lambda *args, **kwargs: frozenset({"AGM-001"}),
    )

    async def blocked(*args, **kwargs):
        raise PermissionError("Rescue action blocked by a court-order or counsel-review hold.")

    monkeypatch.setattr(rescue_module, "_assert_rescue_legal_holds_clear", blocked)
    with pytest.raises(PermissionError, match="court-order or counsel-review hold"):
        await service._generate_rescue_plan(
            company_id, engine_output=engine_output, score_withheld=True,
        )
