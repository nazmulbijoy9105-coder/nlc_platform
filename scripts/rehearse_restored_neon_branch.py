#!/usr/bin/env python3
"""Migrate the exact isolated Neon restore branch and produce a preservation report.

This script is deliberately pinned to the known restored branch. It refuses to
run against production, a different Neon project/branch, a pooler, or a database
not at the expected starting revision. It never prints the connection URL.
"""
from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import asyncpg
from alembic.config import Config
from alembic.script import ScriptDirectory

from app.db_url import prepare_asyncpg_connection

EXPECTED_PROJECT_ID = "rapid-bonus-26545234"
EXPECTED_BRANCH_ID = "br-little-cake-aovrrz0y"
EXPECTED_DATABASE = "neondb"
EXPECTED_START_REVISION = "0042_dedup_key"
EXPECTED_PRE_IDENTITY_REVISION = "0114_annual_return_filing_status_provenance"
def _repository_head_revision() -> str:
    """Return the sole head in this checkout's Alembic revision graph."""
    root = Path(__file__).resolve().parents[1]
    config = Config(str(root / "alembic.ini"))
    heads = ScriptDirectory.from_config(config).get_heads()
    if len(heads) != 1:
        raise RuntimeError(
            f"Repository migration graph must have exactly one head; found {heads!r}."
        )
    return heads[0]


EXPECTED_HEAD_REVISION = _repository_head_revision()
EXPECTED_LEGACY_RULE_FINGERPRINTS = {
    "INC-001": (
        (
            "Certificate of Incorporation Not Obtained",
            "Section 9, Companies Act 1994 (Bangladesh)",
            "certificate_obtained == False",
        ),
        (
            "Memorandum and Articles Not Filed",
            "Section 23, Companies Act 1994 (Bangladesh)",
            "moa_aoa_filed == False",
        ),
    ),
    "INC-002": (
        (
            "Memorandum and Articles Not Filed",
            "Section 11, Companies Act 1994 (Bangladesh)",
            "moa_filed == False OR aoa_filed == False",
        ),
        (
            "Form III Not Filed",
            "Section 23, Companies Act 1994 (Bangladesh)",
            "paid_up_capital_bdt > 0 AND form_iii_filed == False AND days_since_incorporation > 28",
        ),
    ),
}
LEGACY_RULE_REQUIRED_COLUMNS = {
    "rule_id", "rule_name", "statutory_basis", "rule_condition",
    "default_severity", "score_impact", "is_black_override", "is_active",
    "verification_status", "verification_notes", "updated_at",
}
PRE_0042_REQUIRED_TABLES = (
    "webhook_endpoints",
    "webhook_deliveries",
    "rescue_audit_log",
)
PRE_0042_REQUIRED_COLUMNS = {
    "webhook_endpoints": {
        "id", "user_id", "url", "secret", "events", "is_active",
        "last_delivery_at", "last_response_code", "created_at", "updated_at",
    },
    "webhook_deliveries": {
        "id", "endpoint_id", "event_type", "payload", "status", "attempts",
        "max_attempts", "response_code", "response_body", "error_message",
        "delivered_at", "next_retry_at", "created_at",
    },
    "rescue_audit_log": {
        "id", "rescue_plan_id", "finding_id", "rule_id", "rule_version",
        "action_performed", "actor_user_id", "evidence_ref", "outcome",
        "notes", "created_at", "updated_at",
    },
}
POST_MIGRATION_REQUIRED_COLUMNS = {
    **PRE_0042_REQUIRED_COLUMNS,
    "webhook_deliveries": (
        PRE_0042_REQUIRED_COLUMNS["webhook_deliveries"] | {"updated_at"}
    ),
    "compliance_finding_bindings": {
        "id", "company_id", "compliance_flag_id", "evaluation_run_id",
        "jurisdiction", "source_namespace", "historical_rule_id",
        "resolution_status", "attribution_status", "canonical_rule_id",
        "alias_id", "revision_id", "effective_date", "revision_number",
        "definition_hash", "evaluator_name", "evaluator_version",
        "evaluator_artifact_hash", "evidence_status",
        "evidence_manifest_hash", "finding_snapshot", "finding_snapshot_canonical",
        "evidence_manifest_canonical", "finding_snapshot_hash",
        "created_at",
    },
    "legal_rule_finding_contexts": {
        "id", "historical_rule_id", "catalog_version", "source_namespace",
        "jurisdiction", "source_instrument", "source_provision", "effective_date",
        "effective_date_basis", "effective_date_source_ref", "context_snapshot",
        "context_canonical", "context_sha256", "authored_by", "authored_at",
    },
    "legal_rule_finding_context_reviews": {
        "id", "context_id", "review_status", "reviewed_context_sha256",
        "review_basis", "reviewed_by", "reviewed_at",
    },
    "compliance_finding_evidence": {
        "id", "binding_id", "company_id", "company_fact_id", "evidence_role",
        "fact_key", "fact_value_snapshot", "fact_value_canonical",
        "evidence_canonical", "fact_value_hash", "trust_level",
        "verification_status", "observed_on", "source_reference", "document_id",
        "document_sha256", "asserted_by", "authorized_uploader_id", "uploaded_at",
        "verified_by", "verified_at", "captured_at", "evidence_hash",
    },
}
EVIDENCE_TABLES = (
    "agm_notice_evidence",
    "articles_verifications",
    "articles_verification_events",
    "rescue_audit_log",
    "webhook_endpoints",
    "webhook_deliveries",
)
# The release runbook requires no membership rows involving either
# restricted application/audit role. Neon owner -> migration-owner is a
# separate controlled migration membership and is intentionally not in this set.
EXPECTED_PROVIDER_MEMBERSHIPS: set[tuple[str, str, str, bool, bool, bool]] = set()
REPORT_PATH = Path("artifacts/neon-restored-branch-rehearsal.json")


