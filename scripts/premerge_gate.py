#!/usr/bin/env python3
"""Pre-push gate. Exits 0 only when local preconditions for a safe merge hold."""
import ast, json, pathlib, re, subprocess, sys, importlib.util

FAIL = []
def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name} {detail}")
    if not cond: FAIL.append(name)

# 1. clean tree
out = subprocess.run(["git","status","--porcelain=v1"], capture_output=True, text=True).stdout
check("clean working tree", out.strip() == "", out.strip()[:200])

# 2. seed has 85 unique IDs
seed = pathlib.Path("canonical_architecture/rule_seed.py")
ids = []
if seed.exists():
    spec = importlib.util.spec_from_file_location("rule_seed", seed)
    mod  = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    for a in ("CANONICAL_RULE_IDS","RULE_IDS","ALL_RULE_IDS"):
        if hasattr(mod, a):
            ids = list(getattr(mod, a)); break
    check("seed has 85 unique rule IDs", len(ids) == 85 and len(set(ids)) == 85,
          f"count={len(ids)} unique={len(set(ids))}")
else:
    check("seed module exists", False, str(seed))

# 3. domain map covers every seed ID with a non-empty domain
dm = pathlib.Path("canonical_architecture/rule_domain_map_v1.py")
if dm.exists() and ids:
    spec = importlib.util.spec_from_file_location("rule_domain_map_v1", dm)
    m2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(m2)
    map_ids = set(m2.RULE_DOMAIN_MAP)
    check("domain map covers seed IDs", set(ids) == map_ids,
          f"missing={sorted(set(ids)-map_ids)[:5]} extra={sorted(map_ids-set(ids))[:5]}")
    check("no UNMAPPED domain", all(v != "UNMAPPED" for v in m2.RULE_DOMAIN_MAP.values()),
          [k for k,v in m2.RULE_DOMAIN_MAP.items() if v=="UNMAPPED"][:5])
else:
    check("domain map file exists", dm.exists(), str(dm))

# 4. hash manifest 85 entries, 64-hex, matches register
man = pathlib.Path("docs/legal/85_rule_hash_manifest_v1.json")
reg = pathlib.Path("docs/legal/85_rule_source_hash_register_v1.json")
if man.exists() and reg.exists():
    m = json.loads(man.read_text())
    r = json.loads(reg.read_text())
    entries = r.get("rules", r) if isinstance(r, dict) else r
    reg_ids = set(entries.keys()) if isinstance(entries, dict) else set()
    hex64 = re.compile(r"^[0-9a-f]{64}$")
    check("manifest 85 entries", len(m) == 85, f"count={len(m)}")
    check("manifest IDs == register IDs", set(m) == reg_ids)
    bad = [k for k,v in m.items()
           if not (v.get("definition_sha256") and hex64.match(v["definition_sha256"]))
           or not (v.get("source_sha256") and hex64.match(v["source_sha256"]))]
    check("all manifest hashes 64-hex", not bad, f"bad={bad[:5]}")
else:
    check("manifest + register exist", False)

# 5. no forced-released scoring flags in source
# Parse assignments rather than relying on two whitespace-sensitive substrings.
# This catches both ordinary and annotated assignments (including multiline code).
def _literal_true(node):
    if isinstance(node, ast.Constant):
        if node.value is True:
            return True
        if isinstance(node.value, str):
            return node.value.strip().lower() in {"1", "true", "yes", "on"}
    return False

def _forced_release(path):
    try:
        tree = ast.parse(pathlib.Path(path).read_text(encoding="utf-8"), filename=path)
    except (OSError, SyntaxError) as exc:
        return True, f"cannot safely inspect source: {exc}"
    for node in ast.walk(tree):
        targets = []
        value = None
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, ast.AnnAssign):
            targets, value = [node.target], node.value
        for target in targets:
            if isinstance(target, ast.Name) and target.id == "LEGAL_SCORE_RELEASED":
                if _literal_true(value):
                    return True, f"forced true at line {node.lineno}"
                if isinstance(value, ast.Call):
                    args = list(value.args)
                    if args and _literal_true(args[-1]):
                        return True, f"truthy environment default at line {node.lineno}"
    return False, ""

for p in ("app/rule_engine/engine.py", "app/core/config.py", "app/core/settings.py"):
    fp = pathlib.Path(p)
    if fp.exists():
        forced, detail = _forced_release(p)
        check(f"no forced LEGAL_SCORE_RELEASED in {p}", not forced, detail)

# 6. pip-audit with the documented ignore
r = subprocess.run(["pip-audit","--ignore-vuln","CVE-2026-137940","-r","requirements.txt"],
                   capture_output=True, text=True)
check("pip-audit clean with CVE-2026-137940 ignored", r.returncode == 0,
      (r.stdout.strip().splitlines() or [""])[-1][:160])

# 7. private-ltd contract present
check("private_ltd contract present",
      pathlib.Path("docs/legal/private_ltd_fact_evidence_contract_v1.json").exists())

print("\nFAILURES:", FAIL)
sys.exit(1 if FAIL else 0)
