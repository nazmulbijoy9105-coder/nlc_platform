"""Fail-closed NLC scoring gate.

This module validates release evidence at the Python scoring boundary. It does
not determine whether a statutory proposition is legally correct; that remains
the responsibility of an authorised reviewer and the persisted legal register.
"""
from __future__ import annotations

from datetime import date
from hashlib import sha256
import json
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

APPROVED = "APPROVED"
REQUIRED_CASES = frozenset(
    {"applicable", "non_applicable", "exception", "boundary_date"}
)
_SHA256_LENGTH = 64


def _canonical_value(value: Any) -> Any:
    """Convert immutable/date-bearing evidence into deterministic JSON values."""
    if isinstance(value, Mapping):
        return {str(key): _canonical_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_canonical_value(item) for item in value]
    if isinstance(value, (set, frozenset)):
        return sorted((_canonical_value(item) for item in value), key=repr)
    if isinstance(value, date):
        return value.isoformat()
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def canonical_hash(rule: Mapping[str, Any]) -> str:
    """Bind approval to the legal proposition, executable logic and source chain."""
    keys = (
        "rule_id",
        "rule_text",
        "logic",
        "effective_from",
        "effective_to",
        "sources",
        "legal_analysis",
        "applicability",
        "conditions",
        "exceptions",
        "dependencies",
        "required_fact_keys",
        "required_evidence_roles",
        "event_date_mapping",
        "selected_version_id",
        "catalogue_rule_version",
    )
    content = _canonical_value({key: rule.get(key) for key in keys})
    encoded = json.dumps(
        content,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        default=str,
    ).encode("utf-8")
    return sha256(encoded).hexdigest()


