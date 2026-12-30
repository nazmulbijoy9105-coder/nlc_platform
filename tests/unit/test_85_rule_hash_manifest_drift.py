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


def test_source_artifact_verifier_uses_registered_shared_paths(tmp_path):
    import hashlib

    from scripts.verify_instrument_hashes import verify_sources

    payload = b"captured source bytes"
    artifact = tmp_path / "artifacts" / "companies-act.html"
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes(payload)
    register = {
        "sources": [{
            "source_id": "COMPANIES_ACT",
            "sha256": hashlib.sha256(payload).hexdigest(),
            "bytes": len(payload),
            "capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
            "artifact_path": "artifacts/companies-act.html",
        }],
        "latest_capture": {"failed_source_records": []},
    }

    verified, errors, unresolved = verify_sources(register, tmp_path)
    assert verified == 1
    assert not errors
    assert not unresolved


def test_source_artifact_verifier_rejects_path_escape_and_keeps_capture_gap(tmp_path):
    from scripts.verify_instrument_hashes import verify_sources

    register = {
        "sources": [{
            "source_id": "BAD_PATH",
            "sha256": "a" * 64,
            "bytes": 1,
            "capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
            "artifact_path": "../outside.pdf",
        }],
        "latest_capture": {
            "failed_source_records": [{
                "source_id": "INC006_GUIDELINE",
                "status": "DOWNLOAD_FAILED",
                "url": "https://www.bida.gov.bd/storage/app/media/pdf/Guideline2023.pdf",
            }]
        },
    }

    verified, errors, unresolved = verify_sources(register, tmp_path)
    assert verified == 0
    assert any("unsafe artifact_path" in error for error in errors)
    assert any("DOWNLOAD_FAILED" in gap for gap in unresolved)
