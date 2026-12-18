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
    assert 'EXPECTED_HEAD = "0146_consolidated_deadline_provenance"' in script
    assert 'parent.get("default") is not False' in script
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
    assert 'EXPECTED_HEAD = "0146_consolidated_deadline_provenance"' in script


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



def test_credentialed_neon_pull_request_job_is_limited_to_trusted_integration_branch():
    workflow = (ROOT / ".github/workflows/neon-alembic-rehearsal.yml").read_text(
        encoding="utf-8"
    )
    assert "github.event_name == 'workflow_dispatch'" in workflow
    assert "github.event.pull_request.head.repo.full_name == github.repository" in workflow
    assert "github.event.pull_request.head.ref == 'integration/nlc-production-baseline-20261219'" in workflow




def test_persistent_schema_build_targets_only_the_isolated_nonproduction_branch():
    workflow = (ROOT / ".github/workflows/neon-persistent-schema-build.yml").read_text(
        encoding="utf-8"
    )
    assert "NEON_PROJECT_ID: winter-river-11333171" in workflow
    assert "NEON_PARENT_BRANCH_ID: br-sweet-grass-bi0r2b5e" in workflow
    assert "NEON_TARGET_BRANCH_ID: br-bitter-snow-biwv3hzg" in workflow
    assert "NEON_TARGET_ENDPOINT_ID: ep-damp-mud-bikd2y8y" in workflow
    assert "github.event_name == 'workflow_dispatch'" in workflow
    assert "github.event.pull_request.head.repo.full_name == github.repository" in workflow
    assert "github.event.pull_request.head.ref == 'integration/nlc-production-baseline-20261219'" in workflow




def test_dependency_audit_job_retains_report_without_neon_credentials():
    workflow = (ROOT / ".github/workflows/neon-alembic-rehearsal.yml").read_text(
        encoding="utf-8"
    )
    audit_job = workflow.split("  rehearse:", 1)[0]
    assert "  dependency-audit:" in audit_job
    assert "run: python scripts/check_security_closure.py" in audit_job
    assert "actions/upload-artifact@v4" in audit_job
    assert "artifacts/security/pip-audit-current.json" in audit_job
    assert "NEON_API_KEY" not in audit_job