def _database_url(secret_name: str) -> str:
    value = os.environ.get(secret_name, "").strip()
    if not value:
        raise RuntimeError(
            f"{secret_name} is required; use the direct connection URL "
            "for the pinned restored branch."
        )
    if "-pooler." in value.lower():
        raise RuntimeError("Refusing a pooled Neon URL for a migration rehearsal.")
    return value


def _connect_args(raw_url: str) -> tuple[str, dict[str, Any]]:
    url, args = prepare_asyncpg_connection(raw_url, require_tls=True)
    if url.startswith("postgresql+asyncpg://"):
        url = url.replace("postgresql+asyncpg://", "postgresql://", 1)
    return url, args


async def _connect(
    raw_url: str,
    *,
    assume_migration_owner: bool = False,
) -> asyncpg.Connection:
    url, args = _connect_args(raw_url)
    conn = await asyncpg.connect(url, **args)
    if assume_migration_owner:
        identity = await conn.fetchrow(
            "SELECT session_user AS session_user, current_user AS current_user"
        )
        if (
            identity["session_user"] != "nlc_migration_user"
            or identity["current_user"] != "nlc_migration_user"
        ):
            await conn.close()
            raise RuntimeError(
                "Migration rehearsal must log in as nlc_migration_user before "
                "assuming nlc_migration_owner."
            )
        await conn.execute("SET ROLE nlc_migration_owner")
        assumed = await conn.fetchrow(
            "SELECT session_user AS session_user, current_user AS current_user"
        )
        if (
            assumed["session_user"] != "nlc_migration_user"
            or assumed["current_user"] != "nlc_migration_owner"
        ):
            await conn.close()
            raise RuntimeError(
                "Migration rehearsal could not assume nlc_migration_owner."
            )
    return conn


async def _preflight_pre_0042_tables(
    conn: asyncpg.Connection,
) -> dict[str, Any]:
    """Refuse to start Alembic if tables created by 0037/0038 are missing or incomplete."""
    missing_tables: list[str] = []
    schema_mismatches: dict[str, list[str]] = {}

    for table_name, expected_columns in PRE_0042_REQUIRED_COLUMNS.items():
        exists = await conn.fetchval(
            """
            SELECT EXISTS (
                SELECT 1
                  FROM pg_class AS c
                  JOIN pg_namespace AS n ON n.oid = c.relnamespace
                 WHERE n.nspname = 'public'
                   AND c.relname = $1
                   AND c.relkind IN ('r', 'p')
            )
            """,
            table_name,
        )
        if not exists:
            missing_tables.append(table_name)
            continue

        rows = await conn.fetch(
            """
            SELECT column_name
              FROM information_schema.columns
             WHERE table_schema = 'public'
               AND table_name = $1
            """,
            table_name,
        )
        actual_columns = {row["column_name"] for row in rows}
        missing_columns = sorted(expected_columns - actual_columns)
        if missing_columns:
            schema_mismatches[table_name] = missing_columns

    return {
        "missing_tables": sorted(missing_tables),
        "missing_columns_by_table": schema_mismatches,
    }


async def _preflight_legacy_rule_identities(
    conn: asyncpg.Connection,
) -> dict[str, Any]:
    """Check 0115's exact schema and row fingerprints before any Alembic DDL."""
    column_rows = await conn.fetch(
        """
        SELECT column_name
          FROM information_schema.columns
         WHERE table_schema = 'public' AND table_name = 'legal_rules'
        """
    )
    actual_columns = {row["column_name"] for row in column_rows}
    missing_columns = sorted(LEGACY_RULE_REQUIRED_COLUMNS - actual_columns)
    if missing_columns:
        return {
            "table_exists": bool(column_rows),
            "missing_columns": missing_columns,
            "fingerprint_mismatches": [],
            "status": "BLOCKED_SCHEMA_DRIFT",
        }

    rows = await conn.fetch(
        """
        SELECT rule_id, rule_name, statutory_basis,
               rule_condition ->> 'trigger' AS trigger
          FROM public.legal_rules
         WHERE rule_id = ANY($1::text[])
         ORDER BY rule_id
        """,
        list(EXPECTED_LEGACY_RULE_FINGERPRINTS),
    )
    actual = {row["rule_id"]: row for row in rows}
    mismatches = []
    for rule_id, expected in EXPECTED_LEGACY_RULE_FINGERPRINTS.items():
        row = actual.get(rule_id)
        observed = None if row is None else (
            row["rule_name"], row["statutory_basis"], row["trigger"]
        )
        if observed not in expected:
            mismatches.append({
                "rule_id": rule_id,
                "accepted_quarantine_fingerprints": [list(item) for item in expected],
                "observed_fingerprint": list(observed) if observed else None,
            })
    return {
        "table_exists": bool(column_rows),
        "missing_columns": [],
        "fingerprint_mismatches": mismatches,
        "status": "PASS" if not mismatches else "BLOCKED_LEGACY_IDENTITY_DRIFT",
    }


