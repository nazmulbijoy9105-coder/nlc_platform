from unittest.mock import AsyncMock, MagicMock

import pytest

from app.services.legal_proposition_runtime import (
    acquire_runtime_legal_proposition_snapshot,
)


@pytest.mark.asyncio
async def test_snapshot_lock_timeout_is_owned_by_database_guard_function():
    result = MagicMock()
    result.scalar_one.return_value = False
    session = MagicMock()
    session.execute = AsyncMock(return_value=result)

    acquired = await acquire_runtime_legal_proposition_snapshot(session)

    assert acquired is False
    session.execute.assert_awaited_once()
    statement = str(session.execute.await_args.args[0])
    assert "nlc_lock_runtime_legal_propositions" in statement
    assert "current_setting('lock_timeout')" not in statement
    assert "SET LOCAL lock_timeout" not in statement
