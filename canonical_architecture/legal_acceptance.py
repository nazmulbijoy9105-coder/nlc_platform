#!/usr/bin/env python3
"""Fail-closed validator for the per-rule 15-point acceptance evidence matrix.

This validates provenance and reviewer controls; it does not authenticate sources,
decide Bangladesh law, or grant score eligibility.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REGISTER = ROOT / "docs/legal/85_rule_consolidated_authority_register_v1.json"
MATRIX = ROOT / "docs/legal/85_rule_15_point_acceptance_matrix_v1.json"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

CRITERIA = (
    "canonical_identity",
    "statutory_provision",
    "primary_source_authenticity",
    "commencement_amendment_history",
    "legal_proposition_and_duty",
    "trigger_deadline",
    "calendar_computation",
    "company_applicability",
    "exceptions_extensions_remedies",
    "fact_evidence_mapping",
    "contradiction_unavailable_evidence",
    "runtime_mapping",
    "qualified_legal_review",
    "regression_tests",
    "customer_report_wording",
)
ALLOWED_STATUSES = {
    "NOT_ESTABLISHED", "VERIFIED", "DISPUTED",
    "REQUIRES_LAWYER_JUDGMENT", "REJECTED",
}


def _load(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError(f"{path}: top-level JSON value must be an object")
    return value


def _is_sha(value: Any) -> bool:
    return isinstance(value, str) and bool(SHA256_RE.fullmatch(value))


def _valid_datetime(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def _evidence_ref_valid(item: Any) -> bool:
    if not isinstance(item, dict):
        return False
    return all(
        isinstance(item.get(key), str) and bool(item[key].strip())
        for key in ("source_id", "locator", "evidence_type")
    ) and _is_sha(item.get("sha256")) and _valid_datetime(item.get("captured_at"))


def _unavailable_ref_valid(item: Any) -> bool:
    if not isinstance(item, dict):
        return False
    return all(
        isinstance(item.get(key), str) and bool(item[key].strip())
        for key in ("source_id", "locator", "source_url", "failure_reason")
    ) and _valid_datetime(item.get("attempted_at"))


def _reviewer_valid(reviewer: Any) -> bool:
    if not isinstance(reviewer, dict):
        return False
    return (
        isinstance(reviewer.get("reviewer_id"), str)
        and bool(reviewer["reviewer_id"].strip())
        and isinstance(reviewer.get("reviewer_qualification"), str)
        and bool(reviewer["reviewer_qualification"].strip())
        and _valid_datetime(reviewer.get("reviewed_at"))
        and _is_sha(reviewer.get("reviewed_payload_sha256"))
        and reviewer.get("decision") == "ACCEPTED"
    )


def validate(register: dict[str, Any], matrix: dict[str, Any]) -> tuple[list[str], dict[str, Any]]:
    errors: list[str] = []
    register_rows = register.get("rules")
    matrix_rows = matrix.get("rules")
    if not isinstance(register_rows, list) or len(register_rows) != 85:
        return ["canonical authority register must contain exactly 85 rules"], {}
    if not isinstance(matrix_rows, list) or len(matrix_rows) != 85:
        return ["acceptance matrix must contain exactly 85 rules"], {}

    register_by_id = {row.get("rule_id"): row for row in register_rows if isinstance(row, dict)}
    matrix_ids = [row.get("rule_id") for row in matrix_rows if isinstance(row, dict)]
    if len(register_by_id) != 85 or len(set(matrix_ids)) != 85:
        errors.append("duplicate or missing canonical rule IDs")
    if set(register_by_id) != set(matrix_ids):
        errors.append("acceptance matrix rule IDs do not exactly match the canonical register")
    if matrix.get("canonical_rule_count") != 85 or matrix.get("acceptance_requirement_count") != 15:
        errors.append("matrix metadata must declare 85 rules and 15 acceptance requirements")
    criteria_rows = matrix.get("criteria")
    if not isinstance(criteria_rows, list):
        criteria_rows = []
    declared = [item.get("criterion_id") for item in criteria_rows if isinstance(item, dict)]
    if tuple(declared) != CRITERIA:
        errors.append("acceptance criterion IDs/order do not match the fixed 15-point standard")

    verified_count = 0
    blocked_count = 0
    for row in matrix_rows:
        if not isinstance(row, dict):
            errors.append("matrix contains a non-object rule row")
            continue
        rule_id = row.get("rule_id")
        canonical = register_by_id.get(rule_id)
        if canonical is None:
            continue
        expected_uuid = (canonical.get("canonical_identity") or {}).get("canonical_rule_uuid")
        if row.get("canonical_rule_uuid") != expected_uuid:
            errors.append(f"{rule_id}: matrix UUID differs from canonical register; UUID mutation is forbidden")
        if row.get("score_eligible") is not False:
            errors.append(f"{rule_id}: acceptance matrix must keep score_eligible=false")
        if row.get("disposition") != "BLOCKED":
            errors.append(f"{rule_id}: disposition must remain BLOCKED until full acceptance")
        if (canonical.get("release") or {}).get("score_eligible") is not False:
            errors.append(f"{rule_id}: canonical register has premature score eligibility")

        requirements = row.get("requirements")
        if not isinstance(requirements, list) or len(requirements) != 15:
            errors.append(f"{rule_id}: exactly 15 requirement records are mandatory")
            blocked_count += 1
            continue
        req_map = {item.get("criterion_id"): item for item in requirements if isinstance(item, dict)}
        if len(req_map) != 15 or set(req_map) != set(CRITERIA):
            errors.append(f"{rule_id}: missing, duplicate or unknown acceptance requirement")
            blocked_count += 1
            continue

        all_verified = True
        for criterion in CRITERIA:
            item = req_map[criterion]
            status = item.get("status")
            if status not in ALLOWED_STATUSES:
                errors.append(f"{rule_id}/{criterion}: invalid status")
                all_verified = False
                continue
            evidence = item.get("evidence_refs")
            contradictions = item.get("contradiction_refs")
            unavailable = item.get("unavailable_refs")
            if (
                not isinstance(evidence, list)
                or not isinstance(contradictions, list)
                or not isinstance(unavailable, list)
            ):
                errors.append(
                    f"{rule_id}/{criterion}: evidence_refs, contradiction_refs and unavailable_refs must be arrays"
                )
                all_verified = False
                continue
            if any(not _evidence_ref_valid(ref) for ref in evidence):
                errors.append(f"{rule_id}/{criterion}: malformed evidence reference")
            if any(not _evidence_ref_valid(ref) for ref in contradictions):
                errors.append(f"{rule_id}/{criterion}: contradiction references must be traceable source artifacts")
            if any(not _unavailable_ref_valid(ref) for ref in unavailable):
                errors.append(f"{rule_id}/{criterion}: unavailable-source references need source ID, locator, URL, attempt time and reason")
            reviewer_record = item.get("reviewer")
            reviewer_fields = {"reviewer_id", "reviewer_qualification", "reviewed_at", "reviewed_payload_sha256", "decision"}
            if not isinstance(reviewer_record, dict) or not reviewer_fields.issubset(reviewer_record):
                errors.append(f"{rule_id}/{criterion}: explicit reviewer-attribution record is mandatory")
                all_verified = False
            if not isinstance(item.get("blocking_reason"), str) or not item["blocking_reason"].strip():
                if status != "VERIFIED":
                    errors.append(f"{rule_id}/{criterion}: unresolved requirement needs an explicit blocking reason")
            reviewer_ok = _reviewer_valid(reviewer_record)
            evidence_ok = bool(evidence) and all(_evidence_ref_valid(ref) for ref in evidence)
            if status == "VERIFIED":
                if not evidence_ok:
                    errors.append(f"{rule_id}/{criterion}: VERIFIED requires traceable evidence refs with source, locator, SHA-256 and capture time")
                if not reviewer_ok:
                    errors.append(f"{rule_id}/{criterion}: VERIFIED requires reviewer identity, qualification, timestamp, payload hash and ACCEPTED decision")
                if contradictions:
                    errors.append(f"{rule_id}/{criterion}: contradictory evidence cannot be VERIFIED")
                if unavailable:
                    errors.append(f"{rule_id}/{criterion}: unavailable evidence cannot be VERIFIED")
                if criterion == "canonical_identity" and not (isinstance(expected_uuid, str) and expected_uuid.strip()):
                    errors.append(f"{rule_id}/{criterion}: VERIFIED identity requires a non-empty pre-existing canonical UUID")
                if criterion == "qualified_legal_review":
                    owner = item.get("product_owner_disposition")
                    owner_ok = isinstance(owner, dict) and all(
                        isinstance(owner.get(key), str) and bool(owner[key].strip())
                        for key in ("decision_owner", "decision_basis", "decision")
                    ) and _valid_datetime(owner.get("decided_at")) and _is_sha(owner.get("reviewed_payload_sha256")) and owner.get("decision") == "APPROVED"
                    if not owner_ok:
                        errors.append(f"{rule_id}/{criterion}: qualified legal review also requires traceable authorized product-owner disposition")
                else:
                    owner_ok = True
                if not evidence_ok or not reviewer_ok or contradictions or unavailable or not owner_ok:
                    all_verified = False
            else:
                all_verified = False
            if contradictions and status not in {"DISPUTED", "REJECTED", "REQUIRES_LAWYER_JUDGMENT"}:
                errors.append(f"{rule_id}/{criterion}: contradictory evidence must be explicitly disputed/rejected or sent for lawyer judgment")
            if unavailable and status == "VERIFIED":
                errors.append(f"{rule_id}/{criterion}: unavailable source cannot be VERIFIED")
        if all_verified:
            verified_count += 1
        else:
            blocked_count += 1
        if row.get("disposition") == "ACCEPTED" and not all_verified:
            errors.append(f"{rule_id}: ACCEPTED disposition has incomplete or contradictory requirements")
        if all_verified and row.get("disposition") != "ACCEPTED":
            # A complete record still requires explicit rule-level acceptance.
            errors.append(f"{rule_id}: all requirements verified but rule-level acceptance disposition is missing")

    if register.get("legal_release_authorized") is not False:
        errors.append("canonical legal release must remain disabled until independent global authorization")
    if register.get("scoring_release_authorized") is not False:
        errors.append("canonical scoring release must remain disabled")
    report = {
        "canonical_rule_count": len(register_rows),
        "acceptance_requirement_count": 15,
        "requirement_record_count": len(matrix_rows) * 15,
        "fully_verified_rule_count": verified_count,
        "blocked_rule_count": blocked_count,
        "scoring_release_authorized": False,
        "strict_release_ready": verified_count == 85 and blocked_count == 0 and not errors,
        "errors": errors,
    }
    return errors, report



@lru_cache(maxsize=1)
def acceptance_matrix_ready_for_scoring() -> bool:
    """True only when all 85 rules satisfy all 15 independently evidenced requirements.

    This is a precondition, not release authorization. The separate legal approval
    register, persisted proposition approvals and product release switch still apply.
    Missing files, malformed JSON, incomplete records or contradictions fail closed.
    """
    try:
        errors, report = validate(_load(REGISTER), _load(MATRIX))
    except Exception:
        return False
    from canonical_architecture.primary_source_controls import primary_source_register_ready_for_scoring
    return (
        not errors
        and report.get("strict_release_ready") is True
        and primary_source_register_ready_for_scoring()
    )