async def _post_migration_schema_audit(
    conn: asyncpg.Connection,
) -> dict[str, Any]:
    """Verify the final 0044+ schema shape after the Alembic upgrade."""
    audit: dict[str, Any] = {}
    for table_name, required_columns in POST_MIGRATION_REQUIRED_COLUMNS.items():
        rows = await conn.fetch(
            """
            SELECT column_name, is_nullable, column_default
              FROM information_schema.columns
             WHERE table_schema = 'public'
               AND table_name = $1
            """,
            table_name,
        )
        column_meta = {row["column_name"]: dict(row) for row in rows}
        missing = sorted(required_columns - set(column_meta))
        if missing:
            raise RuntimeError(
                f"Post-migration table {table_name} is missing columns: {missing!r}"
            )

        relation = await conn.fetchrow(
            """
            SELECT owner_role.rolname AS owner,
                   relation.relrowsecurity AS rls_enabled,
                   relation.relforcerowsecurity AS rls_forced
              FROM pg_class AS relation
              JOIN pg_namespace AS namespace ON namespace.oid = relation.relnamespace
              JOIN pg_roles AS owner_role ON owner_role.oid = relation.relowner
             WHERE namespace.nspname = 'public'
               AND relation.relname = $1
               AND relation.relkind IN ('r', 'p')
            """,
            table_name,
        )
        if relation is None:
            raise RuntimeError(f"Post-migration table public.{table_name} is missing.")
        if (
            relation["owner"] != "nlc_migration_owner"
            or not relation["rls_enabled"]
            or not relation["rls_forced"]
        ):
            raise RuntimeError(
                f"Post-migration owner/RLS contract failed for {table_name}: "
                f"{dict(relation)!r}"
            )

        if table_name == "webhook_deliveries":
            updated_at = column_meta["updated_at"]
            if updated_at["is_nullable"] != "NO" or not updated_at["column_default"]:
                raise RuntimeError(
                    "Migration 0044 must add webhook_deliveries.updated_at "
                    "as NOT NULL with a server default."
                )

        audit[table_name] = {
            "columns": sorted(column_meta),
            "owner": relation["owner"],
            "rls_enabled": relation["rls_enabled"],
            "rls_forced": relation["rls_forced"],
        }
    return audit


async def _identity(conn: asyncpg.Connection) -> dict[str, Any]:
    row = await conn.fetchrow(
        """
        SELECT current_setting('neon.project_id', true) AS project_id,
               current_setting('neon.branch_id', true) AS branch_id,
               current_database() AS database_name,
               current_user AS current_user,
               session_user AS session_user
        """
    )
    versions = await conn.fetch(
        "SELECT version_num FROM public.alembic_version ORDER BY version_num"
    )
    return {
        **dict(row),
        "alembic_versions": [item["version_num"] for item in versions],
    }


async def _table_row_counts(conn: asyncpg.Connection) -> dict[str, int]:
    rows = await conn.fetch(
        """
        SELECT tablename
        FROM pg_tables
        WHERE schemaname = 'public'
          AND tablename <> 'alembic_version'
        ORDER BY tablename
        """
    )
    counts: dict[str, int] = {}
    for row in rows:
        table_name = row["tablename"]
        quoted = '"' + table_name.replace('"', '""') + '"'
        counts[table_name] = int(
            await conn.fetchval(f"SELECT count(*) FROM public.{quoted}")
        )
    return counts


async def _preflight_restricted_role_security(
    conn: asyncpg.Connection,
) -> dict[str, Any]:
    """Block before DDL if app/audit roles or their memberships are unsafe."""
    role_rows = await conn.fetch(
        """
        SELECT rolname, rolcanlogin, rolsuper, rolcreatedb, rolcreaterole,
               rolinherit, rolreplication, rolbypassrls
        FROM pg_roles
        WHERE rolname IN ('nlc_app_role', 'nlc_ci_audit_role')
        ORDER BY rolname
        """
    )
    roles = [dict(row) for row in role_rows]
    if {row["rolname"] for row in roles} != {
        "nlc_app_role",
        "nlc_ci_audit_role",
    }:
        return {
            "status": "BLOCKED_ROLE_SECURITY",
            "roles": roles,
            "reason": "One or more restricted NLC runtime roles are missing.",
        }

    unsafe_roles = [
        role["rolname"]
        for role in roles
        if (
            not role["rolcanlogin"]
            or role["rolsuper"]
            or role["rolcreatedb"]
            or role["rolcreaterole"]
            or role["rolinherit"]
            or role["rolreplication"]
            or role["rolbypassrls"]
        )
    ]
    membership_rows = await conn.fetch(
        """
        SELECT member_role.rolname AS member_role,
               granted_role.rolname AS granted_role,
               grantor_role.rolname AS grantor_role,
               membership.admin_option,
               membership.inherit_option,
               membership.set_option
        FROM pg_auth_members membership
        JOIN pg_roles granted_role ON granted_role.oid = membership.roleid
        JOIN pg_roles member_role ON member_role.oid = membership.member
        JOIN pg_roles grantor_role ON grantor_role.oid = membership.grantor
        WHERE member_role.rolname IN ('nlc_app_role', 'nlc_ci_audit_role')
           OR granted_role.rolname IN ('nlc_app_role', 'nlc_ci_audit_role')
        ORDER BY 1, 2, 3
        """
    )
    memberships = [dict(row) for row in membership_rows]
    if unsafe_roles or memberships:
        return {
            "status": "BLOCKED_ROLE_SECURITY",
            "roles": roles,
            "unsafe_roles": unsafe_roles,
            "restricted_memberships": memberships,
            "reason": (
                "Restricted roles must be NOINHERIT and have no membership "
                "rows involving nlc_app_role or nlc_ci_audit_role before "
                "the isolated migration rehearsal."
            ),
        }
    return {
        "status": "PASS",
        "roles": roles,
        "restricted_memberships": [],
    }


