#!/usr/bin/env python3
"""Fail-closed consistency gate for the 85-rule source-hash register.

The register maps each of the 85 rules to a shared primary source record
(11 unique Gazette/Act byte captures); the captured PDFs themselves are NOT
committed to the repository. Therefore this gate verifies, fail-closed:

  1. exactly 85 rule->source pairs, all rule IDs unique and 64-hex mapped;
  2. every mapped source_id resolves to a sources[] record;
  3. every resolved source record carries a 64-hex sha256;
  4. every rule ID matches the canonical seed ID list.

Optional local byte verification: when a source's captured file exists on
disk (docs/legal/instruments/<source_id>.pdf, artifacts/<source_id>.pdf or
the recorded artifact_path), its SHA-256 is recomputed and compared.
A byte MISMATCH is fatal. An ABSENT file is reported explicitly and is not
a failure, because instrument bytes are stored outside the repository.

Exit codes: 0 = register consistent (and, if any bytes present, verified);
1 = consistency failure; 2 = byte-hash mismatch.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SEED = ROOT / "canonical_architecture/rule_seed.py"
REG = ROOT / "docs/legal/85_rule_source_hash_register_v1.json"
INSTRUMENTS = ROOT / "docs/legal/instruments"
ARTIFACTS = ROOT / "artifacts"

HEX64 = re.compile(r"^[0-9a-f]{64}$")
FAIL: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"[{'PASS' if cond else 'FAIL'}] {name} {detail}")
    if not cond:
        FAIL.append(name)


def _seed_ids() -> set[str]:
    spec = importlib.util.spec_from_file_location("rule_seed_for_verify", SEED)
    module = importlib.util.module_from_spec(spec)
    sys.modules["rule_seed_for_verify"] = module
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    ids = next(
        (getattr(module, a) for a in
         ("CANONICAL_RULE_IDS", "RULE_IDS", "ALL_RULE_IDS", "RULE_ID_LIST")
         if hasattr(module, a)),
        None,
    )
    if ids is None:
        raise SystemExit("no canonical rule IDs found in rule_seed.py")
    return set(str(i) for i in ids)


def main() -> int:
    reg = json.loads(REG.read_text(encoding="utf-8"))
    pairs = reg.get("rules") or []
    sources = {s.get("source_id"): s for s in reg.get("sources", [])}

    seed_ids = _seed_ids()
    pair_ids = [str(p[0]) for p in pairs]
    check("register has exactly 85 rule mappings", len(pairs) == 85,
          f"count={len(pairs)}")
    check("rule mappings are unique", len(set(pair_ids)) == len(pair_ids))
    check("register rule IDs match the canonical seed",
          set(pair_ids) == seed_ids,
          f"only_register={sorted(set(pair_ids) - seed_ids)[:3]} "
          f"only_seed={sorted(seed_ids - set(pair_ids))[:3]}")

    bad_resolve: list[str] = []
    bad_hash: list[str] = []
    for rid, source_id in pairs:
        rid, source_id = str(rid), str(source_id)
        source = sources.get(source_id)
        if source is None:
            bad_resolve.append(rid)
            continue
        sha = source.get("sha256")
        if not isinstance(sha, str) or not HEX64.match(sha):
            bad_hash.append(rid)
    check("every rule resolves to a source record", not bad_resolve,
          f"bad={bad_resolve[:5]}")
    check("every resolved source carries a 64-hex sha256", not bad_hash,
          f"bad={bad_hash[:5]}")

    if FAIL:
        print("\nFAILURES:", FAIL)
        return 1

    # Optional local byte verification (instrument bytes live outside git).
    verified = absent = 0
    mismatches: list[str] = []
    for source_id, source in sorted(sources.items()):
        sha = source.get("sha256")
        if not isinstance(sha, str) or not HEX64.match(sha):
            continue  # already reported above for mapped rules
        candidates = [
            INSTRUMENTS / f"{source_id}.pdf",
            ARTIFACTS / f"{source_id}.pdf",
        ]
        artifact_path = source.get("artifact_path")
        if artifact_path:
            candidates.append(ROOT / str(artifact_path))
        found = next((p for p in candidates if p.is_file()), None)
        if found is None:
            absent += 1
            continue
        actual = hashlib.sha256(found.read_bytes()).hexdigest()
        if actual != sha:
            mismatches.append(
                f"{source_id}: expected={sha[:12]}.. actual={actual[:12]}.. "
                f"({found.relative_to(ROOT)})"
            )
        else:
            verified += 1

    print(f"[INFO] byte verification: verified={verified} absent={absent} "
          f"mismatch={len(mismatches)} "
          "(instrument bytes are stored outside the repository)")
    for line in mismatches:
        print(f"[FAIL] {line}")
    if mismatches:
        print("\nFAILURES: ['captured bytes do not match the register']")
        return 2

    print("\nFAILURES: []")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
