from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "alembic/versions/0145_lock_runtime_legal_proposition_revisions.py"


def test_runtime_approval_revision_lock_migration_is_append_only_and_serialized():
    source = MIGRATION.read_text(encoding="utf-8")
    assert 'revision = "0145_lock_runtime_legal_proposition_revisions"' in source
    assert 'down_revision = "0144_revoke_audit_role_rls_helpers"' in source
    assert "nlc_lock_runtime_legal_propositions" in source
    assert "RETURNS boolean" in source
    assert "RETURN FALSE" in source
    assert "'0145_LOCK_TIMEOUT'" in source
    assert "NEW.score IS NULL" in source
    assert "NEW.evaluation_status = 'NOT_RELEASED'" in source

    assert "LOCK TABLE" in source
    assert "IN SHARE MODE" in source
    assert "pg_catalog.pg_locks" in source
    assert "count(DISTINCT relation)" in source
<<<<<<< HEAD
=======
    assert "locktype = 'advisory'" in source
    assert "classid = 0" in source
    assert "objid = 918273645" in source
    assert "objsubid = 1" in source
    assert "mode = 'ShareLock'" in source
    assert "SET LOCAL lock_timeout = '0'" not in source
    assert "SELECT current_setting('lock_timeout')" in source
    assert "set_config('lock_timeout', :previous_timeout, true)" in source
    assert "nlc_require_rescue_write_fence" in source
    assert "rescue_plans_require_runtime_fence" in source
    assert "rescue_steps_require_runtime_fence" in source
    assert "objid = 918273646" in source
    assert "current_setting('app.nlc_rescue_runtime', true)" in source
>>>>>>> origin/main
    assert "IN ACCESS EXCLUSIVE MODE" in source
    assert "nlc_invalidate_scores_after_legal_authority_change" in source
    assert "SET updated_at = clock_timestamp()" in source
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
<<<<<<< HEAD
    assert "DROP TABLE" not in source
    assert "DELETE FROM" not in source
=======
    assert "nlc_runtime_snapshot_guards" in source
    assert "guard_kind = 'LEGAL_SNAPSHOT'" in source
    assert "guard_kind = 'LEGAL_SNAPSHOT_TIMEOUT'" in source
    assert "guard_kind = 'RESCUE_WRITE'" in source
    assert "CREATE SCHEMA nlc_internal" in source
    assert "REVOKE ALL ON TABLE nlc_internal.nlc_runtime_snapshot_guards" in source
    assert "GRANT SELECT ON nlc_internal.nlc_runtime_snapshot_guards TO nlc_app_role" in source
    assert source.count("DELETE FROM nlc_internal.nlc_runtime_snapshot_guards") == 2
    assert "DELETE FROM public." not in source
    assert "DROP TABLE IF EXISTS nlc_internal.nlc_runtime_snapshot_guards" in source
    assert "DROP SCHEMA IF EXISTS nlc_internal" in source
>>>>>>> origin/main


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


def test_database_persists_and_enforces_the_complete_rjsc_scope_registry():
    source = MIGRATION.read_text(encoding="utf-8")
    scope_path = ROOT / "canonical_architecture" / "rjsc_scope_registry_v1.json"
    import json
    scope = json.loads(scope_path.read_text(encoding="utf-8"))

    assert len(scope["rules"]) == 85
    assert len({row["rule_id"] for row in scope["rules"]}) == 85
    assert 'op.create_table(\n        "legal_rule_assessment_scope"' in source
    assert '"legal_rule_assessment_scope"' in source
    assert '"RJSC_ONLY"' in source
    assert "Only explicitly in-scope RJSC rules may receive product legal approval" in source
    assert "ENABLE ROW LEVEL SECURITY" in source
    assert "FORCE ROW LEVEL SECURITY" in source
    assert "GRANT SELECT ON public.legal_rule_assessment_scope TO nlc_app_role" in source
<<<<<<< HEAD
=======


def test_0145_has_one_downgrade_and_removes_rescue_write_fence():
    source = MIGRATION.read_text(encoding="utf-8")
    assert source.count("def downgrade() -> None:") == 1
    assert "DROP TRIGGER IF EXISTS rescue_steps_require_runtime_fence" in source
    assert "DROP TRIGGER IF EXISTS rescue_plans_require_runtime_fence" in source
    assert "DROP FUNCTION IF EXISTS public.nlc_require_rescue_write_fence()" in source
    assert "DROP FUNCTION IF EXISTS public.nlc_acquire_rescue_write_fence()" in source
    assert "DROP TABLE IF EXISTS nlc_internal.nlc_runtime_snapshot_guards" in source


def test_rescue_service_acquires_database_fence_for_every_mutation_path():
    source = (ROOT / "app/services/rescue_service.py").read_text(encoding="utf-8")
    assert source.count("await self._acquire_database_write_fence()") == 3
    assert "nlc_acquire_rescue_write_fence" in source
    assert "pg_advisory_xact_lock(918273646)" not in source
    assert "set_config('app.nlc_rescue_runtime', '0145', true)" not in source
>>>>>>> origin/main
