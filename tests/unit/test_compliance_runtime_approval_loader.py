from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COMPLIANCE_SERVICE = ROOT / "app/services/compliance_service.py"


def test_failed_persisted_approval_query_uses_savepoint_and_preserves_outer_lock():
    source = COMPLIANCE_SERVICE.read_text(encoding="utf-8")
    loader = source.index("load_runtime_legal_propositions(self.db)")
    handler = source.index("except Exception:", loader)
    next_stage = source.index("# Bind the evaluator", handler)
    block = source[handler:next_stage]

    assert "async with self.db.begin_nested()" in source[loader - 250:loader]
    assert "await self.db.rollback()" not in block
    assert "with_for_update()" not in block
    assert "QUALIFIED_LEGAL_PROPOSITION_REGISTRY" in block
    assert "profile.legal_proposition_load_failed = True" in block
    assert "outer transaction retains tenant RLS context" in block
