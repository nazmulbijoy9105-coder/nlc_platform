from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_neon_rehearsal_is_pinned_to_non_default_nlc_platform2_staging():
    workflow = (ROOT / ".github/workflows/neon-alembic-rehearsal.yml").read_text(
        encoding="utf-8"
    )
    script = (ROOT / "scripts/rehearse_neon_staging_fresh_install.py").read_text(
        encoding="utf-8"
    )

    assert "NEON_PROJECT_ID: winter-river-11333171" in workflow
    assert "NEON_PARENT_BRANCH_ID: br-sweet-grass-bi0r2b5e" in workflow
    assert 'PROJECT_ID = "winter-river-11333171"' in script
    assert 'PARENT_BRANCH_ID = "br-sweet-grass-bi0r2b5e"' in script
    assert 'PARENT_BRANCH_NAME = "nlc-staging"' in script
    assert 'EXPECTED_HEAD = "0143_repair_agm001_migration_history"' in script
    assert 'parent.get("default") is not False' in script
    assert 'migration_env.pop("DATABASE_URL", None)' in script
    assert 'migration_env["MIGRATION_DATABASE_URL"] = migration_url' in script
    assert 'audit_env["DATABASE_URL"] = audit_url' in script
    assert '"legal_release_authorized": False' in script
    assert '"scoring_release_authorized": False' in script


def test_neon_rehearsal_deletes_only_its_disposable_child():
    script = (ROOT / "scripts/rehearse_neon_staging_fresh_install.py").read_text(
        encoding="utf-8"
    )
    assert '"POST",' in script
    assert '"DELETE", f"{API_ROOT}/branches/{branch_id}"' in script
    assert 'PARENT_BRANCH_ID = "br-sweet-grass-bi0r2b5e"' in script
    assert 'EXPECTED_HEAD = "0143_repair_agm001_migration_history"' in script


def test_neon_roles_are_sql_created_without_neon_superuser_membership():
    script = (ROOT / "scripts/rehearse_neon_staging_fresh_install.py").read_text(
        encoding="utf-8"
    )
    assert "SQL-created roles do not inherit Neon’s neon_superuser membership" in script
    assert "REVOKE neon_superuser FROM nlc_migration_user" in script
    assert "REVOKE neon_superuser FROM nlc_ci_audit_role" in script
    assert "owner_has_neon_superuser" in script
    assert "pg_has_role('nlc_migration_user', 'neon_superuser', 'MEMBER')" in script
    assert 'migration_url = owner_parts.set(' in script
    assert 'audit_url = owner_parts.set(' in script
    assert 'f"{API_ROOT}/branches/{branch_id}/roles"' not in script
