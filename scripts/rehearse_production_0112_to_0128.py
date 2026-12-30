#!/usr/bin/env python3
"""Rehearse the documented production 0112 schema through the current Alembic head on a disposable Neon child.

The script is pinned to the NLC production project and the preserved backup
branch. It captures immutable fingerprints for historical finding/score tables
and the exact legacy INC-001/INC-002/AGM-001 payloads before running Alembic.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import asyncpg
from sqlalchemy.engine import make_url

from app.db_url import prepare_asyncpg_connection
from canonical_architecture.statutory_rules import STATUTORY_RULE_REGISTRY

PROJECT_ID = "rapid-bonus-26545234"
PARENT_BRANCH_ID = "br-divine-glade-aovapmi5"
DATABASE = "neondb"
START_REVISION = "0112_runtime_acl_and_alembic_rls"
HEAD_REVISION = "0153_merge_traceability_and_rjsc_filing_heads"
AGM_MIGRATION_REVISION = "0125_reconcile_agm001_statutory_basis"
AGM_PRE_0125_REVISION = "0124_restore_85_rule_catalogue_parity"
AGM_POST_0125_REVISION = "0125_reconcile_agm001_statutory_basis"
AGM_POST_0126_REVISION = "0126_score_independent_rescue_workflow"
PREVIOUS_REVISION = "0122_rls_staff_scope_and_score_history"
TRACEABILITY_TABLES = ("legal_rule_provisions", "legal_provision_amendments")
# Substrings that must appear in each hardened constraint definition as
# rendered by pg_get_constraintdef (parenthesization is PostgreSQL's own).
_TRACEABILITY_CONSTRAINT_FRAGMENTS = {
    "legal_rule_provisions": {
        "ck_legal_rule_provision_legal_status": ("UNRESOLVED",),
        "ck_legal_rule_provision_effective_interval": (
            "effective_to IS NULL",
            "effective_from IS NOT NULL",
            "effective_to > effective_from",
        ),
        "ck_legal_rule_provision_exact_locator": ("btrim(section_number)",),
        "ck_legal_rule_provision_text_hash": ("[0-9a-f]",),
        "ck_legal_rule_provision_applicability_jsonb_array": (
            "jsonb_typeof(applicability_conditions)",
            "'array'",
        ),
        "ck_legal_rule_provision_exceptions_jsonb_array": (
            "jsonb_typeof(exceptions)",
            "'array'",
        ),
    },
    "legal_provision_amendments": {
        "ck_legal_provision_amendment_interval": (
            "effective_to IS NULL",
            "effective_from IS NOT NULL",
            "effective_to > effective_from",
        ),
        "ck_legal_provision_amendment_text_hash": ("[0-9a-f]",),
        "ck_legal_provision_amendment_text_hash_pair": (
            "amended_text IS NULL",
            "amended_text_sha256 IS NULL",
        ),
        "ck_legal_provision_amendment_transitional_jsonb_array": (
            "jsonb_typeof(transitional_provisions)",
            "'array'",
        ),
        "ck_legal_provision_amendment_savings_jsonb_array": (
            "jsonb_typeof(savings_provisions)",
            "'array'",
        ),
    },
}
HISTORICAL_TABLES = (
    "compliance_flags",
    "compliance_score_history",
    "compliance_evaluation_runs",
    "rescue_audit_log",
)
LEGACY_FINGERPRINTS = {
    "INC-001": {
        ("Certificate of Incorporation Not Obtained",
         "Section 9, Companies Act 1994 (Bangladesh)",
         "certificate_obtained == False"),
        ("Memorandum and Articles Not Filed",
         "Section 23, Companies Act 1994 (Bangladesh)",
         "moa_aoa_filed == False"),
    },
    "AGM-001": {
        ("First AGM Default",
         "Section 81, Companies Act 1994 (Bangladesh)",
         "first_agm_held == False AND days_since_incorporation > 548"),
    },
    "INC-002": {
        ("Memorandum and Articles Not Filed",
         "Section 11, Companies Act 1994 (Bangladesh)",
         "moa_filed == False OR aoa_filed == False"),
        ("Form III Not Filed",
         "Section 23, Companies Act 1994 (Bangladesh)",
         "paid_up_capital_bdt > 0 AND form_iii_filed == False AND days_since_incorporation > 28"),
    },
}
# Derive the evidence-report name from the rehearsed head so the release
# evidence can never appear to stop before the last migrated revision.
REPORT = Path(f"artifacts/neon-production-0112-to-{HEAD_REVISION.split('_')[0]}.json")



def _source_provenance() -> dict[str, Any]:
    """Bind rehearsal evidence to the exact, clean source checkout."""
    root = Path(__file__).resolve().parents[1]
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=root, check=True,
        capture_output=True, text=True,
    ).stdout.strip()
    expected_commit = os.environ.get("NLC_EXPECTED_SOURCE_SHA", "").strip()
    if expected_commit and commit != expected_commit:
        raise RuntimeError(
            f"Rehearsal checkout SHA {commit!r} does not match workflow SHA {expected_commit!r}."
        )
    dirty_status = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=all"], cwd=root,
        check=True, capture_output=True, text=True,
    ).stdout.splitlines()
    # CI jobs create, replace, and clean generated evidence under artifacts/.
    # These outputs are not source inputs; ignore all artifact-path status
    # entries (including tracked deletions) while retaining strict checks for
    # every source path. The exact source files consumed by the rehearsal are
    # independently SHA-256 recorded below.
    dirty = [
        line for line in dirty_status
        if not line[3:].strip('"').startswith("artifacts/")
    ]
    if dirty:
        raise RuntimeError(
            "Rehearsal requires a clean source checkout; refusing to report "
            f"evidence for modified/untracked source files: {dirty[:20]!r}"
        )
    tracked_inputs = [
        *sorted((root / "alembic" / "versions").glob("*.py")),
        root / "alembic.ini",
        root / "scripts" / "rehearse_production_0112_to_0128.py",
        root / ".github" / "workflows" / "production-0112-to-0122-rehearsal.yml",
    ]
    hashes = {}
    for path in tracked_inputs:
        if not path.is_file():
            raise RuntimeError(f"Required rehearsal source input is missing: {path}")
        hashes[str(path.relative_to(root))] = hashlib.sha256(path.read_bytes()).hexdigest()
    return {
        "repository": "nazmulbijoy9105-coder/nlc_platform",
        "commit_sha": commit,
        "expected_commit_sha": expected_commit or None,
        "workflow_run_id": os.environ.get("GITHUB_RUN_ID"),
        "workflow_run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "pull_request_number": os.environ.get("GITHUB_PR_NUMBER"),
        "checkout_clean": True,
        "input_sha256": hashes,
    }

def _url() -> str:
    raw = os.environ.get("MIGRATION_DATABASE_URL", "").strip()
    if not raw or "-pooler." in raw.lower():
        raise RuntimeError("A direct MIGRATION_DATABASE_URL is required.")
    return raw


async def _connect() -> asyncpg.Connection:
    url, args = prepare_asyncpg_connection(_url(), require_tls=True)
    dsn = make_url(url).set(drivername="postgresql").render_as_string(hide_password=False)
    conn = await asyncpg.connect(dsn, **args)
    identity = await conn.fetchrow(
        "SELECT session_user, current_user, current_database(), "
        "current_setting('neon.project_id', true) AS project_id, "
        "current_setting('neon.branch_id', true) AS branch_id"
    )
    if identity["session_user"] != "nlc_migration_user" or identity["current_user"] != "nlc_migration_user":
        await conn.close()
        raise RuntimeError("Expected nlc_migration_user login before SET ROLE.")
    if identity["current_database"] != DATABASE or identity["project_id"] != PROJECT_ID:
        await conn.close()
        raise RuntimeError(f"Wrong Neon target: {dict(identity)!r}")
    target_branch_id = (
        os.environ.get("NLC_TARGET_BRANCH_ID")
        or os.environ.get("NLC_REHEARSAL_BRANCH_ID")
    )
    if identity["branch_id"] != target_branch_id:
        await conn.close()
        raise RuntimeError("Connection does not point to the explicitly pinned Neon target branch.")
    await conn.execute("SET ROLE nlc_migration_owner")
    role = await conn.fetchrow("SELECT session_user, current_user")
    if role["session_user"] != "nlc_migration_user" or role["current_user"] != "nlc_migration_owner":
        await conn.close()
        raise RuntimeError("Could not assume nlc_migration_owner.")
    return conn


def _canonical(value: Any) -> str:
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            pass
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


async def _schema_inventory(conn: asyncpg.Connection) -> dict[str, Any]:
    """Capture deterministic PostgreSQL schema/security metadata for before/after evidence."""
    queries = {
        "columns": """SELECT table_schema, table_name, column_name, data_type, udt_name,
            is_nullable, column_default, character_maximum_length
            FROM information_schema.columns
            WHERE table_schema IN ('public','audit','nlc_private')
            ORDER BY 1,2,ordinal_position""",
        "constraints": """SELECT n.nspname AS schema_name, t.relname AS table_name,
            c.conname, c.contype, pg_get_constraintdef(c.oid, true) AS definition
            FROM pg_constraint c JOIN pg_class t ON t.oid=c.conrelid
            JOIN pg_namespace n ON n.oid=t.relnamespace
            WHERE n.nspname IN ('public','audit','nlc_private') ORDER BY 1,2,3""",
        "indexes": """SELECT schemaname, tablename, indexname, indexdef
            FROM pg_indexes WHERE schemaname IN ('public','audit','nlc_private')
            ORDER BY 1,2,3""",
        "triggers": """SELECT event_object_schema, event_object_table, trigger_name,
            action_timing, event_manipulation, action_statement
            FROM information_schema.triggers
            WHERE event_object_schema IN ('public','audit','nlc_private')
            ORDER BY 1,2,3,5""",
        "policies": """SELECT schemaname, tablename, policyname, permissive, roles,
            cmd, qual, with_check FROM pg_policies
            WHERE schemaname IN ('public','audit','nlc_private') ORDER BY 1,2,3""",
        "rls": """SELECT n.nspname AS schema_name, c.relname AS table_name,
            c.relrowsecurity AS rls_enabled, c.relforcerowsecurity AS rls_forced
            FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE n.nspname IN ('public','audit','nlc_private')
              AND c.relkind IN ('r','p') ORDER BY 1,2""",
        "grants": """SELECT table_schema, table_name, grantee, privilege_type, is_grantable
            FROM information_schema.table_privileges
            WHERE table_schema IN ('public','audit','nlc_private') ORDER BY 1,2,3,4""",
    }
    inventory = {
        name: [dict(row) for row in await conn.fetch(sql)]
        for name, sql in queries.items()
    }
    canonical = _canonical(inventory)
    return {
        "sha256": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
        "counts": {name: len(rows) for name, rows in inventory.items()},
        "objects": inventory,
    }


async def _rows_digest(conn: asyncpg.Connection, table: str) -> dict[str, Any]:
    exists = await conn.fetchval(
        "SELECT to_regclass($1) IS NOT NULL", f"public.{table}"
    )
    if not exists:
        raise RuntimeError(f"Required historical table public.{table} is missing.")
    rows = await conn.fetch(f'SELECT to_jsonb(t) AS payload FROM public."{table}" t ORDER BY to_jsonb(t)::text')
    digest = hashlib.sha256()
    for row in rows:
        digest.update(_canonical(row["payload"]).encode("utf-8"))
        digest.update(b"\n")
    return {"rows": len(rows), "sha256": digest.hexdigest()}


_LIVE_RULE_SQL = (
    "SELECT to_jsonb(r) AS payload, rule_name, statutory_basis, "
    "rule_condition ->> 'trigger' AS trigger "
    "FROM public.legal_rules r WHERE rule_id=$1"
)
_ARCHIVED_RULE_SQL = (
    "SELECT original_payload AS payload, "
    "original_payload ->> 'rule_name' AS rule_name, "
    "original_payload ->> 'statutory_basis' AS statutory_basis, "
    "original_payload -> 'rule_condition' ->> 'trigger' AS trigger "
    "FROM public.legal_rule_identity_archive "
    "WHERE legacy_rule_id=$1 ORDER BY captured_at, legacy_identity_key LIMIT 1"
)


async def _legacy_payloads(
    conn: asyncpg.Connection, *, from_archive: bool = False,
    agm001_from_history: bool = False,
) -> dict[str, Any]:
    """Capture the legacy before-images the postflight compares against.

    When resuming at 0124 or later, 0115 has already quarantined INC-001/INC-002,
    so their original payloads come from the append-only identity archive. Once
    0125 has run, AGM-001 is recovered from its immutable migration before-image.
    """
    output: dict[str, Any] = {}
    for rule_id, allowed in LEGACY_FINGERPRINTS.items():
        archived = from_archive and rule_id != "AGM-001"
        if rule_id == "AGM-001" and agm001_from_history:
            row = await conn.fetchrow(
                "SELECT previous_definition AS payload, "
                "previous_definition ->> 'rule_name' AS rule_name, "
                "previous_definition ->> 'statutory_basis' AS statutory_basis, "
                "previous_definition -> 'rule_condition' ->> 'trigger' AS trigger "
                "FROM public.legal_rule_versions "
                "WHERE rule_id=$1 AND migration_revision=$2",
                rule_id, AGM_MIGRATION_REVISION,
            )
        else:
            row = await conn.fetchrow(
                _ARCHIVED_RULE_SQL if archived else _LIVE_RULE_SQL, rule_id
            )
        if row is None:
            if rule_id == "INC-002":
                continue
            raise RuntimeError(f"{rule_id} is missing before migration reconciliation.")
        fingerprint = (row["rule_name"], row["statutory_basis"], row["trigger"])
        if fingerprint not in allowed:
            raise RuntimeError(f"{rule_id} does not match a known legacy fingerprint: {fingerprint!r}")
        payload = row["payload"]
        if isinstance(payload, str):
            payload = json.loads(payload)
        if not isinstance(payload, dict):
            raise RuntimeError(
                f"{rule_id} before-image is not a JSON object: {type(payload).__name__}"
            )
        output[rule_id] = payload
    return output


async def _rule_payload(conn: asyncpg.Connection, rule_id: str) -> dict[str, Any]:
    row = await conn.fetchrow(
        "SELECT to_jsonb(r) AS payload FROM public.legal_rules r WHERE rule_id=$1",
        rule_id,
    )
    if row is None:
        raise RuntimeError(f"{rule_id} is missing at the 0125 migration boundary.")
    payload = row["payload"]
    if isinstance(payload, str):
        payload = json.loads(payload)
    if not isinstance(payload, dict):
        raise RuntimeError(f"{rule_id} migration-boundary payload is not a JSON object.")
    return payload


async def _alembic_revision(conn: asyncpg.Connection) -> list[str]:
    rows = await conn.fetch("SELECT version_num FROM public.alembic_version ORDER BY version_num")
    return [row["version_num"] for row in rows]


async def _rescue_plan_schema_parity(conn: asyncpg.Connection) -> dict[str, Any]:
    columns = await conn.fetch(
        "SELECT column_name, is_nullable, column_default "
        "FROM information_schema.columns "
        "WHERE table_schema='public' AND table_name='rescue_plans' "
        "AND column_name IN ('initial_score', 'workflow_mode')"
    )
    by_name = {row["column_name"]: dict(row) for row in columns}
    if set(by_name) != {"initial_score", "workflow_mode"}:
        raise RuntimeError(f"0126 rescue-plan columns missing: {sorted(by_name)!r}")
    if by_name["initial_score"]["is_nullable"] != "YES":
        raise RuntimeError("0126 did not make rescue_plans.initial_score nullable.")
    workflow_mode = by_name["workflow_mode"]
    if (
        workflow_mode["is_nullable"] != "NO"
        or "STATUTORY_ACTION_AUTHORIZED" not in str(workflow_mode["column_default"])
    ):
        raise RuntimeError(f"0126 workflow_mode default/nullability mismatch: {workflow_mode!r}")

    index = await conn.fetchrow(
        "SELECT i.indisunique AS is_unique, "
        "pg_get_expr(i.indpred, i.indrelid) AS predicate "
        "FROM pg_index i "
        "JOIN pg_class c ON c.oid=i.indexrelid "
        "JOIN pg_namespace n ON n.oid=c.relnamespace "
        "WHERE n.nspname='public' "
        "AND c.relname='uq_rescue_plans_one_active_per_company'"
    )
    if (
        index is None
        or not index["is_unique"]
        or "is_active IS TRUE" not in str(index["predicate"])
    ):
        raise RuntimeError(f"0127 partial unique active-plan index mismatch: {index!r}")

    duplicates = await conn.fetch(
        "SELECT company_id, count(*) AS active_count "
        "FROM public.rescue_plans WHERE is_active IS TRUE "
        "GROUP BY company_id HAVING count(*) > 1"
    )
    if duplicates:
        raise RuntimeError(
            "0127 left duplicate active rescue plans: "
            f"{[dict(row) for row in duplicates]!r}"
        )
    active_count = await conn.fetchval(
        "SELECT count(*) FROM public.rescue_plans WHERE is_active IS TRUE"
    )
    return {
        "initial_score_nullable": True,
        "workflow_mode_non_null_default": workflow_mode["column_default"],
        "active_plan_unique_index": dict(index),
        "active_plan_rows_after_migration": active_count,
        "duplicate_active_company_count": 0,
    }


async def _active_plan_duplicate_preflight(conn: asyncpg.Connection) -> list[dict[str, Any]]:
    rows = await conn.fetch(
        "SELECT company_id, count(*) AS active_count "
        "FROM public.rescue_plans WHERE is_active IS TRUE "
        "GROUP BY company_id HAVING count(*) > 1 ORDER BY company_id"
    )
    return [dict(row) for row in rows]


async def _postflight(
    conn: asyncpg.Connection,
    before_tables: dict[str, Any],
    before_rules: dict[str, Any],
    agm001_before_0125: dict[str, Any],
) -> dict[str, Any]:
    after_tables = {table: await _rows_digest(conn, table) for table in HISTORICAL_TABLES}
    if before_tables != after_tables:
        raise RuntimeError(f"Historical finding/score data changed: before={before_tables!r}, after={after_tables!r}")

    archive = await conn.fetch(
        "SELECT legacy_rule_id, original_payload, payload_sha256 "
        "FROM public.legal_rule_identity_archive ORDER BY legacy_rule_id"
    )
    archived = {row["legacy_rule_id"]: row for row in archive}
    migration_history_verified = []
    for rule_id, original in before_rules.items():
        if rule_id == "AGM-001":
            original = agm001_before_0125
            history = await conn.fetch(
                "SELECT version, change_reason, changed_by, actor_type, "
                "migration_revision, previous_definition "
                "FROM public.legal_rule_versions "
                "WHERE rule_id=$1 AND migration_revision=$2",
                rule_id,
                AGM_MIGRATION_REVISION,
            )
            if len(history) != 1:
                raise RuntimeError(
                    f"0125 did not create exactly one AGM-001 migration history row: {len(history)}"
                )
            history_row = history[0]
            if (
                history_row["actor_type"] != "MIGRATION"
                or history_row["changed_by"] is not None
                or history_row["migration_revision"] != AGM_MIGRATION_REVISION
                or history_row["version"] != original.get("rule_version")
                or not history_row["change_reason"]
                or _canonical(history_row["previous_definition"]) != _canonical(original)
            ):
                raise RuntimeError(
                    "0125 AGM-001 migration history does not preserve the exact before-image: "
                    f"{dict(history_row)!r}"
                )
            # 0128 must preserve the exact 0125-current catalogue row,
            # then advance its version once more while replacing only the
            # fixed-day description/condition and audit timestamps.
            history_0128 = await conn.fetch(
                "SELECT version, change_reason, changed_by, actor_type, "
                "migration_revision, previous_definition "
                "FROM public.legal_rule_versions "
                "WHERE rule_id=$1 AND migration_revision=$2",
                rule_id,
                "0128_agm001_calendar_month_definition",
            )
            if len(history_0128) != 1:
                raise RuntimeError(
                    "0128 did not create exactly one AGM-001 migration history row: "
                    f"{len(history_0128)}"
                )
            history_0128_row = history_0128[0]
            before_0128 = history_0128_row["previous_definition"]
            if isinstance(before_0128, str):
                before_0128 = json.loads(before_0128)
            version_after_0125 = str(original.get("rule_version", ""))
            version_parts = version_after_0125.split(".")
            if not version_after_0125 or any(not part.isdigit() for part in version_parts):
                raise RuntimeError("0125 AGM-001 version is not numeric.")
            version_parts[-1] = str(int(version_parts[-1]) + 1)
            expected_0128_history_version = ".".join(version_parts)
            version_parts[-1] = str(int(version_parts[-1]) + 1)
            stable_fields = set(before_0128 or {}) - {
                "statutory_basis", "description", "rule_condition", "rule_version",
                "last_modified_at", "updated_at",
            }
            if (
                not isinstance(before_0128, dict)
                or set(before_0128) != set(original)
                or any(before_0128.get(field) != original.get(field) for field in stable_fields)
                or history_0128_row["actor_type"] != "MIGRATION"
                or history_0128_row["changed_by"] is not None
                or history_0128_row["migration_revision"] != "0128_agm001_calendar_month_definition"
                or not history_0128_row["change_reason"]
                or history_0128_row["version"] != expected_0128_history_version
                or not isinstance(before_0128, dict)
                or before_0128.get("rule_version") != expected_0128_history_version
                or before_0128.get("statutory_basis") != "Section 81(1), Companies Act 1994 (Bangladesh)"
                or before_0128.get("description") != original.get("description")
                or before_0128.get("rule_condition") != original.get("rule_condition")
            ):
                raise RuntimeError(
                    "0128 AGM-001 migration history does not preserve the exact 0125-current before-image: "
                    f"{dict(history_0128_row)!r}"
                )
            migration_history_verified.append(rule_id)
            migration_history_verified.append("AGM-001@0128")
            continue
        row = archived.get(rule_id)
        if row is None:
            raise RuntimeError(f"0115 did not archive {rule_id}.")
        original_json = _canonical(original)
        archived_json = _canonical(row["original_payload"])
        if original_json != archived_json:
            raise RuntimeError(f"0115 archive payload differs from original {rule_id}.")
        expected_hash = hashlib.sha256(original_json.encode("utf-8")).hexdigest()
        if row["payload_sha256"] != expected_hash:
            raise RuntimeError(f"0115 archive SHA-256 mismatch for {rule_id}.")

    legacy_rows = await conn.fetch(
        "SELECT rule_id, is_active, default_severity, score_impact, "
        "is_black_override, verification_status, statutory_basis, rule_version, "
        "to_jsonb(r) AS payload FROM public.legal_rules r "
        "WHERE rule_id = ANY($1::text[]) ORDER BY rule_id",
        list(before_rules),
    )
    by_rule = {row["rule_id"]: dict(row) for row in legacy_rows}
    inc001 = by_rule.get("INC-001")
    if (
        inc001 is None
        or not inc001["is_active"]
        or inc001["default_severity"] != "NOT_EVALUATED"
        or inc001["score_impact"] != 0
        or inc001["is_black_override"]
        or inc001["verification_status"] != "PENDING"
    ):
        raise RuntimeError(
            f"INC-001 85-ID catalogue activation parity failed: {inc001!r}"
        )
    agm001 = by_rule.get("AGM-001")
    if (
        agm001 is None
        or not agm001["is_active"]
        or agm001["statutory_basis"] != "Section 81(1), Companies Act 1994 (Bangladesh)"
    ):
        raise RuntimeError(
            f"AGM-001 canonical catalogue identity was not reconciled: {agm001!r}"
        )
    original_agm001 = before_rules["AGM-001"]
    original_agm001 = agm001_before_0125
    previous_version = str(original_agm001["rule_version"])
    version_parts = previous_version.split(".")
    if any(not part.isdigit() for part in version_parts):
        raise RuntimeError(f"AGM-001 has a non-numeric prior version: {previous_version!r}")
    version_parts[-1] = str(int(version_parts[-1]) + 1)  # 0125
    version_parts[-1] = str(int(version_parts[-1]) + 1)  # 0128
    expected_agm001_version = ".".join(version_parts)
    if agm001["rule_version"] != expected_agm001_version:
        raise RuntimeError(
            "AGM-001 version history was not advanced exactly once: "
            f"expected={expected_agm001_version!r}, actual={agm001['rule_version']!r}"
        )
    current_agm001 = agm001["payload"]
    if isinstance(current_agm001, str):
        current_agm001 = json.loads(current_agm001)
    if not isinstance(current_agm001, dict):
        raise RuntimeError("AGM-001 current row payload is not a JSON object")
    before_compare = dict(original_agm001)
    current_compare = dict(current_agm001)
    mutable_fields = (
        "statutory_basis", "description", "rule_condition", "rule_version",
        "last_modified_at", "updated_at",
    )
    for field in mutable_fields:
        before_compare.pop(field, None)
        current_compare.pop(field, None)
    if current_compare != before_compare:
        raise RuntimeError(
            "0125/0128 changed AGM-001 fields beyond the approved citation, "
            "calendar-month definition, version, and timestamps"
        )
    expected_description = (
        "First AGM must be held within 18 calendar months of incorporation. "
        "Calculate with calendar-month arithmetic; do not use a fixed-day approximation."
    )
    expected_condition = {
        "check_fn": "check_agm_001",
        "trigger": (
            "agm_history_verified == True AND agm_count == 0 AND "
            "today > add_calendar_months(incorporation_date, 18)"
        ),
        "data_points": ["agm_history_verified", "incorporation_date", "agm_count"],
    }
    if (
        current_agm001.get("description") != expected_description
        or current_agm001.get("rule_condition") != expected_condition
    ):
        raise RuntimeError("0128 AGM-001 calendar-month definition is not canonical.")

    inc002 = by_rule.get("INC-002")
    if inc002 is not None and (
        inc002["is_active"]
        or inc002["default_severity"] != "NOT_EVALUATED"
        or inc002["score_impact"] != 0
        or inc002["is_black_override"]
        or inc002["verification_status"] != "PENDING"
    ):
        raise RuntimeError(
            f"Legacy INC-002 row was not safely retired: {inc002!r}"
        )

    required_tables = (
        "legal_rule_identity_archive", "legal_rule_identities", "legal_rule_aliases",
        "legal_rule_revisions", "compliance_finding_bindings",
        "compliance_finding_evidence", "legal_rule_finding_contexts",
        "legal_rule_finding_context_reviews",
    )
    missing = [name for name in required_tables if not await conn.fetchval("SELECT to_regclass($1) IS NOT NULL", f"public.{name}")]
    if missing:
        raise RuntimeError(f"Canonical identity/evidence migration tables missing: {missing!r}")

    identity_counts = await conn.fetchrow("""
        SELECT
            (SELECT count(*) FROM public.legal_rule_identities) AS identities,
            (SELECT count(*) FROM public.legal_rule_identities
              WHERE identity_status = 'ACTIVE') AS active_identities,
            (SELECT count(*) FROM public.legal_rule_aliases) AS aliases,
            (SELECT count(*) FROM public.legal_rule_aliases
              WHERE resolution_status = 'UNRESOLVED') AS unresolved_aliases,
            (SELECT count(*) FROM public.legal_rule_aliases
              WHERE resolution_status = 'RESOLVED') AS resolved_aliases,
            (SELECT count(*) FROM public.legal_rule_aliases
              WHERE source_namespace = 'NLC_ENGINE_REGISTRY_V2') AS engine_aliases,
            (SELECT count(*) FROM public.legal_rule_aliases
              WHERE source_namespace <> 'NLC_ENGINE_REGISTRY_V2') AS other_source_aliases,
            (SELECT count(*) FROM public.legal_rule_aliases
              WHERE historical_rule_id = '') AS empty_alias_ids,
            (SELECT count(*) FROM public.legal_rule_aliases
              WHERE source_namespace = 'NLC_ENGINE_REGISTRY_V2'
                AND historical_rule_id = 'INC-001') AS inc001_engine_aliases,
            (SELECT count(*) FROM public.legal_rule_aliases
              WHERE source_namespace = 'NLC_ENGINE_REGISTRY_V2'
                AND historical_rule_id = 'INC-002') AS inc002_engine_aliases,
            (SELECT count(*) FROM public.legal_rule_revisions) AS revisions
    """)
    expected_identity_counts = {
        "identities": 170,
        "active_identities": 85,
        "aliases": 169,
        "unresolved_aliases": 169,
        "resolved_aliases": 0,
        "engine_aliases": 85,
        "other_source_aliases": 84,
        "empty_alias_ids": 0,
        "inc001_engine_aliases": 1,
        "inc002_engine_aliases": 0,
        "revisions": 0,
    }
    if dict(identity_counts) != expected_identity_counts:
        raise RuntimeError(
            "Canonical engine identities/aliases are incomplete or incorrectly resolved: "
            f"actual={dict(identity_counts)!r} expected={expected_identity_counts!r}"
        )
    alias_rows = await conn.fetch("""
        SELECT historical_rule_id
          FROM public.legal_rule_aliases
         WHERE source_namespace = 'NLC_ENGINE_REGISTRY_V2'
    """)
    actual_alias_ids = {row["historical_rule_id"] for row in alias_rows}
    expected_alias_ids = set(STATUTORY_RULE_REGISTRY)
    if actual_alias_ids != expected_alias_ids:
        raise RuntimeError(
            "Canonical engine alias IDs do not exactly match the static registry: "
            f"missing={sorted(expected_alias_ids - actual_alias_ids)!r}, "
            f"unexpected={sorted(actual_alias_ids - expected_alias_ids)!r}"
        )

    binding_counts = {
        table: await conn.fetchval(f'SELECT count(*) FROM public."{table}"')
        for table in ("compliance_finding_bindings", "compliance_finding_evidence")
    }
    if any(binding_counts.values()):
        raise RuntimeError(
            "Identity/evidence migrations unexpectedly backfilled historical findings: "
            f"{binding_counts!r}"
        )

    score_history = await conn.fetchrow(
        "SELECT c.relrowsecurity AS rls, c.relforcerowsecurity AS force_rls, "
        "EXISTS (SELECT 1 FROM pg_trigger t WHERE t.tgrelid=c.oid "
        "AND t.tgname='trg_compliance_score_history_append_only' AND NOT t.tgisinternal) AS append_only "
        "FROM pg_class c WHERE c.oid='public.compliance_score_history'::regclass"
    )
    if not score_history["rls"] or not score_history["force_rls"] or not score_history["append_only"]:
        raise RuntimeError(f"Score history append-only/RLS invariant missing: {dict(score_history)!r}")

    role_boundary = await conn.fetchrow(
        "SELECT pg_has_role('nlc_migration_user', 'nlc_migration_owner', 'SET') AS migration_set, "
        "pg_has_role('nlc_app_role', 'nlc_migration_owner', 'SET') AS app_set"
    )
    if not role_boundary["migration_set"] or role_boundary["app_set"]:
        raise RuntimeError(f"Migration role boundary is not least-privilege: {dict(role_boundary)!r}")

    legal_rule_guard = await conn.fetchval(
        "SELECT pg_get_functiondef('public.nlc_require_legal_rule_version_snapshot()'::regprocedure)"
    )
    if (
        "session_user = 'nlc_migration_user'" not in legal_rule_guard
        or "pg_has_role(session_user, 'nlc_migration_owner', 'SET')" not in legal_rule_guard
    ):
        raise RuntimeError("Legal-rule guard does not recognize only the scoped migration login/owner pair.")

    return {
        "historical_table_fingerprints_before": before_tables,
        "historical_table_fingerprints_after": after_tables,
        "legacy_archive_verified": sorted(
            rule_id for rule_id in before_rules if rule_id != "AGM-001"
        ),
        "migration_version_history_verified": migration_history_verified,
        "legacy_rule_catalogue_states": [dict(row) for row in legacy_rows],
        "required_identity_evidence_tables": list(required_tables),
        "canonical_identity_seed_counts": dict(identity_counts),
        "historical_finding_binding_rows_after_migration": binding_counts,
        "score_history_invariants": dict(score_history),
        "scoped_migration_guard_exception_verified": True,
        "migration_role_boundary": dict(role_boundary),
    }


async def _legal_traceability_hardening_parity(conn: asyncpg.Connection) -> dict[str, Any]:
    """Fail closed unless both append-only legal traceability tables carry
    exactly the hardened production contract: forced RLS, the signed-read and
    super-admin-insert policies for nlc_app_role, SELECT+INSERT-only grants,
    the append-only and statement-level TRUNCATE guards, database-computed
    text digests, the tightened evidence constraints, the stable chronology
    and idempotency keys, and the expanded release-event vocabulary."""
    hardening: dict[str, Any] = {}
    for table in TRACEABILITY_TABLES:
        rls = await conn.fetchrow(
            "SELECT c.relrowsecurity AS rls, c.relforcerowsecurity AS force_rls "
            "FROM pg_class c WHERE c.oid = $1::regclass",
            f"public.{table}",
        )
        if rls is None or not rls["rls"] or not rls["force_rls"]:
            raise RuntimeError(
                f"{table} does not have forced RLS: {dict(rls) if rls else None!r}"
            )

        policies = {
            row["policyname"]: row
            for row in await conn.fetch(
                "SELECT policyname, cmd, roles, qual, with_check FROM pg_policies "
                "WHERE schemaname='public' AND tablename=$1",
                table,
            )
        }
        for policy_name, expected_cmd in (
            (f"{table}_signed_read", "SELECT"),
            (f"{table}_super_admin_insert", "INSERT"),
        ):
            policy = policies.get(policy_name)
            if (
                policy is None
                or policy["cmd"] != expected_cmd
                or list(policy["roles"] or []) != ["nlc_app_role"]
            ):
                raise RuntimeError(
                    f"{table} is missing the {expected_cmd} RLS policy "
                    f"{policy_name} scoped to nlc_app_role: {policy!r}"
                )
        if "nlc_current_user_context_valid()" not in (policies[f"{table}_signed_read"]["qual"] or ""):
            raise RuntimeError(f"{table} signed-read policy lost its context-valid predicate")
        insert_check = policies[f"{table}_super_admin_insert"]["with_check"] or ""
        if (
            "nlc_current_user_context_valid()" not in insert_check
            or "nlc_current_user_is_super_admin()" not in insert_check
            or "nlc_current_user_id()" not in insert_check
        ):
            raise RuntimeError(
                f"{table} super-admin insert policy lost its actor-bound predicate"
            )

        grants = {
            (row["grantee"], row["privilege_type"])
            for row in await conn.fetch(
                "SELECT grantee, privilege_type FROM information_schema.role_table_grants "
                "WHERE table_schema='public' AND table_name=$1",
                table,
            )
        }
        if grants != {("nlc_app_role", "SELECT"), ("nlc_app_role", "INSERT")}:
            raise RuntimeError(
                f"{table} grants are not exactly SELECT+INSERT for nlc_app_role: "
                f"{sorted(grants)!r}"
            )

        triggers = {
            row["tgname"]: row["definition"]
            for row in await conn.fetch(
                "SELECT t.tgname, pg_get_triggerdef(t.oid) AS definition "
                "FROM pg_trigger t WHERE t.tgrelid = $1::regclass AND NOT t.tgisinternal",
                f"public.{table}",
            )
        }
        if "BEFORE UPDATE OR DELETE" not in triggers.get(f"{table}_append_only", ""):
            raise RuntimeError(f"{table} append-only trigger is missing or not BEFORE UPDATE OR DELETE")
        truncate_guard = triggers.get(f"{table}_truncate_guard", "")
        if "BEFORE TRUNCATE" not in truncate_guard or "FOR EACH STATEMENT" not in truncate_guard:
            raise RuntimeError(f"{table} statement-level BEFORE TRUNCATE guard is missing")

        hash_trigger_name = {
            "legal_rule_provisions": "legal_rule_provisions_text_hash_guard",
            "legal_provision_amendments": "legal_provision_amendments_text_hash_guard",
        }[table]
        if "BEFORE INSERT" not in triggers.get(hash_trigger_name, ""):
            raise RuntimeError(
                f"{table} database-computed digest trigger is missing: {hash_trigger_name}"
            )

        constraints = {
            row["conname"]: row["definition"]
            for row in await conn.fetch(
                "SELECT c.conname, pg_get_constraintdef(c.oid, true) AS definition "
                "FROM pg_constraint c WHERE c.conrelid = $1::regclass",
                f"public.{table}",
            )
        }
        for constraint_name, fragments in _TRACEABILITY_CONSTRAINT_FRAGMENTS[table].items():
            definition = constraints.get(constraint_name)
            if definition is None or any(fragment not in definition for fragment in fragments):
                raise RuntimeError(
                    f"{table} hardened constraint {constraint_name} is missing or "
                    f"weakened: {definition!r}"
                )
        if "SUPPORTED" in constraints.get("ck_legal_rule_provision_legal_status", ""):
            raise RuntimeError(
                "legal_rule_provisions may again be created with a non-UNRESOLVED status"
            )

        sequence_column = await conn.fetchrow(
            "SELECT is_identity FROM information_schema.columns "
            "WHERE table_schema='public' AND table_name=$1 AND column_name='sequence_no'",
            table,
        )
        if sequence_column is None or not sequence_column["is_identity"]:
            raise RuntimeError(f"{table} is missing the identity sequence_no chronology key")
        idempotency_column = await conn.fetchrow(
            "SELECT data_type FROM information_schema.columns "
            "WHERE table_schema='public' AND table_name=$1 "
            "AND column_name='idempotency_key_sha256'",
            table,
        )
        if idempotency_column is None or idempotency_column["data_type"] != "character varying":
            raise RuntimeError(f"{table} is missing the idempotency_key_sha256 replay key")
        indexes = {
            row["indexname"]
            for row in await conn.fetch(
                "SELECT indexname FROM pg_indexes "
                "WHERE schemaname='public' AND tablename=$1",
                table,
            )
        }
        for index_name in (f"ix_{table}_sequence", f"ix_{table}_idempotency"):
            if index_name not in indexes:
                raise RuntimeError(f"{table} is missing the {index_name} index")

        hardening[table] = {
            "forced_rls": True,
            "policies": sorted(policies),
            "grants": sorted(f"{grantee}:{privilege}" for grantee, privilege in grants),
            "triggers": sorted(triggers),
            "hardened_constraints": sorted(
                _TRACEABILITY_CONSTRAINT_FRAGMENTS[table]
            ),
            "sequence_no_identity": True,
            "idempotency_key": True,
        }

    provision_hash_fn = await conn.fetchval(
        "SELECT pg_get_functiondef("
        "'public.nlc_compute_legal_provision_text_hash()'::regprocedure)"
    )
    if (
        not provision_hash_fn
        or "sha256" not in provision_hash_fn
        or "convert_to" not in provision_hash_fn
        or "exact_text_sha256" not in provision_hash_fn
    ):
        raise RuntimeError(
            "Provision digest trigger does not compute sha256 of the exact text"
        )
    amendment_hash_fn = await conn.fetchval(
        "SELECT pg_get_functiondef("
        "'public.nlc_compute_legal_amendment_text_hash()'::regprocedure)"
    )
    if (
        not amendment_hash_fn
        or "sha256" not in amendment_hash_fn
        or "convert_to" not in amendment_hash_fn
        or "amended_text_sha256" not in amendment_hash_fn
    ):
        raise RuntimeError(
            "Amendment digest trigger does not compute sha256 of the amended text"
        )

    event_type_definition = await conn.fetchval(
        "SELECT pg_get_constraintdef(c.oid, true) FROM pg_constraint c "
        "WHERE c.conrelid='public.legal_rule_release_events'::regclass "
        "AND c.conname='ck_legal_release_event_type'"
    )
    for event_type in ("RULE_PROVISION_MAPPED", "PROVISION_AMENDMENT_RECORDED"):
        if not event_type_definition or event_type not in event_type_definition:
            raise RuntimeError(
                "Legal release-event vocabulary does not include the "
                f"traceability event {event_type}"
            )
    event_shape_definition = await conn.fetchval(
        "SELECT pg_get_constraintdef(c.oid, true) FROM pg_constraint c "
        "WHERE c.conrelid='public.legal_rule_release_events'::regclass "
        "AND c.conname='ck_legal_release_event_shape'"
    )
    if (
        not event_shape_definition
        or "RULE_PROVISION_MAPPED" not in event_shape_definition
        or "PROVISION_AMENDMENT_RECORDED" not in event_shape_definition
        or "source_id IS NOT NULL" not in event_shape_definition
    ):
        raise RuntimeError("Legal release-event shape lost its traceability branch")

    hardening["release_event_vocabulary_expanded"] = True
    return hardening


async def _application_role_parity() -> dict[str, Any]:
    """Prove the runtime connection is distinct and cannot own or migrate schema."""
    raw = os.environ.get("APP_DATABASE_URL", "").strip()
    if not raw or make_url(raw).username != "nlc_app_role":
        raise RuntimeError("APP_DATABASE_URL must use the dedicated nlc_app_role login.")
    url, args = prepare_asyncpg_connection(raw, require_tls=True)
    dsn = make_url(url).set(drivername="postgresql").render_as_string(hide_password=False)
    app_conn = await asyncpg.connect(dsn, **args)
    try:
        row = await app_conn.fetchrow(
            """
            SELECT session_user, current_user, current_database(),
                   current_setting('neon.project_id', true) AS project_id,
                   current_setting('neon.branch_id', true) AS branch_id,
                   r.rolsuper, r.rolbypassrls, r.rolcreatedb, r.rolcreaterole,
                   has_database_privilege(r.oid, current_database(), 'CREATE') AS db_create,
                   has_schema_privilege(r.oid, 'public', 'CREATE') AS schema_create,
                   (SELECT count(*) FROM pg_class c
                     JOIN pg_namespace n ON n.oid=c.relnamespace
                    WHERE n.nspname IN ('public','nlc_private','audit')
                      AND c.relkind IN ('r','p','v','m','S','f','i','I')
                      AND c.relowner=r.oid) AS owned_relations
              FROM pg_roles r WHERE r.rolname=current_user
            """
        )
        expected_branch = os.environ.get("NLC_TARGET_BRANCH_ID") or os.environ.get("NLC_REHEARSAL_BRANCH_ID")
        if row is None or (
            row["session_user"] != "nlc_app_role"
            or row["current_user"] != "nlc_app_role"
            or row["current_database"] != DATABASE
            or row["project_id"] != PROJECT_ID
            or row["branch_id"] != expected_branch
            or row["rolsuper"] or row["rolbypassrls"] or row["rolcreatedb"]
            or row["rolcreaterole"] or row["db_create"] or row["schema_create"]
            or row["owned_relations"] != 0
        ):
            raise RuntimeError(f"Application role is not least-privilege or target-pinned: {dict(row) if row else None!r}")
        return dict(row)
    finally:
        await app_conn.close()


async def _audit_view_parity() -> dict[str, Any]:
    raw = os.environ.get("NLC_AUDIT_DATABASE_URL", "").strip()
    if not raw:
        raise RuntimeError("NLC_AUDIT_DATABASE_URL is required for restricted-view verification.")
    if make_url(raw).username != "nlc_ci_audit_role":
        raise RuntimeError("Audit-view verification must use nlc_ci_audit_role.")
    url, args = prepare_asyncpg_connection(raw, require_tls=True)
    dsn = make_url(url).set(drivername="postgresql").render_as_string(hide_password=False)
    audit_conn = await asyncpg.connect(dsn, **args)
    try:
        expected_branch_id = (
            os.environ.get("NLC_TARGET_BRANCH_ID")
            or os.environ.get("NLC_REHEARSAL_BRANCH_ID")
        )
        role = await audit_conn.fetchrow(
            """
            SELECT session_user, current_user, current_database(),
                   current_setting('neon.project_id', true) AS project_id,
                   current_setting('neon.branch_id', true) AS branch_id,
                   r.rolsuper, r.rolbypassrls, r.rolcreatedb, r.rolcreaterole,
                   has_schema_privilege(r.oid, 'audit', 'CREATE') AS audit_create,
                   has_table_privilege(r.oid, 'audit.production_release_parity', 'SELECT') AS can_read_view,
                   has_table_privilege(r.oid, 'audit.production_release_parity', 'INSERT') AS can_insert_view
              FROM pg_roles r WHERE r.rolname=current_user
            """
        )
        if role is None or (
            role["session_user"] != "nlc_ci_audit_role"
            or role["current_user"] != "nlc_ci_audit_role"
            or role["current_database"] != DATABASE
            or role["project_id"] != PROJECT_ID
            or role["branch_id"] != expected_branch_id
            or role["rolsuper"] or role["rolbypassrls"] or role["rolcreatedb"]
            or role["rolcreaterole"] or role["audit_create"]
            or not role["can_read_view"] or role["can_insert_view"]
        ):
            raise RuntimeError(f"Audit role is not read-only or target-pinned: {dict(role) if role else None!r}")
        actual_branch_id = await audit_conn.fetchval(
            "SELECT current_setting('neon.branch_id', true)"
        )
        if not expected_branch_id or actual_branch_id != expected_branch_id:
            raise RuntimeError(
                "Restricted audit connection is not pinned to the same Neon branch "
                f"as the migration target: expected={expected_branch_id!r}, "
                f"actual={actual_branch_id!r}"
            )
        row = await audit_conn.fetchrow("SELECT * FROM audit.production_release_parity")
        if row is None:
            raise RuntimeError("Restricted audit role cannot read audit.production_release_parity.")
        result = dict(row)
        required_true = (
            "identity_archive_present", "identities_present", "aliases_present",
            "revisions_present", "finding_bindings_present", "finding_evidence_present",
            "finding_contexts_present", "finding_context_reviews_present",
            "score_history_rls_forced", "score_history_append_only_trigger",
            "score_history_app_mutation_revoked", "score_history_mutation_policies_absent",
            "users_write_scope_restricted", "users_credential_reads_scoped",
            "membership_write_scope_restricted", "membership_reads_scoped",
            "app_role_cannot_bypass_rls", "migration_role_isolated",
            "legal_rule_migration_guard_scoped", "core_tenant_rls_forced",
            "inc001_quarantined", "inc002_quarantined",
        )
        failed = [key for key in required_true if result.get(key) is not True]
        actual_revision = result.get("alembic_revision")
        if actual_revision not in {
            HEAD_REVISION,
            AGM_PRE_0125_REVISION,
            AGM_POST_0125_REVISION,
            AGM_POST_0126_REVISION,
            PREVIOUS_REVISION,
        } or failed:
            raise RuntimeError(
                f"Restricted audit view parity failed: revision={actual_revision!r}; "
                f"failed={failed!r}"
            )
        if result.get("identity_archive_rows") != 2:
            raise RuntimeError("Expected exactly the two preserved legacy identity collision records.")
        expected_identity_counts = (
            {
                "canonical_identity_rows": 85,
                "canonical_alias_rows": 85,
                "unresolved_alias_rows": 85,
                "resolved_alias_rows": 0,
                "canonical_revision_rows": 0,
            }
            if actual_revision == PREVIOUS_REVISION
            else {
                "canonical_identity_rows": 170,
                "canonical_alias_rows": 169,
                "unresolved_alias_rows": 169,
                "resolved_alias_rows": 0,
                "canonical_revision_rows": 0,
            }
        )
        actual_identity_counts = {
            key: result.get(key) for key in expected_identity_counts
        }
        if actual_identity_counts != expected_identity_counts:
            raise RuntimeError(
                f"Restricted audit view canonical identity counts mismatch: {actual_identity_counts!r}"
            )
        if actual_revision in {
            HEAD_REVISION,
            AGM_PRE_0125_REVISION,
            AGM_POST_0125_REVISION,
            AGM_POST_0126_REVISION,
        }:
            if result.get("active_legal_rule_rows") != 85:
                raise RuntimeError(
                    "0125 requires exactly 85 active catalogue rows "
                    f"(observed {result.get('active_legal_rule_rows')!r})."
                )
        if result.get("historical_finding_binding_rows") != 0 or result.get("historical_finding_evidence_rows") != 0:
            raise RuntimeError("Restricted audit view reports historical finding backfill.")
        return result
    finally:
        await audit_conn.close()


async def main() -> None:
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    conn = await _connect()
    started = datetime.now(timezone.utc).isoformat()
    source_provenance = _source_provenance()
    try:
        identity = dict(await conn.fetchrow(
            "SELECT session_user, current_user, current_database(), "
            "current_setting('neon.project_id', true) AS project_id, "
            "current_setting('neon.branch_id', true) AS branch_id"
        ))
        revisions = await _alembic_revision(conn)
        if revisions != [START_REVISION]:
            raise RuntimeError(
                "Fresh disposable rehearsal must start at exactly "
                f"{START_REVISION}; observed {revisions!r}. "
                "Intermediate, already-upgraded, missing, or multiple revision "
                "states require a separately reviewed baseline contract."
            )
        resume_from_0122 = False
        resume_from_0124 = False
        resume_from_0125 = False
        resume_from_0126 = False
        resume_after_agm_migration = False
        schema_before = await _schema_inventory(conn)
        before_tables = {table: await _rows_digest(conn, table) for table in HISTORICAL_TABLES}
        before_rules = await _legacy_payloads(
            conn,
            from_archive=(resume_from_0122 or resume_from_0124 or resume_after_agm_migration),
            agm001_from_history=resume_after_agm_migration,
        )
        active_plan_duplicates = await _active_plan_duplicate_preflight(conn)
        if active_plan_duplicates:
            raise RuntimeError(
                "Refusing 0127 rehearsal: production-derived rescue data already "
                f"contains duplicate active plans: {active_plan_duplicates!r}"
            )
        await conn.close()

        env = os.environ.copy()
        env["ENVIRONMENT"] = "production"
        if not (resume_from_0124 or resume_after_agm_migration):
            subprocess.run(
                ["python", "-m", "alembic", "upgrade", AGM_PRE_0125_REVISION],
                check=True,
                env=env,
            )
            pre_0125_current = subprocess.run(
                ["python", "-m", "alembic", "current"],
                check=True,
                capture_output=True,
                text=True,
                env=env,
            ).stdout.strip()
            if AGM_PRE_0125_REVISION not in pre_0125_current:
                raise RuntimeError(
                    f"Alembic did not stop at {AGM_PRE_0125_REVISION}: {pre_0125_current!r}"
                )

        conn = await _connect()
        if resume_after_agm_migration:
            history = await conn.fetchrow(
                "SELECT previous_definition FROM public.legal_rule_versions "
                "WHERE rule_id=$1 AND migration_revision=$2",
                "AGM-001", AGM_MIGRATION_REVISION,
            )
            if history is None:
                raise RuntimeError(
                    f"Cannot resume at {revisions!r}: 0125 AGM-001 before-image is missing."
                )
            agm001_before_0125 = history["previous_definition"]
            if isinstance(agm001_before_0125, str):
                agm001_before_0125 = json.loads(agm001_before_0125)
            if not isinstance(agm001_before_0125, dict) or agm001_before_0125.get("statutory_basis") != (
                "Section 81, Companies Act 1994 (Bangladesh)"
            ):
                raise RuntimeError("0125 history does not contain the exact AGM-001 legacy before-image.")
            current_agm001 = await _rule_payload(conn, "AGM-001")
            if current_agm001.get("statutory_basis") != (
                "Section 81(1), Companies Act 1994 (Bangladesh)"
            ):
                raise RuntimeError("AGM-001 is not canonical while resuming after 0125.")
        else:
            agm001_before_0125 = await _rule_payload(conn, "AGM-001")
            if agm001_before_0125.get("statutory_basis") != (
                "Section 81, Companies Act 1994 (Bangladesh)"
            ):
                raise RuntimeError(
                    "AGM-001 does not carry the exact legacy citation at the 0125 boundary: "
                    f"{agm001_before_0125.get('statutory_basis')!r}"
                )
        await conn.close()

        subprocess.run(
            ["python", "-m", "alembic", "upgrade", HEAD_REVISION],
            check=True,
            env=env,
        )
        current = subprocess.run(
            ["python", "-m", "alembic", "current"],
            check=True,
            capture_output=True,
            text=True,
            env=env,
        ).stdout.strip()
        if HEAD_REVISION not in current:
            raise RuntimeError(f"Alembic did not reach {HEAD_REVISION}: {current!r}")

        conn = await _connect()
        final_revisions = await _alembic_revision(conn)
        if final_revisions != [HEAD_REVISION]:
            raise RuntimeError(f"Unexpected final Alembic revisions: {final_revisions!r}")
        postflight = await _postflight(
            conn, before_tables, before_rules, agm001_before_0125
        )
        traceability_hardening = await _legal_traceability_hardening_parity(conn)
        schema_after = await _schema_inventory(conn)
        rescue_plan_schema = await _rescue_plan_schema_parity(conn)
        application_role = await _application_role_parity()
        audit_view = await _audit_view_parity()
        report = {
            "status": "PASS",
            "started_at": started,
            "finished_at": datetime.now(timezone.utc).isoformat(),
            "source": source_provenance,
            "target": identity,
            "starting_revision": (
                AGM_POST_0126_REVISION if resume_from_0126
                else AGM_POST_0125_REVISION if resume_from_0125
                else AGM_PRE_0125_REVISION if resume_from_0124
                else PREVIOUS_REVISION if resume_from_0122
                else START_REVISION
            ),
            "final_revision": final_revisions,
            "alembic_current": current,
            **(
                {
                    "mode": "resumed_from_0126",
                    "legacy_before_image_source": "legal_rule_versions.previous_definition",
                }
                if resume_from_0126
                else {
                    "mode": "resumed_from_0125",
                    "legacy_before_image_source": "legal_rule_versions.previous_definition",
                }
                if resume_from_0125
                else {
                    "mode": "resumed_from_0124",
                    "legacy_before_image_source": "legal_rule_identity_archive",
                }
                if resume_from_0124
                else {
                    "mode": "resumed_from_0122",
                    "legacy_before_image_source": "legal_rule_identity_archive",
                }
                if resume_from_0122
                else {}
            ),
            **postflight,
            "legal_traceability_hardening": traceability_hardening,
            "schema_inventory_before": schema_before,
            "schema_inventory_after": schema_after,
            "rescue_plan_schema_parity": rescue_plan_schema,
            "application_role_boundary": application_role,
            "active_plan_duplicate_preflight": active_plan_duplicates,
            "agm001_pre_0125_before_image_sha256": hashlib.sha256(
                _canonical(agm001_before_0125).encode("utf-8")
            ).hexdigest(),
            "restricted_audit_view_parity": audit_view,
        }
        REPORT.write_text(json.dumps(report, indent=2, default=str) + "\n", encoding="utf-8")
        print(json.dumps(report, indent=2, default=str))
    finally:
        if not conn.is_closed():
            await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
