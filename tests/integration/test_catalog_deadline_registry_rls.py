"""The signed CATALOG principal can read only the legal runtime catalogue."""

from datetime import date

import pytest

from app.models.database import set_catalog_context
from app.rule_engine.deadline_repository import load_deadline_registry


@pytest.mark.asyncio
async def test_catalog_principal_can_load_deadline_registry_under_forced_rls(db):
    await set_catalog_context(db)

    definitions = await load_deadline_registry(
        db,
        as_of=date(2026, 12, 29),
        install_globally=False,
    )

    assert isinstance(definitions, tuple)
