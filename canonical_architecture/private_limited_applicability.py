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
