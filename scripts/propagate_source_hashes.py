"""Propagate captured source SHA-256 records to workpack rule fields.

Reads:
  docs/legal/85_rule_source_hash_register_v1.json    (source index + rule->source mapping)
  docs/legal/85_rule_source_and_evidence_workpack_v1.json
  docs/legal/85_rule_consolidated_authority_register_v1.json

Writes back all three with these fields populated per rule:
  Workpack top-level:
    source_document_hash       = sources[source_id]["sha256"]
    source_hash_source_id      = source_id
    source_hash_status         = sources[source_id]["capture_status"]
  Workpack nested:
    source_validation.source_capture_sha256 = same sha256
  Authority top-level:
    source_hash, source_hash_source_id, source_hash_status mirrored

For rules with no valid capture mapping: rule-level hash and source identity are absent,
while capture status is SOURCE_NOT_ARCHIVED. The source-level acquisition record is
retained independently in the hash register.

Reconciliatory: refreshes derived capture metadata from the current mapping on
every run, clearing stale hashes and capture metadata when a mapping disappears.

Does NOT touch: release flags, legal_review_status, operative_interval,
applicability, evidence_contract, or any authentication field.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

BASE = Path("docs/legal")

HASH_REGISTER = BASE / "85_rule_source_hash_register_v1.json"
WORKPACK      = BASE / "85_rule_source_and_evidence_workpack_v1.json"
AUTHORITY     = BASE / "85_rule_consolidated_authority_register_v1.json"

UNRESOLVED = "SOURCE_NOT_ARCHIVED"


def _load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def _save(p: Path, obj: dict) -> None:
    p.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _source_index(hash_register: dict) -> dict[str, dict]:
    """source_id -> record. Primary sources only — that's where mapping resolves."""
    idx: dict[str, dict] = {}
    for rec in hash_register.get("sources", []) or []:
        sid = rec.get("source_id")
<<<<<<< HEAD
        if sid and rec.get("sha256"):
            previous = idx.get(sid)
            if previous is not None and previous != rec:
                raise ValueError(f"Conflicting source records share source_id: {sid}")
=======
        digest = rec.get("sha256")
        capture_status = rec.get("capture_status")
        if (
            sid
            and isinstance(digest, str)
            and len(digest) == 64
            and all(char in "0123456789abcdef" for char in digest.lower())
            and isinstance(capture_status, str)
            and capture_status.startswith("BYTES_CAPTURED")
        ):
>>>>>>> origin/main
            idx[sid] = rec
    # related_sources are not referenced by any rule per the diagnostic
    for rec in hash_register.get("related_sources", []) or []:
        sid = rec.get("source_id")
        digest = rec.get("sha256")
        capture_status = rec.get("capture_status")
        if (
            sid
            and sid not in idx
            and isinstance(digest, str)
            and len(digest) == 64
            and all(char in "0123456789abcdef" for char in digest.lower())
            and isinstance(capture_status, str)
            and capture_status.startswith("BYTES_CAPTURED")
        ):
            idx[sid] = rec
    return idx


def _rule_to_source(hash_register: dict) -> dict[str, str]:
    out: dict[str, str] = {}
    for row in hash_register.get("rules", []) or []:
        if isinstance(row, (list, tuple)) and len(row) == 2:
            rid, sid = row[0], row[1]
            if rid and sid:
                previous = out.get(rid)
                if previous is not None and previous != sid:
                    raise ValueError(
                        f"Conflicting source mappings for rule {rid}: {previous} vs {sid}"
                    )
                out[rid] = sid
    return out


def _populate_workpack_rule(rule: dict, source_id: str | None, src: dict | None) -> str:
    """Write the 4 required fields + URL mismatch flag. Returns 'joined'/'unresolved'/'skipped'."""
    sv = rule.setdefault("source_validation", {})

<<<<<<< HEAD
    # Always reconcile from the authoritative capture register. A populated
    # hash is not proof that its source ID, URL, status or authority mirror is current.

    if src is None:
        # Unresolved: INC-006 path. Clear every capture-derived field so a
        # removed mapping cannot leave stale bytes, timestamps, URL mismatch
        # details, or source identity visible as current provenance.
=======
    if src is None:
        # Refresh every derived field from the current source mapping. A
        # removed/changed source must clear stale hashes and capture metadata.
>>>>>>> origin/main
        rule["source_document_hash"] = None
        rule["source_hash_source_id"] = None
        rule["source_hash_status"] = UNRESOLVED
        for key in (
<<<<<<< HEAD
            "source_capture_sha256",
            "source_capture_url",
            "source_capture_bytes",
            "source_capture_content_type",
            "source_capture_retrieved_at_utc",
            "source_capture_source_id",
        ):
            sv.pop(key, None)
        sv["source_capture_status"] = UNRESOLVED
        sv["source_url_mismatch"] = False
        sv.pop("source_url_declared", None)
        sv.pop("source_url_captured", None)
