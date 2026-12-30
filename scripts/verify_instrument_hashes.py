#!/usr/bin/env python3
"""Verify each captured source artifact once, using its register artifact_path.

Rule rows are mappings to shared source records; they are not separate
per-rule PDF files. Missing bytes, path escapes, digest/size mismatches, or a
recorded failed URL capture are reported explicitly and fail this check.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REG = ROOT / "docs/legal/85_rule_source_hash_register_v1.json"
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def verify_sources(register: dict, root: Path) -> tuple[int, list[str], list[str]]:
    sources = register.get("sources")
    if not isinstance(sources, list):
        return 0, ["source register 'sources' must be a list"], []

    seen: set[str] = set()
    errors: list[str] = []
    missing: list[str] = []
    verified = 0
    root = root.resolve()

    for source in sources:
        if not isinstance(source, dict):
            errors.append("malformed source record")
            continue
        source_id = source.get("source_id")
        if not isinstance(source_id, str) or not source_id:
            errors.append("source record has no source_id")
            continue
        if source_id in seen:
            errors.append(f"{source_id}: duplicate source_id")
            continue
        seen.add(source_id)

        expected = source.get("sha256")
        if not isinstance(expected, str) or not HEX64.fullmatch(expected):
            errors.append(f"{source_id}: missing or invalid registered SHA-256")
            continue
        status = source.get("capture_status")
        if not isinstance(status, str) or not status.startswith("BYTES_CAPTURED"):
            errors.append(f"{source_id}: source is not recorded as byte-captured")
            continue

        artifact_path = source.get("artifact_path")
        if not isinstance(artifact_path, str) or not artifact_path.strip():
            errors.append(f"{source_id}: artifact_path is missing")
            continue
        relative = Path(artifact_path)
        if relative.is_absolute() or ".." in relative.parts:
            errors.append(f"{source_id}: unsafe artifact_path {artifact_path!r}")
            continue
        candidate = (root / relative).resolve()
        if not candidate.is_relative_to(root):
            errors.append(f"{source_id}: artifact_path escapes repository root")
            continue
        if not candidate.is_file():
            missing.append(f"{source_id}: missing bytes at {relative.as_posix()}")
            continue

        actual = hashlib.sha256(candidate.read_bytes()).hexdigest()
        if actual != expected:
            errors.append(
                f"{source_id}: hash mismatch expected={expected} actual={actual}"
            )
            continue
        expected_size = source.get("bytes")
        if isinstance(expected_size, int) and not isinstance(expected_size, bool):
            actual_size = candidate.stat().st_size
            if actual_size != expected_size:
                errors.append(
                    f"{source_id}: size mismatch expected={expected_size} actual={actual_size}"
                )
                continue
        verified += 1

    latest = register.get("latest_capture")
    failed_records = latest.get("failed_source_records", []) if isinstance(latest, dict) else []
    capture_gaps = [
        f"{row.get('source_id')}: {row.get('status')} {row.get('url')}"
        for row in failed_records
        if isinstance(row, dict)
    ]
    return verified, errors, missing + capture_gaps


def main() -> int:
    register = json.loads(REG.read_text(encoding="utf-8"))
    verified, errors, gaps = verify_sources(register, ROOT)
    for item in errors:
        print(f"[FAIL] {item}")
    for item in gaps:
        print(f"[UNRESOLVED CAPTURE] {item}")
    print(
        f"verified_sources={verified} errors={len(errors)} "
        f"missing_or_unresolved={len(gaps)}"
    )
    return 1 if errors or gaps else 0


if __name__ == "__main__":
    raise SystemExit(main())
