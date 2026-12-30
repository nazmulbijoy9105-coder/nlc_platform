"""Generate the 85-rule definition-hash and source-hash manifest.

This tool emits ``docs/legal/85_rule_definition_hash_manifest_v1.json``:
one entry per canonical rule (85/85) containing

* ``definition_sha256`` -- SHA-256 of the canonical JSON v1 of the rule's
definition, using the exact contract in
``app/rule_engine/canonical_identity.py`` (sorted keys, compact
separators, literal UTF-8, no NaN), which is the same contract enforced
by migration 0129 and consumed by the canonical revision-candidate
ledger, and
* the full recorded record of the primary legal source document
(Gazette/Act byte capture) mapped to that rule in
``docs/legal/85_rule_source_hash_register_v1.json``.

The manifest is a hash LEDGER, deliberately not a definition dump: the
rule definition bodies themselves live exactly once, in
``canonical_architecture/statutory_rules.py`` (the single source of
truth), and are NOT duplicated here. Each entry binds rule_id ->
definition digest -> captured source record. The canonical-text
round-trip is verified at build time and raises on mismatch; the tests
recompute every digest from the registry under the same contract.

Zero-hallucination discipline (deliberate design choices):

* ``RULE_DEFINITIONS`` is DERIVED at run time from
``canonical_architecture.statutory_rules.STATUTORY_RULE_REGISTRY``.
Definitions are never hand-typed in this file, so no statutory text can
be invented, edited, or drifted here.
* Source-document SHA-256 values are never hand-typed either. They are
read from the recorded source-hash register (as_of 2026-12-18) and,
when ``--verify-artifacts`` is passed, recomputed from the actual
captured PDF bytes on disk. A byte mismatch is a hard failure (the
manifest is still written with the mismatch evidence before the
non-zero exit); a missing artifact file is recorded honestly as
``ARTIFACT_ABSENT_IN_CHECKOUT``.

``--check`` regenerates in memory and compares against the committed
manifest for CI drift detection. Provenance anchors on the three input
blob SHAs (statutory_rules.py, canonical_identity.py, source register)
and the uncommitted-changes status of those inputs; HEAD is
deliberately NOT recorded so the committed manifest stays check-stable
across unrelated commits.

This tool performs NO database access, grants NO legal authentication,
and NO scoring authorisation. A definition hash is an engineering
digest of the definition text; a source SHA-256 is a byte-capture
digest. Neither establishes legal authenticity, legal effect, or score
eligibility.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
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

SOURCE_HASH_REGISTER_PATH = Path("docs/legal/85_rule_source_hash_register_v1.json")
PRIVATE_LIMITED_SCOPE_PATH = Path(
    "canonical_architecture/private_limited_applicability_v1.json"
)
RJSC_SCOPE_REGISTRY_PATH = Path(
    "canonical_architecture/rjsc_scope_registry_v1.json"
)
DEFAULT_OUTPUT_PATH = Path("docs/legal/85_rule_definition_hash_manifest_v1.json")
DEFINITION_HASH_CONTRACT = "canonical-json-v1"
SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
EXPECTED_RULE_COUNT = 85

# Source-record fields carried verbatim from the hash register into the
# manifest. Byte-capture evidence must not be paraphrased.
SOURCE_FIELDS = (
    "source_id",
    "title",
    "url",
    "final_url",
    "sha256",
    "bytes",
    "content_type",
    "retrieved_at_utc",
    "capture_status",
    "artifact_path",
    "source_roles",
)


def _git(*args: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
        )
        return result.stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def _normalise(value: Any) -> Any:
    """Mirror of scripts/build_canonical_revision_candidates.py::_normalise.

    Kept locally (rather than imported) so this generator does not pull
    the whole application import chain. Semantics must stay identical:
    Enum -> .value, Decimal -> str, dataclass -> dict, mapping keys -> str.
    """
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
    raise TypeError(f"Unsupported definition value: {type(value).__name__}")


def build_rule_definitions() -> dict[str, dict[str, Any]]:
    """Return RULE_DEFINITIONS: all 85 canonical rule definitions.

    Derived from STATUTORY_RULE_REGISTRY (the single source of truth),
    normalised exactly like the revision-candidate builder so that
    ``definition_sha256`` values are cross-compatible with the candidate
    ledger and migration 0129 checks.
    """
    if len(STATUTORY_RULE_REGISTRY) != EXPECTED_RULE_COUNT:
        raise RuntimeError(
            f"STATUTORY_RULE_REGISTRY holds {len(STATUTORY_RULE_REGISTRY)} rules; "
            f"expected {EXPECTED_RULE_COUNT}. Refusing to emit a partial manifest."
        )
    definitions: dict[str, dict[str, Any]] = {}
    for rule_id in sorted(STATUTORY_RULE_REGISTRY):
        rule = STATUTORY_RULE_REGISTRY[rule_id]
        definition = _normalise(rule)
        if definition.get("rule_id") != rule_id:
            raise ValueError(
                f"{rule_id}: registry key and definition rule_id differ"
            )
        definitions[rule_id] = definition
    return definitions


def load_source_register() -> dict[str, Any]:
    path = ROOT / SOURCE_HASH_REGISTER_PATH
    register = json.loads(path.read_text(encoding="utf-8"))
    pairs = register.get("rules") or []
    if len(pairs) != EXPECTED_RULE_COUNT:
        raise RuntimeError(
            f"Source-hash register maps {len(pairs)} rules; expected "
            f"{EXPECTED_RULE_COUNT}. Refusing to emit a partial manifest."
        )
    return register


def _source_records(register: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    records: dict[str, dict[str, Any]] = {}
    for source in register.get("sources", []):
        source_id = source.get("source_id")
        if not source_id or source_id in records:
            raise RuntimeError(
                "Source register contains a missing or duplicate source_id"
            )
        records[source_id] = source
    return records


def _rule_source_map(register: Mapping[str, Any]) -> dict[str, str]:
    pairs = register.get("rules") or []
    mapping: dict[str, str] = {}
    for rule_id, source_id in pairs:
        if rule_id in mapping:
            raise RuntimeError(f"{rule_id}: duplicated rule-to-source mapping")
        mapping[rule_id] = source_id
    return mapping


def _carry_source(source: Mapping[str, Any]) -> dict[str, Any]:
    carried = {field: source.get(field) for field in SOURCE_FIELDS}
    sha = carried.get("sha256")
    if not isinstance(sha, str) or not SHA256_PATTERN.match(sha):
        raise RuntimeError(
            f"{carried.get('source_id')}: recorded source sha256 is not a "
            "64-character lowercase hex digest"
        )
    return carried


def load_private_limited_scope_registry() -> dict[str, dict[str, Any]]:
    """Load the authoritative 85-row RJSC/private-limited scope register.

    Scope metadata is carried beside hashes; it never removes a rule from the
    85/85 engineering hash inventory and never grants legal approval.
    """
    payload = json.loads(
        (ROOT / PRIVATE_LIMITED_SCOPE_PATH).read_text(encoding="utf-8")
    )
    if (
        payload.get("schema") != "nlc.private-limited-rule-applicability"
        or payload.get("product_scope") != "RJSC_ONLY_PRIVATE_LIMITED"
    ):
        raise RuntimeError("Private-limited scope registry identity mismatch")
    rows = payload.get("rules")
    if not isinstance(rows, list) or len(rows) != EXPECTED_RULE_COUNT:
        raise RuntimeError(
            "Private-limited scope registry must contain exactly 85 rules"
        )

    # The canonical RJSC scope registry is authoritative for IN_SCOPE/PARTIAL/
    # OUT_OF_SCOPE and score eligibility. The applicability register is a
    # separate legal gate; require exact rule and scope-class parity.
    scope_payload = json.loads(
        (ROOT / RJSC_SCOPE_REGISTRY_PATH).read_text(encoding="utf-8")
    )
    if (
        scope_payload.get("schema") != "nlc.rule-assessment-scope"
        or scope_payload.get("assessment_scope") != "RJSC_ONLY"
        or scope_payload.get("expected_rule_count") != EXPECTED_RULE_COUNT
    ):
        raise RuntimeError("Canonical RJSC scope registry identity mismatch")
    canonical_rows = scope_payload.get("rules")
    if not isinstance(canonical_rows, list) or len(canonical_rows) != EXPECTED_RULE_COUNT:
        raise RuntimeError("Canonical RJSC scope registry must contain exactly 85 rules")
    canonical_scope = {
        row["rule_id"]: row for row in canonical_rows
        if isinstance(row, dict) and isinstance(row.get("rule_id"), str)
    }
    if len(canonical_scope) != EXPECTED_RULE_COUNT:
        raise RuntimeError("Canonical RJSC scope registry has duplicate/invalid rule IDs")

    result: dict[str, dict[str, Any]] = {}
    for row in rows:
        rule_id = row.get("rule_id")
        scope_class = row.get("rjsc_scope_class")
        if not isinstance(rule_id, str) or not rule_id or rule_id in result:
            raise RuntimeError("Private-limited scope registry has invalid rule IDs")
        canonical = canonical_scope.get(rule_id)
        if canonical is None or scope_class != canonical.get("scope_class"):
            raise RuntimeError(f"{rule_id}: private-limited and canonical RJSC scope differ")
        if scope_class not in {"IN_SCOPE_RJSC", "PARTIAL", "OUT_OF_SCOPE"}:
            raise RuntimeError(f"{rule_id}: invalid RJSC scope class")
        if not isinstance(row.get("assessment_eligible"), bool):
            raise RuntimeError(f"{rule_id}: assessment_eligible must be boolean")
        result[rule_id] = {
            **row,
            "rjsc_scope_score_eligible": canonical.get("score_eligible") is True,
        }
    if set(result) != set(canonical_scope):
        raise RuntimeError("Private-limited and canonical RJSC rule IDs differ")
    return result


def _failed_source_capture_gaps(
    register: Mapping[str, Any],
) -> dict[str, list[dict[str, Any]]]:
    """Return recorded failed URL captures by affected rule without substituting sources."""
    gaps: dict[str, list[dict[str, Any]]] = {}
    latest = register.get("latest_capture") or {}
    for failed in latest.get("failed_source_records", []) or []:
        record = {
            key: failed.get(key)
            for key in ("source_id", "url", "status", "error", "note")
            if failed.get(key) is not None
        }
        for rule_id in failed.get("rule_ids", []) or []:
            gaps.setdefault(rule_id, []).append(record)
    return gaps


def verify_artifacts(
    entries: list[dict[str, Any]],
    sources_by_id: Mapping[str, Mapping[str, Any]],
    artifacts_dir: Path | None,
) -> tuple[int, int, int]:
    """Recompute SHA-256 from actual captured bytes where files exist.

    Returns (verified, absent, mismatched). A mismatch is fatal. Absent
    files are recorded per-entry; the recorded register hash remains the
    evidence of record for this run.
    """
    verified = absent = mismatched = 0
    for entry in entries:
        source = sources_by_id[entry["source_id"]]
        artifact_path = source.get("artifact_path")
        candidates: list[Path] = []
        if artifacts_dir is not None and artifact_path:
            candidates.append(artifacts_dir / Path(artifact_path).name)
            candidates.append(artifacts_dir / artifact_path)
        elif artifact_path:
            candidates.append(ROOT / artifact_path)
        found = next((p for p in candidates if p.is_file()), None)
        if found is None:
            absent += 1
            entry["artifact_verification"] = {
                "status": "ARTIFACT_ABSENT_IN_CHECKOUT",
                "checked_paths": [str(p) for p in candidates],
            }
            continue
        digest = hashlib.sha256(found.read_bytes()).hexdigest()
        if digest != entry["source_sha256"]:
            mismatched += 1
            entry["artifact_verification"] = {
                "status": "HASH_MISMATCH",
                "recomputed_sha256": digest,
                "checked_path": str(found),
            }
        else:
            verified += 1
            entry["artifact_verification"] = {
                "status": "HASH_VERIFIED_FROM_BYTES",
                "recomputed_sha256": digest,
                "checked_path": str(found),
            }
    return verified, absent, mismatched


def build_manifest(
    *, rule_definitions: Mapping[str, dict[str, Any]], register: Mapping[str, Any]
) -> dict[str, Any]:
    sources = _source_records(register)
    rule_source_map = _rule_source_map(register)
    scope_registry = load_private_limited_scope_registry()
    capture_gaps = _failed_source_capture_gaps(register)

    if set(rule_definitions) != set(scope_registry):
        raise RuntimeError(
            "Rule-ID sets differ between STATUTORY_RULE_REGISTRY and the "
            "RJSC/private-limited scope register."
        )
    if set(rule_definitions) != set(rule_source_map):
        missing_in_register = sorted(set(rule_definitions) - set(rule_source_map))
        missing_in_registry = sorted(set(rule_source_map) - set(rule_definitions))
        raise RuntimeError(
            "Rule-ID sets differ between STATUTORY_RULE_REGISTRY and the "
            f"source-hash register (register-missing: {missing_in_register}; "
            f"registry-missing: {missing_in_registry})."
        )

    entries: list[dict[str, Any]] = []
    for rule_id in sorted(rule_definitions):
        definition = rule_definitions[rule_id]
        canonical_text = canonical_definition_json(definition)
        digest = canonical_definition_hash(definition)
        # Build-time self-check: the canonical text must round-trip to the
        # exact definition, and its digest must be reproducible from the
        # registry under the ledger contract. The definition body itself is
        # intentionally NOT stored in the manifest (single source of truth
        # remains canonical_architecture/statutory_rules.py); only the
        # binding evidence is committed.
        if json.loads(canonical_text) != definition:
            raise RuntimeError(f"{rule_id}: canonical JSON does not round-trip")
        if canonical_definition_hash(
            _normalise(STATUTORY_RULE_REGISTRY[rule_id])
        ) != digest:
            raise RuntimeError(
                f"{rule_id}: digest is not reproducible from the registry"
            )
        source_id = rule_source_map[rule_id]
        source = sources.get(source_id)
        if source is None:
            raise RuntimeError(
                f"{rule_id}: mapped source {source_id} has no source record"
            )
        scope = scope_registry[rule_id]
        gaps = capture_gaps.get(rule_id, [])
        entries.append(
            {
                "rule_id": rule_id,
                "definition_sha256": digest,
                "definition_hash_contract": DEFINITION_HASH_CONTRACT,
                "source_id": source_id,
                "source_sha256": _carry_source(source)["sha256"],
                # The full hash inventory includes in-scope, conditional,
                # partial and out-of-scope rule definitions. Scope is
                # explicit and is never inferred from the presence of a hash.
                "rjsc_scope_class": scope["rjsc_scope_class"],
                "rjsc_scope_score_eligible": scope["rjsc_scope_score_eligible"],
                "private_limited_applicability_status": scope[
                    "private_limited_applicability_status"
                ],
                "assessment_eligible": scope["assessment_eligible"],
                # Primary-source bytes and additional/failed source URLs are
                # separate evidence facts. In particular, an available DPP
                # Gazette copy must not erase a failed BIDA-hosted URL.
                "primary_source_capture_status": source.get("capture_status"),
                "source_capture_completeness": (
                    "KNOWN_GAP" if gaps else "NO_KNOWN_GAP_IN_LATEST_CAPTURE"
                ),
                "source_capture_gaps": gaps,
                "artifact_verification": {
                    "status": "NOT_VERIFIED_IN_THIS_RUN"
                },
            }
        )

    commit = _git("rev-parse", "HEAD")
    if not commit:
        raise RuntimeError(
            "Cannot record provenance: git commit lookup failed. The "
            "manifest must be generated inside the git repository."
        )
    provenance = {
        "repository": "nazmulbijoy9105-coder/nlc_platform",
        # The HEAD commit is deliberately NOT recorded here: it changes
        # with every commit, so recording it would make the committed
        # manifest fail --check (CI drift detection) forever. The three
        # input blob SHAs below are the stable drift anchors: they change
        # only when the actual inputs change, which is exactly the drift
        # --check must detect.
        "definition_source": "canonical_architecture/statutory_rules.py",
        "definition_source_blob_sha": _git(
            "rev-parse", f"{commit}:canonical_architecture/statutory_rules.py"
        ),
        "hash_contract_source": "app/rule_engine/canonical_identity.py",
        "hash_contract_source_blob_sha": _git(
            "rev-parse", f"{commit}:app/rule_engine/canonical_identity.py"
        ),
        "source_register": str(SOURCE_HASH_REGISTER_PATH),
        "source_register_blob_sha": _git(
            "rev-parse", f"{commit}:{SOURCE_HASH_REGISTER_PATH}"
        ),
        "uncommitted_changes_in_inputs": _git(
            "status", "--porcelain", "--",
            "canonical_architecture/statutory_rules.py",
            "app/rule_engine/canonical_identity.py",
            str(SOURCE_HASH_REGISTER_PATH),
        ) or "",
    }
    missing_anchors = [
        anchor
        for anchor in (
            "definition_source_blob_sha",
            "hash_contract_source_blob_sha",
            "source_register_blob_sha",
        )
        if not provenance[anchor]
    ]
    if missing_anchors:
        raise RuntimeError(
            f"Cannot record provenance: missing input blob SHA(s): "
            f"{missing_anchors}. Refusing to emit an unverifiable manifest."
        )

    scope_counts = {
        "in_scope_rjsc": sum(
            row["rjsc_scope_class"] == "IN_SCOPE_RJSC"
            for row in scope_registry.values()
        ),
        "partial": sum(
            row["rjsc_scope_class"] == "PARTIAL"
            for row in scope_registry.values()
        ),
        "out_of_scope": sum(
            row["rjsc_scope_class"] == "OUT_OF_SCOPE"
            for row in scope_registry.values()
        ),
        "assessment_eligible": sum(
            row["assessment_eligible"] is True
            for row in scope_registry.values()
        ),
    }

    return {
        "manifest_version": 1,
        "jurisdiction": "BD",
        "product_scope": "RJSC_ONLY_PRIVATE_LIMITED",
        "scope_rule_counts": scope_counts,
        "canonical_rule_count": len(entries),
        "definition_hash_contract": DEFINITION_HASH_CONTRACT,
        "definition_hash_semantics": (
            "definition_sha256 is the SHA-256 of the canonical JSON v1 of the "
            "rule definition. It is an engineering digest of the definition "
            "text only; it carries no legal effect, no legal authentication, "
            "and no scoring authorisation."
        ),
        "source_hash_semantics": (
            "source_sha256 is the recorded SHA-256 of the byte capture of "
            "the primary legal source document (Gazette/Act) as registered "
            "in 85_rule_source_hash_register_v1.json "
            f"(as_of {register.get('as_of_date')}); the full carried record "
            "for each source_id is in the sources index. Byte capture is not "
            "legal authentication."
        ),
        "hash_coverage": register.get("hash_coverage"),
        "unique_primary_source_count": register.get(
            "unique_primary_source_count"
        ),
        "legal_effect": "NONE",
        "score_eligibility": False,
        "provenance": provenance,
        "rules": entries,
        # Deduplicated carried records for every mapped primary source,
        # mirroring the register's own shape (rules[] pairs + sources[]
        # index) instead of duplicating each record 85-fold.
        "sources": [
            _carry_source(sources[source_id])
            for source_id in sorted(
                {entry["source_id"] for entry in entries}
            )
        ],
        "related_sources": register.get("related_sources", []),
        "latest_capture": register.get("latest_capture"),
        "limitations": list(register.get("limitations", [])),
    }


def write_manifest(manifest: Mapping[str, Any], output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=False)
    output.write_text(text + "\n", encoding="utf-8")


def check_manifest(manifest: Mapping[str, Any], existing: Path) -> int:
    if not existing.is_file():
        print(f"CHECK FAILED: {existing} does not exist", file=sys.stderr)
        return 1
    current = json.loads(existing.read_text(encoding="utf-8"))
    if current == dict(manifest):
        print(f"CHECK OK: {existing} matches regenerated manifest (85/85 rules)")
        return 0
    print(
        f"CHECK FAILED: {existing} differs from the regenerated manifest "
        "(registry, contract, or source register drifted)",
        file=sys.stderr,
    )
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / DEFAULT_OUTPUT_PATH,
        help=f"Output path (default: {DEFAULT_OUTPUT_PATH})",
    )
    parser.add_argument(
        "--verify-artifacts",
        action="store_true",
        help=(
            "Recompute SHA-256 from the actual captured source files on disk "
            "and compare against the register. Mismatch is fatal; absent "
            "files are recorded as ARTIFACT_ABSENT_IN_CHECKOUT."
        ),
    )
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        default=None,
        help=(
            "Directory holding captured artifact files (overrides the "
            "recorded artifact_path base when verifying)."
        ),
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Do not write; regenerate in memory and compare to --output.",
    )
    args = parser.parse_args(argv)

    rule_definitions = build_rule_definitions()
    register = load_source_register()
    manifest = build_manifest(
        rule_definitions=rule_definitions, register=register
    )

    if args.verify_artifacts:
        entries = manifest["rules"]
        sources_by_id = {s["source_id"]: s for s in manifest["sources"]}
        verified, absent, mismatched = verify_artifacts(
            entries, sources_by_id, args.artifacts_dir
        )
        manifest["artifact_verification_summary"] = {
            "hash_verified_from_bytes": verified,
            "artifact_absent_in_checkout": absent,
            "hash_mismatch": mismatched,
            "note": (
                "Source-hash register values remain the evidence of record "
                "for this run; on-disk verification is supplementary."
            ),
        }
        if mismatched:
            # Fail closed, but leave the forensic record: the manifest
            # documents exactly which artifacts mismatched and their
            # recomputed digests before the non-zero exit. --check skips
            # the write (check mode never writes).
            if not args.check:
                write_manifest(manifest, args.output)
            print(
                f"FATAL: {mismatched} captured artifact(s) fail SHA-256 "
                "verification against the register. Manifest written with "
                "the mismatch evidence before failing.",
                file=sys.stderr,
            )
            return 2

    if args.check:
        return check_manifest(manifest, args.output)

    write_manifest(manifest, args.output)
    print(f"Wrote {args.output} ({manifest['canonical_rule_count']} rules)")
    print(
        "definition_sha256: computed per canonical-json-v1 for "
        f"{manifest['canonical_rule_count']}/{manifest['canonical_rule_count']} rules"
    )
    print(
        "primary_source sha256: carried from the recorded source-hash register "
        f"({manifest['unique_primary_source_count']} unique primary sources)"
    )
    print("legal_effect: NONE; score_eligibility: False")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
