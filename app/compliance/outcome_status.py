"""Fail-closed customer-facing compliance outcome derivation.

Flag lifecycle (ACTIVE/RESOLVED/ACKNOWLEDGED) is deliberately separate from
legal evaluation outcome. An open finding is not a positive compliance result.
"""
from __future__ import annotations

from typing import Any


def _value(value) -> str:
    return str(getattr(value, "value", value) or "").strip().upper()




def _has_supporting_evidence(flag) -> bool:
    """Require an explicit fact-evidence reference before a legal conclusion.

    A statutory URL or free-text explanation is not factual evidence. Only
    evidence references attached to the engine finding count here.
    """
    statutory_basis = str(getattr(flag, "statutory_basis", "") or "").strip()
    if not statutory_basis:
        return False
    detail = getattr(flag, "detail", None)
    if not isinstance(detail, dict):
        return False
<<<<<<< HEAD
    stack = [detail]
=======
    stack: list[Any] = [detail]
>>>>>>> origin/main
    evidence_keys = {"evidence_ref", "source_reference", "document_id", "evidence_id"}
    while stack:
        current = stack.pop()
        if isinstance(current, dict):
            for key, value in current.items():
                normalized = str(key).strip().lower()
                if (
                    normalized in evidence_keys
                    or normalized.endswith("_evidence_ref")
                    or normalized.endswith("_source_reference")
                ):
                    if isinstance(value, str) and value.strip():
                        return True
                if isinstance(value, (dict, list, tuple)):
                    stack.append(value)
        elif isinstance(current, (list, tuple)):
            stack.extend(value for value in current if isinstance(value, (dict, list, tuple)))
    return False


def derive_compliance_outcome(flag, *, legal_review_verified: bool) -> str:
    """Return a conservative outcome; never infer PASS from lifecycle status.

    Positive COMPLIANT requires an explicit engine COMPLIANT state, an explicit
    passing evaluation state, applicable/unresolved finding context, and an
    verified legal-review status for the applicable rule identifier.
    """
    state = _value(getattr(flag, "state", None))
    evaluation = _value(getattr(flag, "eval_state", None))
    justification_verified = legal_review_verified and _has_supporting_evidence(flag)

    applicability = getattr(flag, "conditional_applies", True)
    if applicability is False:
        return "NOT_APPLICABLE" if justification_verified else "REVIEW_REQUIRED"
    if applicability is None:
        return "REVIEW_REQUIRED"

    tokens = {state, evaluation}
    if tokens & {"NOT_AUTHORISED", "NOT_AUTHORIZED", "UNAUTHORISED", "UNAUTHORIZED"}:
        return "NOT_AUTHORISED" if justification_verified else "REVIEW_REQUIRED"
    if tokens & {"FAILED", "FAIL"}:
        return "FAILED" if justification_verified else "REVIEW_REQUIRED"
    if tokens & {"NOT_PASS", "NOT_PASSED"}:
        return "NOT_PASS" if justification_verified else "REVIEW_REQUIRED"
    if state == "NON_COMPLIANT" and evaluation in {"VIOLATION", "NON_COMPLIANT", "FAILED", "FAIL"}:
        return "NON_COMPLIANT" if justification_verified else "REVIEW_REQUIRED"
    if state == "VERIFIED_ABSENT" and evaluation in {"VIOLATION", "NON_COMPLIANT", "FAILED", "FAIL"}:
<<<<<<< HEAD
        return "NON_COMPLIANT" if legal_review_verified else "REVIEW_REQUIRED"
    if state == "NOT_APPLICABLE":
        return "NOT_APPLICABLE" if legal_review_verified else "REVIEW_REQUIRED"
=======
        return "NON_COMPLIANT" if justification_verified else "REVIEW_REQUIRED"
    if state == "NOT_APPLICABLE":
        return "NOT_APPLICABLE" if justification_verified else "REVIEW_REQUIRED"
>>>>>>> origin/main
    if getattr(flag, "resolved", False):
        return "RESOLVED"
    if state == "COMPLIANT" and evaluation in {"COMPLIANT", "PASS", "PASSED"}:
        return "COMPLIANT" if justification_verified else "REVIEW_REQUIRED"
    if state in {"UNKNOWN", "CONTRADICTORY", "DISPUTED", "REQUIRES_LAWYER_JUDGMENT"}:
        return "REVIEW_REQUIRED"
    if evaluation in {"UNKNOWN", "NOT_EVALUATED", "PENDING", "REVIEW_REQUIRED"}:
        return "REVIEW_REQUIRED"
    return "REVIEW_REQUIRED"
