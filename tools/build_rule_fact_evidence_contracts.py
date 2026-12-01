#!/usr/bin/env python3
"""Build fail-closed 85-rule fact/evidence contract drafts from AST audit output.

This is an inventory generator, not a semantic mapper. It never infers fact
types, evidence issuers, verification procedures, legal sufficiency, or approval.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path
from typing import Any

EXPECTED_REPORT_TYPE = "AST_SOURCE_DEFINITION_RECONCILIATION_NOT_LEGAL_APPROVAL"
ROOT = Path(__file__).resolve().parents[1]
SOURCE_ARTIFACT_PATHS = {
    "scripts/seed_rules.py",
    "canonical_architecture/statutory_rules.py",
    "app/rule_engine/engine.py",
    "canonical_architecture/evidence_model.py",
    "canonical_architecture/applicability_model.py",
    "canonical_architecture/legal_reconciliation.py",
    "canonical_architecture/statutory_rescue.py",
    "tools/audit_rule_source_reconciliation.py",
    "tools/build_rule_fact_evidence_contracts.py",
    "app/rule_engine/canonical_identity.py",
    "alembic/versions/0116_canonical_rule_identity_registry.py",
    "alembic/versions/0123_seed_quarantined_rule_identity_candidates.py",
    "docs/legal/legal_approval_register.yaml",
    "docs/product/product_rule_approval_register.yaml",
}


def source_label(value: str) -> str:
    """Remove only the Python quoting added by ast.unparse for string literals."""
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value


def build_contract(rule: dict[str, Any]) -> dict[str, Any]:
    facts = [
        {
            "fact_key": source_label(fact),
            "source_expression": source_label(fact),
            "data_type": "UNSPECIFIED",
            "collection_source": "UNSPECIFIED",
            "verification_method": "UNSPECIFIED",
            "temporal_basis": "UNSPECIFIED",
            "evidence_links": [],
            "mapping_status": "REQUIRES_DOMAIN_MAPPING",
        }
        for fact in rule["seed_fact_inputs"]
    ]

    # AGM-005's seed inputs omit the company-wide member count even though
    # its pinned statutory-registry requirement makes that count necessary to
    # select the applicable quorum threshold. Preserve it as an explicit draft
    # candidate with its own source provenance; do not infer a type or mapping.
    if rule["historical_rule_id"] == "AGM-005":
        requirement = rule.get("statutory_requirement")
        if not isinstance(requirement, str) or not requirement.strip():
            raise ValueError("AGM-005 statutory requirement is required for member_count")
        if not any(item["fact_key"] == "member_count" for item in facts):
            facts.append(
                {
                    "fact_key": "member_count",
                    "source_expression": "statutory_registry.requirement",
                    "source_evidence": requirement,
                    "data_type": "UNSPECIFIED",
                    "collection_source": "UNSPECIFIED",
                    "verification_method": "UNSPECIFIED",
                    "temporal_basis": "UNSPECIFIED",
                    "evidence_links": [],
                    "mapping_status": "REQUIRES_DOMAIN_MAPPING",
                }
            )

    # The applicability registry is a second, independent source of required
    # company facts. Preserve every declared input as a fact contract as well;
    # otherwise evidence-gated inputs (including *_evidence_ref fields) can be
    # silently omitted when the seed's data_points list is incomplete.
    applicability_fact_keys = [
        source_label(condition)
        for condition in rule["applicability_contract"]["required_conditions"]
    ]
    existing_fact_keys = {item["fact_key"] for item in facts}
    for fact_key in applicability_fact_keys:
        if fact_key not in existing_fact_keys:
            facts.append(
                {
                    "fact_key": fact_key,
                    "source_expression": "applicability_contract.required_conditions",
                    "source_artifact": "canonical_architecture/applicability_model.py",
                    "data_type": "UNSPECIFIED",
                    "collection_source": "UNSPECIFIED",
                    "verification_method": "UNSPECIFIED",
                    "temporal_basis": "UNSPECIFIED",
                    "evidence_links": [],
                    "mapping_status": "REQUIRES_DOMAIN_MAPPING",
                }
            )
            existing_fact_keys.add(fact_key)

    applicability = [
        {
            "condition_expression": source_label(condition),
            "fact_key": None,
            "evaluation_semantics": "UNSPECIFIED",
            "exception_effect": "UNSPECIFIED",
            "mapping_status": "REQUIRES_DOMAIN_MAPPING",
        }
        for condition in rule["applicability_contract"]["required_conditions"]
    ]
    exceptions = [
        {
            "condition_expression": condition,
            "fact_key": None,
            "resulting_state": "NOT_APPLICABLE",
            "evaluation_semantics": "UNSPECIFIED",
            "mapping_status": "REQUIRES_DOMAIN_MAPPING",
        }
        for condition in rule["applicability_contract"]["exception_inputs"]
    ]

    evidence_contract = rule["evidence_contract"]
    evidence_items = []
    for polarity, key in (
        ("COMPLIANCE", "primary_evidence"),
        ("NON_COMPLIANCE", "non_compliance_evidence"),
    ):
        for evidence_type in evidence_contract[key]:
            evidence_items.append(
                {
                    "evidence_type": evidence_type,
                    "polarity": polarity,
                    "issuer": "UNSPECIFIED",
                    "authenticity_check": "UNSPECIFIED",
                    "verification_method": "UNSPECIFIED",
                    "validity_period": "UNSPECIFIED",
                    "source_section_label": evidence_contract["source_section_label"],
                    "evidentiary_standard": evidence_contract["evidentiary_standard"],
                    "fact_keys_supported": [],
                    "mapping_status": "REQUIRES_DOMAIN_AND_LEGAL_REVIEW",
                }
            )

    gaps = []
    if not facts:
        gaps.append("NO_SEED_FACT_INPUTS")
    if not applicability:
        gaps.append("NO_APPLICABILITY_CONDITIONS")
    if not exceptions:
        gaps.append("NO_EXPLICIT_EXCEPTION_INPUTS")
    if evidence_contract["status"] == "MISSING":
        gaps.append("NO_EVIDENCE_REGISTRY_MAPPING")
    if not evidence_items:
        gaps.append("NO_EVIDENCE_ITEMS")
    if facts and evidence_items:
        gaps.append("FACT_TO_EVIDENCE_LINKS_NOT_ESTABLISHED")
    if any(item["issuer"] == "UNSPECIFIED" for item in evidence_items):
        gaps.append("EVIDENCE_ISSUER_UNSPECIFIED")
    if any(item["verification_method"] == "UNSPECIFIED" for item in evidence_items):
        gaps.append("EVIDENCE_VERIFICATION_UNSPECIFIED")
    if rule["runtime_evaluator_status"] != "CONSTRUCTOR_SITE_FOUND":
        gaps.append("RUNTIME_CONSTRUCTOR_SITE_NOT_RESOLVED")

    return {
        "historical_rule_id": rule["historical_rule_id"],
        "identity_resolution": rule["identity_resolution"],
        "historical_origin": rule["historical_origin"],
        "facts": facts,
        "applicability_conditions": applicability,
        "exception_conditions": exceptions,
        "evidence_items": evidence_items,
        "evidence_policy": {
            "evidentiary_standard": evidence_contract["evidentiary_standard"],
            "source_section_label": evidence_contract["source_section_label"],
            "status": evidence_contract["status"],
        },
        "contract_status": "DRAFT_INCOMPLETE",
        "gaps": sorted(set(gaps)),
        "legal_review_status": rule["legal_review_status"],
        "product_decision_status": rule["product_decision_status"],
        "approval_registry": rule["approval_registry"],
        "evaluator_registry": rule["evaluator_registry"],
        "identity_registry": rule["identity_registry"],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True, help="AST reconciliation JSON")
    parser.add_argument("--output", type=Path, required=True, help="Contract inventory JSON")
    args = parser.parse_args()

    source = json.loads(args.input.read_text(encoding="utf-8"))
    baseline_commit = source.get("baseline_commit")
    if not isinstance(baseline_commit, str) or not re.fullmatch(r"[0-9a-f]{40}", baseline_commit):
        raise SystemExit("unexpected AST audit baseline")
    try:
        current_commit = subprocess.run(
            ["git", "rev-parse", "--verify", "HEAD^{commit}"],
            cwd=ROOT, check=True, capture_output=True, text=True,
        ).stdout.strip()
        resolved_commit = subprocess.run(
            ["git", "rev-parse", "--verify", f"{baseline_commit}^{{commit}}"],
            cwd=ROOT, check=True, capture_output=True, text=True,
        ).stdout.strip()
    except subprocess.CalledProcessError as exc:
        raise SystemExit("AST audit baseline is not a resolvable Git commit") from exc
    if resolved_commit != baseline_commit or baseline_commit != current_commit:
        raise SystemExit("AST audit baseline must be the exact current checkout commit")
    try:
        dirty = subprocess.run(
            ["git", "diff", "--quiet", "HEAD", "--", *sorted(SOURCE_ARTIFACT_PATHS)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
    except OSError as exc:
        raise SystemExit("could not inspect pinned source working-tree state") from exc
    if dirty.returncode == 1:
        raise SystemExit("pinned source artifacts have uncommitted changes; regenerate the source audit")
    if dirty.returncode != 0:
        raise SystemExit("Git could not verify pinned source working-tree state")
    source_artifacts = source.get("source_artifacts")
    if not isinstance(source_artifacts, list) or not source_artifacts:
        raise SystemExit("AST audit source_artifacts are required for provenance validation")
    seen_paths: set[str] = set()
    for artifact in source_artifacts:
        if not isinstance(artifact, dict):
            raise SystemExit("malformed AST audit source artifact")
        path = artifact.get("path")
        blob_sha = artifact.get("blob_sha")
        if (
            not isinstance(path, str) or not path or path.startswith("/")
            or ".." in Path(path).parts or path in seen_paths
            or not isinstance(blob_sha, str) or not re.fullmatch(r"[0-9a-f]{40}", blob_sha)
        ):
            raise SystemExit("malformed or duplicate AST audit source artifact")
        seen_paths.add(path)
        try:
            actual_blob = subprocess.run(
                ["git", "rev-parse", f"{baseline_commit}:{path}"],
                cwd=ROOT, check=True, capture_output=True, text=True,
            ).stdout.strip()
        except subprocess.CalledProcessError as exc:
            raise SystemExit(f"AST audit source path is absent from baseline: {path}") from exc
        if actual_blob != blob_sha:
            raise SystemExit(f"AST audit source blob mismatch for {path}")
    if seen_paths != SOURCE_ARTIFACT_PATHS:
        missing = sorted(SOURCE_ARTIFACT_PATHS - seen_paths)
        extra = sorted(seen_paths - SOURCE_ARTIFACT_PATHS)
        raise SystemExit(
            f"AST audit source artifact coverage mismatch; missing={missing}, extra={extra}"
        )
    artifact_blobs = {
        artifact["path"]: artifact["blob_sha"] for artifact in source_artifacts
    }
    if source.get("report_type") != EXPECTED_REPORT_TYPE:
        raise SystemExit("unexpected AST audit report type")
    rules = source.get("rules")
    if not isinstance(rules, list) or len(rules) != 85:
        raise SystemExit("expected exactly 85 AST-audited rules")
    ids = [rule.get("historical_rule_id") for rule in rules]
    if len(set(ids)) != 85 or ids != sorted(ids):
        raise SystemExit("rule IDs must be unique and sorted")
    for rule in rules:
        candidates = rule.get("source_candidates")
        if not isinstance(candidates, list) or not candidates:
            raise SystemExit(f"source candidates are required for {rule.get('historical_rule_id')}")
        for candidate in candidates:
            if not isinstance(candidate, dict):
                raise SystemExit("malformed rule source candidate")
            candidate_path = candidate.get("path")
            candidate_blob = candidate.get("blob_sha")
            if (
                candidate_path not in artifact_blobs
                or candidate_blob != artifact_blobs[candidate_path]
            ):
                raise SystemExit(
                    f"rule source candidate provenance mismatch for "
                    f"{rule.get('historical_rule_id')}: {candidate_path}"
                )

    contracts = [build_contract(rule) for rule in rules]
    result = {
        "schema_version": "1.0.0",
        "baseline_commit": baseline_commit,
        "report_type": "FAIL_CLOSED_FACT_EVIDENCE_CONTRACT_DRAFTS_NOT_APPROVED",
        "jurisdiction": "BD",
        "rule_count": len(contracts),
        "contract_status": "DRAFT_INCOMPLETE",
        "rules": contracts,
        "limitations": [
            "Seed data-point names are preserved as source expressions; no database field or data type is inferred.",
            "Applicability conditions and exceptions are preserved as expressions; no executable semantics are inferred.",
            "Evidence labels are inventory identifiers, not proof that a document exists, is authentic, or is legally sufficient.",
            "No issuer, authenticity check, verification method, validity period, fact-to-evidence link, or evidence sufficiency rule is inferred.",
            "Every rule remains subject to independent Bangladesh counsel review and a separate product-owner decision.",
            "This artifact does not approve legal identity, statutory provenance, scoring, or release.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
