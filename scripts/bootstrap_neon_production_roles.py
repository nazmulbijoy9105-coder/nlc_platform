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
    # Random passwords are generated in memory and returned only to this
    # process. Neon connection_uri resolves them later for each role.
    asyncio.run(_bootstrap_roles(owner_url))
    print(
        "NLC least-privilege roles bootstrapped and verified on the selected "
        f"production branch {expected_branch}."
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"NLC PRODUCTION ROLE BOOTSTRAP FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise
