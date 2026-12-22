#!/usr/bin/env python3
"""Apply the reviewed NLC runtime-role attribute fence on one pinned Neon branch.

This script does not create roles, set credentials, grant memberships, or alter
ownership. Role creation and membership remain an out-of-band Neon-admin task.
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
