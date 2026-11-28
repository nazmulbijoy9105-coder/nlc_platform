"""Regression tests for high-impact admin and finance SQL boundaries."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from app.api.admin import require_super_admin, router
from app.services.finance_service import FinanceService


def test_portfolio_evaluation_route_requires_super_admin_dependency():
    route = next(
        route
        for route in router.routes
        if getattr(route, "path", None) == "/maintenance/evaluate-all"
        and "POST" in getattr(route, "methods", set())
    )

    assert any(
        dependency.call is require_super_admin
        for dependency in route.dependant.dependencies
    )


@pytest.mark.asyncio
async def test_require_super_admin_accepts_super_admin():
    user = SimpleNamespace(role="SUPER_ADMIN")
    assert await require_super_admin(user) is user


@pytest.mark.asyncio
async def test_require_super_admin_rejects_admin_staff():
    with pytest.raises(HTTPException) as exc:
        await require_super_admin(SimpleNamespace(role="ADMIN_STAFF"))

    assert exc.value.status_code == 403


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("table", "column"),
    [
        ("invoices; DROP TABLE users", "invoice_number"),
        ("invoices", "invoice_number) FROM users --"),
        ("payments", "invoice_number"),
        ("invoices", "payment_number"),
    ],
)
async def test_finance_number_allocator_rejects_unapproved_sql_identifiers(
    table, column
):
    db = MagicMock()
    db.execute = AsyncMock()
    service = FinanceService(db)

    with pytest.raises(ValueError, match="Unsupported financial numbering target"):
        await service._next_number("INV", table, column)

    db.execute.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("prefix", "table", "column"),
    [
        ("INV", "invoices", "invoice_number"),
        ("PAY", "payments", "payment_number"),
    ],
)
async def test_finance_number_allocator_binds_prefix_as_a_parameter(
    prefix, table, column
):
    db = MagicMock()
    db.execute = AsyncMock(
        side_effect=[None, MagicMock(scalar_one=MagicMock(return_value=7))]
    )
    await FinanceService(db)._next_number(prefix, table, column)

    query, parameters = db.execute.await_args_list[1].args
    query_text = str(query)
    assert f"WHERE {column} LIKE :prefix" in query_text
    assert set(parameters) == {"prefix"}
    bound_prefix = parameters["prefix"]
    assert bound_prefix.startswith(f"{prefix}-")
    assert bound_prefix.endswith("-%")
    bound_year = bound_prefix[len(prefix) + 1 : -2]
    assert bound_year.isdigit()
