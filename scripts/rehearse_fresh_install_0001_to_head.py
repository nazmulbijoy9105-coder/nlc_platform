#!/usr/bin/env python3
"""Fresh-install the complete NLC schema on a disposable Neon child branch.

This is deliberately separate from the production-derived 0112 restore rehearsal:
it proves an empty PostgreSQL database can migrate from the real Alembic base to
the exact repository head, with the production role boundaries and legal gates.
It never connects to or mutates the Neon default/production branch.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import asyncpg
from sqlalchemy.engine import make_url

from app.db_url import prepare_asyncpg_connection

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "artifacts" / "fresh-install-neon-rehearsal.json"
EXPECTED_HEAD = "0133_qualified_legal_reviewer_registry"
EXPECTED_RULES = 85


def _dsn(raw: str) -> tuple[str, dict]:
    normalized, connect_args = prepare_asyncpg_connection(raw, require_tls=True)
    dsn = make_url(normalized).set(drivername="postgresql").render_as_string(
        hide_password=False
    )
    return dsn, connect_args


async def _connect(raw: str, expected_role: str, expected_project: str, expected_branch: str):
    if not raw:
        raise RuntimeError(f"Missing connection URL for {expected_role}")
    dsn, args = _dsn(raw)
    conn = await asyncpg.connect(dsn, **args)
    try:
        row = await conn.fetchrow(
            """
            SELECT session_user, current_user, current_database(),
                   current_setting('neon.project_id', true) AS project_id,
                   current_setting('neon.branch_id', true) AS branch_id
            """
        )
        if (
            row["session_user"] != expected_role
            or row["current_user"] != expected_role
            or row["current_database"] != "neondb"
            or row["project_id"] != expected_project
            or row["branch_id"] != expected_branch
        ):
            raise RuntimeError(
                f"Connection identity/target mismatch for {expected_role}: {dict(row)!r}"
            )
        return conn
    except Exception:
        await conn.close()
        raise


def _run(command: list[str], env: dict[str, str]) -> str:
    result = subprocess.run(
        command, cwd=ROOT, env=env, capture_output=True, text=True,
        encoding="utf-8", errors="replace",
    )
    if result.returncode:
        raise RuntimeError(
            f"Command failed ({' '.join(command)}):\n{result.stdout}\n{result.stderr}"
        )
    return result.stdout.strip()


async def _role_parity(project_id: str, branch_id: str) -> dict:
    migration = await _connect(
        os.environ["MIGRATION_DATABASE_URL"], "nlc_migration_user",
        project_id, branch_id,
    )
    try:
        await migration.execute("SET ROLE nlc_migration_owner")
        role = await migration.fetchrow(
            """
            SELECT session_user, current_user,
                   has_database_privilege(current_user, current_database(), 'CREATE') AS db_create,
                   has_schema_privilege(current_user, 'public', 'CREATE') AS schema_create,
                   pg_has_role(session_user, 'nlc_migration_owner', 'SET') AS owner_set,
                   (SELECT c.relowner = 'nlc_migration_owner'::regrole
                      FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                     WHERE n.nspname='public' AND c.relname='agms') AS agms_owner,
                   (SELECT c.relowner = 'nlc_migration_owner'::regrole
                      FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                     WHERE n.nspname='public' AND c.relname='legal_qualified_reviewer_credentials') AS reviewer_credential_owner,
                   (SELECT pg_get_userbyid(p.proowner) = 'nlc_migration_owner'
                      FROM pg_proc p
                     WHERE p.oid = 'public.nlc_get_trusted_legal_reviewer_credential(uuid,uuid,text,text,date,date)'::regprocedure) AS reviewer_lookup_owner
            """
        )
        if (
            role["session_user"] != "nlc_migration_user"
            or role["current_user"] != "nlc_migration_owner"
            or role["db_create"] is not True
            or role["schema_create"] is not True
            or role["owner_set"] is not True
            or role["agms_owner"] is not True
            or role["reviewer_credential_owner"] is not True
            or role["reviewer_lookup_owner"] is not True
        ):
            raise RuntimeError(f"Migration-owner boundary failed: {dict(role)!r}")
        return dict(role)
    finally:
        await migration.close()


async def _application_parity(project_id: str, branch_id: str) -> dict:
    app = await _connect(
        os.environ["APP_DATABASE_URL"], "nlc_app_role", project_id, branch_id
    )
    try:
        row = await app.fetchrow(
            """
            SELECT r.rolsuper, r.rolbypassrls, r.rolcreatedb, r.rolcreaterole,
                   has_database_privilege(current_user, current_database(), 'CREATE') AS db_create,
                   has_schema_privilege(current_user, 'public', 'CREATE') AS schema_create,
                   (SELECT count(*) FROM pg_class c
                     JOIN pg_namespace n ON n.oid=c.relnamespace
                    WHERE n.nspname IN ('public','audit','nlc_private')
                      AND c.relkind IN ('r','p','v','m','S','f','i','I')
                      AND c.relowner=r.oid) AS owned_relations,
                   has_table_privilege(current_user, 'public.legal_rule_revisions', 'SELECT') AS revision_select,
                   has_table_privilege(current_user, 'public.legal_rule_revisions', 'INSERT') AS revision_insert,
                   has_table_privilege(current_user, 'public.legal_rule_revisions', 'UPDATE') AS revision_update,
                   has_table_privilege(current_user, 'public.legal_rule_revisions', 'DELETE') AS revision_delete,
                   has_table_privilege(current_user, 'public.legal_qualified_reviewer_credentials', 'SELECT') AS reviewer_credential_select,
                   has_table_privilege(current_user, 'public.legal_qualified_reviewer_credentials', 'INSERT') AS reviewer_credential_insert,
                   has_function_privilege(current_user, 'public.nlc_get_trusted_legal_reviewer_credential(uuid,uuid,text,text,date,date)', 'EXECUTE') AS reviewer_credential_lookup_execute
              FROM pg_roles r WHERE r.rolname=current_user
            """
        )
        if row is None or (
            row["rolsuper"] or row["rolbypassrls"] or row["rolcreatedb"]
            or row["rolcreaterole"] or row["db_create"] or row["schema_create"]
            or row["owned_relations"] != 0
            or row["revision_select"] is not True
            or row["reviewer_credential_select"] is not False
            or row["reviewer_credential_insert"] is not False
            or row["reviewer_credential_lookup_execute"] is not True
            or any(row[k] for k in ("revision_insert", "revision_update", "revision_delete"))
        ):
            raise RuntimeError(f"Application least-privilege boundary failed: {dict(row) if row else None!r}")
        rls = await app.fetchrow(
            """
            SELECT
              (SELECT relrowsecurity AND relforcerowsecurity
                 FROM pg_class WHERE oid='public.legal_rule_revisions'::regclass) AS revision_rls_forced,
              (SELECT relrowsecurity AND relforcerowsecurity
                 FROM pg_class WHERE oid='public.legal_qualified_reviewer_credentials'::regclass) AS reviewer_credential_rls_forced
            """
        )
        if not rls["revision_rls_forced"]:
            raise RuntimeError("Canonical legal revision registry must have ENABLE and FORCE RLS.")
        if not rls["reviewer_credential_rls_forced"]:
            raise RuntimeError("Trusted reviewer credential registry must have ENABLE and FORCE RLS.")
        return {**dict(row), "legal_registry_rls": dict(rls)}
    finally:
        await app.close()


async def _audit_parity(project_id: str, branch_id: str) -> dict:
    audit = await _connect(
        os.environ["NLC_AUDIT_DATABASE_URL"], "nlc_ci_audit_role",
        project_id, branch_id,
    )
    try:
        row = await audit.fetchrow(
            """
            SELECT has_schema_privilege(current_user, 'audit', 'CREATE') AS audit_create,
                   has_table_privilege(current_user, 'audit.production_release_parity', 'SELECT') AS can_read,
                   has_table_privilege(current_user, 'audit.production_release_parity', 'INSERT') AS can_insert,
                   has_table_privilege(current_user, 'public.companies', 'SELECT') AS can_read_companies,
                   has_table_privilege(current_user, 'public.legal_qualified_reviewer_credentials', 'SELECT') AS can_read_reviewer_credentials,
                   has_function_privilege(current_user, 'public.nlc_get_trusted_legal_reviewer_credential(uuid,uuid,text,text,date,date)', 'EXECUTE') AS can_execute_reviewer_lookup
            """
        )
        if row["audit_create"] or not row["can_read"] or row["can_insert"] or row["can_read_companies"] or row["can_read_reviewer_credentials"] or row["can_execute_reviewer_lookup"]:
            raise RuntimeError(f"Audit least-privilege boundary failed: {dict(row)!r}")
        parity = await audit.fetchrow("SELECT * FROM audit.production_release_parity")
        if parity is None:
            raise RuntimeError("Audit role cannot read the restricted release parity view.")
        return {"privileges": dict(row), "release_parity": dict(parity)}
    finally:
        await audit.close()


async def main() -> None:
    project_id = os.environ["NEON_PROJECT_ID"]
    branch_id = os.environ["NLC_TARGET_BRANCH_ID"]
    expected_sha = os.environ["NLC_EXPECTED_SOURCE_SHA"]
    actual_sha = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
        text=True, check=True,
    ).stdout.strip()
    if actual_sha != expected_sha:
        raise RuntimeError(f"Checkout SHA mismatch: expected={expected_sha}, actual={actual_sha}")

    env = os.environ.copy()
    env.update({
        "ENVIRONMENT": "production",
        "REQUIRE_RLS_APP_ROLE": "true",
        "LEGAL_SCORE_RELEASED": "false",
        "LEGAL_RELEASE_AUTHORIZED": "false",
        "SCORING_RELEASE_AUTHORIZED": "false",
        "DATABASE_URL": env["MIGRATION_DATABASE_URL"],
    })

    migration = await _connect(
        env["MIGRATION_DATABASE_URL"], "nlc_migration_user", project_id, branch_id
    )
    try:
        initial = await migration.fetchrow(
            """
            SELECT
              to_regclass('public.alembic_version') IS NULL AS no_alembic_version,
              (SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                WHERE n.nspname='public' AND c.relkind IN ('r','p','v','m')) AS public_relations
            """
        )
        if not initial["no_alembic_version"] or initial["public_relations"] != 0:
            raise RuntimeError(
                "Fresh-install target is not empty: "
                f"alembic_version_absent={initial['no_alembic_version']}, "
                f"public_relations={initial['public_relations']}"
            )
    finally:
        await migration.close()

    graph = _run([sys.executable, "scripts/audit_alembic_graph.py"], env)
    _run([sys.executable, "scripts/check_rule_verification.py"], env)
    _run([sys.executable, "-m", "alembic", "upgrade", "head"], env)
    heads = _run([sys.executable, "-m", "alembic", "heads"], env)
    current = _run([sys.executable, "-m", "alembic", "current"], env)
    if EXPECTED_HEAD not in heads or EXPECTED_HEAD not in current or "(head)" not in heads:
        raise RuntimeError(f"Unexpected Alembic graph/current: heads={heads!r}; current={current!r}")

    migration = await _connect(
        env["MIGRATION_DATABASE_URL"], "nlc_migration_user", project_id, branch_id
    )
    try:
        await migration.execute("SET ROLE nlc_migration_owner")
        revisions = await migration.fetch(
            "SELECT version_num FROM public.alembic_version ORDER BY version_num"
        )
        if [row["version_num"] for row in revisions] != [EXPECTED_HEAD]:
            raise RuntimeError(f"Unexpected Alembic version rows: {[r['version_num'] for r in revisions]!r}")
        counts = await migration.fetchrow(
            """
            SELECT
              (SELECT count(*) FROM public.legal_rules) AS legal_rules,
              (SELECT count(*) FROM public.legal_rule_identities
                WHERE obligation_key LIKE 'BD:NLC_ENGINE_REGISTRY_V2:%') AS engine_identities,
              (SELECT count(*) FROM public.legal_rule_aliases
                WHERE source_namespace='NLC_ENGINE_REGISTRY_V2') AS engine_aliases,
              (SELECT count(*) FROM public.legal_rule_revisions) AS legal_revisions,
              (SELECT count(*) FROM public.legal_rule_release_events
                WHERE release_scope='SCORING' AND decision='APPROVED') AS scoring_approvals,
              (SELECT count(*) FROM public.legal_qualified_reviewer_credentials) AS trusted_reviewer_credentials
            """
        )
        if counts["legal_rules"] != EXPECTED_RULES or counts["engine_identities"] != EXPECTED_RULES or counts["engine_aliases"] != EXPECTED_RULES:
            raise RuntimeError(f"Fresh-install 85-rule parity failed: {dict(counts)!r}")
        if (
            counts["legal_revisions"] != 0
            or counts["scoring_approvals"] != 0
            or counts["trusted_reviewer_credentials"] != 0
        ):
            raise RuntimeError(f"Fresh install unexpectedly contains legal approvals/revisions: {dict(counts)!r}")
        migration_role = await _role_parity(project_id, branch_id)
        app_role = await _application_parity(project_id, branch_id)
        audit_role = await _audit_parity(project_id, branch_id)
        report = {
            "status": "PASS",
            "source_sha": actual_sha,
            "project_id": project_id,
            "branch_id": branch_id,
            "starting_state": dict(initial),
            "alembic_heads": heads,
            "alembic_current": current,
            "final_revision": EXPECTED_HEAD,
            "rule_and_release_counts": dict(counts),
            "migration_role": migration_role,
            "application_role": app_role,
            "audit_role": audit_role,
            "legal_release_authorized": False,
            "scoring_release_authorized": False,
            "legal_score_released": False,
            "finished_at": datetime.now(timezone.utc).isoformat(),
        }
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(json.dumps(report, indent=2, default=str) + "\n", encoding="utf-8")
        print(json.dumps(report, indent=2, default=str))
    finally:
        await migration.close()


if __name__ == "__main__":
    asyncio.run(main())
