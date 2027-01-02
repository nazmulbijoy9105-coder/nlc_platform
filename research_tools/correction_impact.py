#!/usr/bin/env python3
"""Append-only correction impact planner for the research dual-gate model.

This module plans reassessment; it does not decide whether a correction is legally
valid, whether evidence is true, or what the new assessment outcome should be.
"""
from __future__ import annotations

from collections import defaultdict, deque
from typing import Any


def validate_correction_event(event: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    required = ("correction_id", "object_type", "object_id", "prior_version",
                "new_version", "reason", "recorded_at", "new_object_ref")
    for key in required:
        if key not in event or event[key] is None or event[key] == "":
            errors.append(f"missing correction field: {key}")
    if event.get("object_type") not in ("LEGAL_PROPOSITION", "EVIDENCE"):
        errors.append("object_type must be LEGAL_PROPOSITION or EVIDENCE")
    old, new = event.get("prior_version"), event.get("new_version")
    if not isinstance(old, int) or not isinstance(new, int) or new != old + 1:
        errors.append("new_version must equal prior_version + 1")
    return errors


def affected_case_ids(bundle: dict[str, Any], object_type: str, object_id: str) -> list[str]:
    """Return direct and dependency-transitive case impact in stable sorted order."""
    links = bundle.get("case_links", [])
    impacted_propositions = {object_id} if object_type == "LEGAL_PROPOSITION" else set()
    if object_type == "LEGAL_PROPOSITION":
        reverse_dependencies: dict[str, set[str]] = defaultdict(set)
        for proposition in bundle.get("legal_propositions", []):
            pid = proposition.get("proposition_id")
            for dependency in proposition.get("dependencies", {}).get("proposition_ids", []):
                reverse_dependencies[dependency].add(pid)
        queue = deque([object_id])
        while queue:
            changed = queue.popleft()
            for dependent in reverse_dependencies.get(changed, set()):
                if dependent not in impacted_propositions:
                    impacted_propositions.add(dependent)
                    queue.append(dependent)

    result = set()
    for link in links:
        if object_type == "EVIDENCE" and object_id in link.get("evidence_ids", []):
            result.add(link.get("case_id"))
        elif object_type == "LEGAL_PROPOSITION" and impacted_propositions.intersection(
            link.get("proposition_ids", [])
        ):
            result.add(link.get("case_id"))
    return sorted(x for x in result if x)


def plan_reassessment(
    bundle: dict[str, Any],
    correction: dict[str, Any],
    prior_assessments: list[dict[str, Any]],
) -> dict[str, Any]:
    """Create new reassessment instructions without modifying prior assessment records."""
    errors = validate_correction_event(correction)
    if errors:
        raise ValueError("; ".join(errors))
    affected = affected_case_ids(bundle, correction["object_type"], correction["object_id"])
    prior_by_case: dict[str, list[str]] = defaultdict(list)
    for assessment in prior_assessments:
        if assessment.get("case_id") in affected and assessment.get("assessment_id"):
            prior_by_case[assessment["case_id"]].append(assessment["assessment_id"])
    return {
        "correction_id": correction["correction_id"],
        "correction_event": dict(correction),
        "affected_case_ids": affected,
        "reassessments": [
            {
                "case_id": case_id,
                "status": "REASSESSMENT_REQUIRED",
                "trigger_correction_id": correction["correction_id"],
                "prior_assessment_ids": sorted(prior_by_case.get(case_id, [])),
                "new_assessment_id": None,
                "new_outcome": "NOT_YET_ASSESSED"
            }
            for case_id in affected
        ],
        "historical_assessments_mutated": False,
        "limitations": [
            "Impact identification is only as complete as the declared dependency and case-link graph.",
            "The planner does not adjudicate the correction or compute a replacement outcome.",
            "A reviewer must assess the corrected object and affected cases under the approved protocol."
        ]
    }
