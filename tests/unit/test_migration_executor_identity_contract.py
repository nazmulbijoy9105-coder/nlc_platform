from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ALEMBIC_ENV = ROOT / "alembic" / "env.py"


def test_production_migrations_require_an_explicit_migration_url():
    source = ALEMBIC_ENV.read_text(encoding="utf-8")

    assert 'if is_production and not migration_url:' in source
    assert "MIGRATION_DATABASE_URL is required in production/Render" in source
    assert "DATABASE_URL fallback is disabled for migrations" in source


def test_production_migration_login_is_separate_from_owner_privileges():
    source = ALEMBIC_ENV.read_text(encoding="utf-8")

    assert 'session_user != "nlc_migration_user"' in source
    assert 'current_user not in {' in source
    assert '"nlc_migration_owner"' in source
    assert "rolcanlogin, rolsuper, rolcreatedb, rolcreaterole" in source
    assert "NOCREATEDB" in source
    assert "NOCREATEROLE" in source
    assert "NOBYPASSRLS" in source


def test_migration_owner_is_non_login_and_assumed_only_with_set_option():
    source = ALEMBIC_ENV.read_text(encoding="utf-8")

    assert "nlc_migration_owner" in source
    assert "rolcanlogin, rolsuper, rolcreatedb, rolcreaterole" in source
    assert "membership is None or tuple(membership) != (False, False, True)" in source
    assert "member_role.rolname = 'nlc_migrator'" in source
    assert "superuser privilege is not accepted" in source
    assert 'SET ROLE nlc_migration_owner' in source
    assert 'assumed_role != "nlc_migration_owner"' in source
    assert 'if current_user == session_user:' in source
    assert 'RESET ROLE' in source


def test_migration_preflight_requires_object_ownership_before_ddl():
    source = ALEMBIC_ENV.read_text(encoding="utf-8")

    assert "owns_rescue_audit_log" in source
    assert "owns_alembic_version" in source
    assert "ownership_gaps" in source
    assert "migration-managed " in source
    assert "relation, function and custom type" in source
    assert "missing_schema_create" in source
    assert "prepare_production_migration_role" in source
    assert "validate_production_migration_role" in source



def test_alembic_blocks_unreconciled_0042_evidence_before_any_ddl():
    source = ALEMBIC_ENV.read_text(encoding="utf-8")

    assert "def preflight_historical_evidence_schema" in source
    assert '"0042_dedup_key"' in source
    assert '"0043_reconcile_notification_dedup_key"' in source
    assert '"b10c91ac6860"' in source
    assert "Refusing Alembic execution before 0044_webhook_schema_reconcile" in source
    assert "await connection.run_sync(preflight_historical_evidence_schema)" in source



def test_migration_owner_cannot_reintroduce_default_runtime_delete_grants():
    source = ALEMBIC_ENV.read_text(encoding="utf-8")

    assert "FROM pg_default_acl AS d" in source
    assert "aclexplode(d.defaclacl)" in source
    assert "acl.privilege_type = 'DELETE'" in source
    assert "nlc_migration_owner has a global/public default DELETE grant" in source


def test_ci_migration_login_is_not_privileged_and_requires_set_only_owner_membership():
    source = ALEMBIC_ENV.read_text(encoding="utf-8")
    workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")

    assert "login_role = connection.execute(" in source
    assert "login_role is None or tuple(login_role) != (" in source
    assert "True, False, False, False, False, False, False" in source
    assert "CREATE ROLE nlc_migrator LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS;" in workflow
    assert "GRANT nlc_migration_owner TO nlc_migrator WITH ADMIN FALSE, INHERIT FALSE, SET TRUE" in workflow


def test_ordinary_test_database_sessions_use_restricted_app_identity():
    source = (ROOT / "tests" / "conftest.py").read_text(encoding="utf-8")

    assert 'TEST_DATABASE_APP_URL = os.environ.get(' in source
    assert '"APP_DATABASE_URL",' in source
    assert 'username == "nlc_app_role"' in source
    assert "create_async_engine(\n        TEST_DATABASE_APP_URL" in source
    assert "await set_admin_context(session)" in source
    assert "create_async_engine(\n        TEST_DATABASE_MIGRATION_URL" in source


def test_ci_uses_restricted_migration_user_without_making_login_database_owner():
    workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    tenant_workflow = (
        ROOT / ".github" / "workflows" / "tenant-isolation.yml"
    ).read_text(encoding="utf-8")
    conftest = (ROOT / "tests" / "conftest.py").read_text(encoding="utf-8")

    assert "CREATE ROLE nlc_migration_user LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE" in workflow
    assert "GRANT nlc_migration_owner TO nlc_migration_user WITH ADMIN FALSE, INHERIT FALSE, SET TRUE" in workflow
    assert "postgresql+asyncpg://nlc_migration_user@localhost:5432/nlc_test" in workflow
    assert 'assert _migration_url.username == "nlc_migration_user"' in conftest
    assert "ALTER DATABASE nlc_test OWNER TO nlc_migration_user" not in workflow
    assert "ALTER DATABASE nlc_test OWNER TO nlc_migration_user" not in tenant_workflow


def test_migration_executor_requires_pg16_set_membership_and_preserves_primary_error():
    source = ALEMBIC_ENV.read_text(encoding="utf-8")
    assert "server_version < 160000" in source
    assert "migration_error = exc" in source
    assert "if migration_error is None:" in source
    assert "await connection.execute(text(\"RESET ROLE\"))" in source
    assert "logger.exception(" in source
    assert "closing the NullPool connection resets its session state" not in source



def test_0084_guard_accepts_only_the_controlled_migration_login_or_disposable_owner():
    migration = (
        ROOT / "alembic" / "versions"
        / "0084_install_legal_rule_version_guard.py"
    ).read_text(encoding="utf-8")

    assert "migration_principal_is_trusted" in migration
    assert "session_user = 'nlc_migration_user'" in migration
    assert "current_user = 'nlc_migration_owner'" in migration
    assert "pg_has_role(session_user, 'nlc_migration_owner', 'SET')" in migration
    assert "pg_has_role(session_user, 'pg_database_owner', 'USAGE')" in migration
    assert "nlc_app_role must not own the database" in migration
