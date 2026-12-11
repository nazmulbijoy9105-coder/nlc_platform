from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "alembic/versions/0133_qualified_legal_reviewer_registry.py"
ALEMBIC_ENV = ROOT / "alembic/env.py"
REHEARSAL = ROOT / "scripts/rehearse_fresh_install_0001_to_head.py"


def test_0133_is_the_single_forward_head_after_0132():
    source = MIGRATION.read_text(encoding="utf-8")
    assert 'revision = "0133_qualified_legal_reviewer_registry"' in source
    assert 'down_revision = "0132_merge_legal_traceability_and_candidate_ledger"' in source
    assert "def downgrade()" in source
    assert "forward-only" in source


def test_reviewer_credentials_are_empty_append_only_and_not_app_writable():
    source = MIGRATION.read_text(encoding="utf-8")
    assert 'op.create_table(' in source
    assert '"legal_qualified_reviewer_credentials"' in source
    assert "verified_by" in source
    assert "verified_at" in source
    assert "credential_sha256" in source
    assert "credential_version" in source
    assert "status IN ('ACTIVE', 'SUSPENDED', 'REVOKED')" in source
    assert "verified_by <> reviewer_id" in source
    assert "ENABLE ROW LEVEL SECURITY" in source
    assert "FORCE ROW LEVEL SECURITY" in source
    assert "nlc_current_user_context_valid()" in source
    assert "nlc_current_user_principal() IN ('ADMIN', 'CATALOG')" in source
    assert "REVOKE ALL PRIVILEGES" in source
    assert "FROM PUBLIC, nlc_app_role, nlc_ci_audit_role" in source
    assert "SECURITY DEFINER" in source
    assert "nlc_get_trusted_legal_reviewer_credential" in source
    assert "GRANT EXECUTE" in source
    assert "TO nlc_app_role" in source
    assert "GRANT SELECT" not in source
    assert "BEFORE UPDATE OR DELETE" in source
    assert "nlc_reject_legal_traceability_mutation()" in source
    assert "INSERT INTO" not in source


def test_reviewer_credential_table_is_migration_managed_and_fresh_install_checked():
    env = ALEMBIC_ENV.read_text(encoding="utf-8")
    rehearsal = REHEARSAL.read_text(encoding="utf-8")
    assert '"legal_qualified_reviewer_credentials"' in env
    assert 'EXPECTED_HEAD = "0133_qualified_legal_reviewer_registry"' in rehearsal
    assert "trusted_reviewer_credentials" in rehearsal
