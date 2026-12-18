#!/usr/bin/env python3
"""Fresh-install NLC on a disposable child of the pinned nlc_platform2 staging branch.

The parent branch is read-only. All role bootstrap, extensions, migrations and
parity checks run on a temporary child that is deleted in the finally block.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import secrets
import sys
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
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
EXPECTED_HEAD = "0151_first_annual_list_provenance"
ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "artifacts" / "neon-staging-fresh-install-rehearsal.json"
API_ROOT = f"https://console.neon.tech/api/v2/projects/{PROJECT_ID}"


def _request(method: str, url: str, payload: dict | None = None) -> dict:
    token = os.environ.get("NEON_API_KEY", "").strip()
    if not token:
        raise RuntimeError("NEON_API_KEY is required; no Neon request was made.")
    body = json.dumps(payload).encode() if payload is not None else None
    deadline = time.monotonic() + 300
    for attempt in range(1, 9):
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
            return json.loads(raw.decode("utf-8")) if raw else {}
        except HTTPError as exc:
            if exc.code != 423:
                raise RuntimeError(
                    f"Neon API {method} request failed: HTTP {exc.code}"
                ) from exc
            delay = _retry_after_seconds(exc.headers, attempt)
            exc.close()
            remaining = deadline - time.monotonic()
            if attempt == 8 or delay >= remaining:
                raise RuntimeError(
                    "Neon API remained locked after bounded 423 retries."
                ) from exc
            time.sleep(delay)
        except (URLError, TimeoutError) as exc:
            raise RuntimeError(
                f"Neon API {method} request failed: {type(exc).__name__}"
            ) from exc
    raise RuntimeError("Neon API request exceeded its bounded retry window.")


def _retry_after_seconds(headers, attempt: int) -> float:
    """Honor Retry-After for Neon 423 locks, with a bounded fallback delay."""
    value = headers.get("Retry-After") if headers is not None else None
    if value:
        try:
            return max(0.0, float(value))
        except (TypeError, ValueError):
            try:
                retry_at = parsedate_to_datetime(value)
                if retry_at.tzinfo is None:
                    retry_at = retry_at.replace(tzinfo=timezone.utc)
                return max(
                    0.0,
                    (retry_at - datetime.now(timezone.utc)).total_seconds(),
                )
            except (TypeError, ValueError, OverflowError):
                pass
    return float(min(attempt * 5, 30))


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


async def _bootstrap_roles(owner_url: str) -> tuple[str, str, str]:
    # SQL-created roles do not inherit Neon’s neon_superuser membership. API-
    # created roles do, so do not use the Neon role-creation endpoint here.
    migration_password = secrets.token_hex(32)
    audit_password = secrets.token_hex(32)
    app_password = secrets.token_hex(32)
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
                    CREATE ROLE nlc_app_role LOGIN;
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
            """
            ALTER ROLE nlc_migration_owner
                NOLOGIN NOCREATEDB NOCREATEROLE
                NOINHERIT NOREPLICATION BYPASSRLS;
            ALTER ROLE nlc_app_role
                LOGIN NOCREATEDB NOCREATEROLE
                NOINHERIT NOREPLICATION NOBYPASSRLS;
            ALTER ROLE nlc_migration_user
                LOGIN NOCREATEDB NOCREATEROLE
                NOINHERIT NOREPLICATION NOBYPASSRLS;
            ALTER ROLE nlc_ci_audit_role
                LOGIN NOCREATEDB NOCREATEROLE
                NOINHERIT NOREPLICATION NOBYPASSRLS;
            REVOKE neon_superuser FROM nlc_migration_owner;
            REVOKE neon_superuser FROM nlc_migration_user;
            REVOKE neon_superuser FROM nlc_ci_audit_role;
            REVOKE neon_superuser FROM nlc_app_role;
            REVOKE nlc_migration_owner FROM nlc_migration_user;
            GRANT nlc_migration_owner TO nlc_migration_user
                WITH ADMIN FALSE, INHERIT FALSE, SET TRUE;
            GRANT CONNECT, CREATE ON DATABASE neondb TO nlc_migration_owner;
            GRANT CONNECT ON DATABASE neondb TO nlc_app_role;
            GRANT USAGE, CREATE ON SCHEMA public TO nlc_migration_owner;
            CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
            CREATE EXTENSION IF NOT EXISTS "pgcrypto";
            """
        )
        for role_name, password in (
            ("nlc_app_role", app_password),
            ("nlc_migration_user", migration_password),
            ("nlc_ci_audit_role", audit_password),
        ):
            # PostgreSQL's formatter safely quotes fixed role identifiers and secrets.
            statement = await connection.fetchval(
                "SELECT format('ALTER ROLE %I PASSWORD %L', $1, $2)",
                role_name,
                password,
            )
            await connection.execute(statement)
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
                (SELECT rolcanlogin FROM pg_roles
                  WHERE rolname = 'nlc_app_role') AS app_can_login,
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
            "app_can_login": True,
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
    return migration_password, audit_password, app_password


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


async def _assert_empty_fresh_install_target(url: str) -> None:
    """Refuse to call an inherited or partially migrated branch a fresh install."""
    dsn, args = _connect_args(url)
    connection = await asyncpg.connect(dsn, **args)
    try:
        state = await connection.fetchrow(
            """
            SELECT
                to_regclass('public.alembic_version') IS NOT NULL AS has_alembic_version,
                (
                    SELECT COUNT(*)
                      FROM information_schema.tables
                     WHERE table_schema = 'public'
                ) AS public_table_count,
                (
                    SELECT COUNT(*)
                      FROM pg_roles
                     WHERE rolname = ANY($1::text[])
                ) AS existing_nlc_role_count
            """,
            [
                "nlc_migration_owner",
                "nlc_app_role",
                "nlc_migration_user",
                "nlc_ci_audit_role",
            ],
        )
        if (
            state["has_alembic_version"]
            or state["public_table_count"] != 0
            or state["existing_nlc_role_count"] != 0
        ):
            raise RuntimeError(
                "Refusing fresh-install rehearsal on a non-empty Neon child branch: "
                f"alembic_version={state['has_alembic_version']}, "
                f"public_tables={state['public_table_count']}, "
                f"existing_nlc_roles={state['existing_nlc_role_count']}"
            )
    finally:
        await connection.close()


async def _check_database(url: str) -> dict:
    dsn, args = _connect_args(url)
    connection = await asyncpg.connect(dsn, **args)
    try:
        row = await connection.fetchrow(
            "SELECT current_user AS current_role, session_user AS login_role, "
            "current_setting('server_version_num')::int AS server_version, "
            "(SELECT rolsuper FROM pg_roles WHERE rolname = current_user) AS is_superuser, "
            "(SELECT rolbypassrls FROM pg_roles WHERE rolname = current_user) AS bypasses_rls, "
            "(SELECT rolcanlogin FROM pg_roles WHERE rolname = current_user) AS can_login"
        )
        return dict(row)
    finally:
        await connection.close()


def _write_report(report: dict) -> None:
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> None:
    expected_source_sha = os.environ.get("NLC_EXPECTED_SOURCE_SHA", "").strip().lower()
    workflow_source_sha = os.environ.get("GITHUB_SHA", "").strip().lower()
    if not re.fullmatch(r"[0-9a-f]{40}", expected_source_sha):
        raise RuntimeError("NLC_EXPECTED_SOURCE_SHA must pin the exact 40-character commit SHA.")
    if workflow_source_sha and workflow_source_sha != expected_source_sha:
        raise RuntimeError("NLC_EXPECTED_SOURCE_SHA does not match the GitHub workflow commit.")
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
        "source_commit_sha": expected_source_sha,
        "source_commit_sha_verified": True,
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
        asyncio.run(_assert_empty_fresh_install_target(owner_url))
        migration_password, audit_password, app_password = asyncio.run(_bootstrap_roles(owner_url))
        owner_parts = make_url(owner_url)
        migration_url = owner_parts.set(
            username="nlc_migration_user",
            password=migration_password,
        ).render_as_string(hide_password=False)
        audit_url = owner_parts.set(
            username="nlc_ci_audit_role",
            password=audit_password,
        ).render_as_string(hide_password=False)
        app_url = owner_parts.set(
            username="nlc_app_role",
            password=app_password,
        ).render_as_string(hide_password=False)
        report["migration_identity"] = asyncio.run(_check_database(migration_url))
        report["audit_identity"] = asyncio.run(_check_database(audit_url))
        report["app_identity"] = asyncio.run(_check_database(app_url))
        if report["migration_identity"]["login_role"] != "nlc_migration_user":
            raise RuntimeError("Migration URI did not authenticate as nlc_migration_user.")
        if report["audit_identity"]["login_role"] != "nlc_ci_audit_role":
            raise RuntimeError("Audit URI did not authenticate as nlc_ci_audit_role.")
        app_identity = report["app_identity"]
        if (
            app_identity["current_role"] != "nlc_app_role"
            or app_identity["login_role"] != "nlc_app_role"
            or app_identity["is_superuser"]
            or app_identity["bypasses_rls"]
            or not app_identity["can_login"]
        ):
            raise RuntimeError(
                f"APP_DATABASE_URL role contract failed: {app_identity!r}"
            )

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
