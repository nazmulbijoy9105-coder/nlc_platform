from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "alembic/versions/0145_lock_runtime_legal_proposition_revisions.py"
LEGACY_GUARD_MIGRATION = ROOT / "alembic/versions/0146_guard_legacy_evaluation_writes.py"


def test_runtime_approval_revision_lock_migration_is_append_only_and_serialized():
    source = MIGRATION.read_text(encoding="utf-8")
    assert 'revision = "0145_lock_runtime_legal_proposition_revisions"' in source
    assert 'down_revision = "0144_revoke_audit_role_rls_helpers"' in source
    assert "nlc_lock_runtime_legal_propositions" in source
    assert "pg_advisory_xact_lock_shared" in source
    assert "pg_advisory_xact_lock(" in source
    assert source.count("pg_advisory_xact_lock_shared(918273645)") == 1
    assert source.count("pg_advisory_xact_lock(918273645)") == 2
    assert "nlc_serialize_legal_authority_mutation" in source
    assert "legal_sources_runtime_authority_barrier" in source
    assert "legal_reviewer_qualification_runtime_authority_barrier" in source
    assert "SELECT rule_id" in source
    assert "ORDER BY rule_id" in source
    assert "DROP FUNCTION IF EXISTS public.nlc_lock_runtime_legal_propositions()" in source
    assert "DROP TABLE" not in source
    assert "DELETE FROM" not in source


def test_database_rejects_evaluation_runs_without_runtime_snapshot_marker():
    source = LEGACY_GUARD_MIGRATION.read_text(encoding="utf-8")
    lock_source = MIGRATION.read_text(encoding="utf-8")

    assert 'revision = "0146_guard_legacy_evaluation_writes"' in source
    assert 'down_revision = "0145_lock_runtime_legal_proposition_revisions"' in source
    assert "BEFORE INSERT ON public.compliance_evaluation_runs" in source
    assert "current_setting(" in source
    assert "'app.nlc_legal_proposition_runtime', true" in source
    assert "IS DISTINCT FROM '0146'" in source
    assert "set_config(" in lock_source
    assert "'app.nlc_legal_proposition_runtime', '0146', true" in lock_source
