"""Fail-closed validator for the three independent NLC completion gates.

This validates submitted evidence manifests; it does not create legal or
empirical evidence and never upgrades source candidates by inference.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

EXPECTED_RULE_COUNT = 85
RULE_ID_PATTERN = re.compile(r"^[A-Z]{2,5}-[0-9]{3}$")
SHA256_PATTERN = re.compile(r"^[a-fA-F0-9]{64}$")
SAFE_UNRESOLVED_OUTCOMES = {"REVIEW_REQUIRED", "NOT_EVALUATED", "WITHHELD"}
REQUIRED_SCENARIO_KINDS = {
    "POSITIVE", "NEGATIVE", "BOUNDARY_DATE", "AMENDMENT_TRANSITION",
    "EXCEPTION", "MISSING_FACT", "STALE_FACT", "CONTRADICTORY_FACT",
    "AMBIGUOUS_PROVENANCE", "TENANT_ISOLATION", "OUT_OF_SCOPE_INJECTION",
    "UNRESOLVED",
}
CONDITIONS = ("B0", "B1", "P1")


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _sha256(value: Any) -> bool:
    return isinstance(value, str) and bool(SHA256_PATTERN.fullmatch(value))


def _unique_rule_ids(value: Any) -> tuple[set[str], list[str]]:
    errors: list[str] = []
    if not isinstance(value, list):
        return set(), ["catalogue.active_rule_ids must be an array"]
    ids = [item for item in value if isinstance(item, str)]
    if len(ids) != len(value):
        errors.append("catalogue.active_rule_ids contains non-string values")
    if len(ids) != len(set(ids)):
        errors.append("catalogue.active_rule_ids contains duplicates")
    if len(ids) != EXPECTED_RULE_COUNT:
        errors.append(f"catalogue must contain exactly {EXPECTED_RULE_COUNT} active rule IDs")
    invalid = sorted(item for item in ids if not RULE_ID_PATTERN.fullmatch(item))
    if invalid:
        errors.append(f"invalid canonical rule IDs: {', '.join(invalid)}")
    return set(ids), errors


def _validate_doctrinal(manifest: dict[str, Any], rule_ids: set[str]) -> list[str]:
    errors: list[str] = []
    package = manifest.get("doctrinal")
    if not isinstance(package, dict):
        return ["doctrinal evidence package is missing"]
    rows = package.get("rules")
    if not isinstance(rows, list):
        return ["doctrinal.rules must be an array"]
    by_id = {row.get("rule_id"): row for row in rows if isinstance(row, dict)}
    if len(by_id) != len(rows):
        errors.append("doctrinal.rules contains duplicate or malformed rows")
    if set(by_id) != rule_ids:
        errors.append("doctrinal rule IDs do not exactly match the active catalogue")
    for rule_id in sorted(rule_ids):
        row = by_id.get(rule_id)
        if not isinstance(row, dict):
            continue
        source = row.get("primary_source")
        if not isinstance(source, dict) or not (
            _nonempty(source.get("official_uri"))
            and _sha256(source.get("artifact_sha256"))
            and _nonempty(source.get("retrieved_at"))
        ):
            errors.append(f"{rule_id}: original primary-source artifact/URI, SHA-256 and retrieval time are required")
        propositions = row.get("propositions")
        if not isinstance(propositions, list) or not propositions:
            errors.append(f"{rule_id}: at least one provision-to-proposition mapping is required")
        elif any(
            not isinstance(item, dict)
            or not all(_nonempty(item.get(key)) for key in ("provision", "locator", "proposition"))
            for item in propositions
        ):
            errors.append(f"{rule_id}: every proposition mapping needs provision, locator and proposition")
        temporal = row.get("temporal")
        if not isinstance(temporal, dict) or temporal.get("disposition") not in {
            "ADJUDICATED", "NOT_APPLICABLE"
        } or not _nonempty(temporal.get("basis")):
            errors.append(f"{rule_id}: temporal treatment is unresolved or lacks its basis")
        scope = row.get("scope")
        if not isinstance(scope, dict) or scope.get("decision") not in {
            "IN_SCOPE", "OUT_OF_SCOPE", "CONDITIONAL"
        } or not _nonempty(scope.get("rationale")):
            errors.append(f"{rule_id}: RJSC scope decision is unresolved or lacks rationale")
        reviewer = row.get("review")
        if not isinstance(reviewer, dict) or not all(
            _nonempty(reviewer.get(key)) for key in ("reviewer_id", "role", "reviewed_at", "decision")
        ):
            errors.append(f"{rule_id}: source-specific review record is incomplete")
        if row.get("disposition") not in {
            "VERIFIED_IN_SCOPE", "VERIFIED_OUT_OF_SCOPE", "CONDITIONAL"
        }:
            errors.append(f"{rule_id}: rule is not in an adjudicated doctrinal disposition")
    return errors


def _validate_mechanism(manifest: dict[str, Any], rule_ids: set[str]) -> list[str]:
    errors: list[str] = []
    package = manifest.get("mechanism")
    if not isinstance(package, dict):
        return ["integrated mechanism evidence is missing"]
    for key in ("dependency_manifest_sha256", "acceptance_suite_sha256"):
        if not _sha256(package.get(key)):
            errors.append(f"mechanism.{key} must be a SHA-256 digest")
    if not _nonempty(package.get("suite_commit_sha")) or package.get("all_tests_passed") is not True:
        errors.append("mechanism must identify its exact suite commit and attest all acceptance tests passed")
    rows = package.get("rules")
    if not isinstance(rows, list):
        return errors + ["mechanism.rules must be an array"]
    by_id = {row.get("rule_id"): row for row in rows if isinstance(row, dict)}
    if len(by_id) != len(rows) or set(by_id) != rule_ids:
        errors.append("mechanism rule results do not exactly match the active catalogue")
    safe_unresolved_scenarios = 0
    passed_scenario_kinds: set[str] = set()
    for rule_id in sorted(rule_ids):
        row = by_id.get(rule_id)
        if not isinstance(row, dict):
            continue
        if not _nonempty(row.get("evaluator_version")) or not _sha256(row.get("evaluator_artifact_sha256")):
            errors.append(f"{rule_id}: evaluator version and immutable artifact digest are required")
        scenarios = row.get("scenarios")
        if not isinstance(scenarios, list) or not scenarios:
            errors.append(f"{rule_id}: acceptance scenarios are missing")
            continue
        for scenario in scenarios:
            if not isinstance(scenario, dict):
                errors.append(f"{rule_id}: malformed scenario result")
                continue
            if scenario.get("status") != "PASSED" or scenario.get("expected") != scenario.get("actual"):
                errors.append(f"{rule_id}: scenario did not meet its expected outcome")
            kind = scenario.get("kind")
            if scenario.get("status") == "PASSED" and scenario.get("expected") == scenario.get("actual") and isinstance(kind, str):
                passed_scenario_kinds.add(kind)
            if kind == "UNRESOLVED" and scenario.get("actual") in SAFE_UNRESOLVED_OUTCOMES:
                safe_unresolved_scenarios += 1
    missing_kinds = sorted(REQUIRED_SCENARIO_KINDS - passed_scenario_kinds)
    if missing_kinds:
        errors.append("mechanism acceptance suite is missing passed scenarios: " + ", ".join(missing_kinds))
    if safe_unresolved_scenarios == 0:
        errors.append("mechanism must demonstrate at least one unresolved case routed to review or withholding")
    return errors


def _validate_empirical(manifest: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    package = manifest.get("empirical")
    if not isinstance(package, dict):
        return ["empirical evidence package is missing"]
    prereg = package.get("preregistration")
    if not isinstance(prereg, dict) or not _nonempty(prereg.get("protocol_uri")) or not _sha256(prereg.get("protocol_sha256")):
        errors.append("empirical preregistration URI and immutable protocol digest are required")
    conditions = package.get("conditions")
    if not isinstance(conditions, dict) or set(conditions) != set(CONDITIONS):
        return errors + ["empirical conditions must define exactly B0, B1 and P1"]
    for condition in CONDITIONS:
        row = conditions.get(condition)
        if not isinstance(row, dict) or not _nonempty(row.get("operational_definition")):
            errors.append(f"{condition}: operational definition is required; labels must not be inferred")
            continue
        if not _sha256(row.get("dataset_sha256")) or not _sha256(row.get("system_sha256")):
            errors.append(f"{condition}: frozen dataset and system digests are required")
        runs = row.get("runs")
        if not isinstance(runs, list) or not runs:
            errors.append(f"{condition}: no empirical runs have been collected")
        elif any(
            not isinstance(run, dict)
            or run.get("status") != "COMPLETE"
            or run.get("protocol_sha256") != prereg.get("protocol_sha256")
            or run.get("dataset_sha256") != row.get("dataset_sha256")
            or run.get("system_sha256") != row.get("system_sha256")
            for run in runs
        ):
            errors.append(f"{condition}: one or more empirical runs are incomplete or not pinned to the preregistered protocol/dataset/system")
    review = package.get("independent_review")
    if not isinstance(review, dict) or review.get("independent") is not True or review.get("conflicts_declared") is not True or not all(
        _nonempty(review.get(key)) for key in (
            "reviewer_id", "role", "reviewed_at", "findings",
            "implementation_owner_id", "analysis_author_id",
        )
    ):
        errors.append("independent review evidence is incomplete or not declared independent")
    elif review.get("reviewer_id") in {
        review.get("implementation_owner_id"), review.get("analysis_author_id")
    }:
        errors.append("independent reviewer must be distinct from implementation owner and analysis author")
    analysis = package.get("statistical_analysis")
    if not isinstance(analysis, dict) or not _sha256(analysis.get("report_sha256")) or not _nonempty(analysis.get("methods")) or not _nonempty(analysis.get("results_uri")):
        errors.append("reproducible statistical analysis and results report are required")
    limitations = package.get("limitations")
    if not isinstance(limitations, list) or not limitations or any(not _nonempty(item) for item in limitations):
        errors.append("explicit limitations and threats to validity are required")
    return errors


def evaluate_completion_gates(manifest: dict[str, Any]) -> dict[str, Any]:
    rule_ids, catalogue_errors = _unique_rule_ids(
        manifest.get("catalogue", {}).get("active_rule_ids")
        if isinstance(manifest.get("catalogue"), dict) else None
    )
    doctrinal_errors = catalogue_errors + _validate_doctrinal(manifest, rule_ids)
    mechanism_errors = catalogue_errors + _validate_mechanism(manifest, rule_ids)
    empirical_errors = _validate_empirical(manifest)
    gates = {
        "doctrinal_source_package": doctrinal_errors,
        "integrated_mechanism": mechanism_errors,
        "empirical_paper": empirical_errors,
    }
    return {
        "gates": {
            name: {"status": "COMPLETE" if not reasons else "BLOCKED", "reasons": reasons}
            for name, reasons in gates.items()
        },
        "overall_complete": all(not reasons for reasons in gates.values()),
        "active_rule_count": len(rule_ids),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="JSON completion-evidence manifest")
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    result = evaluate_completion_gates(manifest)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["overall_complete"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
