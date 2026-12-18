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
    assert 'EXPECTED_HEAD = "0151_first_annual_list_provenance"' in script
    assert 'parent.get("default") is not False' in script
    assert 'EXPECTED_HEAD = "0151_first_annual_list_provenance"' in script
    assert "asyncio.run(_assert_empty_fresh_install_target(owner_url))" in script
    assert "public_table_count" in script
    assert "existing_nlc_role_count" in script
    assert "workflow_dispatch:" in workflow
    assert "branches: [main]" in workflow
    assert "NLC_EXPECTED_SOURCE_SHA: ${{ github.sha }}" in workflow
    assert "source_commit_sha_verified" in script
    assert 'os.environ.pop("DATABASE_URL", None)' in script
    assert 'os.environ.pop("APP_DATABASE_URL", None)' in script
    assert 'os.environ["MIGRATION_DATABASE_URL"] = migration_url' in script
    assert 'os.environ["DATABASE_URL"] = audit_url' in script
    assert '"legal_release_authorized": False' in script
    assert '"scoring_release_authorized": False' in script


def test_neon_rehearsal_deletes_only_its_disposable_child():
    script = (ROOT / "scripts/rehearse_neon_staging_fresh_install.py").read_text(
        encoding="utf-8"
    )
    assert '"POST",' in script
    assert '"DELETE", f"{API_ROOT}/branches/{branch_id}"' in script
    assert 'PARENT_BRANCH_ID = "br-sweet-grass-bi0r2b5e"' in script
    assert 'EXPECTED_HEAD = "0151_first_annual_list_provenance"' in script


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


def test_neon_rehearsal_uses_fixed_in_process_migration_and_audit_calls():
    script = (ROOT / "scripts/rehearse_neon_staging_fresh_install.py").read_text(
        encoding="utf-8"
    )
    assert "alembic_command.upgrade(alembic_config, \"head\")" in script
    assert "_current_alembic_heads(owner_url)" in script
    assert "audit_rule_parity.main()" in script
    assert "subprocess" not in script



def test_neon_role_bootstrap_fails_closed_on_preexisting_superuser_roles():
    script = (ROOT / "scripts/rehearse_neon_staging_fresh_install.py").read_text(
        encoding="utf-8"
    )
    assert "AND rolsuper" in script
    assert "pre-existing SUPERUSER roles" in script
    assert script.index("pre-existing SUPERUSER roles") < script.index(
        "ALTER ROLE nlc_migration_owner"
    )
    assert '"audit_is_superuser": False' in script
    assert '"app_is_superuser": False' in script


def test_neon_fresh_install_checks_clean_target_before_creating_roles_or_migrating():
    script = (ROOT / "scripts/rehearse_neon_staging_fresh_install.py").read_text(
        encoding="utf-8"
    )
    assert script.index("_assert_empty_fresh_install_target(owner_url)") < script.index(
        "_bootstrap_roles(owner_url)"
    )
    assert script.index("_assert_empty_fresh_install_target(owner_url)") < script.index(
        "alembic_command.upgrade(alembic_config, \"head\")"
    )


def test_neon_rehearsal_provisions_login_capable_restricted_app_role():
    script = (ROOT / "scripts/rehearse_neon_staging_fresh_install.py").read_text(
        encoding="utf-8"
    )
    assert "CREATE ROLE nlc_app_role LOGIN" in script
    assert "ALTER ROLE nlc_app_role" in script
    assert "LOGIN NOCREATEDB NOCREATEROLE" in script
    assert "PASSWORD '{app_password}'" not in script
    assert "SELECT format('ALTER ROLE %I PASSWORD %L', $1, $2)" in script
    assert "await connection.execute(statement)" in script
    assert '"app_can_login": True' in script
    assert 'username="nlc_app_role"' in script
    assert 'report["app_identity"]' in script
    assert 'app_identity["login_role"] != "nlc_app_role"' in script
    assert "GRANT CONNECT ON DATABASE neondb TO nlc_app_role" in script


def test_neon_api_423_retry_honours_retry_after_and_uses_bounded_fallback():
    import runpy

    module = runpy.run_path(str(ROOT / "scripts/rehearse_neon_staging_fresh_install.py"))
    retry_after = module["_retry_after_seconds"]

    assert retry_after({"Retry-After": "12"}, 1) == 12.0
    assert retry_after({}, 2) == 10.0
    assert retry_after({}, 99) == 30.0
    script = (ROOT / "scripts/rehearse_neon_staging_fresh_install.py").read_text(
        encoding="utf-8"
    )
    assert "deadline = time.monotonic() + 300" in script
    assert "attempt == 8" in script
    assert "Neon API remained locked after bounded 423 retries." in script


def test_legacy_production_rehearsal_cannot_connect_to_obsolete_neon():
    script = (
        ROOT / "scripts/rehearse_production_0112_to_0128.py"
    ).read_text(encoding="utf-8")
    assert "LEGACY_REHEARSAL_DISABLED = True" in script
    assert "if LEGACY_REHEARSAL_DISABLED:" in script
    assert "must not connect" in script


def test_obsolete_neon_jobs_are_disabled_until_new_production_target_is_validated():
    ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    production = (ROOT / ".github/workflows/production-release.yml").read_text(encoding="utf-8")
    role_audit = (ROOT / ".github/workflows/neon-role-membership-audit.yml").read_text(encoding="utf-8")
    assert "neon-staging-fresh-install:" in ci
    assert "    if: false" in ci[ci.index("neon-staging-fresh-install:"):ci.index("  ", ci.index("neon-staging-fresh-install:") + 5)]
    assert "if: false" in production[production.index("  release:"):]
    assert "if: false" in role_audit[role_audit.index("  audit-role-memberships:"):]