async def _security_audit(conn: asyncpg.Connection) -> dict[str, Any]:
    role_rows = await conn.fetch(
        """
        SELECT rolname, rolcanlogin, rolsuper, rolcreatedb, rolcreaterole,
               rolinherit, rolreplication, rolbypassrls
        FROM pg_roles
        WHERE rolname IN ('nlc_app_role', 'nlc_ci_audit_role')
        ORDER BY rolname
        """
    )
    roles = [dict(row) for row in role_rows]
    if {row["rolname"] for row in roles} != {
        "nlc_app_role",
        "nlc_ci_audit_role",
    }:
        raise RuntimeError("One or more restricted NLC runtime roles are missing.")
    for role in roles:
        if (
            not role["rolcanlogin"]
            or role["rolsuper"]
            or role["rolcreatedb"]
            or role["rolcreaterole"]
            or role["rolinherit"]
            or role["rolreplication"]
            or role["rolbypassrls"]
        ):
            raise RuntimeError(
                f"Restricted role {role['rolname']} has unsafe role attributes."
            )

    membership_rows = await conn.fetch(
        """
        SELECT member_role.rolname AS member_role,
               granted_role.rolname AS granted_role,
               grantor_role.rolname AS grantor_role,
               membership.admin_option,
               membership.inherit_option,
               membership.set_option
        FROM pg_auth_members membership
        JOIN pg_roles granted_role ON granted_role.oid = membership.roleid
        JOIN pg_roles member_role ON member_role.oid = membership.member
        JOIN pg_roles grantor_role ON grantor_role.oid = membership.grantor
        WHERE member_role.rolname IN ('nlc_app_role', 'nlc_ci_audit_role', 'neondb_owner')
           OR granted_role.rolname IN ('nlc_app_role', 'nlc_ci_audit_role', 'neondb_owner')
        ORDER BY 1, 2, 3
        """
    )
    memberships = {
        (
            row["member_role"],
            row["granted_role"],
            row["grantor_role"],
            row["admin_option"],
            row["inherit_option"],
            row["set_option"],
        )
        for row in membership_rows
        if row["member_role"] in {"nlc_app_role", "nlc_ci_audit_role"}
        or row["granted_role"] in {"nlc_app_role", "nlc_ci_audit_role"}
    }
    if memberships != EXPECTED_PROVIDER_MEMBERSHIPS:
        raise RuntimeError(
            "Restricted NLC role membership topology differs from the approved "
            f"Neon provider exception: {sorted(memberships)!r}"
        )

    rls_gaps = await conn.fetch(
        """
        SELECT c.relname
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public'
          AND c.relkind = 'r'
          AND c.relname <> 'alembic_version'
          AND (NOT c.relrowsecurity OR NOT c.relforcerowsecurity)
        ORDER BY c.relname
        """
    )
    if rls_gaps:
        raise RuntimeError(
            "Public tenant tables without ENABLE + FORCE RLS: "
            + ", ".join(row["relname"] for row in rls_gaps)
        )

    dangerous_privileges = await conn.fetch(
        """
        SELECT c.relname
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public'
          AND c.relkind = 'r'
          AND (
              has_table_privilege('nlc_app_role', c.oid, 'TRUNCATE')
              OR has_table_privilege('nlc_app_role', c.oid, 'REFERENCES')
              OR has_table_privilege('nlc_app_role', c.oid, 'TRIGGER')
          )
        ORDER BY c.relname
        """
    )
    runtime_delete_grants = await conn.fetch(
        """
        SELECT c.relname
          FROM pg_class AS c
          JOIN pg_namespace AS n ON n.oid = c.relnamespace
         WHERE n.nspname = 'public'
           AND c.relkind IN ('r', 'p', 'v', 'm', 'f')
           AND has_table_privilege('nlc_app_role', c.oid, 'DELETE')
         ORDER BY c.relname
        """
    )
    if {row["relname"] for row in runtime_delete_grants} != {"webhook_endpoints"}:
        raise RuntimeError(
            "Runtime DELETE grants must be limited to webhook_endpoints; "
            f"observed {[row['relname'] for row in runtime_delete_grants]!r}."
        )

    for table in ("user_activity_logs", "rescue_audit_log"):
        if await conn.fetchval(
            "SELECT has_table_privilege('nlc_app_role', "
            "to_regclass('public.' || $1), 'DELETE')",
            table,
        ):
            raise RuntimeError(
                f"Append-only evidence table {table} grants DELETE to nlc_app_role."
            )

    alembic_acl = await conn.fetchrow(
        """
        SELECT c.relrowsecurity, c.relforcerowsecurity,
               has_table_privilege('nlc_app_role', c.oid, 'SELECT') AS can_select,
               has_table_privilege('nlc_app_role', c.oid, 'INSERT') AS can_insert,
               has_table_privilege('nlc_app_role', c.oid, 'UPDATE') AS can_update,
               has_table_privilege('nlc_app_role', c.oid, 'DELETE') AS can_delete,
               has_table_privilege('nlc_app_role', c.oid, 'TRUNCATE') AS can_truncate
          FROM pg_class AS c
          JOIN pg_namespace AS n ON n.oid = c.relnamespace
         WHERE n.nspname = 'public' AND c.relname = 'alembic_version'
        """
    )
    if alembic_acl is None or not alembic_acl["relrowsecurity"] or not alembic_acl["relforcerowsecurity"]:
        raise RuntimeError("public.alembic_version must have ENABLE + FORCE RLS.")
    if any(
        alembic_acl[key]
        for key in ("can_select", "can_insert", "can_update", "can_delete", "can_truncate")
    ):
        raise RuntimeError("nlc_app_role must have no privileges on public.alembic_version.")

    app_schema_create = await conn.fetchval(
        "SELECT has_schema_privilege('nlc_app_role', 'public', 'CREATE')"
    )
    audit_role_schema_create = await conn.fetchval(
        "SELECT has_schema_privilege('nlc_ci_audit_role', 'public', 'CREATE')"
    )
    audit_role_public_access = await conn.fetch(
        """
        SELECT c.relname
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public'
          AND c.relkind IN ('r', 'v', 'm')
          AND (
              has_table_privilege('nlc_ci_audit_role', c.oid, 'SELECT')
              OR has_table_privilege('nlc_ci_audit_role', c.oid, 'INSERT')
              OR has_table_privilege('nlc_ci_audit_role', c.oid, 'UPDATE')
              OR has_table_privilege('nlc_ci_audit_role', c.oid, 'DELETE')
          )
        ORDER BY c.relname
        """
    )
    audit_schema_usage = await conn.fetchval(
        "SELECT has_schema_privilege('nlc_ci_audit_role', 'audit', 'USAGE')"
    )
    audit_view_select = await conn.fetchval(
        "SELECT has_table_privilege('nlc_ci_audit_role', 'audit.active_legal_rule_ids', 'SELECT')"
    )
    key_table_exists = await conn.fetchval(
        "SELECT to_regclass('nlc_private.rls_signing_key') IS NOT NULL"
    )
    app_can_use_private_schema = await conn.fetchval(
        "SELECT has_schema_privilege('nlc_app_role', 'nlc_private', 'USAGE')"
    )
    app_can_read_signing_key = (
        await conn.fetchval(
            "SELECT has_table_privilege('nlc_app_role', 'nlc_private.rls_signing_key', 'SELECT')"
        )
        if key_table_exists
        else True
    )
    signing_key_state = (
        await conn.fetchrow(
            """
            SELECT count(*)::int AS rows, min(length(secret))::int AS minimum_length
            FROM nlc_private.rls_signing_key
            WHERE singleton = true
            """
        )
        if key_table_exists
        else None
    )
    if (
        app_schema_create
        or audit_role_schema_create
        or dangerous_privileges
        or audit_role_public_access
        or not audit_schema_usage
        or not audit_view_select
        or not key_table_exists
        or app_can_use_private_schema
        or app_can_read_signing_key
        or signing_key_state is None
        or signing_key_state["rows"] != 1
        or signing_key_state["minimum_length"] is None
        or signing_key_state["minimum_length"] < 32
    ):
        raise RuntimeError(
            "Runtime/audit role grants do not match the restricted production contract."
        )

    views = await conn.fetch(
        """
        SELECT c.relname, c.reloptions,
               has_table_privilege('nlc_app_role', c.oid, 'SELECT') AS can_select,
               has_table_privilege('nlc_app_role', c.oid, 'INSERT') AS can_insert,
               has_table_privilege('nlc_app_role', c.oid, 'UPDATE') AS can_update,
               has_table_privilege('nlc_app_role', c.oid, 'DELETE') AS can_delete
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public'
          AND c.relkind = 'v'
          AND c.relname IN (
              'vw_admin_dashboard_kpis',
              'vw_company_flag_summary',
              'vw_risk_distribution',
              'vw_upcoming_deadlines',
              'vw_revenue_pipeline'
          )
        ORDER BY c.relname
        """
    )
    view_security = {
        row["relname"]: row["reloptions"] or [] for row in views
    }
    expected_views = {
        "vw_admin_dashboard_kpis",
        "vw_company_flag_summary",
        "vw_risk_distribution",
        "vw_upcoming_deadlines",
        "vw_revenue_pipeline",
    }
    if set(view_security) != expected_views:
        raise RuntimeError(
            "Expected all five dashboard security-invoker views; observed "
            f"{sorted(view_security)!r}."
        )
    for name, options in view_security.items():
        if "security_invoker=true" not in options:
            raise RuntimeError(f"Dashboard view {name} is not security_invoker.")
    for row in views:
        if not row["can_select"] or any(
            row[key] for key in ("can_insert", "can_update", "can_delete")
        ):
            raise RuntimeError(
                f"Dashboard view {row['relname']} must be SELECT-only for nlc_app_role."
            )

    evidence = []
    for table in EVIDENCE_TABLES:
        row = await conn.fetchrow(
            """
            SELECT c.relrowsecurity, c.relforcerowsecurity,
                   obj_description(c.oid, 'pg_class') AS table_comment
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relname = $1 AND c.relkind = 'r'
            """,
            table,
        )
        if row is None:
            raise RuntimeError(f"Required evidence table public.{table} is missing.")
        count = int(await conn.fetchval(f'SELECT count(*) FROM public."{table}"'))
        comment = row["table_comment"] or ""
        if not row["relrowsecurity"] or not row["relforcerowsecurity"]:
            raise RuntimeError(f"Evidence table {table} is not ENABLE + FORCE RLS.")
        schema_only_reconstruction = (
            "SCHEMA-ONLY RECONSTRUCTION" in comment.upper()
        )
        if schema_only_reconstruction and count != 0:
            raise RuntimeError(
                f"Evidence table {table} is marked schema-only but contains {count} rows."
            )
        evidence.append(
            {
                "table": table,
                "rows": count,
                "rls_enabled": row["relrowsecurity"],
                "rls_forced": row["relforcerowsecurity"],
                "schema_only_reconstruction": schema_only_reconstruction,
                "comment": comment,
            }
        )

    return {
        "restricted_roles": roles,
        "provider_role_memberships": [
            {
                "member": item[0],
                "granted_role": item[1],
                "grantor": item[2],
                "admin_option": item[3],
                "inherit_option": item[4],
                "set_option": item[5],
            }
            for item in sorted(memberships)
        ],
        "rls_gap_tables": [],
        "app_schema_create": app_schema_create,
        "app_dangerous_privilege_tables": [],
        "audit_role_schema_create": audit_role_schema_create,
        "audit_role_public_access_tables": [],
        "audit_schema_usage": audit_schema_usage,
        "audit_view_select": audit_view_select,
        "private_signing_key_table_exists": key_table_exists,
        "app_can_use_private_schema": app_can_use_private_schema,
        "app_can_read_signing_key": app_can_read_signing_key,
        "private_signing_key_rows": signing_key_state["rows"] if signing_key_state else 0,
        "private_signing_key_minimum_length": signing_key_state["minimum_length"] if signing_key_state else None,
        "security_invoker_views": view_security,
        "schema_only_evidence_tables": evidence,
    }


