#!/usr/bin/env python3
"""Bootstrap least-privilege NLC roles on one explicitly selected Neon branch.

This script is intended only for the guarded production-release workflow.
It connects as Neon-managed neondb_owner, creates SQL-owned NLC roles (not
Neon API-created roles), and verifies the privilege contract. It never prints
or persists generated role passwords.
"""
from __future__ import annotations

import asyncio
import os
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
    async def _roles_already_provisioned() -> bool:
        """True iff all three runtime roles exist and already have a password."""
        from app.db_url import prepare_asyncpg_connection
        from sqlalchemy.engine import make_url
        import asyncpg

        normalized, args = prepare_asyncpg_connection(owner_url, require_tls=True)
        dsn = make_url(normalized).set(drivername="postgresql").render_as_string(
            hide_password=False
        )
        conn = await asyncpg.connect(dsn, **args)
        try:
            row = await conn.fetchrow(
                """
                SELECT count(*) AS total,
                       count(*) FILTER (WHERE a.rolpassword IS NOT NULL) AS with_password
                  FROM pg_roles r
                  LEFT JOIN pg_authid a ON a.oid = r.oid
                 WHERE r.rolname IN (
                     'nlc_migration_user', 'nlc_app_role', 'nlc_ci_audit_role'
                 )
                """
            )
            return int(row["total"]) == 3 and int(row["with_password"]) == 3
        finally:
            await conn.close()

    if (
        asyncio.run(_roles_already_provisioned())
        and os.environ.get("NLC_FORCE_PASSWORD_ROTATION") != "true"
    ):
        raise RuntimeError(
            "All three NLC roles already exist with passwords. "
            "Refusing to rotate them silently: Render's runtime env and the "
            "repository migration secret would keep the old, now-invalid passwords. "
            "Set NLC_FORCE_PASSWORD_ROTATION=true to rotate anyway and update "
            "every consumer in the same change."
        )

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
            stream.write(f"{key}={value}\n")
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
