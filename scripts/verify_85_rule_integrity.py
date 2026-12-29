#!/usr/bin/env python3
"""Fail-closed integrity audit for the canonical 85-rule registry.

The audit is read-only against PostgreSQL. Set NLC_AUDIT_DATABASE_URL explicitly;
it never falls back to an application or migration URL. Source artifacts are
hashed from the repository paths named in the source hash register.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.util
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_seed_ids(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in tree.body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id == "ILRMF_RULES":
            value = ast.literal_eval(node.value)
            return {row["rule_id"] for row in value}
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "ILRMF_RULES" for t in node.targets):
            value = ast.literal_eval(node.value)
            return {row["rule_id"] for row in value}
    raise RuntimeError("ILRMF_RULES literal not found in scripts/seed_rules.py")


def load_migration() -> Any:
    path = ROOT / "alembic/versions/0149_authoritative_rule_registry.py"
    spec = importlib.util.spec_from_file_location("nlc_0149_integrity_audit", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load migration: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def source_maps(register: dict[str, Any]) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
    sources = {row["source_id"]: row for row in register["sources"]}
    per_rule = {rule_id: source_id for rule_id, source_id in register["rules"]}
    return sources, per_rule


def verify_repository_artifacts(register: dict[str, Any]) -> list[str]:
    failures: list[str] = []
    sources, per_rule = source_maps(register)
    if len(per_rule) != 85 or len(set(per_rule)) != 85:
        failures.append(f"source register must contain 85 unique rule mappings; got {len(per_rule)}")
    for source_id, item in sources.items():
        path = ROOT / item["artifact_path"]
        expected = item["sha256"]
        if not HEX64.fullmatch(expected):
            failures.append(f"{source_id}: source SHA-256 is not 64 lowercase hex")
            continue
        if not path.is_file():
            failures.append(f"{source_id}: artifact file missing: {item['artifact_path']}")
            continue
        raw = path.read_bytes()
        actual = hashlib.sha256(raw).hexdigest()
        if actual != expected:
            failures.append(f"{source_id}: artifact SHA-256 mismatch expected={expected} actual={actual}")
        if len(raw) != int(item["bytes"]):
            failures.append(f"{source_id}: byte length mismatch expected={item['bytes']} actual={len(raw)}")
    for rule_id, source_id in per_rule.items():
        if source_id not in sources:
            failures.append(f"{rule_id}: source_id {source_id} has no source artifact record")
    return failures


def expected_definition_hash(rule_row: dict[str, Any], item: dict[str, Any], migration: Any) -> str:
    applicability = {
        "event_types": [],
        "entity_types": item["entity_types"],
        "required_facts": item["required_facts"],
        "optional_facts": [],
        "unknown_policy": "NOT_EVALUATED",
    }
    definition = {
        "rule_id": item["rule_id"],
        "statutory_basis": rule_row["statutory_basis"],
        "trigger": rule_row["rule_condition"],
        "description": rule_row["description"],
        "applicability": applicability,
    }
    return migration._sha256(definition)


def verify_database(database_url: str, register: dict[str, Any], workpack: dict[str, Any]) -> list[str]:
    try:
        from sqlalchemy import create_engine, text
    except ImportError as exc:
        raise RuntimeError("SQLAlchemy is required for --database audit") from exc

    migration = load_migration()
    expected = {row["rule_id"]: row for row in migration._EXPECTED_RULES}
    sources, per_rule = source_maps(register)
    failures: list[str] = []
    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql("SET TRANSACTION READ ONLY")
            legal_rows = conn.execute(text("""
                SELECT rule_id, rule_name, statutory_basis, description, rule_condition, is_active
                FROM public.legal_rules
            """)).mappings().all()
            registry_rows = conn.execute(text("""
                SELECT rule_id, rule_name, statutory_basis, definition_hash, source_hash,
                       source_reference, status, applicability_contract, evidence_contract,
                       evidence_contract_status
                FROM public.rule_registry
            """)).mappings().all()
            artifact_rows = conn.execute(text("""
                SELECT id, source_reference, source_hash, byte_length, captured_bytes,
                       capture_status, final_url, authentication_status
                FROM public.legal_source_artifacts
            """)).mappings().all()
            binding_rows = conn.execute(text("""
                SELECT b.rule_id, b.source_hash, b.source_reference, a.source_hash AS artifact_hash,
                       a.captured_bytes, a.byte_length
                FROM public.rule_source_bindings b
                LEFT JOIN public.legal_source_artifacts a ON a.id=b.artifact_id
            """)).mappings().all()
            contract_rows = conn.execute(text("""
                SELECT rule_id, required_fact_keys, evidence_types, missing_evidence_policy,
                       contract_status
                FROM public.rule_evidence_contracts
            """)).mappings().all()
            provision_rows = conn.execute(text("""
                SELECT rule_id, provision_locator, source_hash, mapping_status
                FROM public.rule_provision_mappings
            """)).mappings().all()
    finally:
        engine.dispose()

    expected_ids = set(per_rule)
    active_seed_ids = {r["rule_id"] for r in legal_rows if r["is_active"]}
    active_registry = {r["rule_id"]: r for r in registry_rows if r["status"] == "ACTIVE"}
    if active_seed_ids != expected_ids:
        failures.append(f"legal_rules active ID parity failed missing={sorted(expected_ids-active_seed_ids)} extra={sorted(active_seed_ids-expected_ids)}")
    if set(active_registry) != expected_ids or len(active_registry) != 85:
        failures.append(f"rule_registry active ID parity failed count={len(active_registry)} missing={sorted(expected_ids-set(active_registry))} extra={sorted(set(active_registry)-expected_ids)}")
    if len({r["rule_id"] for r in legal_rows}) != len(legal_rows):
        failures.append("legal_rules contains duplicate rule IDs")
    if len({r["rule_id"] for r in registry_rows}) != len(registry_rows):
        failures.append("rule_registry contains duplicate rule IDs")

    legal_by_id = {r["rule_id"]: dict(r) for r in legal_rows}
    for rule_id in sorted(expected_ids):
        row = active_registry.get(rule_id)
        seed = legal_by_id.get(rule_id)
        if row is None or seed is None:
            continue
        if row["rule_name"] != seed["rule_name"] or row["statutory_basis"] != seed["statutory_basis"]:
            failures.append(f"{rule_id}: registry/seed identity mismatch")
        item = expected.get(rule_id)
        if item is None:
            failures.append(f"{rule_id}: missing migration source contract")
            continue
        calculated = expected_definition_hash(seed, item, migration)
        if row["definition_hash"] != calculated:
            failures.append(f"{rule_id}: definition_hash mismatch expected={calculated} actual={row['definition_hash']}")
        source_id = per_rule[rule_id]
        source = sources.get(source_id)
        if source is None:
            failures.append(f"{rule_id}: source register entry missing for {source_id}")
        elif row["source_hash"] != source["sha256"]:
            failures.append(f"{rule_id}: registry source_hash differs from source hash register")
        if not HEX64.fullmatch(row["definition_hash"] or ""):
            failures.append(f"{rule_id}: malformed definition_hash")
        if not HEX64.fullmatch(row["source_hash"] or ""):
            failures.append(f"{rule_id}: malformed source_hash")
        if row["evidence_contract_status"] != "CANDIDATE":
            failures.append(f"{rule_id}: candidate evidence contract was unexpectedly promoted")
        evidence = row["evidence_contract"] or {}
        if evidence.get("missing_evidence_policy") != "NOT_EVALUATED":
            failures.append(f"{rule_id}: missing-evidence policy is not fail-closed")

    if len(binding_rows) != 85 or {r["rule_id"] for r in binding_rows} != expected_ids:
        failures.append(f"rule_source_bindings parity failed rows={len(binding_rows)} distinct_ids={len({r['rule_id'] for r in binding_rows})}")
    for row in binding_rows:
        if row["artifact_hash"] is None or row["source_hash"] != row["artifact_hash"]:
            failures.append(f"{row['rule_id']}: source binding is orphaned or hash-mismatched")
        if row["captured_bytes"] is None:
            failures.append(f"{row['rule_id']}: bound DB artifact has no captured_bytes payload")

    if len(contract_rows) != 85 or {r["rule_id"] for r in contract_rows} != expected_ids:
        failures.append(f"rule_evidence_contracts parity failed rows={len(contract_rows)}")
    for row in contract_rows:
        if row["missing_evidence_policy"] != "NOT_EVALUATED":
            failures.append(f"{row['rule_id']}: evidence contract missing policy is not NOT_EVALUATED")
        if row["contract_status"] != "CANDIDATE":
            failures.append(f"{row['rule_id']}: evidence contract is not candidate pending review")
        if not row["required_fact_keys"] or not row["evidence_types"]:
            failures.append(f"{row['rule_id']}: fact/evidence contract is empty")

    if not artifact_rows:
        failures.append("legal_source_artifacts is empty")
    for row in artifact_rows:
        if row["captured_bytes"] is None:
            failures.append(f"artifact {row['source_reference']}: DB has metadata/hash only, no bytes")
        else:
            raw = bytes(row["captured_bytes"])
            if hashlib.sha256(raw).hexdigest() != row["source_hash"]:
                failures.append(f"artifact {row['source_reference']}: DB byte payload SHA-256 mismatch")
            if len(raw) != row["byte_length"]:
                failures.append(f"artifact {row['source_reference']}: DB byte payload length mismatch")

    if any(r["mapping_status"] == "CONFIRMED" for r in provision_rows):
        failures.append("provision mappings contain CONFIRMED rows without the independent legal approval audit path")
    return failures


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", action="store_true", help="also audit the database using NLC_AUDIT_DATABASE_URL")
    parser.add_argument("--manifest-output", default="docs/legal/85_rule_hash_manifest_v1.json")
    args = parser.parse_args()

    register_path = ROOT / "docs/legal/85_rule_source_hash_register_v1.json"
    workpack_path = ROOT / "docs/legal/85_rule_source_and_evidence_workpack_v1.json"
    register = load_json(register_path)
    workpack = load_json(workpack_path)
    seed_ids = load_seed_ids(ROOT / "scripts/seed_rules.py")
    workpack_ids = {r["rule_id"] for r in workpack["rules"]}
    _, per_rule = source_maps(register)

    failures: list[str] = []
    for label, ids in (("workpack", workpack_ids), ("source register", set(per_rule))):
        if ids != seed_ids:
            failures.append(f"{label}/seed ID mismatch missing={sorted(seed_ids-ids)} extra={sorted(ids-seed_ids)}")
    if len(seed_ids) != 85:
        failures.append(f"seed must contain 85 unique IDs; got {len(seed_ids)}")

    source_failures = verify_repository_artifacts(register)
    failures.extend(source_failures)

    sources, _ = source_maps(register)
    manifest = {}
    for rule_id in sorted(seed_ids):
        source = sources.get(per_rule.get(rule_id, ""))
        manifest[rule_id] = {
            "source_id": per_rule.get(rule_id),
            "source_uri": source.get("final_url") if source else None,
            "source_sha256": source.get("sha256") if source else None,
            "artifact_path": source.get("artifact_path") if source else None,
            "source_bytes": source.get("bytes") if source else None,
            "source_capture_status": source.get("capture_status") if source else "UNRESOLVED",
            "definition_sha256": None,
            "definition_hash_status": "REQUIRES_DATABASE_ROW",
        }
    output = ROOT / args.manifest_output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    if args.database:
        database_url = os.environ.get("NLC_AUDIT_DATABASE_URL")
        if not database_url:
            failures.append("NLC_AUDIT_DATABASE_URL is required for --database; no fallback is permitted")
        else:
            failures.extend(verify_database(database_url, register, workpack))

    print(f"seed_ids={len(seed_ids)} workpack_ids={len(workpack_ids)} source_register_ids={len(per_rule)}")
    print(f"source_artifacts={len(sources)} manifest={output.relative_to(ROOT)}")
    if failures:
        for failure in failures:
            print(f"[FAIL] {failure}")
        print(f"FAILURES={len(failures)}")
        return 1
    print("[PASS] repository source artifact bytes and SHA-256 values verified")
    print("[PASS] 85-rule seed/workpack/source-register ID parity verified")
    if args.database:
        print("[PASS] database integrity checks verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
