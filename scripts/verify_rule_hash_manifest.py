#!/usr/bin/env python3
"""Fail-closed verification of canonical definition and captured-source hashes."""
from __future__ import annotations

import json
import re
import sys
from dataclasses import asdict, is_dataclass
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import Any, Mapping

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.rule_engine.canonical_identity import canonical_definition_hash  # noqa: E402
from canonical_architecture.statutory_rules import STATUTORY_RULE_REGISTRY  # noqa: E402

MANIFEST = ROOT / "docs/legal/85_rule_hash_manifest_v1.json"
REGISTER = ROOT / "docs/legal/85_rule_source_hash_register_v1.json"
HEX64 = re.compile(r"^[0-9a-f]{64}$")
FAIL: list[str] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    print(f"[{'PASS' if condition else 'FAIL'}] {name} {detail}")
    if not condition:
        FAIL.append(name)


def normalise(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Decimal):
        return str(value)
    if is_dataclass(value):
        return normalise(asdict(value))
    if isinstance(value, Mapping):
        return {str(key): normalise(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [normalise(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError(f"Unsupported rule-definition value: {type(value).__name__}")


manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
register = json.loads(REGISTER.read_text(encoding="utf-8"))
check("manifest has exactly 85 rule IDs", isinstance(manifest, dict) and len(manifest) == 85)
check("canonical registry has exactly 85 rules", len(STATUTORY_RULE_REGISTRY) == 85)

pairs = register.get("rules")
source_rows = register.get("sources")
rule_to_source: dict[str, str] = {}
duplicate_rules: list[str] = []
if isinstance(pairs, list):
    for pair in pairs:
        if not isinstance(pair, list) or len(pair) != 2:
            FAIL.append("malformed rule/source mapping")
            continue
        rule_id, source_id = map(str, pair)
        if rule_id in rule_to_source:
            duplicate_rules.append(rule_id)
        rule_to_source[rule_id] = source_id
else:
    FAIL.append("source register rules must be a list")

source_by_id: dict[str, dict[str, Any]] = {}
duplicate_sources: list[str] = []
if isinstance(source_rows, list):
    for source in source_rows:
        if not isinstance(source, dict) or not isinstance(source.get("source_id"), str):
            FAIL.append("malformed source record")
            continue
        source_id = source["source_id"]
        if source_id in source_by_id:
            duplicate_sources.append(source_id)
        source_by_id[source_id] = source
else:
    FAIL.append("source register sources must be a list")

manifest_ids = set(manifest) if isinstance(manifest, dict) else set()
register_ids = set(rule_to_source)
registry_ids = set(STATUTORY_RULE_REGISTRY)
check("manifest IDs == source-register IDs", manifest_ids == register_ids,
      f"missing={sorted(register_ids-manifest_ids)[:5]} extra={sorted(manifest_ids-register_ids)[:5]}")
check("manifest IDs == canonical registry IDs", manifest_ids == registry_ids,
      f"missing={sorted(registry_ids-manifest_ids)[:5]} extra={sorted(manifest_ids-registry_ids)[:5]}")
check("register has unique rule and source IDs",
      not duplicate_rules and not duplicate_sources,
      f"duplicate_rules={duplicate_rules[:5]} duplicate_sources={duplicate_sources[:5]}")

bad_definitions: list[str] = []
bad_sources: list[str] = []
bad_uris: list[str] = []
for rule_id, row in manifest.items() if isinstance(manifest, dict) else []:
    if not isinstance(row, dict):
        bad_definitions.append(rule_id)
        bad_sources.append(rule_id)
        bad_uris.append(rule_id)
        continue
    actual_definition = row.get("definition_sha256")
    if not isinstance(actual_definition, str) or not HEX64.fullmatch(actual_definition):
        bad_definitions.append(rule_id)
    elif rule_id in STATUTORY_RULE_REGISTRY:
        expected_definition = canonical_definition_hash(normalise(STATUTORY_RULE_REGISTRY[rule_id]))
        if actual_definition != expected_definition:
            bad_definitions.append(rule_id)

    source_id = rule_to_source.get(rule_id)
    source = source_by_id.get(source_id) if source_id else None
    expected_source = source.get("sha256") if source else None
    actual_source = row.get("source_sha256")
    if (
        not isinstance(expected_source, str)
        or not HEX64.fullmatch(expected_source)
        or not isinstance(actual_source, str)
        or not HEX64.fullmatch(actual_source)
        or actual_source != expected_source
    ):
        bad_sources.append(rule_id)
    if source is None or row.get("source_uri") != source.get("url"):
        bad_uris.append(rule_id)

check("definition hashes equal canonical registry digests",
      not bad_definitions, f"bad={bad_definitions[:5]}")
check("source hashes equal mapped source-register digests",
      not bad_sources, f"bad={bad_sources[:5]}")
check("source URIs equal mapped source-register URLs",
      not bad_uris, f"bad={bad_uris[:5]}")

print("\\nFAILURES:", FAIL)
sys.exit(1 if FAIL else 0)
