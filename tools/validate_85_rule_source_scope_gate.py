#!/usr/bin/env python3
"""Validate current source capture against the canonical RJSC product scope.

Current-run byte capture is deliberately separate from historical source
mappings. A historical digest is never counted as captured by this run.
SHA-256 establishes byte identity only, not legal authenticity or approval.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

EXPECTED_RULE_COUNT = 85
EXPECTED_SCOPE_COUNTS = {"IN_SCOPE_RJSC": 28, "PARTIAL": 41, "OUT_OF_SCOPE": 16}
UNRESOLVED_RULE_IDS = frozenset({"INC-006"})
CAPTURED_BYTES = "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED"


def _scope_by_id(scope: dict[str, Any]) -> tuple[dict[str, dict[str, Any]], dict[str, int]]:
    rows = scope.get("rules")
    if not isinstance(rows, list):
        raise ValueError("RJSC scope registry rules must be a list")
    indexed: dict[str, dict[str, Any]] = {}
    counts = {key: 0 for key in EXPECTED_SCOPE_COUNTS}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("RJSC scope registry contains a non-object rule row")
        rule_id, scope_class = row.get("rule_id"), row.get("scope_class")
        if not isinstance(rule_id, str) or not rule_id:
            raise ValueError("RJSC scope registry contains a missing rule ID")
        if rule_id in indexed:
            raise ValueError(f"RJSC scope registry contains duplicate rule ID: {rule_id}")
        if scope_class not in counts:
            raise ValueError(f"Unknown RJSC scope class for {rule_id}: {scope_class!r}")
        indexed[rule_id] = row
        counts[scope_class] += 1
    if len(indexed) != EXPECTED_RULE_COUNT or len(rows) != EXPECTED_RULE_COUNT:
        raise ValueError("RJSC scope registry must classify exactly 85 unique rule IDs")
    if counts != EXPECTED_SCOPE_COUNTS:
        raise ValueError(
            "RJSC scope classification counts must remain 28 core, 41 conditional, "
            f"and 16 excluded; found {counts}"
        )
    return indexed, counts


def parse_rule_source_mappings(
    hash_register: dict[str, Any], expected_rule_ids: set[str]
) -> dict[str, str | None]:
    """Parse the register's canonical JSON representation: [rule_id, source_id] pairs."""
    rows = hash_register.get("rules")
    if not isinstance(rows, list):
        raise ValueError("Source-hash register rules must be a list of [rule_id, source_id] pairs")
    mappings: dict[str, str | None] = {}
    for row in rows:
        if not isinstance(row, list) or len(row) != 2:
            raise ValueError(f"Malformed source-hash mapping row: {row!r}")
        rule_id, source_id = row
        if not isinstance(rule_id, str) or not rule_id:
            raise ValueError(f"Invalid rule ID in source-hash mapping row: {row!r}")
        if source_id is not None and (not isinstance(source_id, str) or not source_id):
            raise ValueError(f"Invalid source ID for {rule_id}: {source_id!r}")
        if rule_id in mappings:
            raise ValueError(f"Duplicate source-hash mapping for rule ID: {rule_id}")
        mappings[rule_id] = source_id
    if set(mappings) != expected_rule_ids or len(mappings) != EXPECTED_RULE_COUNT:
        raise ValueError(
            "Source-hash register rule IDs must match the exact canonical 85-rule set; "
            f"missing={sorted(expected_rule_ids - set(mappings))}; "
            f"unexpected={sorted(set(mappings) - expected_rule_ids)}"
        )
    return mappings


def _captured_source_ids(hash_register: dict[str, Any]) -> set[str]:
    rows = hash_register.get("sources", [])
    if not isinstance(rows, list):
        raise ValueError("Source-hash register sources must be a list")
    source_ids: set[str] = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Source-hash register contains a non-object source row")
        source_id, digest = row.get("source_id"), row.get("sha256")
        if not isinstance(source_id, str) or not source_id or source_id in source_ids:
            raise ValueError(f"Missing or duplicate captured source ID: {source_id!r}")
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError(f"Captured source {source_id} has no valid SHA-256 digest")
        if row.get("capture_status") != CAPTURED_BYTES:
            raise ValueError(f"Captured source {source_id} is not marked {CAPTURED_BYTES}")
        source_ids.add(source_id)
    return source_ids


