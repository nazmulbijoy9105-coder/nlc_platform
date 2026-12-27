#!/usr/bin/env python3
"""Fail-closed verification of canonical definition and captured-source hashes."""
import json
import re
import sys

FAIL = []

def check(name, condition, detail=""):
    print(f"[{'PASS' if condition else 'FAIL'}] {name} {detail}")
    if not condition:
        FAIL.append(name)

with open("docs/legal/85_rule_hash_manifest_v1.json", encoding="utf-8") as handle:
    manifest = json.load(handle)
with open("docs/legal/85_rule_source_hash_register_v1.json", encoding="utf-8") as handle:
    register = json.load(handle)

check("manifest has exactly 85 rule IDs", isinstance(manifest, dict) and len(manifest) == 85,
      f"count={len(manifest) if isinstance(manifest, dict) else 'invalid'}")
hex64 = re.compile(r"^[0-9a-f]{64}$")
bad_definitions = [
    rule_id for rule_id, row in manifest.items()
    if not isinstance(row, dict) or not isinstance(row.get("definition_sha256"), str)
    or not hex64.fullmatch(row["definition_sha256"])
]
check("all definition hashes are 64-hex", not bad_definitions, f"bad={bad_definitions[:5]}")

rule_rows = register.get("rules", [])
source_rows = register.get("sources", [])
rule_to_source = {}
duplicate_rule_ids = []
for pair in rule_rows if isinstance(rule_rows, list) else []:
    if not isinstance(pair, (list, tuple)) or len(pair) != 2:
        FAIL.append("malformed rule/source mapping")
        continue
    rule_id, source_id = map(str, pair)
    if rule_id in rule_to_source:
        duplicate_rule_ids.append(rule_id)
    rule_to_source[rule_id] = source_id
source_by_id = {}
duplicate_source_ids = []
for row in source_rows if isinstance(source_rows, list) else []:
    if not isinstance(row, dict) or not row.get("source_id"):
        FAIL.append("malformed source record")
        continue
    source_id = str(row["source_id"])
    if source_id in source_by_id:
        duplicate_source_ids.append(source_id)
    source_by_id[source_id] = row

manifest_ids = set(manifest) if isinstance(manifest, dict) else set()
register_ids = set(rule_to_source)
check("manifest IDs == register IDs", manifest_ids == register_ids,
      f"missing={sorted(register_ids-manifest_ids)[:5]} extra={sorted(manifest_ids-register_ids)[:5]}")
check("register has unique rule and source IDs",
      not duplicate_rule_ids and not duplicate_source_ids,
      f"duplicate_rules={duplicate_rule_ids[:5]} duplicate_sources={duplicate_source_ids[:5]}")

bad_sources = []
for rule_id, row in manifest.items():
    source_id = rule_to_source.get(rule_id)
    source = source_by_id.get(source_id) if source_id else None
    expected = source.get("sha256") if source else None
    actual = row.get("source_sha256") if isinstance(row, dict) else None
    if not isinstance(actual, str) or not hex64.fullmatch(actual) or actual != expected:
        bad_sources.append(rule_id)
check("manifest source hashes equal mapped captured-source hashes",
      not bad_sources, f"bad={bad_sources[:5]}")

print("\\nFAILURES:", FAIL)
sys.exit(1 if FAIL else 0)
