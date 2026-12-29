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
    assert 'EXPECTED_HEAD = "0152_immutable_rjsc_filing_verification"' in script
    assert 'parent.get("default") is not False' in script
    assert 'os.environ.pop("DATABASE_URL", None)' in script
    assert 'os.environ["APP_DATABASE_URL"] = app_url' in script
    assert 'os.environ["MIGRATION_DATABASE_URL"] = migration_url' in script
    assert "_existing_rls_signing_secret" in script
    assert "persisted_rls_secret or secrets.token_hex(32)" in script
    assert 'verify_runtime_database_role()' in script
    assert 'verify_worker_runtime_security()' in script
    assert '"app_can_login": True' in script
    assert 'os.environ["DATABASE_URL"] = audit_url' in script
    assert '"legal_release_authorized": False' in script
    assert '"scoring_release_authorized": False' in script


def test_0144_to_0148_is_atomic_and_later_revisions_commit_individually():
    env = (ROOT / "alembic/env.py").read_text(encoding="utf-8")
    upgrade = (ROOT / "scripts/rehearse_neon_staging_upgrade.py").read_text(
        encoding="utf-8"
    )
    assert 'NLC_ATOMIC_MIGRATION_CHAIN' in env
    assert 'transaction_per_migration=not _atomic_release_migration_chain()' in env
    assert 'os.environ["NLC_ATOMIC_MIGRATION_CHAIN"] = "1"' in upgrade
    assert 'os.environ["NLC_ATOMIC_MIGRATION_CHAIN"] = "0"' in upgrade
    assert 'alembic_config, "0148_director_event_date_provenance"' in upgrade
    assert 'alembic_config, "head"' in upgrade
    assert "repeated_upgrade_heads" in upgrade


def test_neon_fresh_install_and_upgrade_reject_nonempty_parent_children():
    fresh = (ROOT / "scripts/rehearse_neon_staging_fresh_install.py").read_text(
        encoding="utf-8"
    )
    upgrade = (ROOT / "scripts/rehearse_neon_staging_upgrade.py").read_text(
        encoding="utf-8"
    )
    for script in (fresh, upgrade):
        assert "async def _assert_empty_public_schema" in script
        assert "to_regclass('public.alembic_version')" in script
        assert "relkind IN ('r', 'p', 'v', 'm', 'S', 'f')" in script
        assert "public_relations" in script
        assert "Fresh-install parent is not empty" in script
    assert "asyncio.run(_assert_empty_public_schema(owner_url))" in fresh
    assert "if not persistent_target:" in fresh
    assert "asyncio.run(_assert_empty_public_schema(owner_url))" in upgrade


def test_disposable_neon_branch_creation_recovers_lost_post_response():
    for path in (
        "scripts/rehearse_neon_staging_fresh_install.py",
        "scripts/rehearse_neon_staging_upgrade.py",
    ):
        script = (ROOT / path).read_text(encoding="utf-8")
        assert 'f"{API_ROOT}/branches?limit=100"' in script
        assert 'item.get("name") == branch_name' in script
        assert 'item.get("parent_id") == PARENT_BRANCH_ID' in script


def test_neon_rehearsal_deletes_only_its_disposable_child():
    script = (ROOT / "scripts/rehearse_neon_staging_fresh_install.py").read_text(
        encoding="utf-8"
    )
    assert '"POST",' in script
    assert '"DELETE", f"{API_ROOT}/branches/{branch_id}"' in script
    assert 'PARENT_BRANCH_ID = "br-sweet-grass-bi0r2b5e"' in script
    assert 'EXPECTED_HEAD = "0149_sync_canonical_rule_definitions"' in script


def test_neon_roles_are_sql_created_without_neon_superuser_membership():
    script = (ROOT / "scripts/rehearse_neon_staging_fresh_install.py").read_text(
        encoding="utf-8"
    )
    assert "SQL-created roles do not inherit Neon’s neon_superuser membership" in script
    # Do not attempt to revoke provider-managed Neon superuser membership.
    # Detect it and fail closed instead.
    assert "managed neon_superuser membership and cannot be safely revoked" in script
    assert "REVOKE nlc_migration_owner FROM nlc_migration_user" in script
    assert "REVOKE neon_superuser FROM nlc_migration_user" not in script
    assert "REVOKE neon_superuser FROM nlc_ci_audit_role" not in script
    assert "owner_has_neon_superuser" in script
    assert "pg_has_role('nlc_migration_user', 'neon_superuser', 'MEMBER')" in script
    assert 'migration_url = owner_parts.set(' in script
    assert 'audit_url = owner_parts.set(' in script
    assert 'f"{API_ROOT}/branches/{branch_id}/roles"' not in script


