"""PostgreSQL checks for the canonical candidate-ledger serialization contract."""

from sqlalchemy import text
import pytest


pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_candidate_ledger_database_canonical_json_is_sorted_and_compact(db):
    result = await db.execute(
        text(
            "SELECT public.canonical_jsonb_text(CAST(:payload AS jsonb))"
        ),
        {"payload": '{"z":1,"a":{"β":true},"items":[3,2]}'},
    )

    assert result.scalar_one() == '{"a":{"β":true},"items":[3,2],"z":1}'