def validate_source_scope_gate(
    manifest: dict[str, Any],
    report: dict[str, Any],
    scope: dict[str, Any],
    hash_register: dict[str, Any],
    *,
    acquisition_outcome: str = "success",
) -> dict[str, Any]:
    scope_by_id, scope_counts = _scope_by_id(scope)
    all_ids = set(scope_by_id)
    core_ids = {rid for rid, row in scope_by_id.items() if row["scope_class"] == "IN_SCOPE_RJSC"}
    conditional_ids = {rid for rid, row in scope_by_id.items() if row["scope_class"] == "PARTIAL"}
    excluded_ids = {rid for rid, row in scope_by_id.items() if row["scope_class"] == "OUT_OF_SCOPE"}

    mapped_list, missing_list = (
        report.get("rules_with_primary_source_hash", []),
        report.get("rules_missing_primary_source_hash", []),
    )
    if not isinstance(mapped_list, list) or not isinstance(missing_list, list):
        raise ValueError("Hash application report must contain mapped and missing rule ID lists")
    mapped_ids, missing_ids = set(mapped_list), set(missing_list)
    if len(mapped_ids) != len(mapped_list) or len(missing_ids) != len(missing_list):
        raise ValueError("Hash application report contains duplicate rule IDs")
    if mapped_ids & missing_ids or mapped_ids | missing_ids != all_ids:
        raise ValueError("Mapped and missing rule IDs must partition the exact 85-rule catalogue")
    if report.get("canonical_rule_count") != EXPECTED_RULE_COUNT:
        raise ValueError("Hash application report does not declare 85 canonical rules")
    if report.get("rules_with_primary_source_hash_count") != len(mapped_ids):
        raise ValueError("Mapped rule count does not match the mapped rule ID list")
    if report.get("rules_missing_primary_source_hash_count") != len(missing_ids):
        raise ValueError("Missing rule count does not match the missing rule ID list")

    register_mappings = parse_rule_source_mappings(hash_register, all_ids)
    register_mapped_ids = {rid for rid, source_id in register_mappings.items() if source_id is not None}
    register_missing_ids = all_ids - register_mapped_ids
    if register_mapped_ids != mapped_ids or register_missing_ids != missing_ids:
        raise ValueError(
            "Current hash-application report does not match the source-hash register's "
            "85 [rule_id, source_id] pairs"
        )
    known_source_ids = _captured_source_ids(hash_register)
    unknown_source_ids = sorted(
        {source_id for source_id in register_mappings.values() if source_id is not None}
        - known_source_ids
    )
    if unknown_source_ids:
        raise ValueError(f"Current rule mappings reference sources without captured bytes: {unknown_source_ids}")

    problems: list[str] = []
    if UNRESOLVED_RULE_IDS - conditional_ids:
        problems.append("INC-006 must remain in the PARTIAL/conditional scope class")
    if any(register_mappings.get(rid) is not None for rid in UNRESOLVED_RULE_IDS):
        problems.append("INC-006 must remain unmapped until its exact declared source bytes are acquired and verified")
    if not UNRESOLVED_RULE_IDS.issubset(missing_ids):
        problems.append("INC-006 must remain in the current-run missing mapping list")

    core_missing = sorted(core_ids - mapped_ids)
    if acquisition_outcome != "success":
        problems.append("one or more RJSC in-scope source candidates failed acquisition")

    records = manifest.get("records", [])
    if not isinstance(records, list):
        raise ValueError("Acquisition manifest records must be a list")
    failed_product_records = [
        row for row in records
        if isinstance(row, dict) and row.get("product_scope_required") is True and not row.get("sha256")
    ]
    product_failed = manifest.get("failed_or_rejected_product_scope_source_urls")
    product_missing = manifest.get("product_scope_rules_with_missing_source_urls")
    if product_failed != len(failed_product_records):
        problems.append("Manifest failed RJSC source count does not match individual failed source records")
    if product_failed != 0:
        details = [
            f"{row.get('url')} [status={row.get('status')}; attempts={row.get('attempts')}; "
            f"error={row.get('error')}; rule_ids={row.get('rule_ids', [])}]"
            for row in failed_product_records
        ]
        problems.append(f"failed/rejected RJSC source URLs={product_failed}: " + " | ".join(details))
    if product_missing != 0:
        problems.append(f"RJSC rules with missing source URLs={product_missing}")
    if core_missing:
        problems.append(f"core RJSC rules without current-run primary-source hashes={core_missing}")

    if problems:
        raise ValueError("; ".join(problems))

    historical_rows = hash_register.get("historical_rule_source_mappings", [])
    if not isinstance(historical_rows, list):
        raise ValueError("Historical source mappings must be a list")
    return {
        "canonical_rule_count": EXPECTED_RULE_COUNT,
        "scope_classification_counts": scope_counts,
        "rjsc_core_rule_count": len(core_ids),
        "conditional_rule_count": len(conditional_ids),
        "excluded_rule_count": len(excluded_ids),
        "current_run_primary_source_hash_mappings": len(mapped_ids),
        "current_run_primary_source_hash_missing": len(missing_ids),
        "current_run_missing_rule_ids": sorted(missing_ids),
        "historical_rule_source_mapping_count": len(historical_rows),
        "rjsc_core_rules_with_current_run_primary_source_hash": len(core_ids & mapped_ids),
        "rjsc_core_source_capture_status": "COMPLETE",
        "overall_current_run_capture_status": (
            "COMPLETE" if not missing_ids else "INCOMPLETE_NON_CORE_GAPS_RECORDED"
        ),
        "inc006_status": "UNRESOLVED_NO_CURRENT_SOURCE_BYTES",
        "failed_rjsc_source_records": [],
        "hashes_are_not_legal_authenticity_or_effect_approval": True,
        "legal_verification_established": False,
        "legal_release_authorized": False,
        "scoring_release_authorized": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--scope-registry", required=True, type=Path)
    parser.add_argument("--hash-register", required=True, type=Path)
    parser.add_argument("--acquisition-outcome", required=True)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    report = json.loads(args.report.read_text(encoding="utf-8"))
    scope = json.loads(args.scope_registry.read_text(encoding="utf-8"))
    hash_register = json.loads(args.hash_register.read_text(encoding="utf-8"))
    result = validate_source_scope_gate(
        manifest, report, scope, hash_register,
        acquisition_outcome=args.acquisition_outcome,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
