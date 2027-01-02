"""Load the pinned 85-rule source manifest into an isolated candidate ledger.

This is an explicit staging operation. It never writes active legal revisions,
aliases, statutory effective dates, or score-eligibility flags.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Mapping

import asyncpg
from sqlalchemy.engine import make_url


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.db_url import prepare_asyncpg_connection
from app.rule_engine.canonical_identity import (
    canonical_definition_hash,
    canonical_definition_json,
)
from canonical_architecture.statutory_rules import STATUTORY_RULE_REGISTRY
from scripts.build_canonical_revision_candidates import SOURCE_DEPENDENCY_PATHS, _git, _normalise


PROJECT_ID = "winter-river-11333171"
PRODUCTION_BRANCH_ID = "br-shy-dew-biwey3yz"
REHEARSAL_PARENT_BRANCH_ID = "br-sweet-grass-bi0r2b5e"
EXPECTED_CONFIRMATION = "LOAD_85_CANDIDATE_RECORDS"
EXPECTED_REVISION = "0133_agm_multi_extraordinary"
EXPECTED_REVISION = "0148_director_event_date_provenance"
EXPECTED_NAMESPACE = "NLC_STATIC_STATUTORY_REGISTRY"
SOURCE_PATH = "canonical_architecture/statutory_rules.py"


def _load_manifest(path: Path) -> dict[str, Any]:
    manifest = json.loads(path.read_text(encoding="utf-8"))
    rows = manifest.get("candidates")
    if (
        manifest.get("candidate_count") != 85
        or not isinstance(rows, list)
        or len(rows) != 85
    ):
        raise RuntimeError("Candidate manifest must contain exactly 85 rows.")
    expected_ids = set(STATUTORY_RULE_REGISTRY)
    actual_ids = {row.get("historical_rule_id") for row in rows}
    if actual_ids != expected_ids or len(actual_ids) != 85:
        raise RuntimeError("Candidate manifest IDs do not exactly match the 85-rule registry.")
    if manifest.get("manifest_version") != 1:
        raise RuntimeError("Unsupported candidate manifest version.")
    if manifest.get("legal_approval") != "NOT_GRANTED" or manifest.get("scoring_authorisation") != "NOT_GRANTED":
        raise RuntimeError("Candidate manifest must explicitly withhold legal approval and scoring authorisation.")
    if manifest.get("source_namespace") != EXPECTED_NAMESPACE:
        raise RuntimeError("Unexpected candidate source namespace.")
    commit = str(manifest.get("source_commit") or "")
    blob = str(manifest.get("source_blob_sha") or "")
    if len(commit) != 40 or len(blob) != 40:
        raise RuntimeError("Manifest must pin a full commit SHA and source blob SHA.")
    source_revision_key = f"git:{commit}:{blob}"
    if _git("rev-parse", "HEAD") != commit:
        raise RuntimeError("Manifest commit does not match the current checked-out HEAD.")
    if _git("rev-parse", f"{commit}:{SOURCE_PATH}") != blob:
        raise RuntimeError("Manifest source blob does not match the pinned commit.")

    expected_source_blobs = {
        path: _git("rev-parse", f"{commit}:{path}")
        for path in SOURCE_DEPENDENCY_PATHS
    }
    if manifest.get("source_blobs") != expected_source_blobs:
        raise RuntimeError(
            "Manifest source dependency blobs do not match the pinned commit."
        )
    for path, committed_source_blob in expected_source_blobs.items():
        working_blob = _git("hash-object", path)
        dirty_source = _git("status", "--porcelain", "--", path)
        if working_blob != committed_source_blob or dirty_source:
            raise RuntimeError(
                f"Candidate loader requires clean checked-out source dependency {path!r} "
                "to match the manifest's pinned commit/blob."
            )

    for row in rows:
        rule_id = row.get("historical_rule_id")
        definition = row.get("definition_json")
        if not isinstance(definition, dict):
            raise RuntimeError("Candidate definition must be a JSON object.")
        expected_definition = _normalise(STATUTORY_RULE_REGISTRY[rule_id])
        if definition != expected_definition:
            raise RuntimeError(f"{rule_id}: candidate definition does not match the pinned canonical registry.")
        canonical_text = canonical_definition_json(definition)
        if row.get("definition_canonical_text") != canonical_text:
            raise RuntimeError(f"{row.get('historical_rule_id')}: canonical text mismatch.")
        if row.get("definition_sha256") != canonical_definition_hash(definition):
            raise RuntimeError(f"{row.get('historical_rule_id')}: definition SHA-256 mismatch.")
        if row.get("source_revision_key") != source_revision_key:
            raise RuntimeError(f"{row.get('historical_rule_id')}: source revision key mismatch.")
        expected_evidence = {
            "repository": "nazmulbijoy9105-coder/nlc_platform",
            "git_commit": commit,
            "source_path": SOURCE_PATH,
            "source_blob_sha": blob,
            "source_blobs": expected_source_blobs,
            "definition_hash_contract": "canonical-json-v1",
            "legal_effect": "NONE",
            "score_eligibility": False,
        }
        if row.get("jurisdiction") != "BD" or row.get("evidence_json") != expected_evidence:
            raise RuntimeError(f"{rule_id}: jurisdiction or source evidence does not match the pinned manifest contract.")
        if (
            row.get("candidate_revision_number") is not None
            or row.get("canonical_rule_id") is not None
            or row.get("proposed_effective_from") is not None
            or row.get("proposed_effective_to") is not None
            or row.get("legal_source_ref") is not None
            or row.get("legal_source_sha256") is not None
            or row.get("evaluator_name") is not None
            or row.get("evaluator_version") is not None
            or row.get("evaluator_artifact_sha256") is not None
            or row.get("candidate_status") != "SOURCE_CANDIDATE"
        ):
            raise RuntimeError("Source-only candidate contains an unauthorised legal/evaluator field.")
    return manifest



def _assert_isolated_target(identity: Mapping[str, Any], expected_branch_id: str) -> None:
    if not expected_branch_id or not expected_branch_id.startswith("br-"):
        raise RuntimeError("NLC_TARGET_BRANCH_ID must identify the exact Neon rehearsal branch.")
    if expected_branch_id == PRODUCTION_BRANCH_ID:
        raise RuntimeError("Candidate loader refuses the pinned production Neon branch.")
    if identity["database"] != "neondb":
        raise RuntimeError(f"Unexpected candidate database: {identity['database']!r}.")
    if identity["project_id"] != PROJECT_ID:
        raise RuntimeError("Candidate loader is connected to the wrong Neon project.")
    if identity["branch_id"] != expected_branch_id or identity["branch_id"] == PRODUCTION_BRANCH_ID:
        raise RuntimeError("Connected Neon branch does not match the explicitly pinned non-production target.")
    if identity["session_user"] != "nlc_migration_user" or identity["current_user"] not in {
        "nlc_migration_user", "nlc_migration_owner"
    }:
        raise RuntimeError("Candidate loader requires the restricted nlc_migration_user login.")
    if any(identity[field] is not False for field in (
        "login_superuser", "login_createdb", "login_createrole",
        "login_inherit", "login_replication", "login_bypassrls",
    )):
        raise RuntimeError(
            "Candidate loader migration login must be NOSUPERUSER, NOCREATEDB, "
            "NOCREATEROLE, NOINHERIT, NOREPLICATION and NOBYPASSRLS."
        )
    if identity["can_set_migration_owner"] is not True:
        raise RuntimeError(
            "Candidate loader login lacks explicit SET-only membership in nlc_migration_owner."
        )


def _assert_disposable_neon_branch(branch_id: str) -> None:
    """Verify the connected target is this run's disposable child branch."""
    api_key = os.environ.get("NEON_API_KEY", "").strip()
    run_id = os.environ.get("GITHUB_RUN_ID", "").strip()
    run_attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "").strip()
    parent_id = os.environ.get("NEON_PARENT_BRANCH_ID", "").strip()
    if not api_key or not run_id.isdigit() or not run_attempt.isdigit():
        raise RuntimeError(
            "Candidate staging requires the authenticated GitHub Actions run "
            "and Neon API metadata; manual/shared-branch loads are refused."
        )
    allow_production_child = os.environ.get("NLC_ALLOW_PRODUCTION_CHILD_REHEARSAL") == "1"
    if parent_id == PRODUCTION_BRANCH_ID:
        if not allow_production_child:
            raise RuntimeError(
                "Production-child candidate staging requires the explicit rehearsal-only opt-in."
            )
        expected_parent_id = PRODUCTION_BRANCH_ID
        expected_name_prefix = "nlc-0133-live-production-rehearsal"
    elif parent_id == REHEARSAL_PARENT_BRANCH_ID:
        expected_parent_id = REHEARSAL_PARENT_BRANCH_ID
        expected_name_prefix = "nlc-0133-candidate-rehearsal"
    else:
        raise RuntimeError("Candidate staging parent is not an explicitly approved rehearsal source.")
    request = urllib.request.Request(
        f"https://console.neon.tech/api/v2/projects/{PROJECT_ID}/branches/{branch_id}",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Accept": "application/json",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise RuntimeError("Unable to verify disposable Neon branch metadata; refusing candidate writes.") from exc
    metadata = payload.get("branch") if isinstance(payload, dict) else None
    expected_name = f"{expected_name_prefix}-{run_id}-{run_attempt}"
    if not isinstance(metadata, dict) or (
        metadata.get("id") != branch_id
        or metadata.get("project_id") != PROJECT_ID
        or metadata.get("parent_id") != expected_parent_id
        or metadata.get("name") != expected_name
        or metadata.get("default") is not False
        or metadata.get("protected") is not False
    ):
        raise RuntimeError(
            "Neon target is not the exact non-default, unprotected disposable "
            "child created for this GitHub Actions run."
        )


def _assert_candidate_ledger_security(security: Mapping[str, Any] | None) -> None:
    """Require forced RLS, migration-owner ownership, and the exact owner-only policy."""
    if (
        security is None
        or security.get("relrowsecurity") is not True
        or security.get("relforcerowsecurity") is not True
        or security.get("owner") != "nlc_migration_owner"
        or security.get("owner_policy") is not True
    ):
        raise RuntimeError("Candidate ledger ownership/RLS policy preflight failed.")


def _decode_json(value: Any) -> Any:
    return json.loads(value) if isinstance(value, str) else value


def _assert_stored_candidate_matches(stored: Mapping[str, Any], candidate: Mapping[str, Any], source_key: str) -> None:
    expected = {
        "jurisdiction": candidate["jurisdiction"],
        "source_namespace": candidate["source_namespace"],
        "historical_rule_id": candidate["historical_rule_id"],
        "source_revision_key": source_key,
        "canonical_rule_id": None,
        "candidate_revision_number": None,
        "proposed_effective_from": None,
        "proposed_effective_to": None,
        "legal_source_ref": None,
        "legal_source_sha256": None,
        "definition_canonical_text": candidate["definition_canonical_text"],
        "definition_sha256": candidate["definition_sha256"],
        "evaluator_name": None,
        "evaluator_version": None,
        "evaluator_artifact_sha256": None,
        "candidate_status": "SOURCE_CANDIDATE",
        "review_notes": candidate["review_notes"],
        "candidate_sequence": 1,
        "created_by": "canonical-candidate-loader",
    }
    for field, expected_value in expected.items():
        if stored[field] != expected_value:
            raise RuntimeError(f"Stored candidate integrity mismatch for {candidate['historical_rule_id']}: {field}.")
    if _decode_json(stored["definition_json"]) != candidate["definition_json"]:
        raise RuntimeError(f"Stored candidate definition mismatch: {candidate['historical_rule_id']}")
    if _decode_json(stored["evidence_json"]) != candidate["evidence_json"]:
        raise RuntimeError(f"Stored candidate evidence mismatch: {candidate['historical_rule_id']}")


async def _expect_append_only_rejection(connection: asyncpg.Connection, label: str, sql: str, *args: Any) -> None:
    async with connection.transaction():
        try:
            async with connection.transaction():
                await connection.execute(sql, *args)
        except asyncpg.PostgresError as exc:
            if "append-only" not in str(exc).lower():
                raise RuntimeError(f"{label} was rejected for an unexpected reason: {exc}") from exc
        else:
            raise RuntimeError(f"Candidate ledger failed to reject {label}.")


async def _verify_append_only_guards(connection: asyncpg.Connection, candidate_id: Any) -> dict[str, bool]:
    await _expect_append_only_rejection(
        connection, "UPDATE",
        "UPDATE public.legal_rule_revision_candidates "
        "SET review_notes = COALESCE(review_notes, '') || ' mutation-test' WHERE id = $1",
        candidate_id,
    )
    await _expect_append_only_rejection(
        connection, "DELETE",
        "DELETE FROM public.legal_rule_revision_candidates WHERE id = $1",
        candidate_id,
    )
    await _expect_append_only_rejection(
        connection, "TRUNCATE",
        "TRUNCATE TABLE public.legal_rule_revision_candidates",
    )
    return {"update_rejected": True, "delete_rejected": True, "truncate_rejected": True}


async def _load(manifest: dict[str, Any]) -> dict[str, Any]:
    if os.environ.get("ENVIRONMENT", "").strip().lower() in {"prod", "production"}:
        raise RuntimeError("Candidate staging loader refuses production environments.")
    if os.environ.get("NLC_CANDIDATE_TARGET") != "isolated":
        raise RuntimeError("Set NLC_CANDIDATE_TARGET=isolated for a disposable/staging branch.")
    if os.environ.get("NLC_CANDIDATE_LOAD_CONFIRMATION") != EXPECTED_CONFIRMATION:
        raise RuntimeError(f"Set NLC_CANDIDATE_LOAD_CONFIRMATION={EXPECTED_CONFIRMATION}.")
    raw_url = os.environ.get("MIGRATION_DATABASE_URL", "").strip()
    if not raw_url:
        raise RuntimeError("MIGRATION_DATABASE_URL is required; DATABASE_URL fallback is disabled.")

    dsn, connect_args = prepare_asyncpg_connection(raw_url, require_tls=True)
    asyncpg_dsn = make_url(dsn).set(drivername="postgresql").render_as_string(
        hide_password=False
    )
    connection = await asyncpg.connect(dsn=asyncpg_dsn, **connect_args)
    try:
        target_branch_id = os.environ.get("NLC_TARGET_BRANCH_ID", "").strip()
        identity = await connection.fetchrow(
            "SELECT session_user, current_user, current_database() AS database, "
            "current_setting('neon.project_id', true) AS project_id, "
            "current_setting('neon.branch_id', true) AS branch_id, "
            "login.rolsuper AS login_superuser, "
            "login.rolcreatedb AS login_createdb, "
            "login.rolcreaterole AS login_createrole, "
            "login.rolinherit AS login_inherit, "
            "login.rolreplication AS login_replication, "
            "login.rolbypassrls AS login_bypassrls, "
            "pg_has_role(session_user, 'nlc_migration_owner', 'SET') AS can_set_migration_owner "
            "FROM pg_roles AS login WHERE login.rolname = session_user"
        )
        _assert_isolated_target(identity, target_branch_id)
        _assert_disposable_neon_branch(target_branch_id)
        if identity["current_user"] != "nlc_migration_owner":
            await connection.execute("SET ROLE nlc_migration_owner")
        if await connection.fetchval("SELECT current_user") != "nlc_migration_owner":
            raise RuntimeError("Unable to assume nlc_migration_owner.")

        revision_rows = await connection.fetch(
            "SELECT version_num FROM public.alembic_version"
        )
        if [row["version_num"] for row in revision_rows] != [EXPECTED_REVISION]:
            raise RuntimeError(f"Database must be at the exact single Alembic head {EXPECTED_REVISION}.")

        security = await connection.fetchrow(
            """
            SELECT c.relrowsecurity, c.relforcerowsecurity,
                   pg_get_userbyid(c.relowner) AS owner,
                   EXISTS (
                       SELECT 1 FROM pg_policies p
                        WHERE p.schemaname = 'public'
                          AND p.tablename = 'legal_rule_revision_candidates'
                          AND p.policyname = 'legal_rule_revision_candidates_migration_owner'
                          AND p.cmd = 'ALL'
                          AND p.roles = ARRAY['nlc_migration_owner'::name]
                          AND regexp_replace(lower(COALESCE(p.qual, '')), '\\s+', '', 'g')
                              = '(current_user=''nlc_migration_owner''::name)'
                          AND regexp_replace(lower(COALESCE(p.with_check, '')), '\\s+', '', 'g')
                              = '(current_user=''nlc_migration_owner''::name)'
                   ) AS owner_policy
              FROM pg_class c
             WHERE c.oid = to_regclass('public.legal_rule_revision_candidates')
            """
        )
        _assert_candidate_ledger_security(security)

        legal_revision_row_count_before = await connection.fetchval(
            "SELECT count(*) FROM public.legal_rule_revisions"
        )
        source_key = f"git:{manifest['source_commit']}:{manifest['source_blob_sha']}"
        insert_sql = """
            INSERT INTO public.legal_rule_revision_candidates (
                jurisdiction, source_namespace, historical_rule_id,
                source_revision_key, canonical_rule_id, candidate_revision_number,
                proposed_effective_from, proposed_effective_to, legal_source_ref,
                legal_source_sha256, definition_json, definition_canonical_text,
                definition_sha256, evaluator_name, evaluator_version,
                evaluator_artifact_sha256, candidate_status, review_notes,
                evidence_json, created_by
            ) VALUES (
                $1, $2, $3, $4, NULL, NULL, NULL, NULL, NULL, NULL,
                $5::jsonb, $6, $7, NULL, NULL, NULL, 'SOURCE_CANDIDATE',
                $8, $9::jsonb, 'canonical-candidate-loader'
            )
            ON CONFLICT (
                source_namespace, historical_rule_id, source_revision_key,
                candidate_sequence
            ) DO NOTHING
        """
        records = []
        for row in sorted(manifest["candidates"], key=lambda item: item["historical_rule_id"]):
            records.append((
                row["jurisdiction"],
                row["source_namespace"],
                row["historical_rule_id"],
                source_key,
                json.dumps(row["definition_json"], ensure_ascii=False, separators=(",", ":")),
                row["definition_canonical_text"],
                row["definition_sha256"],
                row["review_notes"],
                json.dumps(row["evidence_json"], ensure_ascii=False, sort_keys=True),
            ))

        async with connection.transaction():
            await connection.executemany(insert_sql, records)
            stored = await connection.fetch(
                """
                SELECT id, jurisdiction, source_namespace, historical_rule_id,
                       source_revision_key, canonical_rule_id, candidate_revision_number,
                       proposed_effective_from, proposed_effective_to, legal_source_ref,
                       legal_source_sha256, definition_json, definition_canonical_text,
                       definition_sha256, evaluator_name, evaluator_version,
                       evaluator_artifact_sha256, candidate_status, review_notes,
                       evidence_json, candidate_sequence, created_by
                  FROM public.legal_rule_revision_candidates
                 WHERE source_namespace = $1 AND source_revision_key = $2
                 ORDER BY historical_rule_id
                """,
                EXPECTED_NAMESPACE,
                source_key,
            )
            if len(stored) != 85:
                raise RuntimeError(f"Expected 85 stored candidates; found {len(stored)}.")
            expected = {row["historical_rule_id"]: row for row in manifest["candidates"]}
            stored_ids = {row["historical_rule_id"] for row in stored}
            if stored_ids != set(expected):
                raise RuntimeError("Stored candidate IDs do not exactly match the pinned 85-rule registry.")
            for row in stored:
                _assert_stored_candidate_matches(row, expected[row["historical_rule_id"]], source_key)
            legal_revision_row_count_after = await connection.fetchval(
                "SELECT count(*) FROM public.legal_rule_revisions"
            )
            if legal_revision_row_count_after != legal_revision_row_count_before:
                raise RuntimeError("Candidate staging unexpectedly changed the total legal revision row count.")
            # Verify UPDATE/DELETE/TRUNCATE protection before the candidate
            # insert transaction commits. Any failed guard rolls back all 85 rows.
            append_only_guards = await _verify_append_only_guards(
                connection, stored[0]["id"]
            )

        final_candidate_count = await connection.fetchval(
            "SELECT count(*) FROM public.legal_rule_revision_candidates "
            "WHERE source_namespace = $1 AND source_revision_key = $2",
            EXPECTED_NAMESPACE,
            source_key,
        )
        if final_candidate_count != 85:
            raise RuntimeError("Append-only guard verification changed the candidate row count.")

        return {
            "database": identity["database"],
            "migration_revision": EXPECTED_REVISION,
            "source_commit": manifest["source_commit"],
            "source_blob_sha": manifest["source_blob_sha"],
            "candidate_count": len(stored),
            "candidate_status": "SOURCE_CANDIDATE",
            "legal_revision_row_count": legal_revision_row_count_after,
            "legal_revision_row_count_semantics": "TOTAL_ROWS_NOT_ACTIVE_OR_EFFECTIVE",
            "append_only_guards_verified": append_only_guards,
        }
    finally:
        await connection.close()


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    manifest = _load_manifest(args.manifest)
    result = await _load(manifest)
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
