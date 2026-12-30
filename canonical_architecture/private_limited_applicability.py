"""Fail-closed, rule-specific applicability for NLC's private-limited product."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_REGISTRY_PATH = Path(__file__).with_name("private_limited_applicability_v1.json")
_EXPECTED_SCHEMA = "nlc.private-limited-rule-applicability"
_ALLOWED_STATUSES = {
    "UNASSESSED",
    "VERIFIED_APPLICABLE",
    "CONDITIONALLY_APPLICABLE",
    "VERIFIED_NOT_APPLICABLE",
    "DISPUTED",
    "REQUIRES_LAWYER_JUDGMENT",
    "OUT_OF_RJSC_SCOPE",
    "CONDITIONAL_CANDIDATE_UNVERIFIED",
}


def load_private_limited_applicability_registry() -> dict[str, dict[str, Any]]:
    payload = json.loads(_REGISTRY_PATH.read_text(encoding="utf-8"))
    if payload.get("schema") != _EXPECTED_SCHEMA:
        raise RuntimeError("Private-limited applicability registry schema mismatch.")
    if payload.get("product_scope") != "RJSC_ONLY_PRIVATE_LIMITED":
        raise RuntimeError("Private-limited applicability registry scope mismatch.")
    rows = payload.get("rules")
    if not isinstance(rows, list) or len(rows) != 85:
        raise RuntimeError("Private-limited applicability registry must contain exactly 85 rules.")
    registry: dict[str, dict[str, Any]] = {}
    for row in rows:
        rule_id = row.get("rule_id")
        status = row.get("private_limited_applicability_status")
        eligible = row.get("assessment_eligible")
        if not isinstance(rule_id, str) or not rule_id or rule_id in registry:
            raise RuntimeError("Private-limited applicability registry has invalid rule identities.")
        if status not in _ALLOWED_STATUSES:
            raise RuntimeError(f"Unknown private-limited applicability status for {rule_id}.")
        if eligible is not (status in {"VERIFIED_APPLICABLE", "CONDITIONALLY_APPLICABLE"}):
            raise RuntimeError(f"Applicability eligibility/status mismatch for {rule_id}.")
        registry[rule_id] = row

    # The applicability registry must never redefine product scope. Keep its
    # exact 85 identities and class labels synchronized with the canonical
    # RJSC scope registry; legal applicability remains a separate review gate.
    from canonical_architecture.rjsc_scope import RJSC_RULE_SCOPE

    if set(registry) != set(RJSC_RULE_SCOPE):
        missing = sorted(set(RJSC_RULE_SCOPE) - set(registry))
        extra = sorted(set(registry) - set(RJSC_RULE_SCOPE))
        raise RuntimeError(
            "Private-limited applicability identity parity failure: "
            f"missing={missing} extra={extra}"
        )
    for rule_id, row in registry.items():
        canonical_class = RJSC_RULE_SCOPE[rule_id]["scope_class"]
        if row.get("rjsc_scope_class") != canonical_class or row.get("scope_class") != canonical_class:
            raise RuntimeError(
                f"Private-limited applicability scope mismatch for {rule_id}: "
                f"expected {canonical_class}"
            )
        expected_status = {
            "IN_SCOPE_RJSC": "UNASSESSED",
            "PARTIAL": "CONDITIONAL_CANDIDATE_UNVERIFIED",
            "OUT_OF_SCOPE": "OUT_OF_RJSC_SCOPE",
        }[canonical_class]
        if row.get("private_limited_applicability_status") != expected_status:
            raise RuntimeError(
                f"Private-limited applicability status/scope mismatch for {rule_id}: "
                f"expected {expected_status}"
            )
        if row.get("assessment_eligible") is not False:
            raise RuntimeError(
                f"Unreviewed applicability cannot be assessment eligible: {rule_id}"
            )
    return registry


PRIVATE_LIMITED_RULE_APPLICABILITY = load_private_limited_applicability_registry()


def private_limited_rule_applicability(rule_id: str) -> dict[str, Any]:
    """Return a copy of the review record; unknown rules fail closed."""
    row = PRIVATE_LIMITED_RULE_APPLICABILITY.get(rule_id)
    if row is None:
        return {
            "rule_id": rule_id,
            "private_limited_applicability_status": "UNASSESSED",
            "assessment_eligible": False,
            "reason": "RULE_NOT_PRESENT_IN_PRIVATE_LIMITED_APPLICABILITY_REGISTER",
        }
    return dict(row)


def is_private_limited_rule_assessment_eligible(rule_id: str) -> bool:
    row = PRIVATE_LIMITED_RULE_APPLICABILITY.get(rule_id)
    return bool(row and row.get("assessment_eligible") is True)
