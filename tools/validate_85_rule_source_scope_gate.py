#!/usr/bin/env python3
"""Validate 85-rule source capture against the explicit RJSC product scope.

A SHA-256 mapping proves byte identity only. This gate checks source-capture
coverage, not issuer authenticity, statutory validity, legal interpretation,
company applicability, independent legal approval, or scoring authorization.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

EXPECTED_RULE_COUNT = 85
ALLOWED_NON_CORE_UNMAPPED_RULE_IDS = frozenset({"INC-006"})


def validate_source_scope_gate(
    manifest: dict[str, Any],
    report: dict[str, Any],
    scope: dict[str, Any],
    *,
    acquisition_outcome: str = "success",
) -> dict[str, Any]:
    rules = scope.get("rules", [])
    scope_by_id = {
        row.get("rule_id"): row
        for row in rules
        if isinstance(row, dict) and isinstance(row.get("rule_id"), str)
    }
    if len(scope_by_id) != EXPECTED_RULE_COUNT or len(rules) != EXPECTED_RULE_COUNT:
        raise ValueError("RJSC scope registry must classify exactly 85 unique rule IDs")

    core_ids = {
        rule_id for rule_id, row in scope_by_id.items()
        if row.get("scope_class") == "IN_SCOPE_RJSC"
    }
    partial_ids = {
        rule_id for rule_id, row in scope_by_id.items()
        if row.get("scope_class") == "PARTIAL"
    }
    out_of_scope_ids = {
        rule_id for rule_id, row in scope_by_id.items()
        if row.get("scope_class") == "OUT_OF_SCOPE"
    }

    if (len(core_ids), len(partial_ids), len(out_of_scope_ids)) != (28, 41, 16):
        raise ValueError(
            "RJSC scope registry must retain 28 core, 41 conditional and 16 excluded rules"
        )
    if scope_by_id["INC-006"].get("scope_class") != "PARTIAL":
        raise ValueError("INC-006 must remain conditional PARTIAL, not universal RJSC scope")

    # Once catalogue identity and scope classification are valid, require
    # every core RJSC rule to have a primary-source hash.
    mapped_for_core_check = report.get("rules_with_primary_source_hash", [])
    if isinstance(mapped_for_core_check, list):
        core_missing = sorted(core_ids - set(mapped_for_core_check))
        if core_missing:
            raise ValueError(
                f"core RJSC rules without primary-source hashes={core_missing}"
            )

    mapped_list = report.get("rules_with_primary_source_hash", [])
    missing_list = report.get("rules_missing_primary_source_hash", [])
    if not isinstance(mapped_list, list) or not isinstance(missing_list, list):
        raise ValueError("Hash application report must contain mapped and missing rule ID lists")
    mapped_ids = set(mapped_list)
    missing_ids = set(missing_list)
    all_ids = set(scope_by_id)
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

    core_missing = sorted(core_ids - mapped_ids)
    unexpected_missing = sorted(missing_ids - ALLOWED_NON_CORE_UNMAPPED_RULE_IDS)
    product_failed = manifest.get("failed_or_rejected_product_scope_source_urls")
    product_missing = manifest.get("product_scope_rules_with_missing_source_urls")
    problems = []
    if acquisition_outcome != "success":
        problems.append("one or more RJSC in-scope source candidates failed acquisition")
    if product_failed != 0:
        problems.append(f"failed/rejected RJSC source URLs={product_failed}")
    if product_missing != 0:
        problems.append(f"RJSC rules with missing source URLs={product_missing}")
    if core_missing:
        problems.append(f"core RJSC rules without primary-source hashes={core_missing}")
    if unexpected_missing:
        problems.append(f"unexpected unmapped rule IDs={unexpected_missing}")
    if len(mapped_ids) < 84:
        problems.append(f"total primary-source hash mappings={len(mapped_ids)}/85; expected at least 84")
    if problems:
        raise ValueError("; ".join(problems))

    return {
        "canonical_rule_count": EXPECTED_RULE_COUNT,
        "total_primary_source_hash_mappings": len(mapped_ids),
        "total_primary_source_hash_missing": len(missing_ids),
        "missing_rule_ids": sorted(missing_ids),
        "rjsc_core_rule_count": len(core_ids),
        "rjsc_core_rules_with_primary_source_hash": len(core_ids & mapped_ids),
        "rjsc_core_rules_missing_primary_source_hash": [],
        "rjsc_core_source_capture_status": "COMPLETE",
        "overall_catalogue_source_capture_status": (
            "COMPLETE" if not missing_ids else "84_OF_85_WITH_CONDITIONAL_INC_006_GAP"
        ),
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
    parser.add_argument("--acquisition-outcome", required=True)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    report = json.loads(args.report.read_text(encoding="utf-8"))
    scope = json.loads(args.scope_registry.read_text(encoding="utf-8"))
    result = validate_source_scope_gate(
        manifest, report, scope, acquisition_outcome=args.acquisition_outcome
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
