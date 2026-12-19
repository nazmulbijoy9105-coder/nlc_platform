#!/usr/bin/env python3
"""Apply and verify the NLC schema on the explicitly pinned empty Neon staging branch.

This runner never changes the Neon default branch or Render production service.
It deliberately leaves the runtime blocked when source-backed deadline rows are
absent; it does not seed invented legal sources, hashes, reviewer identities,
operative dates, or release approvals.
"""Fresh-install NLC on a disposable child of the pinned nlc_platform2 staging branch.

The parent branch is read-only. All role bootstrap, extensions, migrations and
parity checks run on a temporary child that is deleted in the finally block.
"""
from __future__ import annotations

import asyncio
import json
import os
import subprocess
from pathlib import Path
from datetime import date
from typing import Any

import asyncpg
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.db_url import prepare_asyncpg_connection

PROJECT_ID = os.environ["NLC_EXPECTED_NEON_PROJECT_ID"]
BRANCH_ID = os.environ["NLC_EXPECTED_NEON_BRANCH_ID"]
DEFAULT_BRANCH_ID = os.environ["NLC_DEFAULT_NEON_BRANCH_ID"]
DATABASE = "neondb"
EXPECTED_HEAD = "0136_director_event_date_provenance"
EXPECTED_RULE_COUNT = 85


def _connection_details(raw_url: str) -> tuple[str, dict[str, Any]]:
    url, connect_args = prepare_asyncpg_connection(raw_url, require_tls=True)
    dsn = make_url(url).set(drivername="postgresql").render_as_string(
        hide_password=False
    )
    return dsn, connect_args


async def _connect(raw_url: str) -> asyncpg.Connection:
    dsn, connect_args = _connection_details(raw_url)
    return await asyncpg.connect(dsn, **connect_args, timeout=20)


async def _identity(conn: asyncpg.Connection) -> dict[str, Any]:
    row = await conn.fetchrow(
        "SELECT session_user,current_user,current_database(),"
        "current_setting('neon.project_id',true) AS project_id,"
        "current_setting('neon.branch_id',true) AS branch_id"
    )
    return dict(row)


async def _assert_role_identity(raw_url: str, expected_role: str) -> asyncpg.Connection:
    conn = await _connect(raw_url)
    identity = await _identity(conn)
    if (
        identity["session_user"] != expected_role
        or identity["current_user"] != expected_role
        or identity["current_database"] != DATABASE
        or identity["project_id"] != PROJECT_ID
        or identity["branch_id"] != BRANCH_ID
    ):
        await conn.close()
        raise RuntimeError(
            f"Wrong Neon connection identity for {expected_role}: "
            f"{ {k: identity.get(k) for k in ('session_user','current_user','current_database','project_id','branch_id')} }"
        )
    return conn


def _run(command: list[str]) -> str:
    result = subprocess.run(
        command,
        check=True,
        capture_output=True,
        text=True,
        env=os.environ.copy(),
    )
    return (result.stdout + result.stderr).strip()


async def _verify_database() -> dict[str, Any]:
    migration_url = os.environ["MIGRATION_DATABASE_URL"]
    app_url = os.environ["APP_DATABASE_URL"]
    audit_url = os.environ["NLC_AUDIT_DATABASE_URL"]

    migration = await _assert_role_identity(migration_url, "nlc_migration_user")
    version_table = await migration.fetchval("SELECT to_regclass('public.alembic_version')")
    preexisting_tables = await migration.fetchval(
        "SELECT count(*) FROM information_schema.tables "
        "WHERE table_schema='public' AND table_type='BASE TABLE'"
    )
    if version_table is not None or preexisting_tables != 0:
        await migration.close()
        raise RuntimeError(
            "The selected Neon staging branch is not an empty fresh-install target: "
            f"alembic_version={version_table!r}, public_base_tables={preexisting_tables}."
        )
    app = await _assert_role_identity(app_url, "nlc_app_role")
    audit = await _assert_role_identity(audit_url, "nlc_ci_audit_role")
    try:
        # The migration login may SET ROLE to the non-login owner, but it has
        # no inherited DDL privileges and never bypasses RLS itself.
        await migration.execute("SET ROLE nlc_migration_owner")
        migration_role = await migration.fetchrow(
            """
            SELECT session_user,current_user,
                   (SELECT rolcanlogin FROM pg_roles WHERE rolname=current_user) AS owner_can_login,
                   (SELECT rolsuper FROM pg_roles WHERE rolname=current_user) AS owner_super,
                   (SELECT rolbypassrls FROM pg_roles WHERE rolname=current_user) AS owner_bypassrls,
                   has_database_privilege(current_user,current_database(),'CREATE') AS db_create,
                   has_schema_privilege(current_user,'public','CREATE') AS public_create
            """
        )
        if tuple(migration_role) != (
            "nlc_migration_user", "nlc_migration_owner", False, False, True, True, True
        ):
            raise RuntimeError(f"Migration owner role contract failed: {dict(migration_role)!r}")

        roles = await migration.fetch(
            """
            SELECT rolname,rolcanlogin,rolsuper,rolcreatedb,rolcreaterole,
                   rolinherit,rolbypassrls
              FROM pg_roles
             WHERE rolname IN ('nlc_app_role','nlc_migration_user',
                               'nlc_migration_owner','nlc_ci_audit_role')
             ORDER BY rolname
            """
        )
        role_map = {row["rolname"]: dict(row) for row in roles}
        expected_roles = {
            "nlc_app_role": (True, False, False, False, False, False),
            "nlc_migration_user": (True, False, False, False, False, False),
            "nlc_migration_owner": (False, False, False, False, False, True),
            "nlc_ci_audit_role": (True, False, False, False, False, False),
        }
        for role, expected in expected_roles.items():
            actual = role_map.get(role)
            if actual is None or tuple(actual[key] for key in (
                "rolcanlogin","rolsuper","rolcreatedb","rolcreaterole",
                "rolinherit","rolbypassrls"
            )) != expected:
                raise RuntimeError(f"Role attribute contract failed for {role}: {actual!r}")

        membership = await migration.fetchrow(
            """
            SELECT m.admin_option,m.inherit_option,m.set_option
              FROM pg_auth_members m
              JOIN pg_roles member ON member.oid=m.member
              JOIN pg_roles granted ON granted.oid=m.roleid
             WHERE member.rolname='nlc_migration_user'
               AND granted.rolname='nlc_migration_owner'
            """
        )
        if membership is None or tuple(membership) != (False, False, True):
            raise RuntimeError("Migration-user membership is not SET-only.")

        app_security = await app.fetchrow(
            """
            SELECT (SELECT rolbypassrls FROM pg_roles WHERE rolname=current_user) AS bypassrls,
                   has_schema_privilege(current_user,'public','CREATE') AS public_create,
                   has_table_privilege(current_user,'public.alembic_version','SELECT') AS alembic_select,
                   has_table_privilege(current_user,'public.alembic_version','INSERT') AS alembic_insert,
                   has_table_privilege(current_user,'public.alembic_version','UPDATE') AS alembic_update,
                   has_table_privilege(current_user,'public.alembic_version','DELETE') AS alembic_delete
            """
        )
        if tuple(app_security) != (False, False, False, False, False, False):
            raise RuntimeError(f"Application role privilege contract failed: {dict(app_security)!r}")

        audit_security = await audit.fetchrow(
            """
            SELECT has_schema_privilege(current_user,'audit','USAGE') AS audit_usage,
                   has_schema_privilege(current_user,'audit','CREATE') AS audit_create,
                   has_table_privilege(current_user,'audit.legal_rule_registry_inventory','SELECT') AS audit_select,
                   has_table_privilege(current_user,'audit.legal_rule_registry_inventory','INSERT') AS audit_insert,
                   has_table_privilege(current_user,'audit.legal_rule_registry_inventory','UPDATE') AS audit_update,
                   has_table_privilege(current_user,'audit.legal_rule_registry_inventory','DELETE') AS audit_delete
            """
        )
        if tuple(audit_security) != (True, False, True, False, False, False):
            raise RuntimeError(f"Read-only audit role contract failed: {dict(audit_security)!r}")

        rls_rows = await migration.fetch(
            """
            SELECT c.relname,c.relrowsecurity,c.relforcerowsecurity
              FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
             WHERE n.nspname='public'
               AND c.relname IN ('companies','directors','compliance_evaluation_runs',
                                 'compliance_score_history')
             ORDER BY c.relname
            """
        )
        rls = {row["relname"]: (row["relrowsecurity"], row["relforcerowsecurity"]) for row in rls_rows}
        required_rls = {"companies","directors","compliance_evaluation_runs","compliance_score_history"}
        if set(rls) != required_rls or any(value != (True, True) for value in rls.values()):
            raise RuntimeError(f"Tenant RLS/FORCE contract failed: {rls!r}")

        version = await migration.fetchval("SELECT version_num FROM public.alembic_version")
        if version != EXPECTED_HEAD:
            raise RuntimeError(f"Alembic head mismatch: expected {EXPECTED_HEAD}, found {version!r}")

        rule_ids = await migration.fetch("SELECT rule_id FROM public.legal_rules ORDER BY rule_id")
        database_rule_ids = {row["rule_id"] for row in rule_ids}
        from canonical_architecture.statutory_rules import STATUTORY_RULE_REGISTRY
        from canonical_architecture.rjsc_scope import (
            RJSC_DEADLINE_RULE_IDS,
            RJSC_IN_SCOPE_RULE_IDS,
            RJSC_OUT_OF_SCOPE_RULE_IDS,
            RJSC_PARTIAL_RULE_IDS,
            assert_rjsc_scope_parity,
        )
        assert_rjsc_scope_parity(STATUTORY_RULE_REGISTRY)
        if database_rule_ids != set(STATUTORY_RULE_REGISTRY):
            raise RuntimeError(
                "Database/catalogue rule identity parity failed: "
                f"db={len(database_rule_ids)} source={len(STATUTORY_RULE_REGISTRY)}"
            )

        counts = await migration.fetchrow(
            """
            SELECT
              (SELECT count(*) FROM public.legal_rules) AS legal_rules,
              (SELECT count(*) FROM public.legal_sources) AS legal_sources,
              (SELECT count(*) FROM public.legal_rule_source_mappings) AS source_mappings,
              (SELECT count(*) FROM public.legal_deadline_definitions) AS deadline_definitions,
              (SELECT count(*) FROM public.compliance_evaluation_runs) AS evaluation_runs,
              (SELECT count(*) FROM public.compliance_score_history) AS score_history
            """
        )
        if counts["legal_rules"] != EXPECTED_RULE_COUNT:
            raise RuntimeError(
                f"Expected {EXPECTED_RULE_COUNT} seeded legal rules, found {counts['legal_rules']}"
            )

        # The application must not be considered ready while source-linked
        # deadline rows are absent. Verify the actual startup repository path
        # rejects this empty dependency chain instead of applying defaults.
        from app.rule_engine.deadline_repository import load_deadline_registry
        from app.db_url import prepare_asyncpg_connection
        app_async_url, app_connect_args = prepare_asyncpg_connection(app_url, require_tls=True)
        app_engine = create_async_engine(app_async_url, connect_args=app_connect_args, pool_pre_ping=True)
        startup_blocked_reason = None
        try:
            async with app_engine.connect() as connection:
                async with AsyncSession(bind=connection, expire_on_commit=False) as session:
                    try:
                        await load_deadline_registry(session, as_of=date(2026, 12, 12))
                    except RuntimeError as exc:
                        startup_blocked_reason = str(exc)
        finally:
            await app_engine.dispose()
        if counts["deadline_definitions"] == 0 and not startup_blocked_reason:
            raise RuntimeError("Expected missing source-backed deadline rows to block runtime startup.")

        from app.rule_engine import engine as engine_module
        if (
            engine_module.LEGAL_SCORE_RELEASED
            or engine_module.LEGAL_RELEASE_AUTHORIZED
            or engine_module.SCORING_RELEASE_AUTHORIZED
            or engine_module.VERIFIED_RULE_IDS
            or engine_module.legal_score_is_released()
        ):
            raise RuntimeError("Legal/scoring release gate unexpectedly opened on staging.")

        return {
            "database": DATABASE,
            "project_id": PROJECT_ID,
            "branch_id": BRANCH_ID,
            "alembic_head": version,
            "rule_ids": len(database_rule_ids),
            "scope_counts": {
                "in_scope_rjsc": len(RJSC_IN_SCOPE_RULE_IDS),
                "partial": len(RJSC_PARTIAL_RULE_IDS),
                "out_of_scope_disabled": len(RJSC_OUT_OF_SCOPE_RULE_IDS),
                "deadline_candidates": len(RJSC_DEADLINE_RULE_IDS),
            },
            "data_counts": dict(counts),
            "rls_force": rls,
            "migration_owner_contract": dict(migration_role),
            "app_role_contract": dict(app_security),
            "audit_role_contract": dict(audit_security),
            "deadline_runtime_startup_blocked": bool(startup_blocked_reason),
            "deadline_runtime_block_reason": startup_blocked_reason,
            "legal_score_released": False,
            "legal_release_authorized": False,
            "scoring_release_authorized": False,
            "status": "SCHEMA_MIGRATED_FAIL_CLOSED_NO_LEGAL_DEADLINE_DATA",
        }
    finally:
        await migration.execute("RESET ROLE")
        await migration.close()
        await app.close()
        await audit.close()


def main() -> None:
    os.environ["ENVIRONMENT"] = "production"
    migration_url = os.environ.get("MIGRATION_DATABASE_URL", "").strip()
    if not migration_url:
        raise RuntimeError("MIGRATION_DATABASE_URL is required; no DATABASE_URL fallback.")
    if BRANCH_ID == DEFAULT_BRANCH_ID:
        raise RuntimeError("Refusing to migrate the Neon default branch.")
    if not os.environ.get("NLC_EXPECTED_SOURCE_SHA"):
        raise RuntimeError("NLC_EXPECTED_SOURCE_SHA is required for an auditable staging run.")
    if "-pooler." in migration_url.lower():
        raise RuntimeError("A direct Neon migration connection is required.")
    for key in ("APP_DATABASE_URL", "NLC_AUDIT_DATABASE_URL"):
        if "-pooler." in os.environ.get(key, "").lower():
            raise RuntimeError(f"A direct Neon connection is required for {key}.")
    print(json.dumps({
        "phase": "preflight",
        "expected_project_id": PROJECT_ID,
        "expected_branch_id": BRANCH_ID,
        "default_branch_id": DEFAULT_BRANCH_ID,
        "expected_source_sha": os.environ.get("NLC_EXPECTED_SOURCE_SHA"),
    }, sort_keys=True))
    print(_run([
        "python", "-m", "pytest", "-q",
        "tests/unit/test_deadline_engine.py",
        "tests/unit/test_outcome_status.py",
        "tests/unit/test_engine_determinism_and_incomplete_facts.py",
        "tests/unit/test_director_event_date_provenance.py",
        "tests/unit/test_legal_score_release_gate.py",
        "tests/unit/test_evaluation_integrity.py",
        "tests/unit/test_alembic_production_migration_role.py",
        "tests/unit/test_migration_0130_inc001_quarantine_parity_view.py",
    ]))
    print(_run(["alembic", "upgrade", "head"]))
    print(_run(["alembic", "check"]))
    report = asyncio.run(_verify_database())
    report["source_sha"] = os.environ.get("NLC_EXPECTED_SOURCE_SHA")
    report_json = json.dumps(report, sort_keys=True, default=str)
    report_path = os.environ.get("NLC_REPORT_PATH")
    if report_path:
        path = Path(report_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(report_json + "\\n", encoding="utf-8")
    print(report_json)


if __name__ == "__main__":
    main()
import secrets
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from alembic import command as alembic_command
from alembic.config import Config
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import asyncpg
from sqlalchemy.engine import make_url

from app.db_url import prepare_asyncpg_connection
from tools import audit_rule_parity

PROJECT_ID = "winter-river-11333171"
PARENT_BRANCH_ID = "br-sweet-grass-bi0r2b5e"
PARENT_BRANCH_NAME = "nlc-staging"
EXPECTED_HEAD = "0144_revoke_audit_role_rls_helpers"
ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "artifacts" / "neon-staging-fresh-install-rehearsal.json"
API_ROOT = f"https://console.neon.tech/api/v2/projects/{PROJECT_ID}"


def _request(method: str, url: str, payload: dict | None = None) -> dict:
    token = os.environ.get("NEON_API_KEY", "").strip()
    if not token:
        raise RuntimeError("NEON_API_KEY is required; no Neon request was made.")
    body = json.dumps(payload).encode() if payload is not None else None
    request = Request(
        url,
        data=body,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
    )
    try:
        with urlopen(request, timeout=45) as response:
            raw = response.read()
    except (HTTPError, URLError, TimeoutError) as exc:
        raise RuntimeError(f"Neon API {method} request failed: {type(exc).__name__}") from exc
    return json.loads(raw.decode("utf-8")) if raw else {}


def _connection_uri(branch_id: str, endpoint_id: str, role_name: str) -> str:
    query = urlencode({
        "branch_id": branch_id,
        "endpoint_id": endpoint_id,
        "database_name": "neondb",
        "role_name": role_name,
        "pooled": "false",
    })
    result = _request("GET", f"{API_ROOT}/connection_uri?{query}")
    uri = str(result.get("uri") or "")
    if not uri.startswith("postgresql://"):
        raise RuntimeError(f"Neon did not return a PostgreSQL URI for role {role_name}.")
    return uri


def _connect_args(raw: str) -> tuple[str, dict]:
    normalized, args = prepare_asyncpg_connection(raw, require_tls=True)
    dsn = make_url(normalized).set(drivername="postgresql").render_as_string(
        hide_password=False
    )
    return dsn, args


async def _bootstrap_roles(owner_url: str) -> tuple[str, str]:
    # SQL-created roles do not inherit Neon’s neon_superuser membership. API-
    # created roles do, so do not use the Neon role-creation endpoint here.
    migration_password = secrets.token_hex(32)
    audit_password = secrets.token_hex(32)
    dsn, args = _connect_args(owner_url)
    connection = await asyncpg.connect(dsn, **args)
    try:
        await connection.execute(
            """
            DO $roles$
            BEGIN
                IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'nlc_migration_owner') THEN
                    CREATE ROLE nlc_migration_owner NOLOGIN;
                END IF;
                IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'nlc_app_role') THEN
                    CREATE ROLE nlc_app_role NOLOGIN;
                END IF;
                IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'nlc_migration_user') THEN
                    CREATE ROLE nlc_migration_user LOGIN;
                END IF;
                IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'nlc_ci_audit_role') THEN
                    CREATE ROLE nlc_ci_audit_role LOGIN;
                END IF;
            END
            $roles$;
            """
        )
        # Neon does not permit a managed non-superuser to change a role's
        # SUPERUSER attribute. New SQL-created roles default to NOSUPERUSER;
        # existing privileged roles must fail closed before any role mutation.
        privileged_roles = await connection.fetch(
            """
            SELECT rolname
              FROM pg_roles
             WHERE rolname IN (
                 'nlc_migration_owner', 'nlc_app_role',
                 'nlc_migration_user', 'nlc_ci_audit_role'
             ) AND rolsuper
             ORDER BY rolname
            """
        )
        if privileged_roles:
            names = [str(row["rolname"]) for row in privileged_roles]
            raise RuntimeError(
                "Refusing Neon role bootstrap: pre-existing SUPERUSER roles "
                f"cannot be safely demoted by this managed connection: {names!r}"
            )
        await connection.execute(
            f"""
            ALTER ROLE nlc_migration_owner
                NOLOGIN NOCREATEDB NOCREATEROLE
                NOINHERIT NOREPLICATION BYPASSRLS;
            ALTER ROLE nlc_app_role
                NOLOGIN NOCREATEDB NOCREATEROLE
                NOINHERIT NOREPLICATION NOBYPASSRLS;
            ALTER ROLE nlc_migration_user
                LOGIN NOCREATEDB NOCREATEROLE
                NOINHERIT NOREPLICATION NOBYPASSRLS
                PASSWORD '{migration_password}';
            ALTER ROLE nlc_ci_audit_role
                LOGIN NOCREATEDB NOCREATEROLE
                NOINHERIT NOREPLICATION NOBYPASSRLS
                PASSWORD '{audit_password}';
            REVOKE neon_superuser FROM nlc_migration_owner;
            REVOKE neon_superuser FROM nlc_migration_user;
            REVOKE neon_superuser FROM nlc_ci_audit_role;
            REVOKE neon_superuser FROM nlc_app_role;
            REVOKE nlc_migration_owner FROM nlc_migration_user;
            GRANT nlc_migration_owner TO nlc_migration_user
                WITH ADMIN FALSE, INHERIT FALSE, SET TRUE;
            GRANT CONNECT, CREATE ON DATABASE neondb TO nlc_migration_owner;
            GRANT USAGE, CREATE ON SCHEMA public TO nlc_migration_owner;
            CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
            CREATE EXTENSION IF NOT EXISTS "pgcrypto";
            """
        )
        identity = await connection.fetchrow(
            """
            SELECT
                (SELECT rolsuper OR rolbypassrls FROM pg_roles
                  WHERE rolname = 'nlc_migration_user') AS migration_login_privileged,
                pg_has_role('nlc_migration_user', 'neon_superuser', 'MEMBER')
                    AS migration_has_neon_superuser,
                (SELECT rolbypassrls FROM pg_roles
                  WHERE rolname = 'nlc_migration_owner') AS owner_bypasses_rls,
                (SELECT rolsuper FROM pg_roles
                  WHERE rolname = 'nlc_migration_owner') AS owner_is_superuser,
                pg_has_role('nlc_migration_owner', 'neon_superuser', 'MEMBER')
                    AS owner_has_neon_superuser,
                (SELECT rolcanlogin FROM pg_roles
                  WHERE rolname = 'nlc_migration_owner') AS owner_can_login,
                (SELECT rolsuper FROM pg_roles
                  WHERE rolname = 'nlc_ci_audit_role') AS audit_is_superuser,
                (SELECT rolbypassrls FROM pg_roles
                  WHERE rolname = 'nlc_ci_audit_role') AS audit_bypasses_rls,
                pg_has_role('nlc_ci_audit_role', 'neon_superuser', 'MEMBER')
                    AS audit_has_neon_superuser,
                (SELECT rolsuper FROM pg_roles
                  WHERE rolname = 'nlc_app_role') AS app_is_superuser,
                (SELECT rolbypassrls FROM pg_roles
                  WHERE rolname = 'nlc_app_role') AS app_bypasses_rls,
                pg_has_role('nlc_app_role', 'neon_superuser', 'MEMBER')
                    AS app_has_neon_superuser
            """
        )
        actual = dict(identity)
        expected = {
            "migration_login_privileged": False,
            "migration_has_neon_superuser": False,
            "owner_bypasses_rls": True,
            "owner_is_superuser": False,
            "owner_has_neon_superuser": False,
            "owner_can_login": False,
            "audit_is_superuser": False,
            "audit_bypasses_rls": False,
            "audit_has_neon_superuser": False,
            "app_is_superuser": False,
            "app_bypasses_rls": False,
            "app_has_neon_superuser": False,
        }
        if actual != expected:
            raise RuntimeError(f"Neon role bootstrap contract mismatch: {actual!r}")
        membership = await connection.fetchrow(
            """
            SELECT admin_option, inherit_option, set_option
              FROM pg_auth_members
             WHERE roleid = (SELECT oid FROM pg_roles WHERE rolname = 'nlc_migration_owner')
               AND member = (SELECT oid FROM pg_roles WHERE rolname = 'nlc_migration_user')
            """
        )
        if membership is None or tuple(membership) != (False, False, True):
            raise RuntimeError("Neon migration role membership is not SET-only.")
    finally:
        await connection.close()
    return migration_password, audit_password


async def _current_alembic_heads(owner_url: str) -> list[str]:
    dsn, args = _connect_args(owner_url)
    connection = await asyncpg.connect(dsn, **args)
    try:
        rows = await connection.fetch(
            "SELECT version_num FROM public.alembic_version ORDER BY version_num"
        )
        return [str(row["version_num"]) for row in rows]
    finally:
        await connection.close()


async def _check_database(url: str) -> dict:
    dsn, args = _connect_args(url)
    connection = await asyncpg.connect(dsn, **args)
    try:
        row = await connection.fetchrow(
            "SELECT current_user AS current_role, session_user AS login_role, "
            "current_setting('server_version_num')::int AS server_version"
        )
        return dict(row)
    finally:
        await connection.close()


def _write_report(report: dict) -> None:
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> None:
    if os.environ.get("NEON_PROJECT_ID") != PROJECT_ID:
        raise RuntimeError("NEON_PROJECT_ID does not match the pinned nlc_platform2 project.")
    if os.environ.get("NEON_PARENT_BRANCH_ID") != PARENT_BRANCH_ID:
        raise RuntimeError("NEON_PARENT_BRANCH_ID does not match the pinned nlc-staging branch.")

    parent = _request("GET", f"{API_ROOT}/branches/{PARENT_BRANCH_ID}").get("branch", {})
    if (
        parent.get("id") != PARENT_BRANCH_ID
        or parent.get("name") != PARENT_BRANCH_NAME
        or parent.get("default") is not False
    ):
        raise RuntimeError("Refusing rehearsal: Neon parent is not the pinned non-default nlc-staging branch.")

    run_tag = os.environ.get("GITHUB_RUN_ID") or str(int(time.time()))
    branch_name = f"nlc-fresh-install-{run_tag}-{secrets.token_hex(3)}"
    created = _request(
        "POST",
        f"{API_ROOT}/branches",
        {
            "branch": {"name": branch_name, "parent_id": PARENT_BRANCH_ID},
            "endpoints": [{"type": "read_write"}],
        },
    )
    branch_id = str((created.get("branch") or {}).get("id") or "")
    endpoints = created.get("endpoints") or []
    endpoint_id = str(endpoints[0].get("id") or "") if endpoints else ""
    report = {
        "status": "RUNNING",
        "project_id": PROJECT_ID,
        "parent_branch_id": PARENT_BRANCH_ID,
        "parent_branch_name": PARENT_BRANCH_NAME,
        "temporary_branch_id": branch_id or None,
        "temporary_branch_name": branch_name,
        "expected_alembic_head": EXPECTED_HEAD,
        "legal_release_authorized": False,
        "scoring_release_authorized": False,
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    try:
        if not branch_id or not endpoint_id:
            raise RuntimeError("Neon did not return a disposable branch and read-write endpoint.")
        ready = False
        for _ in range(40):
            state = _request("GET", f"{API_ROOT}/branches/{branch_id}").get("branch", {})
            if state.get("current_state") == "ready":
                ready = True
                break
            time.sleep(3)
        if not ready:
            raise RuntimeError("Disposable Neon child branch did not become ready.")

        owner_url = _connection_uri(branch_id, endpoint_id, "neondb_owner")
        migration_password, audit_password = asyncio.run(_bootstrap_roles(owner_url))
        owner_parts = make_url(owner_url)
        migration_url = owner_parts.set(
            username="nlc_migration_user",
            password=migration_password,
        ).render_as_string(hide_password=False)
        audit_url = owner_parts.set(
            username="nlc_ci_audit_role",
            password=audit_password,
        ).render_as_string(hide_password=False)
        report["migration_identity"] = asyncio.run(_check_database(migration_url))
        report["audit_identity"] = asyncio.run(_check_database(audit_url))
        if report["migration_identity"]["login_role"] != "nlc_migration_user":
            raise RuntimeError("Migration URI did not authenticate as nlc_migration_user.")
        if report["audit_identity"]["login_role"] != "nlc_ci_audit_role":
            raise RuntimeError("Audit URI did not authenticate as nlc_ci_audit_role.")

        previous_env = {
            key: os.environ.get(key)
            for key in ("DATABASE_URL", "APP_DATABASE_URL", "MIGRATION_DATABASE_URL", "ENVIRONMENT")
        }
        previous_argv = sys.argv[:]
        previous_cwd = Path.cwd()
        try:
            os.environ.pop("DATABASE_URL", None)
            os.environ.pop("APP_DATABASE_URL", None)
            os.environ["MIGRATION_DATABASE_URL"] = migration_url
            os.environ["ENVIRONMENT"] = "production"
            os.chdir(ROOT)
            alembic_config = Config(str(ROOT / "alembic.ini"))
            alembic_command.upgrade(alembic_config, "head")
            current_heads = asyncio.run(_current_alembic_heads(owner_url))
            report["alembic_heads"] = current_heads
            if current_heads != [EXPECTED_HEAD]:
                raise RuntimeError(
                    f"Fresh Neon install reached {current_heads!r}, expected only {EXPECTED_HEAD}."
                )

            os.environ["DATABASE_URL"] = audit_url
            sys.argv = [
                "audit_rule_parity.py",
                "--no-api",
                "--report-json",
                "artifacts/neon-staging-rule-parity.json",
            ]
            audit_exit_code = audit_rule_parity.main()
            if audit_exit_code != 0:
                raise RuntimeError(
                    f"Read-only Neon rule parity audit failed with exit code {audit_exit_code}."
                )
        finally:
            os.chdir(previous_cwd)
            sys.argv = previous_argv
            for key, value in previous_env.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
        report_path = ROOT / "artifacts" / "neon-staging-rule-parity.json"
        report["rule_parity_report"] = str(report_path.relative_to(ROOT))
        report["status"] = "PASS"
    except Exception as exc:
        report["status"] = "FAIL"
        report["error_type"] = type(exc).__name__
        raise
    finally:
        report["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
        cleanup_error = None
        try:
            if branch_id:
                _request("DELETE", f"{API_ROOT}/branches/{branch_id}")
                report["temporary_branch_deleted"] = True
        except Exception as cleanup_exc:
            report["temporary_branch_deleted"] = False
            report["cleanup_error"] = type(cleanup_exc).__name__
            report["status"] = "FAIL"
            cleanup_error = cleanup_exc
        _write_report(report)
        if cleanup_error is not None:
            raise RuntimeError(
                "Temporary Neon child cleanup failed; inspect the recorded branch ID."
            ) from cleanup_error


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"NEON STAGING REHEARSAL FAILED: {exc}", file=sys.stderr)
        raise