async def _app_role_spoof_audit(raw_url: str) -> dict[str, Any]:
    conn = await _connect(raw_url)
    try:
        identity_row = await conn.fetchrow(
            """
            SELECT current_setting('neon.project_id', true) AS project_id,
                   current_setting('neon.branch_id', true) AS branch_id,
                   current_database() AS database_name,
                   current_user AS current_user,
                   session_user AS session_user
            """
        )
        identity = dict(identity_row)
        if identity["project_id"] != EXPECTED_PROJECT_ID:
            raise RuntimeError("App-role connection points to a different Neon project.")
        if identity["branch_id"] != EXPECTED_BRANCH_ID:
            raise RuntimeError("App-role connection points to a different Neon branch.")
        if identity["database_name"] != EXPECTED_DATABASE:
            raise RuntimeError("App-role connection points to a different database.")
        if (
            identity["current_user"] != "nlc_app_role"
            or identity["session_user"] != "nlc_app_role"
        ):
            raise RuntimeError("RLS spoof test must connect directly as nlc_app_role.")

        async with conn.transaction():
            await conn.execute(
                """
                SELECT set_config('app.current_user_id', 'ADMIN', true),
                       set_config('app.current_user_signature', repeat('0', 64), true)
                """
            )
            principal = await conn.fetchval(
                "SELECT public.nlc_current_user_principal()"
            )
            visible = await conn.fetchrow(
                """
                SELECT
                    (SELECT count(*) FROM public.companies) AS companies,
                    (SELECT count(*) FROM public.users) AS users,
                    (SELECT count(*) FROM public.compliance_evaluation_runs) AS evaluations
                """
            )
        if principal is not None or any(int(value) != 0 for value in visible.values()):
            raise RuntimeError(
                "Unsigned ADMIN spoof was not rejected by the signed RLS boundary."
            )
        return {
            "identity": identity,
            "unsigned_admin_principal": principal,
            "visible_rows_with_unsigned_admin": dict(visible),
            "result": "PASS",
        }
    finally:
        await conn.close()


