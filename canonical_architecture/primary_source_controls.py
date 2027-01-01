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

        source_gaps = register.get("source_gaps", [])
        if not isinstance(source_gaps, list):
            return False
        if any(
            not isinstance(gap, dict) or gap.get("status") != "RESOLVED"
            for gap in source_gaps
        ):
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
            applicability = row.get("company_type_applicability") or {}
            scope_class = applicability.get("scope_class")
            if applicability.get("scope_review_status") != "VERIFIED":
                return False
            if (
                not applicability.get("scope_review_evidence")
                or not applicability.get("scope_review_reviewer_id")
                or not applicability.get("scope_review_reviewer_qualification")
                or not applicability.get("scope_reviewed_at")
                or not SHA256_RE.fullmatch(
                    str(applicability.get("scope_reviewed_payload_sha256") or "")
                )
            ):
                return False
            disposition = row.get("disposition")
            if scope_class == "OUT_OF_SCOPE":
                if disposition != "OUT_OF_RJSC_SCOPE":
                    return False
                # External-law merits are not required for a rule excluded from
                # the RJSC-only product, but the exclusion itself needs review.
                continue

            proposition = row.get("legal_proposition") or {}
            interval = row.get("operative_interval") or {}
            protocols = row.get("fact_evidence_protocols")
            source_capture = row.get("source_capture") or {}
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
            if (
                applicability.get("status") != "VERIFIED"
                or scope_class not in {"IN_SCOPE_RJSC", "PARTIAL"}
            ):
                return False
            if scope_class == "PARTIAL":
                if (
                    disposition != "APPROVED_CONDITIONAL"
                    or applicability.get("conditional_applicability_status") != "VERIFIED"
                    or not applicability.get("verified_condition_keys")
                ):
                    return False
            elif disposition != "APPROVED_APPLICABLE":
                return False
            if (
                not isinstance(source_capture.get("sha256"), str)
                or not SHA256_RE.fullmatch(source_capture["sha256"])
            ):
                return False
            if not isinstance(protocols, list) or not protocols:
                return False
            if any(
                not isinstance(item, dict)
                or item.get("protocol_status") != "VERIFIED"
                for item in protocols
            ):
                return False
            if disposition != "APPROVED_APPLICABLE":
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