=======
            "source_capture_sha256", "source_capture_source_id",
            "source_capture_url", "source_capture_bytes",
            "source_capture_content_type", "source_capture_retrieved_at_utc",
            "source_capture_artifact_path", "source_capture_workflow_id",
            "source_url_declared", "source_url_captured",
        ):
            sv.pop(key, None)
        # Keep an explicit unresolved state, but do not publish null digest or
        # source-identity fields as if a rule had a captured artifact.
        sv["source_capture_status"] = UNRESOLVED
        sv["source_url_mismatch"] = False
>>>>>>> origin/main
        return "unresolved"

    h = src["sha256"]
    rule["source_document_hash"]  = h
    rule["source_hash_source_id"] = source_id
    rule["source_hash_status"]    = src.get("capture_status")

    sv["source_capture_sha256"]           = h
    sv["source_capture_status"]           = src.get("capture_status")
    sv["source_capture_source_id"]        = source_id
    sv["source_capture_url"]              = src.get("url")
    sv["source_capture_bytes"]            = src.get("bytes")
    sv["source_capture_content_type"]     = src.get("content_type")
    sv["source_capture_retrieved_at_utc"] = src.get("retrieved_at_utc")
    sv["source_capture_artifact_path"] = src.get("artifact_path")
    sv["source_capture_workflow_id"] = src.get("workflow_id")

    declared = sv.get("primary_source_url")
    captured = src.get("url")
    sv["source_url_mismatch"] = bool(declared and captured and declared != captured)
    if sv["source_url_mismatch"]:
        sv["source_url_declared"] = declared
        sv["source_url_captured"] = captured
    else:
<<<<<<< HEAD
        # A corrected URL mapping must not retain the prior mismatch details.
=======
>>>>>>> origin/main
        sv.pop("source_url_declared", None)
        sv.pop("source_url_captured", None)

    return "joined"


def _populate_authority_rule(ar: dict, source_id: str | None, src: dict | None) -> None:
    capture_fields = {
        "source_capture_sha256": src.get("sha256") if src else None,
        "source_capture_status": src.get("capture_status") if src else None,
        "source_capture_source_id": source_id if src else None,
        "source_capture_url": src.get("url") if src else None,
        "source_capture_bytes": src.get("bytes") if src else None,
        "source_capture_content_type": src.get("content_type") if src else None,
        "source_capture_retrieved_at_utc": src.get("retrieved_at_utc") if src else None,
        "source_capture_artifact_path": src.get("artifact_path") if src else None,
        "source_capture_workflow_id": src.get("workflow_id") if src else None,
    }
    if src is None:
        ar["source_hash"] = None
        ar["source_hash_source_id"] = None
        ar["source_hash_status"] = UNRESOLVED
<<<<<<< HEAD
        # Clear nested authority-register mirrors as well as the top-level
        # fields; unresolved sources must not retain apparently current hashes.
        source_refs = ar.get("source_references")
        if isinstance(source_refs, dict):
            for key in (
                "source_capture_sha256",
                "source_capture_url",
                "source_capture_bytes",
                "source_capture_content_type",
                "source_capture_retrieved_at_utc",
                "source_capture_source_id",
            ):
                source_refs.pop(key, None)
            source_refs["source_capture_status"] = UNRESOLVED
=======
        for key in capture_fields:
            ar.pop(key, None)
        references = ar.get("source_references")
        if isinstance(references, dict):
            for key in capture_fields:
                references.pop(key, None)
            references["source_capture_status"] = UNRESOLVED
>>>>>>> origin/main
        return

    ar["source_hash"] = src["sha256"]
    ar["source_hash_source_id"] = source_id
    ar["source_hash_status"] = src.get("capture_status")
    # Refresh every derived capture field together. A new digest must never be
    # paired with an old URL, byte count, retrieval timestamp or artifact trace.
    ar.update(capture_fields)
    references = ar.setdefault("source_references", {})
    if isinstance(references, dict):
        references.update(capture_fields)


def main() -> int:
    hash_register = _load(HASH_REGISTER)
    workpack      = _load(WORKPACK)
    authority     = _load(AUTHORITY)

    sources      = _source_index(hash_register)
    rule_to_src  = _rule_to_source(hash_register)
    auth_by_rule = {r.get("rule_id"): r for r in authority.get("rules", []) or []}

    joined = 0
    skipped = 0
    unresolved: list[str] = []
    url_mismatch: list[str] = []

    for rule in workpack.get("rules", []) or []:
        rid = rule.get("rule_id")
        if not rid:
            continue
        source_id = rule_to_src.get(rid)
        src = sources.get(source_id) if source_id else None

        outcome = _populate_workpack_rule(rule, source_id, src)
        if outcome == "joined":
            joined += 1
            if rule["source_validation"].get("source_url_mismatch"):
                url_mismatch.append(rid)
        elif outcome == "unresolved":
            unresolved.append(rid)

        ar = auth_by_rule.get(rid)
        if ar is not None:
            _populate_authority_rule(ar, source_id, src)

    _save(WORKPACK, workpack)
    _save(AUTHORITY, authority)

    print(f"joined={joined}  unresolved={len(unresolved)}  url_mismatch={len(url_mismatch)}")
    if unresolved:
        print(f"unresolved rule_ids: {unresolved}")
    if url_mismatch:
        print(f"url_mismatch rule_ids: {url_mismatch}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
