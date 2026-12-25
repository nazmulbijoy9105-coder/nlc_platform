#!/usr/bin/env python3
"""Build docs/legal/85_rule_hash_manifest_v1.json (85/85, fail-closed).

definition_sha256 is the SHA-256 of the canonical JSON v1 of each rule
definition (the same digest contract used by the canonical revision
candidate ledger, migration 0129 and
scripts/build_canonical_revision_candidates.py). Definitions come from
canonical_architecture/statutory_rules.py STATUTORY_RULE_REGISTRY -- the
single definition source -- and are never hand-copied here.

source_uri and source_sha256 come from the recorded byte-capture register
docs/legal/85_rule_source_hash_register_v1.json: each of the 85 rules[]
pairs must resolve to a sources[] record carrying a 64-hex SHA-256.

Fail-closed rules:
  * seed CANONICAL_RULE_IDS must equal the registry's 85 rule IDs;
  * any missing mapping, missing source record, or non-64-hex hash aborts;
  * the emitted manifest is what verify_rule_hash_manifest.py checks.

No legal effect: hashes are engineering digests of the definition text and
of the captured source bytes. Neither establishes legal authenticity,
legal effect, or scoring authorisation.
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
REGISTRY = ROOT / "canonical_architecture/statutory_rules.py"
CONTRACT = ROOT / "app/rule_engine/canonical_identity.py"
REG = ROOT / "docs/legal/85_rule_source_hash_register_v1.json"
OUT = ROOT / "docs/legal/85_rule_hash_manifest_v1.json"

HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _load_module(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    # Register before exec: dataclasses resolve __module__ through sys.modules.
    sys.modules[name] = module
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


def _normalise(value):  # mirrors build_canonical_revision_candidates._normalise
    from dataclasses import asdict, is_dataclass
    from decimal import Decimal
    from enum import Enum
    from typing import Mapping

    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Decimal):
        return str(value)
    if is_dataclass(value):
        return _normalise(asdict(value))
    if isinstance(value, Mapping):
        return {str(k): _normalise(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [_normalise(v) for v in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError(f"unsupported definition value: {type(value).__name__}")


def main() -> int:
    seed = _load_module("rule_seed_for_manifest", SEED)
    registry_mod = _load_module("statutory_rules_for_manifest", REGISTRY)
    contract = _load_module("canonical_identity_for_manifest", CONTRACT)

    ids = next(
        (getattr(seed, a) for a in
         ("CANONICAL_RULE_IDS", "RULE_IDS", "ALL_RULE_IDS", "RULE_ID_LIST")
         if hasattr(seed, a)),
        None,
    )
    if not ids:
        print("ERROR: no canonical rule IDs found in rule_seed.py")
        return 1
    ids = sorted(set(str(i) for i in ids))

    registry = registry_mod.STATUTORY_RULE_REGISTRY
    if len(registry) != 85 or len(ids) != 85:
        print(f"ERROR: expected 85 rules, seed={len(ids)} registry={len(registry)}")
        return 1
    if set(ids) != set(registry.keys()):
        print("ERROR: seed and STATUTORY_RULE_REGISTRY rule-ID sets differ")
        print("  only in seed:", sorted(set(ids) - set(registry))[:5])
        print("  only in registry:", sorted(set(registry) - set(ids))[:5])
        return 1

    reg = json.loads(REG.read_text(encoding="utf-8"))
    pairs = reg.get("rules") or []
    sources = {s.get("source_id"): s for s in reg.get("sources", [])}
    if len(pairs) != 85:
        print(f"ERROR: hash register maps {len(pairs)} rules, expected 85")
        return 1

    manifest: dict[str, dict[str, object]] = {}
    for rid, source_id in pairs:
        rid, source_id = str(rid), str(source_id)
        if rid not in ids:
            print(f"ERROR: register maps unknown rule id {rid}")
            return 1
        source = sources.get(source_id)
        if source is None:
            print(f"ERROR: {rid} maps to missing source {source_id}")
            return 1
        sha = source.get("sha256")
        if not isinstance(sha, str) or not HEX64.match(sha):
            print(f"ERROR: {rid} source {source_id} lacks a 64-hex sha256")
            return 1
        definition = _normalise(registry[rid])
        if definition.get("rule_id") != rid:
            print(f"ERROR: {rid} registry key and definition rule_id differ")
            return 1
        manifest[rid] = {
            "definition_sha256": contract.canonical_definition_hash(definition),
            "source_uri": source.get("url"),
            "source_sha256": sha,
        }

    if len(manifest) != 85:
        print(f"ERROR: produced {len(manifest)} entries, expected 85")
        return 1

    OUT.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                   encoding="utf-8")
    print(f"wrote {OUT.name} for {len(manifest)} rules "
          f"({reg.get('unique_primary_source_count')} unique primary sources)")
    print("  definition_sha256: 85/85 (canonical-json-v1)")
    print("  source_sha256:     85/85 from the recorded source register")
    print("  legal_effect: NONE; score_eligibility: false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
