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
    rule_pairs = entries if isinstance(entries, list) else []
    rule_to_source = {
        str(pair[0]): str(pair[1])
        for pair in rule_pairs
        if isinstance(pair, (list, tuple)) and len(pair) == 2
    }
    sources = r.get("sources", [])
    source_by_id = {
        str(row.get("source_id")): row
        for row in sources
        if isinstance(row, dict) and row.get("source_id")
    }
    reg_ids = set(rule_to_source) if rule_to_source else (set(entries) if isinstance(entries, dict) else set())
    hex64 = re.compile(r"^[0-9a-f]{64}$")
    check("manifest 85 entries", len(m) == 85, f"count={len(m)}")
    check("manifest IDs == register IDs", set(m) == reg_ids)
    bad_definition = [k for k,v in m.items()
                      if not isinstance(v, dict) or not hex64.fullmatch(str(v.get("definition_sha256") or ""))]
    bad_source = []
    for rule_id, row in m.items():
        source_id = rule_to_source.get(rule_id)
        registered = source_by_id.get(source_id) if source_id else None
        expected = registered.get("sha256") if registered else None
        actual = row.get("source_sha256") if isinstance(row, dict) else None
        if not (isinstance(actual, str) and hex64.fullmatch(actual) and actual == expected):
            bad_source.append(rule_id)
    check("all definition hashes are 64-hex", not bad_definition, f"bad={bad_definition[:5]}")
    check("manifest source hashes equal mapped captured-source hashes", not bad_source,
          f"bad={bad_source[:5]}")
else:
    check("manifest + register exist", False)

# 5. no forced scoring-release switch anywhere in application Python.
# Parse syntax rather than matching two whitespace-sensitive spellings.
release_names = {"LEGAL_SCORE_RELEASED", "SCORING_RELEASE_AUTHORIZED", "SCORING_RELEASE_ENABLED"}
release_violations = []
python_files = sorted(pathlib.Path("app").rglob("*.py"))
for fp in python_files:
    try:
        tree = ast.parse(fp.read_text(encoding="utf-8"), filename=str(fp))
    except (OSError, SyntaxError) as exc:
        release_violations.append(f"{fp}: cannot inspect ({exc})")
        continue
    for node in ast.walk(tree):
        targets = []
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, ast.AnnAssign):
            targets = [node.target]
        elif isinstance(node, ast.NamedExpr):
            targets = [node.target]
        names = {target.id if isinstance(target, ast.Name) else
                 target.attr if isinstance(target, ast.Attribute) else None
                 for target in targets}
        if names & release_names and isinstance(getattr(node, "value", None), ast.Constant) and node.value.value is True:
            release_violations.append(f"{fp}:{node.lineno}: forced true release assignment")
        value = getattr(node, "value", None)
        if isinstance(value, ast.Call) and isinstance(value.func, ast.Attribute) and value.func.attr == "getenv" and len(value.args) > 1:
            key = value.args[0]
            default = value.args[1]
            if isinstance(key, ast.Constant) and key.value in release_names and isinstance(default, ast.Constant) and str(default.value).strip().lower() in {"1", "true", "yes", "on"}:
                release_violations.append(f"{fp}:{node.lineno}: enabled environment default")
check("application has no forced scoring-release switch",
      bool(python_files) and not release_violations,
      f"violations={release_violations[:5]}")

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
