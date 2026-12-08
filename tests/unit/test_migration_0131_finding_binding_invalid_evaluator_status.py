from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "alembic" / "versions" / "0131_finding_binding_invalid_evaluator_status.py"
MODEL = ROOT / "app" / "models" / "finding_evidence.py"
RESOLVER = ROOT / "app" / "rule_engine" / "canonical_identity.py"


def test_invalid_evaluator_metadata_is_a_persistable_non_resolved_binding_state():
    migration = MIGRATION.read_text(encoding="utf-8")
    model = MODEL.read_text(encoding="utf-8")
    resolver = RESOLVER.read_text(encoding="utf-8")
    assert 'revision = "0131_finding_binding_invalid_evaluator_status"' in migration
    assert 'down_revision = "0130_inc001_quarantine_parity_view"' in migration
    assert "'INVALID_EVALUATOR_METADATA'" in migration
    assert "'INVALID_EVALUATOR_METADATA'" in model
    assert 'status="INVALID_EVALUATOR_METADATA"' in resolver
    assert 'revision_id=str(revision.get("id") or "") or None' in resolver
    assert "op.drop_constraint(" in migration
    assert "NOT VALID" in migration
    assert "VALIDATE CONSTRAINT ck_finding_binding_resolution_status" in migration


def test_resolution_status_constraint_is_added_not_validated_then_validated_separately():
    source = MIGRATION.read_text(encoding="utf-8")
    assert "CHECK ({RESOLUTION_STATUS_CHECK}) NOT VALID" in source
    assert "with op.get_context().autocommit_block():" in source
    assert "VALIDATE CONSTRAINT ck_finding_binding_resolution_status" in source