def runtime_logic_digest(*source_paths: str) -> str:
    """Hash deployed evaluator/guard source so code changes invalidate approvals."""
    digest = sha256()
    if not source_paths:
        raise ValueError("At least one executable source path is required")
    for source_path in sorted(source_paths):
        path = Path(source_path)
        if not path.is_file():
            raise ValueError("Executable source file is unavailable")
        digest.update(path.name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def parse_date(value: Any) -> date:
    if not isinstance(value, str):
        raise ValueError("Date must be ISO YYYY-MM-DD")
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError("Date must be canonical ISO YYYY-MM-DD")
    return parsed


def _blocked(rule_id: str, reason: str, status: str = "UNDETERMINED") -> dict[str, str]:
    return {"rule_id": rule_id, "status": status, "reason": reason}


def assess_rule(
    rule: Mapping[str, Any],
    facts_date: str,
    evaluator: Callable[[Mapping[str, Any], date], str],
) -> dict[str, str]:
    """Validate one version and run the already-selected rule evaluator."""
    rule_id = str(rule.get("rule_id") or "<unknown>")
    try:
        day = parse_date(facts_date)
        start = parse_date(rule.get("effective_from"))
        end_raw = rule.get("effective_to")
        end = parse_date(end_raw) if end_raw is not None else None
        if end is not None and end <= start:
            return _blocked(rule_id, "Invalid effective interval")
        if day < start or (end is not None and day >= end):
            return _blocked(rule_id, "Rule version not effective on facts date")
        if rule.get("blocked") is True:
            return _blocked(rule_id, "Rule explicitly blocked")

        if not all(
            isinstance(rule.get(key), str) and rule[key].strip()
            for key in (
                "rule_text",
                "logic",
                "legal_analysis",
                "catalogue_rule_version",
                "selected_version_id",
            )
        ):
            return _blocked(
                rule_id, "Missing legal proposition, executable logic or selected version"
            )

        approval = rule.get("approval")
        if not isinstance(approval, Mapping):
            return _blocked(rule_id, "Missing approval")
        current_hash = canonical_hash(rule)
        if approval.get("hash") != current_hash:
            return _blocked(
                rule_id, "Approval invalidated by content change", "STALE"
            )
        if (
            approval.get("status") != APPROVED
            or not isinstance(approval.get("reviewer"), str)
            or not approval["reviewer"].strip()
        ):
            return _blocked(rule_id, "Missing authorised approval reviewer")

        cases = rule.get("logic_tests")
        if not isinstance(cases, list):
            return _blocked(rule_id, "Missing CI logic-test attestations")
        case_types = [case.get("type") for case in cases if isinstance(case, Mapping)]
        if len(case_types) != len(set(case_types)):
            return _blocked(rule_id, "Duplicate logic-test attestation")
        passed = {
            case.get("type")
            for case in cases
            if isinstance(case, Mapping)
            and case.get("passed") is True
            and case.get("hash") == current_hash
            and isinstance(case.get("ci_run_id"), str)
            and case["ci_run_id"].strip()
            and isinstance(case.get("ci_commit_sha"), str)
            and len(case["ci_commit_sha"]) == 40
            and all(char in "0123456789abcdefABCDEF" for char in case["ci_commit_sha"])
            and case.get("logic_build_sha256") == rule.get("logic")
        }
        if not REQUIRED_CASES.issubset(passed):
            return _blocked(rule_id, "Missing passing hash-bound logic tests")

        sources = rule.get("sources")
        if not isinstance(sources, list) or not sources:
            return _blocked(rule_id, "Missing statutory source evidence")
        for source in sources:
            if not isinstance(source, Mapping):
                return _blocked(rule_id, "Malformed statutory source evidence")
            source_digest = source.get("source_sha256")
            if not (
                source.get("supports_conclusion") is True
                and isinstance(source.get("type"), str)
                and source["type"].strip()
                and isinstance(source.get("pinpoint"), str)
                and source["pinpoint"].strip()
                and isinstance(source.get("reviewer"), str)
                and source["reviewer"].strip()
                and isinstance(source_digest, str)
                and len(source_digest) == _SHA256_LENGTH
                and all(char in "0123456789abcdefABCDEF" for char in source_digest)
                and isinstance(source.get("version"), str)
                and source["version"].strip()
                and isinstance(source.get("applicability"), Mapping)
                and bool(source.get("applicability"))
            ):
                return _blocked(rule_id, "Unreconciled or unauthenticated source evidence")

        result = evaluator(rule, day)
        if result not in {"PASS", "FAIL", "NOT_APPLICABLE"}:
            return _blocked(rule_id, "Evaluator returned unknown result")
        return {"rule_id": rule_id, "status": result, "reason": "Evaluated"}
    except Exception as exc:
        # Do not expose internal exception messages or convert failures to PASS.
        return _blocked(rule_id, f"Guard/evaluator failure: {type(exc).__name__}")


def score_rules(
    rules: Sequence[Mapping[str, Any]],
    facts_date: str | Mapping[str, str],
    evaluator: Callable[[Mapping[str, Any], date], str],
    *,
    expected_rule_ids: set[str] | frozenset[str] | None = None,
    inventory_rule_ids: set[str] | frozenset[str] | None = None,
    expected_inventory_ids: set[str] | frozenset[str] | None = None,
) -> dict[str, Any]:
    """Fail closed on empty, incomplete, duplicate, unknown or stale rule sets.

    expected_rule_ids describes the exact rules passed to this scoring gate.
    expected_inventory_ids describes the full canonical catalogue; the caller
    must independently supply inventory_rule_ids from its reconciled selector.
    """
    try:
        rules = list(rules)
        if not rules:
            return {"status": "UNDETERMINED", "reason": "Empty ruleset", "results": []}

        ids = [rule.get("rule_id") for rule in rules]
        if any(not isinstance(rule_id, str) or not rule_id.strip() for rule_id in ids):
            return {
                "status": "UNDETERMINED",
                "reason": "Missing rule IDs",
                "results": [],
            }
        if len(ids) != len(set(ids)):
            return {
                "status": "UNDETERMINED",
                "reason": "Duplicate rule IDs",
                "results": [],
            }
        if (
            expected_rule_ids is None
            or expected_inventory_ids is None
            or inventory_rule_ids is None
        ):
            return {
                "status": "UNDETERMINED",
                "reason": "Missing mandatory inventory reconciliation contract",
                "results": [],
            }
        if set(ids) != set(expected_rule_ids):
            return {
                "status": "UNDETERMINED",
                "reason": "Scoring rule inventory mismatch",
                "results": [],
            }
        if set(inventory_rule_ids) != set(expected_inventory_ids):
            return {
                "status": "UNDETERMINED",
                "reason": "Canonical catalogue inventory mismatch",
                "results": [],
            }

        results = []
        for rule in rules:
            rule_id = rule["rule_id"]
            selected_date = (
                facts_date.get(rule_id)
                if isinstance(facts_date, Mapping)
                else facts_date
            )
            if selected_date is None:
                results.append(_blocked(rule_id, "No verified facts/event date"))
            else:
                results.append(assess_rule(rule, selected_date, evaluator))

        if any(item["status"] in {"UNDETERMINED", "STALE"} for item in results):
            return {"status": "UNDETERMINED", "results": results}
        if any(item["status"] == "FAIL" for item in results):
            return {"status": "RED", "results": results}
        return {"status": "GREEN", "results": results}
    except Exception as exc:
        return {
            "status": "UNDETERMINED",
            "reason": f"Guard failure: {type(exc).__name__}",
            "results": [],
        }