def test_neon_rehearsal_uses_fixed_in_process_migration_and_audit_calls():
    script = (ROOT / "scripts/rehearse_neon_staging_fresh_install.py").read_text(
        encoding="utf-8"
    )
    assert 'alembic_command.upgrade(alembic_config, "0144_revoke_audit_role_rls_helpers")' in script
    assert 'alembic_command.upgrade(alembic_config, "0148_director_event_date_provenance")' in script
    assert 'alembic_command.upgrade(alembic_config, "head")' in script
    assert "repeated_upgrade_heads" in script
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



def test_credentialed_neon_rehearsal_never_runs_on_pull_requests():
    workflow = (ROOT / ".github/workflows/neon-alembic-rehearsal.yml").read_text(
        encoding="utf-8"
    )
    assert "github.event_name == 'workflow_dispatch'" in workflow
    assert "github.event_name == 'push'" in workflow
    assert "github.event_name == 'pull_request'" not in workflow.split("jobs:", 1)[1]
    assert "github.ref == 'refs/heads/integration/nlc-production-baseline-20261219'" in workflow


def test_persistent_schema_writer_never_runs_on_pull_requests():
    workflow = (ROOT / ".github/workflows/neon-persistent-schema-build.yml").read_text(
        encoding="utf-8"
    )
    assert "github.event_name == 'workflow_dispatch'" in workflow
    assert "github.event_name == 'push'" in workflow
    assert "github.event_name == 'pull_request'" not in workflow.split("jobs:", 1)[1]
    assert "github.ref == 'refs/heads/integration/nlc-production-baseline-20261219'" in workflow




def test_persistent_schema_build_targets_only_the_isolated_nonproduction_branch():
    workflow = (ROOT / ".github/workflows/neon-persistent-schema-build.yml").read_text(
        encoding="utf-8"
    )
    assert "NEON_PROJECT_ID: winter-river-11333171" in workflow
    assert "NEON_PARENT_BRANCH_ID: br-sweet-grass-bi0r2b5e" in workflow
    assert "NEON_TARGET_BRANCH_ID: br-bitter-snow-biwv3hzg" in workflow
    assert "NEON_TARGET_ENDPOINT_ID: ep-damp-mud-bikd2y8y" in workflow
    assert "github.event_name == 'workflow_dispatch'" in workflow
    assert "github.event_name == 'push'" in workflow
    assert "github.event_name == 'pull_request'" not in workflow.split("jobs:", 1)[1]






def test_security_closure_workflow_retains_full_audit_report_without_secrets():
    workflow = (ROOT / ".github/workflows/security-closure-release-reminder.yml").read_text(
        encoding="utf-8"
    )
    assert "  pull_request:" in workflow
    assert "requirements.txt" in workflow
    assert "pip install -r requirements.txt" in workflow
    assert "pip install pip-audit" not in workflow
    assert "artifacts/security/pip-audit-current.json" in workflow
    assert "actions/upload-artifact@v4" in workflow
    assert "secrets." not in workflow



def test_fresh_and_upgrade_rehearsals_verify_real_app_login_and_worker_deadline_loader():
    fresh = (ROOT / "scripts/rehearse_neon_staging_fresh_install.py").read_text(encoding="utf-8")
    upgrade = (ROOT / "scripts/rehearse_neon_staging_upgrade.py").read_text(encoding="utf-8")
    worker = (ROOT / "app/worker/celery_app.py").read_text(encoding="utf-8")
    for script in (fresh, upgrade):
        assert 'username="nlc_app_role"' in script
        assert 'report["application_identity"]' in script
        assert 'report["api_runtime_role_verified"] = True' in script
        assert 'verify_worker_runtime_security()' in script
        assert 'report["worker_runtime"]' in script
        assert 'report["deadline_runtime_activation"]' in script
        assert 'NLC_RLS_HMAC_SECRET' in script
    assert 'active_definition_count' in worker
    assert 'NO_ACTIVE_APPROVED_DEFINITIONS' in worker
    assert 'load_deadline_registry(' in worker
