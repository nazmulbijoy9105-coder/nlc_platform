#!/usr/bin/env python3
"""Build/check the 85-rule definition/source hash manifest.

Definition digests use canonical-json-v1 from the same registry contract used
by the legal revision ledger. Source digests are joined from the 85-rule
source register; neither digest establishes legal authenticity or approval.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, is_dataclass
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import Any, Mapping

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.rule_engine.canonical_identity import canonical_definition_hash  # noqa: E402
from canonical_architecture.statutory_rules import STATUTORY_RULE_REGISTRY  # noqa: E402

REG = ROOT / "docs/legal/85_rule_source_hash_register_v1.json"
OUT = ROOT / "docs/legal/85_rule_hash_manifest_v1.json"
EXPECTED = 85
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _normalise(value: Any) -> Any:
    """Match the canonical revision-candidate definition normalisation."""
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Decimal):
        return str(value)
    if is_dataclass(value):
        return _normalise(asdict(value))
    if isinstance(value, Mapping):
        return {str(key): _normalise(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_normalise(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError(f"Unsupported rule-definition value: {type(value).__name__}")


def build_manifest() -> dict[str, dict[str, str]]:
    if len(STATUTORY_RULE_REGISTRY) != EXPECTED:
        raise RuntimeError(
            f"canonical registry has {len(STATUTORY_RULE_REGISTRY)} rules; expected {EXPECTED}"
        )
    register = json.loads(REG.read_text(encoding="utf-8"))
    pairs = register.get("rules")
    source_rows = register.get("sources")
    if not isinstance(pairs, list) or len(pairs) != EXPECTED:
        raise RuntimeError("source register must contain exactly 85 rule/source pairs")
    if not isinstance(source_rows, list):
        raise RuntimeError("source register sources must be a list")

    rule_to_source: dict[str, str] = {}
    for pair in pairs:
        if not isinstance(pair, list) or len(pair) != 2:
            raise RuntimeError(f"malformed rule/source pair: {pair!r}")
        rule_id, source_id = map(str, pair)
        if rule_id in rule_to_source:
            raise RuntimeError(f"duplicate rule/source mapping: {rule_id}")
        rule_to_source[rule_id] = source_id

    sources: dict[str, dict[str, Any]] = {}
    for source in source_rows:
        if not isinstance(source, dict) or not isinstance(source.get("source_id"), str):
            raise RuntimeError("malformed source record")
        source_id = source["source_id"]
        if source_id in sources:
            raise RuntimeError(f"duplicate source_id: {source_id}")
        digest = source.get("sha256")
        if not isinstance(digest, str) or not HEX64.fullmatch(digest):
            raise RuntimeError(f"{source_id}: invalid registered SHA-256")
        if not str(source.get("capture_status", "")).startswith("BYTES_CAPTURED"):
            raise RuntimeError(f"{source_id}: source bytes are not recorded as captured")
        sources[source_id] = source

    registry_ids = set(STATUTORY_RULE_REGISTRY)
    if registry_ids != set(rule_to_source):
        raise RuntimeError(
            "registry/register rule-ID mismatch: "
            f"missing={sorted(registry_ids-set(rule_to_source))[:5]} "
            f"extra={sorted(set(rule_to_source)-registry_ids)[:5]}"
        )

    manifest: dict[str, dict[str, str]] = {}
    for rule_id in sorted(registry_ids):
        source_id = rule_to_source[rule_id]
        source = sources.get(source_id)
        if source is None:
            raise RuntimeError(f"{rule_id}: mapped source {source_id} is missing")
        url = source.get("url")
        if not isinstance(url, str) or not url.strip():
            raise RuntimeError(f"{source_id}: source URL is missing")
        definition = _normalise(STATUTORY_RULE_REGISTRY[rule_id])
        if definition.get("rule_id") != rule_id:
            raise RuntimeError(f"{rule_id}: registry key/definition mismatch")
        manifest[rule_id] = {
            "definition_sha256": canonical_definition_hash(definition),
            "source_uri": url,
            "source_sha256": source["sha256"],
        }
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--check",
        action="store_true",
        help="compare the committed manifest with regenerated canonical values without writing",
    )
    args = parser.parse_args()
    expected = json.dumps(build_manifest(), indent=2, sort_keys=True) + "\n"
    if args.check:
        actual = OUT.read_text(encoding="utf-8") if OUT.exists() else None
        if actual != expected:
            print(f"CHECK FAILED: {OUT} differs from the canonical registry/source register")
            return 1
        print(f"CHECK OK: {OUT} is byte-for-byte reproducible")
        return 0
    OUT.write_text(expected, encoding="utf-8")
    print(f"wrote {OUT} for {EXPECTED} rules")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
