"""Regression coverage for the committed 85-rule hash ledger."""

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def test_committed_hash_manifest_is_complete_and_matches_register():
    manifest = json.loads(
        (ROOT / "docs/legal/85_rule_hash_manifest_v1.json").read_text(encoding="utf-8")
    )
    register = json.loads(
        (ROOT / "docs/legal/85_rule_source_hash_register_v1.json").read_text(encoding="utf-8")
    )
    source_by_id = {row["source_id"]: row for row in register["sources"]}
    rule_to_source = {rule_id: source_id for rule_id, source_id in register["rules"]}

    assert len(manifest) == 85
    assert set(manifest) == set(rule_to_source)
    for rule_id, row in manifest.items():
        assert HEX64.fullmatch(row["definition_sha256"]), rule_id
        assert HEX64.fullmatch(row["source_sha256"]), rule_id
        source = source_by_id[rule_to_source[rule_id]]
        assert row["source_sha256"] == source["sha256"], rule_id
        assert row["source_uri"] == source["url"], rule_id


def test_hash_manifest_generator_check_and_verifier_are_read_only_gates():
    generated = subprocess.run(
        [sys.executable, "scripts/generate_rule_hash_manifest.py", "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert generated.returncode == 0, generated.stdout + generated.stderr

    verified = subprocess.run(
        [sys.executable, "scripts/verify_rule_hash_manifest.py"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert verified.returncode == 0, verified.stdout + verified.stderr
