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

def _reg_ids(entries):
    if isinstance(entries, dict):
        return set(str(k) for k in entries.keys())
    out = set()
    if isinstance(entries, list):
        for e in entries:
            if isinstance(e, (list, tuple)) and e:
                out.add(str(e[0]))
            elif isinstance(e, dict):
                rid = e.get("rule_id") or e.get("id")
                if rid:
                    out.add(str(rid))
    return out

reg_ids = _reg_ids(entries)
manifest_ids = set(manifest.keys())

check("manifest IDs == register IDs", manifest_ids == reg_ids,
      f"only_in_manifest={sorted(manifest_ids-reg_ids)[:5]} "
      f"only_in_register={sorted(reg_ids-manifest_ids)[:5]}")

print("\nFAILURES:", FAIL)
sys.exit(1 if FAIL else 0)
