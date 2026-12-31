"""Fail-closed primary-source controls for Bangladesh RJSC deadlines and fees."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REGISTER = ROOT / "docs/legal/primary_source_reconciliation_v1.json"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


@lru_cache(maxsize=1)
def _register() -> dict[str, Any]:
    with REGISTER.open(encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError("invalid primary-source reconciliation register")
    return value


def deadline_blocked_by_source_conflict(rule_id: str) -> bool:
    """Block deadline evaluation for every unresolved primary-source conflict."""
    try:
        issues = _register().get("unresolved_source_issues", [])
    except Exception:
        return True
    if not isinstance(issues, list):
        return True
    return any(
        isinstance(issue, dict)
        and issue.get("rule_id") == rule_id
        and issue.get("status") != "RESOLVED"
        and issue.get("deadline_enabled") is False
        for issue in issues
    )


def late_fee_calculation_enabled() -> bool:
    """Return true only after the official RJSC fee schedule is reconciled."""
    try:
        policy = _register().get("late_fee_policy", {})
        return (
            isinstance(policy, dict)
            and policy.get("enabled") is True
            and policy.get("status") == "RESOLVED"
        )
    except Exception:
        return False


def calculate_rjsc_late_fee(*_args: Any, **_kwargs: Any) -> None:
    """Prevent use of an unverified RJSC late-fee formula."""
    if not late_fee_calculation_enabled():
        raise RuntimeError(
            "RJSC late-fee calculation is disabled: official eBRS fee sources conflict."
        )
    raise NotImplementedError(
        "A reconciled fee schedule has not been implemented."
    )


def primary_source_register_ready_for_scoring() -> bool:
    """Require authenticated sources, propositions, intervals and fact protocols."""
    try:
        register = _register()
        rows = register.get("rules")
        if (
            register.get("canonical_rule_count") != 85
            or not isinstance(rows, list)
            or len(rows) != 85
        ):
            return False
        rule_ids = {
            row.get("rule_id")
            for row in rows
            if isinstance(row, dict)
        }
        if len(rule_ids) != 85:
            return False

        artifacts = register.get("source_artifacts")
        if not isinstance(artifacts, list) or not artifacts:
            return False
        for artifact in artifacts:
            digest = artifact.get("sha256") if isinstance(artifact, dict) else None
            if not isinstance(digest, str) or not SHA256_RE.fullmatch(digest):
                return False

        if register.get("unresolved_source_issues"):
            return False

        for row in rows:
            if not isinstance(row, dict):
                return False
            proposition = row.get("legal_proposition") or {}
            interval = row.get("operative_interval") or {}
            applicability = row.get("company_type_applicability") or {}
            protocols = row.get("fact_evidence_protocols")
            if (
                proposition.get("status") != "VERIFIED"
                or not proposition.get("exact_bangla_text")
            ):
                return False
            if (
                interval.get("status") != "VERIFIED"
                or not interval.get("effective_from")
            ):
                return False
            if applicability.get("status") != "VERIFIED":
                return False
            if not isinstance(protocols, list) or not protocols:
                return False
            if any(
                not isinstance(item, dict)
                or item.get("protocol_status") != "VERIFIED"
                for item in protocols
            ):
                return False
            if row.get("disposition") not in {
                "APPROVED_APPLICABLE",
                "APPROVED_NOT_APPLICABLE",
                "OUT_OF_RJSC_SCOPE",
            }:
                return False

        forms = register.get("form_artifacts", [])
        if not isinstance(forms, list):
            return False
        for item in forms:
            if (
                not isinstance(item, dict)
                or item.get("legal_status") != "VERIFIED"
                or not isinstance(item.get("sha256"), str)
                or not SHA256_RE.fullmatch(item["sha256"])
            ):
                return False

        release = register.get("release") or {}
        return release.get("legal_release_authorized") is True
    except Exception:
        return False
