#!/usr/bin/env python3
"""Fail-closed: contract must be well-formed and every fact must default NOT_EVALUATED."""
import json, pathlib, sys

FAIL = []
def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name} {detail}")
    if not cond: FAIL.append(name)

p = pathlib.Path("docs/legal/private_ltd_fact_evidence_contract_v1.json")
check("contract file exists", p.exists(), str(p))
if p.exists():
    c = json.loads(p.read_text(encoding="utf-8"))
    check("entity_type == PRIVATE_LIMITED", c.get("entity_type") == "PRIVATE_LIMITED")
    check("missing_fact_policy == NOT_EVALUATED",
          c.get("missing_fact_policy") == "NOT_EVALUATED")

    doms = c.get("domains", {})
    check("has 7 domains", len(doms) == 7, f"count={len(doms)}")

    fact_keys = set()
    all_rules = set()
    bad_missing = []
    empty_fields = []
    for dname, d in doms.items():
        for r in d.get("rules", []):
            all_rules.add(r)
        for f in d.get("facts", []):
            fk = f.get("fact_key")
            fact_keys.add(fk)
            if f.get("missing_outcome") != "NOT_EVALUATED":
                bad_missing.append((fk, f.get("missing_outcome")))
            for k in ("fact_key","required_for","evidence_type","verification_source","missing_outcome"):
                if not f.get(k):
                    empty_fields.append((fk, k))
    check("all fact_keys unique", len(fact_keys) == sum(len(d.get("facts",[])) for d in doms.values()),
          f"unique={len(fact_keys)}")
    check("every fact defaults NOT_EVALUATED", not bad_missing, f"bad={bad_missing[:5]}")
    check("no empty required fields", not empty_fields, f"empty={empty_fields[:5]}")

    print(f"  domains={len(doms)} facts={len(fact_keys)} rules_referenced={len(all_rules)}")

print("\nFAILURES:", FAIL)
sys.exit(1 if FAIL else 0)
