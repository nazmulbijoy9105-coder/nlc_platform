from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COMPLIANCE_SERVICE = ROOT / "app/services/compliance_service.py"


def test_failed_persisted_approval_query_rolls_back_before_more_database_work():
    source = COMPLIANCE_SERVICE.read_text(encoding="utf-8")
    loader = source.index("load_runtime_legal_propositions(self.db)")
    handler = source.index("except Exception:", loader)
    next_stage = source.index("# Bind the evaluator", handler)
    block = source[handler:next_stage]

    rollback = block.index("await self.db.rollback()")
    relock = block.index("with_for_update()", rollback)
    fallback = block.index("QUALIFIED_LEGAL_PROPOSITION_REGISTRY", relock)
    fail_closed = block.index("profile.legal_proposition_load_failed = True", fallback)

    assert rollback < relock < fallback < fail_closed
    assert "all statutory findings remain unauthorized" in block
