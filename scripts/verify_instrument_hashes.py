#!/usr/bin/env python3
"""Fail-closed: every register hash must equal SHA-256 of the instrument bytes.

Instrument bytes live under docs/legal/instruments/<rule_id><EXT>.
Missing bytes = failure, not a warning. Handles dict- or list-shaped registers.
"""
import hashlib, json, pathlib, sys

REG       = pathlib.Path("docs/legal/85_rule_source_hash_register_v1.json")
BYTES_DIR = pathlib.Path("docs/legal/instruments")
EXT       = ".pdf"

reg = json.loads(REG.read_text(encoding="utf-8"))
entries = reg.get("rules", reg) if isinstance(reg, dict) else reg

def iter_entries(entries):
    if isinstance(entries, dict):
        for rid, v in entries.items():
            yield str(rid), v
    elif isinstance(entries, list):
        for i, item in enumerate(entries):
            if isinstance(item, dict):
                rid = item.get("rule_id") or item.get("id") or str(i)
                yield str(rid), item
            else:
                yield str(i), item
    else:
        raise SystemExit(f"unsupported register type: {type(entries).__name__}")

def expected_hash(v):
    if isinstance(v, str):
        return v
    if isinstance(v, dict):
        return v.get("source_hash") or v.get("source_sha256") or v.get("hash")
    return None

fail, missing, ok = [], [], 0
for rid, v in iter_entries(entries):
    expected = expected_hash(v)
    if not expected:
        fail.append(f"{rid}: no source_hash"); continue
    inst = BYTES_DIR / f"{rid}{EXT}"
    if not inst.exists():
        missing.append(rid); continue
    actual = hashlib.sha256(inst.read_bytes()).hexdigest()
    if actual != expected:
        fail.append(f"{rid}: hash mismatch expected={expected[:12]}.. actual={actual[:12]}..")
    else:
        ok += 1

for rid in missing:
    print(f"[MISSING BYTES] {rid} -> {BYTES_DIR / (rid + EXT)}")
for f in fail:
    print(f"[FAIL] {f}")
print(f"ok={ok} missing={len(missing)} fail={len(fail)} total={ok+len(missing)+len(fail)}")
sys.exit(1 if (missing or fail) else 0)
