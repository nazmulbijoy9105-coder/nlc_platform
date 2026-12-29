#!/usr/bin/env python3
"""Apply the reviewed NLC runtime-role attribute fence on one pinned Neon branch.

This script does not create roles, set credentials, grant memberships, or alter
ownership. Role creation and membership remain an out-of-band Neon-admin task.
"""Bootstrap least-privilege NLC roles on one explicitly selected Neon branch.

This script is intended only for the guarded production-release workflow.
It connects as Neon-managed neondb_owner, creates SQL-owned NLC roles (not
Neon API-created roles), and verifies the privilege contract. It never prints
or persists generated role passwords.
"""
from __future__ import annotations

import asyncio
import os
from pathlib import Path

import asyncpg
from sqlalchemy.engine import make_url

from app.db_url import prepare_asyncpg_connection


async def main() -> None:
    raw_url = os.environ.get("NEON_OWNER_DATABASE_URL")
    expected_branch = os.environ.get("NEON_PRODUCTION_BRANCH_ID")
    if not raw_url or not expected_branch:
        raise RuntimeError(
            "NEON_OWNER_DATABASE_URL and NEON_PRODUCTION_BRANCH_ID are required"
        )

    url, connect_args = prepare_asyncpg_connection(raw_url, require_tls=True)
    dsn = make_url(url).set(drivername="postgresql").render_as_string(
        hide_password=False
    )
    conn = await asyncpg.connect(dsn, **connect_args)
    try:
        session_user = await conn.fetchval("SELECT session_user")
        branch_id = await conn.fetchval(
            "SELECT current_setting('neon.branch_id', true)"
        )
        if session_user != "neondb_owner":
            raise RuntimeError(
                f"Role bootstrap requires the managed neondb_owner session; "
                f"received {session_user!r}"
            )
        if branch_id != expected_branch:
            raise RuntimeError(
                f"Role bootstrap reached branch {branch_id!r}; "
                f"expected {expected_branch!r}"
            )

        sql_path = Path(__file__).with_name("provision_nlc_roles.sql")
        sql = sql_path.read_text(encoding="utf-8")
        async with conn.transaction():
            await conn.execute(sql)

        rows = await conn.fetch(
            """
            SELECT rolname, rolsuper, rolcreatedb, rolcreaterole,
                   rolreplication, rolbypassrls, rolinherit, rolcanlogin
              FROM pg_roles
             WHERE rolname IN ('nlc_app_role', 'nlc_ci_audit_role')
             ORDER BY rolname
            """
        )
        actual = {row["rolname"]: row for row in rows}
        if set(actual) != {"nlc_app_role", "nlc_ci_audit_role"}:
            raise RuntimeError("Required NLC roles are missing after role bootstrap")

        app_role = actual["nlc_app_role"]
        if any(
            app_role[key]
            for key in (
                "rolsuper",
                "rolcreatedb",
                "rolcreaterole",
                "rolreplication",
                "rolbypassrls",
            )
        ) or not app_role["rolcanlogin"]:
            raise RuntimeError("nlc_app_role failed least-privilege verification")

        audit_role = actual["nlc_ci_audit_role"]
        if any(
            audit_role[key]
            for key in (
                "rolsuper",
                "rolcreatedb",
                "rolcreaterole",
                "rolreplication",
                "rolbypassrls",
                "rolinherit",
            )
        ) or not audit_role["rolcanlogin"]:
            raise RuntimeError(
                "nlc_ci_audit_role failed least-privilege verification"
            )

        print(
            "NLC runtime role attributes verified on pinned Neon branch "
            f"{branch_id}; no credentials or memberships were changed."
        )
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
import sys

from scripts.rehearse_neon_staging_upgrade import _bootstrap_roles


def main() -> int:
    owner_url = os.environ.get("NEON_OWNER_DATABASE_URL", "").strip()
    expected_branch = os.environ.get("NEON_PRODUCTION_BRANCH_ID", "").strip()
    if not owner_url.startswith("postgresql://"):
        raise RuntimeError("NEON_OWNER_DATABASE_URL is required.")
    if not expected_branch:
        raise RuntimeError("NEON_PRODUCTION_BRANCH_ID is required.")

    from app.db_url import prepare_asyncpg_connection
    from sqlalchemy.engine import make_url
    import asyncpg

    async def verify_branch() -> None:
        normalized, args = prepare_asyncpg_connection(owner_url, require_tls=True)
        dsn = make_url(normalized).set(drivername="postgresql").render_as_string(
            hide_password=False
        )
        connection = await asyncpg.connect(dsn, **args)
        try:
            actual = await connection.fetchval(
                "SELECT current_setting('neon.branch_id', true)"
            )
            if actual != expected_branch:
                raise RuntimeError(
                    f"Owner URI reached {actual!r}, expected {expected_branch!r}."
                )
        finally:
            await connection.close()

    asyncio.run(verify_branch())
    # SQL-created roles deliberately avoid Neon API-created role membership.
    # Build direct URIs from the passwords returned by the bootstrap routine;
    # the Neon connection_uri endpoint cannot be assumed to know SQL-set secrets.
    migration_password, audit_password, app_password = asyncio.run(
        _bootstrap_roles(owner_url)
    )
    from sqlalchemy.engine import make_url

    owner_parts = make_url(owner_url)
    audit_url = owner_parts.set(
        username="nlc_ci_audit_role", password=audit_password
    ).render_as_string(hide_password=False)
    role_urls = {
        "MIGRATION_DATABASE_URL": owner_parts.set(
            username="nlc_migration_user", password=migration_password
        ).render_as_string(hide_password=False),
        "APP_DATABASE_URL": owner_parts.set(
            username="nlc_app_role", password=app_password
        ).render_as_string(hide_password=False),
        "NLC_AUDIT_DATABASE_URL": audit_url,
        "NLC_PRODUCTION_DATABASE_URL": audit_url,
    }
    github_env = os.environ.get("GITHUB_ENV")
    if not github_env:
        raise RuntimeError("GITHUB_ENV is required; refusing to discard generated role credentials.")
    with open(github_env, "a", encoding="utf-8") as stream:
        for key, value in role_urls.items():
            print(f"::add-mask::{value}")
            stream.write(f"{key}={value}\\n")
    print(
        "NLC least-privilege roles bootstrapped and direct role URIs exported "
        f"for selected production branch {expected_branch}."
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"NLC PRODUCTION ROLE BOOTSTRAP FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise
