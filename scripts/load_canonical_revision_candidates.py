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
from pathlib import Path
from typing import Any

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


EXPECTED_CONFIRMATION = "LOAD_85_CANDIDATE_RECORDS"
EXPECTED_REVISION = "0129_canonical_rule_revision_candidate_ledger"
EXPECTED_NAMESPACE = "NLC_STATIC_STATUTORY_REGISTRY"
SOURCE_PATH = "canonical_architecture/statutory_rules.py"


def _git(*args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
    )
    return result.stdout.strip()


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

    for row in rows:
        definition = row.get("definition_json")
        if not isinstance(definition, dict):
            raise RuntimeError("Candidate definition must be a JSON object.")
        canonical_text = canonical_definition_json(definition)
        if row.get("definition_canonical_text") != canonical_text:
            raise RuntimeError(f"{row.get('historical_rule_id')}: canonical text mismatch.")
        if row.get("definition_sha256") != canonical_definition_hash(definition):
            raise RuntimeError(f"{row.get('historical_rule_id')}: definition SHA-256 mismatch.")
        if row.get("source_revision_key") != source_revision_key:
            raise RuntimeError(f"{row.get('historical_rule_id')}: source revision key mismatch.")
        if (
            row.get("canonical_rule_id") is not None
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
        session_user, current_user, database = await connection.fetchrow(
            "SELECT session_user, current_user, current_database()"
        )
        if database != "neondb":
            raise RuntimeError(f"Unexpected candidate database: {database!r}.")
        if session_user not in {"nlc_migrator", "nlc_migration_user"} or current_user not in {
            session_user, "nlc_migration_owner"
        }:
            raise RuntimeError("Candidate loader requires the controlled migration login.")
        if current_user != "nlc_migration_owner":
            await connection.execute("SET ROLE nlc_migration_owner")
        if await connection.fetchval("SELECT current_user") != "nlc_migration_owner":
            raise RuntimeError("Unable to assume nlc_migration_owner.")

        revision_rows = await connection.fetch(
            "SELECT version_num FROM public.alembic_version"
        )
        if [row["version_num"] for row in revision_rows] != [EXPECTED_REVISION]:
            raise RuntimeError("Database must be at the exact single Alembic head 0129.")

        security = await connection.fetchrow(
            """
            SELECT c.relrowsecurity, c.relforcerowsecurity,
                   pg_get_userbyid(c.relowner) AS owner,
                   EXISTS (
                       SELECT 1 FROM pg_policies p
                        WHERE p.schemaname = 'public'
                          AND p.tablename = 'legal_rule_revision_candidates'
                          AND p.policyname = 'legal_rule_revision_candidates_migration_owner'
                   ) AS owner_policy
              FROM pg_class c
             WHERE c.oid = to_regclass('public.legal_rule_revision_candidates')
            """
        )
        if (
            security is None
            or not security["relrowsecurity"]
            or not security["relforcerowsecurity"]
            or security["owner"] != "nlc_migration_owner"
            or not security["owner_policy"]
        ):
            raise RuntimeError("Candidate ledger ownership/RLS policy preflight failed.")

        active_revision_count_before = await connection.fetchval(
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
                SELECT historical_rule_id, definition_canonical_text,
                       definition_sha256, candidate_status, candidate_sequence
                  FROM public.legal_rule_revision_candidates
                 WHERE source_namespace = $1 AND source_revision_key = $2
                 ORDER BY historical_rule_id
                """,
                EXPECTED_NAMESPACE,
                source_key,
            )
            if len(stored) != 85:
                raise RuntimeError(f"Expected 85 stored candidates; found {len(stored)}.")
            expected = {
                row["historical_rule_id"]: row for row in manifest["candidates"]
            }
            for row in stored:
                candidate = expected.get(row["historical_rule_id"])
                if (
                    candidate is None
                    or row["definition_canonical_text"] != candidate["definition_canonical_text"]
                    or row["definition_sha256"] != candidate["definition_sha256"]
                    or row["candidate_status"] != "SOURCE_CANDIDATE"
                    or row["candidate_sequence"] != 1
                ):
                    raise RuntimeError(
                        f"Stored candidate integrity mismatch: {row['historical_rule_id']}"
                    )
            active_revision_count_after = await connection.fetchval(
                "SELECT count(*) FROM public.legal_rule_revisions"
            )
            if active_revision_count_after != active_revision_count_before:
                raise RuntimeError("Candidate staging unexpectedly changed active legal revisions.")

        return {
            "database": database,
            "migration_revision": EXPECTED_REVISION,
            "source_commit": manifest["source_commit"],
            "source_blob_sha": manifest["source_blob_sha"],
            "candidate_count": len(stored),
            "candidate_status": "SOURCE_CANDIDATE",
            "active_legal_revision_count": active_revision_count_after,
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
