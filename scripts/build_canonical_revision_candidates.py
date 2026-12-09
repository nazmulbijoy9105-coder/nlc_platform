"""Build a deterministic, non-authoritative candidate manifest for the 85-rule registry.

This tool does not write to PostgreSQL, resolve aliases, or assign legal dates.
It records the exact source commit/blob and emits candidate definitions only.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import asdict, is_dataclass
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import Any, Mapping

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.rule_engine.canonical_identity import (  # noqa: E402
    canonical_definition_hash,
    canonical_definition_json,
)
from canonical_architecture.statutory_rules import (  # noqa: E402
    STATUTORY_RULE_REGISTRY,
)

SOURCE_PATH = "canonical_architecture/statutory_rules.py"
SOURCE_DEPENDENCY_PATHS = (
    SOURCE_PATH,
    "app/rule_engine/canonical_identity.py",
    "scripts/build_canonical_revision_candidates.py",
)
SOURCE_NAMESPACE = "NLC_STATIC_STATUTORY_REGISTRY"


def _git(*args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
    )
    return result.stdout.strip()


def _normalise(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Decimal):
        return str(value)
    if is_dataclass(value):
        return _normalise(asdict(value))
    if isinstance(value, Mapping):
        return {str(key): _normalise(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_normalise(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError(f"Unsupported candidate definition value: {type(value).__name__}")


def _build_candidate_manifest_for_registry(
    registry: Mapping[str, Any],
    *,
    commit_sha: str | None = None,
    source_blob_sha: str | None = None,
) -> dict[str, Any]:
    """Build a manifest for a supplied registry; private to deterministic tests."""
    head_commit = _git("rev-parse", "HEAD")
    commit = commit_sha or head_commit
    if len(commit) != 40 or any(ch not in "0123456789abcdef" for ch in commit.lower()):
        raise ValueError("commit_sha must be a full 40-character Git SHA")
    if commit != head_commit:
        raise ValueError("commit_sha must match the current checkout HEAD; export from a separate checkout for historical commits")
    source_blobs = {
        path: _git("rev-parse", f"{commit}:{path}")
        for path in SOURCE_DEPENDENCY_PATHS
    }
    committed_blob = source_blobs[SOURCE_PATH]
    blob = source_blob_sha or committed_blob
    if len(blob) != 40 or any(ch not in "0123456789abcdef" for ch in blob.lower()):
        raise ValueError("source_blob_sha must be a full 40-character Git blob SHA")
    if blob != committed_blob:
        raise ValueError("source_blob_sha does not belong to the supplied commit")
    for path, committed_source_blob in source_blobs.items():
        working_blob = _git("hash-object", path)
        dirty = _git("status", "--porcelain", "--", path)
        if working_blob != committed_source_blob or dirty:
            raise RuntimeError(
                f"{path} differs from the clean committed source blob; "
                "commit or discard the change before generating a pinned manifest"
            )

    candidates = []
    for rule_id in sorted(registry):
        rule = registry[rule_id]
        definition = _normalise(rule)
        if definition.get("rule_id") != rule_id:
            raise ValueError(f"{rule_id}: registry key and definition ID differ")
        digest = canonical_definition_hash(definition)
        candidates.append({
            "jurisdiction": "BD",
            "source_namespace": SOURCE_NAMESPACE,
            "historical_rule_id": rule_id,
            "source_revision_key": f"git:{commit}:{blob}",
            "canonical_rule_id": None,
            "candidate_revision_number": None,
            "proposed_effective_from": None,
            "proposed_effective_to": None,
            "legal_source_ref": None,
            "legal_source_sha256": None,
            "definition_json": definition,
            "definition_canonical_text": canonical_definition_json(definition),
            "definition_sha256": digest,
            "evaluator_name": None,
            "evaluator_version": None,
            "evaluator_artifact_sha256": None,
            "candidate_status": "SOURCE_CANDIDATE",
            "review_notes": (
                "Static registry snapshot only. Identity, statutory source, "
                "operative dates and evaluator linkage remain unverified."
            ),
            "evidence_json": {
                "repository": "nazmulbijoy9105-coder/nlc_platform",
                "git_commit": commit,
                "source_path": SOURCE_PATH,
                "source_blob_sha": blob,
                "source_blobs": source_blobs,
                "definition_hash_contract": "canonical-json-v1",
                "legal_effect": "NONE",
                "score_eligibility": False,
            },
        })
    if len(candidates) != len(registry) or len({c["historical_rule_id"] for c in candidates}) != len(candidates):
        raise ValueError("Registry must contain unique rule IDs")
    return {
        "manifest_version": 1,
        "candidate_count": len(candidates),
        "source_commit": commit,
        "source_blob_sha": blob,
        "source_blobs": source_blobs,
        "source_namespace": SOURCE_NAMESPACE,
        "legal_approval": "NOT_GRANTED",
        "scoring_authorisation": "NOT_GRANTED",
        "candidates": candidates,
    }


def build_candidate_manifest(
    *,
    commit_sha: str | None = None,
    source_blob_sha: str | None = None,
) -> dict[str, Any]:
    """Export only the committed production registry whose blob is pinned below."""
    return _build_candidate_manifest_for_registry(
        STATUTORY_RULE_REGISTRY,
        commit_sha=commit_sha,
        source_blob_sha=source_blob_sha,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    manifest = build_candidate_manifest()
    if manifest["candidate_count"] != 85:
        raise RuntimeError(
            "Pinned NLC engine candidate export requires exactly 85 unique rule IDs; "
            f"found {manifest['candidate_count']}"
        )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        f"Wrote {manifest['candidate_count']} non-authoritative candidates "
        f"from {manifest['source_commit']}:{manifest['source_blob_sha']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
