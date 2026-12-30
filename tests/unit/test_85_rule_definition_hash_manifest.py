"""Tests for scripts/generate_rule_hash_manifest.py.

The generator must stay zero-hallucination: definitions are derived from
STATUTORY_RULE_REGISTRY, source hashes come from the recorded hash
register, mismatches against on-disk bytes are fatal, and the manifest
never claims legal effect or scoring eligibility.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from app.rule_engine.canonical_identity import (  # noqa: E402
    canonical_definition_hash,
    canonical_definition_json,
)
from canonical_architecture.statutory_rules import (  # noqa: E402
    STATUTORY_RULE_REGISTRY,
)
from scripts.build_canonical_revision_candidates import (  # noqa: E402
    _normalise,
)
from scripts.generate_rule_hash_manifest import (  # noqa: E402
    EXPECTED_RULE_COUNT,
    SHA256_PATTERN,
    build_manifest,
    build_rule_definitions,
    load_source_register,
    main,
)
from tests.unit.test_85_rule_source_hash_application import (  # noqa: E402
    _write,
)


def test_rule_definitions_cover_exactly_85_unique_rules():
    definitions = build_rule_definitions()
    assert len(definitions) == EXPECTED_RULE_COUNT
    assert len(set(definitions)) == EXPECTED_RULE_COUNT


def test_definition_hashes_match_candidate_ledger_contract():
    definitions = build_rule_definitions()
    for rule_id, definition in definitions.items():
        expected = canonical_definition_hash(_normalise(STATUTORY_RULE_REGISTRY[rule_id]))
        assert canonical_definition_hash(definition) == expected, rule_id
        # canonical text round-trips to the same definition
        assert json.loads(canonical_definition_json(definition)) == definition


def _manifest_with_rules():
    manifest = build_manifest(
        rule_definitions=build_rule_definitions(),
        register=load_source_register(),
    )
    return manifest, {entry["rule_id"]: entry for entry in manifest["rules"]}


def test_manifest_hashes_are_64_hex_and_sources_resolve():
    manifest, by_rule = _manifest_with_rules()
    assert manifest["canonical_rule_count"] == EXPECTED_RULE_COUNT
    assert len(by_rule) == EXPECTED_RULE_COUNT
    register_sources = {
        s["source_id"]: s for s in load_source_register()["sources"]
    }
    manifest_sources = {s["source_id"]: s for s in manifest["sources"]}
    for rule_id, entry in by_rule.items():
        assert SHA256_PATTERN.match(entry["definition_sha256"]), rule_id
        assert SHA256_PATTERN.match(entry["source_sha256"]), rule_id
        assert entry["source_id"] in register_sources, rule_id
        assert entry["definition_hash_contract"] == "canonical-json-v1"
        # the entry's carried digest matches the register's own record
        assert (
            entry["source_sha256"]
            == register_sources[entry["source_id"]]["sha256"]
        ), rule_id
    # the deduplicated sources index carries the full records exactly once
    assert set(manifest_sources) == {e["source_id"] for e in manifest["rules"]}
    for source_id, carried in manifest_sources.items():
        assert carried["sha256"] == register_sources[source_id]["sha256"]


def test_manifest_claims_no_legal_effect_or_scoring():
    manifest, _ = _manifest_with_rules()
    assert manifest["legal_effect"] == "NONE"
    assert manifest["score_eligibility"] is False
    # the register's honest coverage statement is carried verbatim
    assert manifest["hash_coverage"] == load_source_register()["hash_coverage"]


def test_check_mode_detects_drift(tmp_path):
    output = tmp_path / "manifest.json"
    assert main(["--output", str(output)]) == 0
    assert output.is_file()
    assert main(["--check", "--output", str(output)]) == 0

    tampered = json.loads(output.read_text(encoding="utf-8"))
    tampered["rules"][0]["definition_sha256"] = "f" * 64
    _write(output, tampered)
    assert main(["--check", "--output", str(output)]) == 1


def test_verify_artifacts_records_absence_without_real_bytes(tmp_path):
    output = tmp_path / "manifest.json"
    exit_code = main(
        ["--verify-artifacts", "--artifacts-dir", str(tmp_path), "--output", str(output)]
    )
    assert exit_code == 0  # absent artifacts are recorded, not fatal
    manifest = json.loads(output.read_text(encoding="utf-8"))
    summary = manifest["artifact_verification_summary"]
    assert summary["hash_mismatch"] == 0
    assert summary["artifact_absent_in_checkout"] == EXPECTED_RULE_COUNT
    for entry in manifest["rules"]:
        assert entry["artifact_verification"]["status"] == "ARTIFACT_ABSENT_IN_CHECKOUT"


def test_verify_artifacts_fails_closed_on_byte_mismatch(tmp_path):
    output = tmp_path / "manifest.json"
    manifest, by_rule = _manifest_with_rules()
    victim = next(
        s for s in manifest["sources"]
        if s["source_id"] == by_rule["AGM-003"]["source_id"]
    )
    fake = tmp_path / Path(victim["artifact_path"]).name
    fake.write_bytes(b"not the captured gazette bytes")  # sha256 will not match
    exit_code = main(
        ["--verify-artifacts", "--artifacts-dir", str(tmp_path), "--output", str(output)]
    )
    assert exit_code == 2
    result = json.loads(output.read_text(encoding="utf-8"))
    checked = next(
        e for e in result["rules"] if e["rule_id"] == "AGM-003"
    )
    assert checked["artifact_verification"]["status"] == "HASH_MISMATCH"
    assert checked["artifact_verification"]["recomputed_sha256"] == hashlib.sha256(
        b"not the captured gazette bytes"
    ).hexdigest()


def test_full_hash_ledger_keeps_private_limited_scope_and_capture_gaps_separate():
    manifest, by_rule = _manifest_with_rules()
    scope = json.loads(
        (ROOT / "canonical_architecture/private_limited_applicability_v1.json")
        .read_text(encoding="utf-8")
    )
    scope_by_id = {row["rule_id"]: row for row in scope["rules"]}
    canonical_scope = json.loads(
        (ROOT / "canonical_architecture/rjsc_scope_registry_v1.json")
        .read_text(encoding="utf-8")
    )
    canonical_scope_by_id = {
        row["rule_id"]: row for row in canonical_scope["rules"]
    }

    assert manifest["product_scope"] == "RJSC_ONLY_PRIVATE_LIMITED"
    assert manifest["canonical_rule_count"] == 85
    assert len(by_rule) == 85
    assert set(by_rule) == set(scope_by_id)

    for rule_id, entry in by_rule.items():
        scope_row = scope_by_id[rule_id]
        assert entry["rjsc_scope_class"] == scope_row["rjsc_scope_class"]
        assert (
            entry["private_limited_applicability_status"]
            == scope_row["private_limited_applicability_status"]
        )
        assert entry["assessment_eligible"] is scope_row["assessment_eligible"]
        assert entry["rjsc_scope_score_eligible"] is (
            canonical_scope_by_id[rule_id]["score_eligible"]
        )
        # Hash coverage is an engineering inventory, not product eligibility.
        assert SHA256_PATTERN.fullmatch(entry["definition_sha256"])
        assert SHA256_PATTERN.fullmatch(entry["source_sha256"])

    assert sum(
        entry["rjsc_scope_score_eligible"] is True
        for entry in by_rule.values()
    ) == 28

    inc006 = by_rule["INC-006"]
    assert inc006["source_sha256"] == (
        "42c32fef5107f89305faf55d4f7b84840bc9c4a1271b49bf521eda5b69e6543c"
    )
    assert inc006["primary_source_capture_status"] == (
        "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED"
    )
    assert inc006["source_capture_completeness"] == "KNOWN_GAP"
    assert len(inc006["source_capture_gaps"]) == 1
    gap = inc006["source_capture_gaps"][0]
    assert gap["source_id"] == "BD_BB_FEID_CIRCULAR_LETTER_06_2023"
    assert gap["url"] == (
        "https://www.bida.gov.bd/storage/app/media/pdf/Guideline2023.pdf"
    )
    assert gap["status"] == "DOWNLOAD_FAILED"
