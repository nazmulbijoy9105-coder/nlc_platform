#!/usr/bin/env python3
"""Build the 85-rule manifest from canonical definitions and captured source bytes.

Definition hashes are deterministic hashes of canonical serialized rule
definitions. Source hashes are copied only from the source register's mapped
captured artifact digest. Neither hash establishes legal authenticity,
operative effect, or legal approval.
"""
import hashlib
import importlib.util
import json
import pathlib
import sys

SEED = pathlib.Path("canonical_architecture/rule_seed.py")
REG = pathlib.Path("docs/legal/85_rule_source_hash_register_v1.json")
OUT = pathlib.Path("docs/legal/85_rule_hash_manifest_v1.json")

spec = importlib.util.spec_from_file_location("canonical_architecture.rule_seed", SEED)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
ids = next((getattr(mod, name) for name in
            ("CANONICAL_RULE_IDS", "RULE_IDS", "ALL_RULE_IDS")
            if hasattr(mod, name)), None)
if not ids or len(ids) != 85 or len(set(ids)) != 85:
    raise SystemExit("ERROR: canonical seed must expose exactly 85 unique rule IDs")

definitions = getattr(mod, "RULE_DEFINITIONS", {}) or {}
register = json.loads(REG.read_text(encoding="utf-8"))
rule_rows = register.get("rules", register) if isinstance(register, dict) else register
source_rows = register.get("sources", []) if isinstance(register, dict) else []
if not isinstance(rule_rows, list) or not isinstance(source_rows, list):
    raise SystemExit("ERROR: source register must contain list-shaped rules and sources")

rule_to_source = {}
for pair in rule_rows:
    if not isinstance(pair, (list, tuple)) or len(pair) != 2:
        raise SystemExit(f"ERROR: malformed rule/source mapping: {pair!r}")
    rule_id, source_id = map(str, pair)
    if rule_id in rule_to_source:
        raise SystemExit(f"ERROR: duplicate source mapping for {rule_id}")
    rule_to_source[rule_id] = source_id

sources = {}
for row in source_rows:
    if not isinstance(row, dict) or not row.get("source_id"):
        raise SystemExit("ERROR: malformed captured source row")
    source_id = str(row["source_id"])
    if source_id in sources:
        raise SystemExit(f"ERROR: duplicate source_id {source_id}")
    sources[source_id] = row

if set(rule_to_source) != set(ids):
    raise SystemExit(
        "ERROR: rule/source register IDs differ from canonical seed; "
        f"missing={sorted(set(ids) - set(rule_to_source))[:5]}, "
        f"extra={sorted(set(rule_to_source) - set(ids))[:5]}"
    )

manifest = {}
for rule_id in sorted(ids):
    definition = definitions.get(rule_id)
    if isinstance(definition, str):
        definition_bytes = definition.encode("utf-8") if definition else b""
    elif definition is not None:
        definition_bytes = json.dumps(
            definition, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")
    else:
        definition_bytes = b""

    source = sources.get(rule_to_source[rule_id])
    source_hash = source.get("sha256") if source else None
    manifest[rule_id] = {
        "definition_sha256": hashlib.sha256(definition_bytes).hexdigest() if definition_bytes else None,
        "source_uri": source.get("url", "") if source else "",
        "source_sha256": source_hash,
    }

OUT.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\\n", encoding="utf-8")
missing_definitions = [rid for rid, row in manifest.items() if not row["definition_sha256"]]
missing_sources = [rid for rid, row in manifest.items() if not row["source_sha256"]]
print(f"wrote {OUT} for {len(manifest)} rules")
print(f"definition hashes missing: {len(missing_definitions)} {missing_definitions[:5]}")
print(f"mapped captured-source hashes missing: {len(missing_sources)} {missing_sources[:5]}")
if missing_definitions or missing_sources:
    raise SystemExit(1)
