from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "alembic/versions/0145_lock_runtime_legal_proposition_revisions.py"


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
    assert "previous_lock_timeout := current_setting('lock_timeout')" in source
    assert "set_config('lock_timeout', '5s', true)" in source
    assert "set_config('lock_timeout', previous_lock_timeout, true)" in source
    assert "DROP FUNCTION IF EXISTS public.nlc_lock_runtime_legal_propositions()" in source
    assert "DROP TABLE" not in source
    assert "DELETE FROM" not in source


def test_database_rejects_legacy_evaluation_runs_in_same_migration_as_runtime_lock():
    source = MIGRATION.read_text(encoding="utf-8")

    assert "LOCK TABLE public.compliance_evaluation_runs" in source
    assert "IN ACCESS EXCLUSIVE MODE" in source
    assert "BEFORE INSERT ON public.compliance_evaluation_runs" in source
    assert "current_setting(" in source
    assert "'app.nlc_legal_proposition_runtime', true" in source
    assert "IS DISTINCT FROM '0145'" in source
    assert "set_config(" in source
    assert "'app.nlc_legal_proposition_runtime', '0145', true" in source


def test_database_rejects_expired_or_mismatched_legal_approval_and_unverified_sources():
    source = MIGRATION.read_text(encoding="utf-8")

    assert "Legal proposition approval must be current and unexpired" in source
    assert "legal_reviewer_qualification_registry" in source
    assert "approved_mapping_id" in source
    assert "approved_provision_citation" in source
    assert "approved_temporal_versions" in source
    assert "nlc_is_legal_source_artifact_authenticated" in source
    assert "transitional_status" in source
    assert "legal_effect_status" in source
    assert "effective_to_exclusive" in source
