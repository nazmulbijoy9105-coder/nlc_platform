#!/usr/bin/env python3
"""Fail-closed parity gate: 85 IDs, 64-hex hashes, manifest == register."""
import json, re, sys

FAIL = []
def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name} {detail}")
    if not cond: FAIL.append(name)

manifest = json.load(open("docs/legal/85_rule_hash_manifest_v1.json"))
check("manifest has exactly 85 rule IDs", len(manifest) == 85, f"count={len(manifest)}")

hex64 = re.compile(r"^[0-9a-f]{64}$")
bad_def = [r for r,v in manifest.items() if not v.get("definition_sha256") or not hex64.match(v["definition_sha256"])]
bad_src = [r for r,v in manifest.items() if not v.get("source_sha256") or not hex64.match(v["source_sha256"])]
check("all definition hashes are 64-hex", not bad_def, f"bad={bad_def[:5]}")
check("all source hashes are 64-hex",     not bad_src, f"bad={bad_src[:5]}")

reg = json.load(open("docs/legal/85_rule_source_hash_register_v1.json"))
entries = reg.get("rules", reg) if isinstance(reg, dict) else reg
reg_ids = set(entries.keys()) if isinstance(entries, dict) else set()
check("manifest IDs == register IDs", set(manifest) == reg_ids,
      f"only_in_manifest={sorted(set(manifest)-reg_ids)[:5]} only_in_register={sorted(reg_ids-set(manifest))[:5]}")

print("\nFAILURES:", FAIL)
sys.exit(1 if FAIL else 0)
