"""Reconcile the 85-rule legal-source registers without inferring legal approval.

This is an inventory/reconciliation tool, not a legal verifier. It reports
candidate mappings, source-byte integrity, issuer authentication, amendment
history and operative intervals as separate dimensions.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
LEGAL = ROOT / "docs" / "legal"


def _load(name: str) -> dict[str, Any]:
    return json.loads((LEGAL / name).read_text(encoding="utf-8"))


def _rule_ids(records: list[dict[str, Any]]) -> list[str]:
    return [str(record["rule_id"]) for record in records]


def _blocker(blockers: dict[str, Any], blocker_id: str) -> dict[str, Any]:
    return next(item for item in blockers["blockers"] if item["id"] == blocker_id)


def build_report() -> dict[str, Any]:
    authority = _load("85_rule_consolidated_authority_register_v1.json")
    workpack = _load("85_rule_source_and_evidence_workpack_v1.json")
    intervals = _load("85_rule_operating_interval_register_v1.json")
    hashes = _load("85_rule_source_hash_register_v1.json")
    blockers = _load("85_rule_legal_release_completion_blockers_v1.json")

    authority_rules = authority["rules"]
    workpack_rules = workpack["rules"]
    interval_rules = intervals["rules"]
    canonical_ids = sorted(_rule_ids(workpack_rules))
    if len(canonical_ids) != 85 or len(set(canonical_ids)) != 85:
        raise ValueError("The canonical workpack must contain exactly 85 unique rules")
    for label, records in (
        ("authority", authority_rules),
        ("operative interval", interval_rules),
    ):
        ids = _rule_ids(records)
        if sorted(ids) != canonical_ids or len(set(ids)) != 85:
            raise ValueError(f"{label} register does not match the canonical 85-rule ID set")

    authority_by_id = {row["rule_id"]: row for row in authority_rules}
    workpack_by_id = {row["rule_id"]: row for row in workpack_rules}
    interval_by_id = {row["rule_id"]: row for row in interval_rules}

    # Raw candidates are not necessarily exact rule mappings. In particular,
    # VAT-003 has a recorded s.64 candidate but the workpack explicitly marks
    # it non-mappable because the tax-period return proposition conflicts with
    # the rule's annual-return label.
    raw_candidate_ids = sorted(
        rule_id
        for rule_id, row in authority_by_id.items()
        if (row.get("authority") or {}).get("candidate_provisions")
    )
    reported_exact_count = int(
        workpack["coverage"]["rules_with_candidate_exact_provisions"]
    )
    candidate_exact_ids = sorted(
        str(row["rule_id"])
        for row in workpack_rules
        if (row.get("source_validation") or {}).get("candidate_exact_provisions")
        and (row.get("source_validation") or {}).get(
            "candidate_exact_mapping_disposition"
        ) != "NON_MAPPABLE_PENDING_RULE_REDESIGN"
    )
    missing_exact_ids = sorted(set(canonical_ids) - set(candidate_exact_ids))
    reported_missing_exact_count = int(
        workpack["coverage"]["rules_without_candidate_exact_provisions"]
    )
    authority_missing_candidate_ids = sorted(
        rule_id for rule_id in canonical_ids if rule_id not in raw_candidate_ids
    )
    non_mappable_candidate_ids = sorted(
        set(missing_exact_ids) - set(authority_missing_candidate_ids)
    )
    if (
        reported_exact_count != len(candidate_exact_ids)
        or reported_missing_exact_count != len(missing_exact_ids)
        or len(missing_exact_ids) != 4
    ):
        raise ValueError(
            "The per-rule exact-mapping dispositions do not reconcile to the workpack coverage counts"
        )
    if non_mappable_candidate_ids != ["TL-001", "TL-002", "VAT-003"]:
        raise ValueError(
            "Raw provision candidates and exact-mapping exclusions changed; "
            "require a fresh rule-by-rule legal reconciliation"
        )

    hash_rule_ids = sorted(
        str(row[0]) for row in hashes.get("rules", [])
        if isinstance(row, (list, tuple)) and len(row) == 2
    )
    hash_missing_ids = sorted(set(canonical_ids) - set(hash_rule_ids))
    capture_status_counts: dict[str, int] = {}
    for row in workpack_rules:
        status = str((row.get("source_validation") or {}).get(
            "source_capture_status", "MISSING"
        ))
        capture_status_counts[status] = capture_status_counts.get(status, 0) + 1

    issuer_authenticated = int(
        intervals["coverage"]["independently_authenticated_issuers"]
    )
    approved_rules = int(workpack["coverage"]["approved_rules"])
    resolved_intervals = int(
        intervals["coverage"]["rules_with_resolved_rule_specific_intervals"]
    )
    amendment_complete = sum(
        1 for row in workpack_rules
        if (row.get("statutory_chain") or {}).get("amendment_completeness")
        == "COMPLETE_EXHAUSTIVE"
    )

    provision_blocker = _blocker(blockers, "PROVISION_MAPPING")
    artifact_blocker = _blocker(blockers, "ARTIFACT_INTEGRITY")
    amendment_blocker = _blocker(blockers, "AMENDMENT_HISTORY")

    return {
        "schema_version": "1.0.0",
        "reconciliation_id": "NLC_BD_85_RULE_SOURCE_EVIDENCE_RECONCILIATION",
        "as_of_date": "2026-12-15",
        "status": "BLOCKED",
        "interpretation": (
            "85/85 register rows establish catalogue representation only. "
            "They do not establish authenticated instruments, valid exact-provision "
            "mappings, exhaustive amendment histories, operative intervals or legal approval."
        ),
        "catalogue_coverage": {
            "canonical_rules": 85,
            "authority_register_rows": len(authority_rules),
            "source_workpack_rows": len(workpack_rules),
            "operative_interval_register_rows": len(interval_rules),
            "row_identity_parity": True,
        },
        "provision_mapping": {
            "workpack_reported_exact_rule_mappings": reported_exact_count,
            "missing_or_non_mappable_rule_ids": missing_exact_ids,
            "raw_nonempty_authority_candidate_arrays": len(raw_candidate_ids),
            "raw_candidate_but_not_counted_as_exact_rule_ids": non_mappable_candidate_ids,
            "authority_rules_with_no_raw_candidate": authority_missing_candidate_ids,
            "prior_blocker_claim": provision_blocker["current"],
            "prior_84_of_85_claim_reconciled": False,
            "status": "81_OF_85_CANDIDATE_EXACT_MAPPINGS; LEGAL_VALIDATION_PENDING",
            "vat_003_reason": (
                "The workpack identifies section 64 as a candidate but also records "
                "that the annual-return label conflicts with section 64's tax-period "
                "return structure. This is not counted as an exact rule mapping."
            ),
        },
        "source_byte_integrity": {
            "rule_source_hash_mappings": len(hash_rule_ids),
            "hash_register_claim": hashes.get("hash_coverage"),
            "unique_primary_source_artifacts": int(
                hashes.get("unique_primary_source_count", 0)
            ),
            "missing_rule_ids": hash_missing_ids,
            "workpack_capture_status_counts": capture_status_counts,
            "prior_blocker_claim": artifact_blocker["current"],
            "prior_85_of_85_hash_claim_reconciled": False,
            "status": "85_OF_85_HASH_LINKS_RECORDED; LATEST_CAPTURE_84_OF_85; INC_006_HISTORICAL_HASH_NOT_RECAPTURED",
        },
        "legal_authentication_and_approval": {
            "independently_authenticated_issuers": issuer_authenticated,
            "rules_with_qualified_legal_approval": approved_rules,
            "source_authentication_status": "NOT_ESTABLISHED",
            "status": "NO_RULE_LEGALLY_APPROVED",
        },
        "amendment_history": {
            "rules": len(workpack_rules),
            "rules_with_non_exhaustive_history": sum(
                1 for row in workpack_rules
                if (row.get("statutory_chain") or {}).get(
                    "amendment_completeness"
                ) == "OPEN_NOT_EXHAUSTIVE"
            ),
            "complete_exhaustive_histories": amendment_complete,
            "candidate_amendment_entries": int(
                intervals["coverage"]["amendment_candidate_entries"]
            ),
            "rules_with_amendment_candidates": int(
                intervals["coverage"]["rules_with_amendment_candidates"]
            ),
            "rules_without_amendment_candidates": int(
                intervals["coverage"]["rules_without_amendment_candidates"]
            ),
            "prior_blocker_claim": amendment_blocker["current"],
            "status": "ALL_RULE_HISTORIES_OPEN_NOT_EXHAUSTIVE",
        },
        "operative_intervals": {
            "resolved_rule_specific_intervals": resolved_intervals,
            "status": "NO_FINAL_RULE_SPECIFIC_INTERVALS",
        },
        "release": {
            "legal_release_authorized": False,
            "scoring_release_authorized": False,
            "legacy_legal_score_released": False,
            "score_eligible_rule_ids": [],
            "production_release_authorized": False,
        },
        "reconciliation_constraints": [
            "Do not promote a candidate provision to a confirmed provision by counting non-empty fields.",
            "Do not promote a byte hash, URL, capture timestamp or content type to issuer or instrument authentication.",
            "Do not treat a candidate amendment list as an exhaustive amendment history.",
            "Do not infer an operative interval from the base instrument commencement date.",
            "Do not resolve VAT-003's annual-return proposition by retaining section 64 without a valid rule-to-provision analysis.",
            "Do not treat INC-006 historical hash link as a current recapture; recompute against preserved original bytes before asserting current byte integrity.",
            "Do not change legal or scoring release flags as a consequence of this reconciliation.",
        ],
    }


if __name__ == "__main__":
    print(json.dumps(build_report(), indent=2, ensure_ascii=False))
