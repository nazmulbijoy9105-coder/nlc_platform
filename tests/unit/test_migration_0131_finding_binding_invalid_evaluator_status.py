import re
from datetime import date
from pathlib import Path

from app.rule_engine.canonical_identity import (
    canonical_definition_hash,
    resolve_rule_identity,
)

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


def test_resolver_returns_invalid_evaluator_metadata_as_non_resolved_state():
    definition = {"rule_id": "AGM-001", "name": "candidate"}
    result = resolve_rule_identity(
        source_namespace="NLC_TEST",
        historical_rule_id="AGM-001",
        effective_date=date(2026, 1, 1),
        aliases=[{
            "id": "alias-1",
            "source_namespace": "NLC_TEST",
            "historical_rule_id": "AGM-001",
            "valid_from": date(2020, 1, 1),
            "valid_to": None,
            "resolution_status": "RESOLVED",
            "canonical_rule_id": "identity-1",
        }],
        identities={"identity-1": {"identity_status": "ACTIVE"}},
        revisions=[{
            "id": "revision-1",
            "canonical_rule_id": "identity-1",
            "effective_from": date(2020, 1, 1),
            "effective_to": None,
            "revision_number": 1,
            "definition_json": definition,
            "definition_hash": canonical_definition_hash(definition),
            "evaluator_name": None,
            "evaluator_version": "1.0",
            "evaluator_artifact_hash": "a" * 64,
        }],
    )

    assert result.status == "INVALID_EVALUATOR_METADATA"
    assert result.resolved is False
    assert result.revision_id is None


def test_model_and_migration_resolution_status_sets_match_exactly():
    migration = MIGRATION.read_text(encoding="utf-8")
    model = MODEL.read_text(encoding="utf-8")
    migration_match = re.search(r"resolution_status IN \((.*?)\)", migration, re.DOTALL)
    model_match = re.search(r"resolution_status IN \((.*?)\)", model, re.DOTALL)
    assert migration_match is not None
    assert model_match is not None
    migration_statuses = set(re.findall(r"'([A-Z_]+)'", migration_match.group(1)))
    model_statuses = set(re.findall(r"'([A-Z_]+)'", model_match.group(1)))
    assert migration_statuses == model_statuses

    upgrade = migration.split("def upgrade()", 1)[1].split("def downgrade()", 1)[0]
    assert upgrade.index("op.drop_constraint(") < upgrade.index("ADD CONSTRAINT")
    assert "NOT VALID" in upgrade
    assert "VALIDATE CONSTRAINT ck_finding_binding_resolution_status" in upgrade