def _run_command(command: list[str], env: dict[str, str]) -> str:
    result = subprocess.run(
        command,
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )
    output = (result.stdout or "") + (result.stderr or "")
    for secret_name in (
        "NLC_RESTORED_REHEARSAL_DATABASE_URL",
        "NLC_RESTORED_REHEARSAL_APP_DATABASE_URL",
    ):
        secret = env.get(secret_name, "")
        if secret:
            output = output.replace(secret, "[REDACTED_DATABASE_URL]")
    if result.returncode != 0:
        raise RuntimeError(
            f"Command failed ({result.returncode}): {' '.join(command)}\n"
            + output[-12000:]
        )
    return output[-12000:]


async def main() -> int:
    report: dict[str, Any] = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "expected_project_id": EXPECTED_PROJECT_ID,
        "expected_branch_id": EXPECTED_BRANCH_ID,
        "expected_start_revision": EXPECTED_START_REVISION,
        "expected_head_revision": EXPECTED_HEAD_REVISION,
        "migration_applied": False,
    }
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

    try:
        raw_url = _database_url("NLC_RESTORED_REHEARSAL_DATABASE_URL")
        app_raw_url = _database_url("NLC_RESTORED_REHEARSAL_APP_DATABASE_URL")
        conn = await _connect(raw_url, assume_migration_owner=True)
        try:
            before_identity = await _identity(conn)
            report["before_identity"] = before_identity
            if before_identity["project_id"] != EXPECTED_PROJECT_ID:
                raise RuntimeError("Refusing: Neon project ID does not match the pinned project.")
            if before_identity["branch_id"] != EXPECTED_BRANCH_ID:
                raise RuntimeError("Refusing: Neon branch ID is not the isolated restored branch.")
            if before_identity["database_name"] != EXPECTED_DATABASE:
                raise RuntimeError("Refusing: connected database name is not neondb.")
            if (
                before_identity["current_user"] != "nlc_migration_owner"
                or before_identity["session_user"] != "nlc_migration_user"
            ):
                raise RuntimeError(
                    "Refusing: migration connection must authenticate as nlc_migration_user "
                    "and assume nlc_migration_owner."
                )
            if before_identity["alembic_versions"] != [EXPECTED_START_REVISION]:
                raise RuntimeError(
                    "Refusing: restored branch must be exactly at "
                    f"{EXPECTED_START_REVISION}; observed "
                    f"{before_identity['alembic_versions']!r}."
                )
            preflight = await _preflight_pre_0042_tables(conn)
            report["pre_0042_schema_preflight"] = preflight
            if preflight["missing_tables"] or preflight["missing_columns_by_table"]:
                report["status"] = "BLOCKED_SCHEMA_DRIFT"
                report["migration_applied"] = False
                report["error"] = (
                    "Migration rehearsal blocked before Alembic: revision 0042 "
                    "requires the 0037/0038 webhook and rescue-audit tables. "
                    "Reconcile their original schema and recovery evidence first."
                )
                report["finished_at"] = datetime.now(timezone.utc).isoformat()
                REPORT_PATH.write_text(
                    json.dumps(report, indent=2, default=str) + "\n"
                )
                print(
                    "BLOCKED_SCHEMA_DRIFT: no Alembic command was run; "
                    f"pre-0042 schema gaps: {preflight!r}",
                    file=sys.stderr,
                )
                return 2

            role_preflight = await _preflight_restricted_role_security(conn)
            report["pre_migration_role_security_preflight"] = role_preflight
            if role_preflight["status"] != "PASS":
                report["status"] = role_preflight["status"]
                report["migration_applied"] = False
                report["error"] = (
                    "Migration rehearsal blocked before Alembic: restricted "
                    "application/audit roles or memberships are not hardened. "
                    "No migration command was run; complete the reviewed DBA "
                    "role-hardening procedure and repeat the read-only preflight."
                )
                report["finished_at"] = datetime.now(timezone.utc).isoformat()
                REPORT_PATH.write_text(
                    json.dumps(report, indent=2, default=str) + "\n"
                )
                print(
                    "BLOCKED_ROLE_SECURITY: no Alembic command was run; "
                    f"role preflight: {role_preflight!r}",
                    file=sys.stderr,
                )
                return 2

            before_counts = await _table_row_counts(conn)
            report["before_table_row_counts"] = before_counts
        finally:
            await conn.close()

        env = os.environ.copy()
        env["ENVIRONMENT"] = "production"
        env["MIGRATION_DATABASE_URL"] = raw_url
        env["DATABASE_URL"] = raw_url
        report["upgrade_to_0114_output"] = _run_command(
            ["alembic", "upgrade", EXPECTED_PRE_IDENTITY_REVISION], env
        )
        report["migration_applied_through_0114"] = True

        conn = await _connect(raw_url, assume_migration_owner=True)
        try:
            pre_identity = await _identity(conn)
            report["pre_identity_upgrade_identity"] = pre_identity
            if pre_identity["alembic_versions"] != [EXPECTED_PRE_IDENTITY_REVISION]:
                raise RuntimeError(
                    "Expected the isolated branch to stop at "
                    f"{EXPECTED_PRE_IDENTITY_REVISION}; observed "
                    f"{pre_identity['alembic_versions']!r}."
                )
            legacy_preflight = await _preflight_legacy_rule_identities(conn)
            report["legacy_rule_identity_preflight"] = legacy_preflight
        finally:
            await conn.close()

        if legacy_preflight["status"] != "PASS":
            report["status"] = legacy_preflight["status"]
            report["migration_applied"] = False
            report["error"] = (
                "Migration 0115 preflight blocked after upgrading the isolated "
                "branch through 0114. The 0043-0114 migrations were applied to "
                "the rehearsal branch only; 0115–0121 were not run. Resolve the "
                "schema/fingerprint mismatch with an explicit reviewed disposition."
            )
            report["finished_at"] = datetime.now(timezone.utc).isoformat()
            REPORT_PATH.write_text(
                json.dumps(report, indent=2, default=str) + "\n"
            )
            print(
                f"{legacy_preflight['status']}: branch stopped at 0114; "
                f"0115–0118 not applied: {legacy_preflight!r}",
                file=sys.stderr,
            )
            return 2

        report["upgrade_to_head_output"] = _run_command(
            ["alembic", "upgrade", "head"], env
        )
        report["migration_applied"] = True
        report["alembic_graph_audit_output"] = _run_command(
            ["python", "scripts/audit_alembic_graph.py"], env
        )
        report["alembic_heads_output"] = _run_command(["alembic", "heads"], env)

        try:
            report["downgrade_rehearsal_output"] = _run_command(
                ["alembic", "downgrade", EXPECTED_PRE_IDENTITY_REVISION],
                env,
            )
            report["downgrade_rehearsal"] = "DOWNGRADED"
        except RuntimeError as exc:
            if "forward-only" not in str(exc).lower():
                raise
            report["downgrade_rehearsal_output"] = str(exc)[-12000:]
            report["downgrade_rehearsal"] = "EXPECTED_FORWARD_ONLY_BLOCK"

        report["post_downgrade_upgrade_output"] = _run_command(
            ["alembic", "upgrade", "head"], env
        )
        report["downgrade_upgrade_rehearsal"] = "PASS"

        conn = await _connect(raw_url, assume_migration_owner=True)
        try:
            after_identity = await _identity(conn)
            report["after_identity"] = after_identity
            if after_identity["project_id"] != EXPECTED_PROJECT_ID:
                raise RuntimeError("Neon project identity changed during rehearsal.")
            if after_identity["branch_id"] != EXPECTED_BRANCH_ID:
                raise RuntimeError("Neon branch identity changed during rehearsal.")
            if (
                after_identity["current_user"] != "nlc_migration_owner"
                or after_identity["session_user"] != "nlc_migration_user"
            ):
                raise RuntimeError("Migration connection identity changed after upgrade.")
            if after_identity["alembic_versions"] != [EXPECTED_HEAD_REVISION]:
                raise RuntimeError(
                    f"Expected one head {EXPECTED_HEAD_REVISION}; observed "
                    f"{after_identity['alembic_versions']!r}."
                )
            rule_parity = await conn.fetchrow(
                """
                SELECT
                    count(*) AS catalogue_rows,
                    count(*) FILTER (WHERE is_active IS TRUE) AS active_rows
                FROM public.legal_rules
                """
            )
            if (
                rule_parity["catalogue_rows"] not in {85, 86}
                or rule_parity["active_rows"] != 85
            ):
                raise RuntimeError(
                    "0125 catalogue identity parity failed: "
                    "0125 catalogue parity failed: "
                    f"{dict(rule_parity)!r}"
                )
            report["85_rule_catalogue_parity"] = dict(rule_parity)
            report["post_migration_schema_audit"] = (
                await _post_migration_schema_audit(conn)
            )
            after_counts = await _table_row_counts(conn)
            report["after_table_row_counts"] = after_counts
            report["security_audit"] = await _security_audit(conn)
        finally:
            await conn.close()
        report["app_role_spoof_audit"] = await _app_role_spoof_audit(app_raw_url)

        decreases = {
            table: {"before": count, "after": after_counts.get(table)}
            for table, count in before_counts.items()
            if after_counts.get(table) is None or after_counts[table] < count
        }
        report["row_count_decreases"] = decreases
        if decreases:
            raise RuntimeError(
                "Migration reduced or removed pre-existing table row counts; "
                f"manual data-preservation review required: {decreases!r}"
            )

        report["status"] = "PASS"
        report["finished_at"] = datetime.now(timezone.utc).isoformat()
        REPORT_PATH.write_text(json.dumps(report, indent=2, default=str) + "\n")
        print(
            "PASS: isolated restored Neon branch migrated from "
            f"{EXPECTED_START_REVISION} to {EXPECTED_HEAD_REVISION}; "
            "branch identity, row counts, RLS, role privileges, views and "
            "schema-only evidence tables verified."
        )
        return 0
    except Exception as exc:  # noqa: BLE001 - preserve the failure report for the operator
        report["status"] = "FAIL"
        report["error"] = str(exc)
        report["finished_at"] = datetime.now(timezone.utc).isoformat()
        REPORT_PATH.write_text(json.dumps(report, indent=2, default=str) + "\n")
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
