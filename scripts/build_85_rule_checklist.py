#!/usr/bin/env python3
"""Generate an 85-rule checklist and assert exact identity parity across five registers.

This validates register structure only; it does not authenticate law or authorize release.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.validate_85_rule_authority_register import assess_rule, validate  # noqa: E402

LEGAL = ROOT / "docs" / "legal"
FILES = {
    "authority": LEGAL / "85_rule_consolidated_authority_register_v1.json",
    "workpack": LEGAL / "85_rule_source_and_evidence_workpack_v1.json",
    "manifest": LEGAL / "85_rule_provenance_manifest.json",
    "intervals": LEGAL / "85_rule_operating_interval_register_v1.json",
    "hashes": LEGAL / "85_rule_source_hash_register_v1.json",
}
GATES = {
    "canonical_identity": "Canonical rule identity resolved",
    "primary_authority_and_artifact": "Primary authority and captured artifact verified",
    "legal_proposition": "Rule proposition legally verified",
    "company_applicability": "Company applicability assessed",
    "fact_to_evidence_mapping": "Required facts mapped to evidence",
    "evidence_issuer_authentication": "Evidence issuer and collection authenticated",
    "operative_interval_and_amendment_history": "Operative interval and amendment chain resolved",
    "runtime_mapping_and_tests": "Runtime evaluator mapping and emitted IDs tested",
    "qualified_legal_review": "Qualified Bangladesh legal review approved",
    "product_owner_disposition": "Separate product-owner disposition approved",
}


def load(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def inventory(rows: object, label: str, errors: list[str]) -> set[str]:
    if not isinstance(rows, list):
        errors.append(f"{label}: rules must be an array")
        return set()

    if label == "hashes":
        values = []
        for row in rows:
            if (
                not isinstance(row, list)
                or len(row) != 2
                or not isinstance(row[0], str)
            ):
                errors.append("hashes: malformed rule-to-source mapping row")
                continue
            values.append(row[0])
    else:
        values = [row.get("rule_id") for row in rows if isinstance(row, dict)]
        if len(values) != len(rows):
            errors.append(f"{label}: malformed row")

    duplicates = sorted({value for value in values if values.count(value) > 1})
    if duplicates:
        errors.append(f"{label}: duplicate IDs {duplicates}")
    return {value for value in values if isinstance(value, str) and value}


def assert_parity(data: dict) -> dict:
    errors: list[str] = []
    inventories = {
        name: inventory(register.get("rules"), name, errors)
        for name, register in data.items()
    }
    authority_ids = inventories["authority"]
    for name, rule_ids in inventories.items():
        if len(rule_ids) != 85:
            errors.append(f"{name}: expected 85 unique IDs, found {len(rule_ids)}")
        if rule_ids != authority_ids:
            errors.append(
                f"{name}: missing={sorted(authority_ids - rule_ids)} "
                f"extra={sorted(rule_ids - authority_ids)}"
            )

    return {
        "assertion": (
            "authority == workpack == manifest == intervals == source_hash_mapping"
        ),
        "expected_rule_count": 85,
        "counts": {name: len(rule_ids) for name, rule_ids in inventories.items()},
        "exact_id_parity": not errors,
        "errors": errors,
        "rule_ids": sorted(authority_ids),
    }


def build(data: dict) -> dict:
    authority = data["authority"]
    workpack = {row["rule_id"]: row for row in data["workpack"]["rules"]}
    intervals = {row["rule_id"]: row for row in data["intervals"]["rules"]}
    source_pairs = data["hashes"].get("rules", [])
    source_mapping = {
        pair[0]: pair[1]
        for pair in source_pairs
        if isinstance(pair, list) and len(pair) == 2
    }
    sources = {
        source.get("source_id"): source
        for source in data["hashes"].get("sources", [])
        if isinstance(source, dict)
    }

    provenance = {row["rule_id"]: row for row in data["manifest"]["rules"]}
    rows = []
    for rule in sorted(authority["rules"], key=lambda item: item["rule_id"]):
        rule_id = rule["rule_id"]
        gates = assess_rule(rule)["gates"]
        source_validation = (rule.get("authority") or {}).get("source_validation") or {}
        locator = source_validation.get("captured_text_locator_verification") or {}
        interval = intervals.get(rule_id, {})
        operative = interval.get("operative_interval") or {}
        workpack_rule = workpack.get(rule_id, {})
        manifest_rule = provenance.get(rule_id, {})
        applicability = rule.get("applicability") or {}
        fact_schema = rule.get("fact_schema") or {}
        authority_block = rule.get("authority") or {}
        primary_instrument = dict(authority_block.get("primary_instrument") or {})
        # Keep commencement unknown explicit; do not infer an effective date
        # from publication, a consolidated footnote, or captured bytes.
        primary_instrument.setdefault("commencement_date", None)
        primary_instrument.setdefault(
            "commencement_evidence",
            {
                "status": "NOT_ESTABLISHED",
                "source_reference": None,
            },
        )
        source_validation = authority_block.get("source_validation") or {}
        legal_review = rule.get("legal_review") or {}
        product_decision = rule.get("product_decision") or {}
        release = rule.get("release") or {}
        scope = applicability.get("manifest_scope") or manifest_rule.get("company_scope") or {}
        required_fact_keys = [
            item.get("fact_key")
            for item in fact_schema.get("required_facts", [])
            if isinstance(item, dict) and item.get("fact_key")
        ]
        unresolved_items = list(interval.get("unresolved_items") or [])
        unresolved_questions = list(rule.get("unresolved_questions") or [])
        unresolved_questions.extend(manifest_rule.get("unresolved_questions") or [])
        source_id = source_mapping.get(rule_id)
        source = sources.get(source_id, {})

        checks = [
            {
                "key": key,
                "label": label,
                "passed": gates.get(key) is True,
                "status": "PASS" if gates.get(key) is True else "OPEN",
            }
            for key, label in GATES.items()
        ]
        extras = [
            ("workpack_row", rule_id in workpack, "Matching workpack row exists"),
            ("interval_row", rule_id in intervals, "Matching operative-interval row exists"),
            ("source_hash_mapping", bool(source_id), "Rule-to-source hash mapping exists"),
            ("source_hash_record", bool(source), "Mapped source record exists"),
            (
                "source_digest_match",
                bool(source_validation.get("source_capture_sha256"))
                and source_validation.get("source_capture_sha256") == source.get("sha256"),
                "Rule and source SHA-256 agree",
            ),
            (
                "candidate_locator",
                locator.get("status") == "LOCATOR_FOUND_IN_CAPTURED_TEXT"
                and bool(locator.get("provision_locators"))
                and all(
                    item.get("locator_found") is True
                    for item in locator.get("provision_locators", [])
                ),
                "Candidate provision locator found in captured text",
            ),
            (
                "operative_interval",
                operative.get("status") == "RESOLVED" and bool(operative.get("from")),
                "Rule-specific operative interval resolved",
            ),
            (
                "amendment_chain",
                interval.get("amendment_completeness") == "COMPLETE",
                "Amendment chain complete",
            ),
            (
                "legal_authenticity",
                source.get("capture_status") == "LEGALLY_AUTHENTICATED",
                "Source legally authenticated",
            ),
        ]
        checks.extend(
            {
                "key": key,
                "label": label,
                "passed": bool(passed),
                "status": "PASS" if passed else "OPEN",
            }
            for key, passed, label in extras
        )
        rows.append(
            {
                "rule_id": rule_id,
                "rule_name": rule.get("rule_name"),
                "recorded_statutory_basis": rule.get("recorded_statutory_basis"),
                "record_status": rule.get("record_status"),
                "canonical_identity": rule.get("canonical_identity") or {},
                "rjsc_scope": scope,
                "scope_mapping_status": applicability.get("model_status")
                or (manifest_rule.get("company_scope") or {}).get("status"),
                "primary_instrument": primary_instrument,
                "commencement_instrument": authority_block.get(
                    "commencement_instrument"
                ),
                "candidate_provisions": authority_block.get("candidate_provisions", []),
                "confirmed_exact_provisions": source_validation.get(
                    "confirmed_exact_provisions", []
                ),
                "amendment_events": authority_block.get("amendment_events", []),
                "amendment_completeness": authority_block.get("amendment_completeness"),
                "source_validation": source_validation,
                "operative_interval": rule.get("temporal", {}).get("rule_interval")
                or operative,
                "evidence_contract": rule.get("evidence_contract")
                or workpack_rule.get("evidence_contract", {}),
                "fact_schema": fact_schema,
                "required_fact_keys": required_fact_keys,
                "legal_review": legal_review,
                "unresolved_items": unresolved_items,
                "unresolved_questions": sorted(set(unresolved_questions)),
                "product_decision": product_decision,
                "release": release,
                "source_id": source_id,
                "source_sha256": source.get("sha256"),
                "source_capture_status": source.get("capture_status"),
                "operative_interval_status": operative.get("status"),
                "operative_interval_amendment_completeness": (
                    interval.get("amendment_completeness")
                ),
                "legal_review_status": (rule.get("legal_review") or {}).get("status"),
                "product_decision_status": (rule.get("product_decision") or {}).get(
                    "status"
                ),
                "score_eligible": (rule.get("release") or {}).get("score_eligible")
                is True,
                "checks": checks,
                "passed_check_count": sum(check["passed"] for check in checks),
                "total_check_count": len(checks),
                "legal_gate_ready": all(gates.values()),
            }
        )

    return {
        "checklist_schema_version": "1.0.0",
        "source_register_id": authority.get("register_id"),
        "as_of_date": authority.get("as_of_date"),
        "canonical_rule_count": len(rows),
        "legal_verification_status": authority.get("legal_verification_status"),
        "legal_release_authorized": authority.get("legal_release_authorized") is True,
        "scoring_release_authorized": authority.get("scoring_release_authorized") is True,
        "approved_rules": sum(
            row["legal_review"].get("status") == "APPROVED"
            and row["product_decision"].get("status") == "APPROVED"
            for row in rows
        ),
        "parity_assertion": assert_parity(data),
        "release_policy": "CHECKLIST_ONLY_NO_LEGAL_OR_SCORING_RELEASE_AUTHORITY",
        "rules": rows,
    }


def render_md(report: dict) -> str:
    output = [
        "# NLC 85-rule per-rule checklist",
        "",
        f"- Register date: {report['as_of_date']}",
        f"- Rules: {report['canonical_rule_count']}/85",
        (
            "- Exact five-register ID parity: "
            f"{report['parity_assertion']['exact_id_parity']}"
        ),
        "- Legal release: NOT AUTHORIZED",
        "- Scoring release: NOT AUTHORIZED",
        "",
        (
            "A matching hash or found text locator does not establish legal "
            "authenticity, legal effect, or proposition fit."
        ),
        "",
        "| Rule | Statutory basis | Record | Legal gates | All checks | Capture | Interval |",
        "|---|---|---|---:|---:|---|---|",
    ]
    for rule in report["rules"]:
        basis = (rule.get("recorded_statutory_basis") or "").replace("|", "/")
        legal_gate_count = sum(check["passed"] for check in rule["checks"][:10])
        output.append(
            f"| {rule['rule_id']} — {rule['rule_name']} | {basis} | "
            f"{rule['record_status']} | {legal_gate_count}/10 | "
            f"{rule['passed_check_count']}/{rule['total_check_count']} | "
            f"{rule.get('source_capture_status') or 'MISSING'} | "
            f"{rule.get('operative_interval_status') or 'MISSING'} |"
        )

    output.extend(["", "## Detailed per-rule checklist", ""])
    for rule in report["rules"]:
        output.extend(
            [
                f"### {rule['rule_id']} — {rule['rule_name']}",
                f"- Basis: {rule.get('recorded_statutory_basis') or 'NOT RECORDED'}",
                f"- Canonical identity: {rule['canonical_identity']}",
                f"- RJSC scope: {rule['rjsc_scope']}; mapping: {rule['scope_mapping_status']}",
                f"- Primary instrument: {rule['primary_instrument']}",
                f"- Candidate provisions: {rule['candidate_provisions']}",
                f"- Confirmed exact provisions: {rule['confirmed_exact_provisions']}",
                f"- Amendment events: {rule['amendment_events']}; completeness: {rule['amendment_completeness']}",
                f"- Source validation: {rule['source_validation']}",
                f"- Operative interval: {rule['operative_interval']}",
                f"- Evidence contract: {rule['evidence_contract']}",
                f"- Fact schema: {rule['fact_schema']}",
                f"- Required fact keys: {rule['required_fact_keys']}",
                f"- Legal review: {rule['legal_review']}",
                f"- Unresolved items: {rule['unresolved_items']}",
                f"- Unresolved questions: {rule['unresolved_questions']}",
                f"- Product decision: {rule['product_decision']}",
                f"- Release: {rule['release']}",
                (
                    f"- Source ID: {rule.get('source_id') or 'UNMAPPED'}; "
                    f"SHA-256: {rule.get('source_sha256') or 'MISSING'}"
                ),
            ]
        )
        output.extend(
            f"- [{'x' if check['passed'] else ' '}] {check['label']} — {check['status']}"
            for check in rule["checks"]
        )
        output.append("")

    return "\n".join(output)


def main() -> int:
    parser = argparse.ArgumentParser()
    for key, default_path in FILES.items():
        parser.add_argument(f"--{key}", type=Path, default=default_path)
    parser.add_argument("--check-only", action="store_true")
    parser.add_argument("--json-out", type=Path, default=LEGAL / "85_rule_per_rule_checklist_v1.json")
    parser.add_argument(
        "--markdown-out",
        type=Path,
        default=LEGAL / "85_rule_per_rule_checklist_v1.md",
    )
    args = parser.parse_args()
    data = {key: load(getattr(args, key)) for key in FILES}

    parity = assert_parity(data)
    if not parity["exact_id_parity"]:
        print(json.dumps(parity, indent=2), file=sys.stderr)
        return 2

    errors, _assessments = validate(
        data["authority"],
        data["workpack"],
        data["manifest"],
    )
    if errors:
        print(json.dumps({"structural_errors": errors}, indent=2), file=sys.stderr)
        return 2

    report = build(data)
    rule_ids = [rule["rule_id"] for rule in report["rules"]]
    if len(rule_ids) != 85 or len(set(rule_ids)) != 85:
        print("FAIL: checklist must contain exactly 85 unique rule IDs", file=sys.stderr)
        return 2

    if not args.check_only:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.markdown_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        args.markdown_out.write_text(render_md(report).rstrip() + "\n", encoding="utf-8")

    result = {
        "result": "PASS",
        "rule_count": 85,
        "exact_id_parity": True,
        "legal_gate_ready_count": sum(
            rule["legal_gate_ready"] for rule in report["rules"]
        ),
        "legal_release_authorized": False,
        "scoring_release_authorized": False,
        "outputs": (
            None
            if args.check_only
            else [str(args.json_out), str(args.markdown_out)]
        ),
    }
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
