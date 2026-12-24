#!/usr/bin/env python3
"""Build docs/legal/85_rule_hash_manifest_v1.json from seed + hash register.

definition_sha256 is computed from the seed's RULE_DEFINITIONS if present;
otherwise it is left null so verify_rule_hash_manifest.py fails closed.
source_sha256 comes from docs/legal/85_rule_source_hash_register_v1.json.
"""
import hashlib, importlib.util, json, pathlib, sys

SEED = pathlib.Path("canonical_architecture/rule_seed.py")
REG  = pathlib.Path("docs/legal/85_rule_source_hash_register_v1.json")
OUT  = pathlib.Path("docs/legal/85_rule_hash_manifest_v1.json")

spec = importlib.util.spec_from_file_location("rule_seed", SEED)
mod  = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
ids = next((getattr(mod, a) for a in
            ("CANONICAL_RULE_IDS","RULE_IDS","ALL_RULE_IDS") if hasattr(mod, a)), None)
if not ids:
    print("ERROR: no canonical rule IDs found in seed"); sys.exit(1)
ids = sorted(set(ids))

defs = getattr(mod, "RULE_DEFINITIONS", {}) or {}
srcs = getattr(mod, "RULE_SOURCES", {}) or {}

manifest = {}
for rid in ids:
    d = defs.get(rid, "")
    definition_bytes = d.encode("utf-8") if isinstance(d, str) else b""
    manifest[rid] = {
        "definition_sha256": hashlib.sha256(definition_bytes).hexdigest() if definition_bytes else None,
        "source_uri": srcs.get(rid, "") if isinstance(srcs, dict) else "",
        "source_sha256": None,
    }

reg = json.loads(REG.read_text(encoding="utf-8"))
entries = reg.get("rules", reg) if isinstance(reg, dict) else reg
if isinstance(entries, dict):
    for rid, v in entries.items():
        hv = v if isinstance(v, str) else v.get("source_hash")
        if rid in manifest and hv:
            manifest[rid]["source_sha256"] = hv

OUT.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
print(f"wrote {OUT} for {len(manifest)} rules")
nulls_def = [r for r,v in manifest.items() if not v["definition_sha256"]]
nulls_src = [r for r,v in manifest.items() if not v["source_sha256"]]
print(f"  definition_sha256 null: {len(nulls_def)} {nulls_def[:5]}")
print(f"  source_sha256     null: {len(nulls_src)} {nulls_src[:5]}")
