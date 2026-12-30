"""Tests for scripts/generate_rule_hash_manifest.py.

Zero-hallucination contract: the manifest must carry, for all 85 rules,
a definition_sha256 computed with the canonical-json-v1 digest contract
from STATUTORY_RULE_REGISTRY, and the source_sha256 recorded in the
source-hash register. The manifest asserts no legal effect.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
GENERATOR = ROOT / "scripts/generate_rule_hash_manifest.py"
MANIFEST = ROOT / "docs/legal/85_rule_hash_manifest_v1.json"
REGISTER = ROOT / "docs/legal/85_rule_source_hash_register_v1.json"
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _load_manifest() -> dict:
    assert MANIFEST.is_file(), "manifest must exist; run the generator"
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def _register_map() -> tuple[dict, dict]:
    register = json.loads(REGISTER.read_text(encoding="utf-8"))
    pairs = {str(p[0]): str(p[1]) for p in register["rules"]}
    sources = {s["source_id"]: s for s in register["sources"]}
    return pairs, sources


def test_generator_runs_and_covers_all_85_rules():
    result = subprocess.run(
        [sys.executable, str(GENERATOR)],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    manifest = _load_manifest()
    assert len(manifest) == 85
    assert all(HEX64.match(v["definition_sha256"]) for v in manifest.values())
    assert all(HEX64.match(v["source_sha256"]) for v in manifest.values())


def test_definition_hashes_match_canonical_json_v1_contract():
    sys.path.insert(0, str(ROOT))
    from app.rule_engine.canonical_identity import canonical_definition_hash
    from scripts.build_canonical_revision_candidates import _normalise
    from canonical_architecture.statutory_rules import STATUTORY_RULE_REGISTRY

    assert len(STATUTORY_RULE_REGISTRY) == 85
    manifest = _load_manifest()
    assert set(manifest) == set(STATUTORY_RULE_REGISTRY)
    for rule_id, entry in manifest.items():
        expected = canonical_definition_hash(
            _normalise(STATUTORY_RULE_REGISTRY[rule_id])
        )
        assert entry["definition_sha256"] == expected, rule_id


def test_source_hashes_match_the_recorded_register():
    manifest = _load_manifest()
    pairs, sources = _register_map()
    assert set(manifest) == set(pairs)
    for rule_id, entry in manifest.items():
        source = sources[pairs[rule_id]]
        assert entry["source_sha256"] == source["sha256"], rule_id
        assert entry["source_uri"] == source["url"], rule_id


def test_generator_fails_closed_on_tampered_register(tmp_path, monkeypatch):
    pairs, _ = _register_map()
    tampered = json.loads(REGISTER.read_text(encoding="utf-8"))
    tampered["rules"][0] = ["ACC-001", "SRC-does-not-exist"]
    tampered_path = tmp_path / "register.json"
    tampered_path.write_text(json.dumps(tampered), encoding="utf-8")

    import scripts.generate_rule_hash_manifest as generator

    monkeypatch.setattr(generator, "REG", tampered_path)
    rc = generator.main()
    assert rc == 1


def test_verify_rule_hash_manifest_passes_against_generated_manifest():
    verifier = ROOT / "scripts/verify_rule_hash_manifest.py"
    result = subprocess.run(
        [sys.executable, str(verifier)],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "FAILURES: []" in result.stdout
