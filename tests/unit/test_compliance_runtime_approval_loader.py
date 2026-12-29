from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COMPLIANCE_SERVICE = ROOT / "app/services/compliance_service.py"


def test_failed_persisted_approval_query_uses_savepoint_and_preserves_outer_lock():
    source = COMPLIANCE_SERVICE.read_text(encoding="utf-8")
    acquire = source.index("acquire_runtime_legal_proposition_snapshot(self.db)")
    savepoint = source.index("async with self.db.begin_nested()", acquire)
    loader = source.index("load_runtime_legal_propositions(", savepoint)
    handler = source.index("except Exception:", loader)
    next_stage = source.index("# Bind the evaluator", handler)
    block = source[handler:next_stage]

    assert acquire < savepoint < loader
    assert "lock_acquired=True" in source[loader:handler]
    assert "await self.db.rollback()" not in block
    assert "with_for_update()" not in block
    assert "profile.legal_proposition_registry = {}" in block
    assert "QUALIFIED_LEGAL_PROPOSITION_REGISTRY" not in block
    assert "profile.legal_proposition_load_failed = True" in block
    # The savepoint keeps the caller's transaction and signed tenant context
    # intact when the optional persisted-proposition read fails.
    assert "async with self.db.begin_nested()" in source[savepoint:loader]
    assert "await self.db.rollback()" not in block
