from pathlib import Path
import json

import pytest

import scripts.build_canonical_revision_candidates as exporter
from scripts.build_canonical_revision_candidates import build_candidate_manifest
import scripts.load_canonical_revision_candidates as loader
from app.rule_engine.canonical_identity import canonical_definition_hash, canonical_definition_json
from scripts.load_canonical_revision_candidates import (
    _assert_isolated_target, _assert_stored_candidate_matches, _load_manifest,
)


def _pin_git(monkeypatch, commit, blob):
    def fake_git(*args):
        if args == ("rev-parse", f"{commit}:{exporter.SOURCE_PATH}"):
            return blob
        if args == ("rev-parse", "HEAD"):
            return commit
        if args == ("hash-object", exporter.SOURCE_PATH):
            return blob
        if args == ("status", "--porcelain", "--", exporter.SOURCE_PATH):
            return ""
        raise AssertionError(f"Unexpected git invocation: {args!r}")

    monkeypatch.setattr(exporter, "_git", fake_git)


def _pin_loader_git(monkeypatch, commit, blob):
    def fake_git(*args):
        if args == ("rev-parse", "HEAD"):
            return commit
        if args == ("rev-parse", f"{commit}:{loader.SOURCE_PATH}"):
            return blob
        raise AssertionError(f"Unexpected loader git invocation: {args!r}")

    monkeypatch.setattr(loader, "_git", fake_git)


def test_loader_accepts_exact_pinned_85_rule_manifest(monkeypatch, tmp_path):
    _pin_git(monkeypatch, "a" * 40, "b" * 40)
    _pin_loader_git(monkeypatch, "a" * 40, "b" * 40)
    manifest = build_candidate_manifest()
    path = tmp_path / "candidates.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")

    loaded = _load_manifest(path)

    assert loaded["candidate_count"] == 85
    assert len(loaded["candidates"]) == 85


def test_loader_rejects_manifest_with_missing_candidate(monkeypatch, tmp_path):
    _pin_git(monkeypatch, "a" * 40, "b" * 40)
    _pin_loader_git(monkeypatch, "a" * 40, "b" * 40)
    manifest = build_candidate_manifest()
    manifest["candidates"].pop()
    path = tmp_path / "candidates.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(RuntimeError, match="exactly 85"):
        _load_manifest(path)


def test_loader_rejects_candidate_with_invented_legal_date(monkeypatch, tmp_path):
    _pin_git(monkeypatch, "a" * 40, "b" * 40)
    _pin_loader_git(monkeypatch, "a" * 40, "b" * 40)
    manifest = build_candidate_manifest()
    manifest["candidates"][0]["proposed_effective_from"] = "1994-09-12"
    path = tmp_path / "candidates.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(RuntimeError, match="unauthorised legal/evaluator field"):
        _load_manifest(path)


def test_loader_rejects_candidate_with_tampered_definition_digest(monkeypatch, tmp_path):
    _pin_git(monkeypatch, "a" * 40, "b" * 40)
    _pin_loader_git(monkeypatch, "a" * 40, "b" * 40)
    manifest = build_candidate_manifest()
    manifest["candidates"][0]["definition_sha256"] = "0" * 64
    path = tmp_path / "candidates.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(RuntimeError, match="definition SHA-256 mismatch"):
        _load_manifest(path)

def test_loader_rejects_rehashed_definition_that_differs_from_pinned_registry(monkeypatch, tmp_path):
    _pin_git(monkeypatch, "a" * 40, "b" * 40)
    _pin_loader_git(monkeypatch, "a" * 40, "b" * 40)
    manifest = build_candidate_manifest()
    row = manifest["candidates"][0]
    row["definition_json"]["tampered_extension"] = "not in registry"
    row["definition_canonical_text"] = canonical_definition_json(row["definition_json"])
    row["definition_sha256"] = canonical_definition_hash(row["definition_json"])
    path = tmp_path / "candidates.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(RuntimeError, match="does not match the pinned canonical registry"):
        _load_manifest(path)


def test_loader_rejects_production_branch_even_when_environment_claims_isolated():
    identity = {"session_user": "nlc_migration_user", "current_user": "nlc_migration_user", "database": "neondb", "project_id": loader.PROJECT_ID, "branch_id": loader.PRODUCTION_BRANCH_ID}
    with pytest.raises(RuntimeError, match="pinned production Neon branch"):
        _assert_isolated_target(identity, loader.PRODUCTION_BRANCH_ID)


def test_loader_requires_exact_non_production_branch_identity():
    identity = {"session_user": "nlc_migration_user", "current_user": "nlc_migration_user", "database": "neondb", "project_id": loader.PROJECT_ID, "branch_id": "br-actual-target"}
    _assert_isolated_target(identity, "br-actual-target")
    with pytest.raises(RuntimeError, match="does not match"):
        _assert_isolated_target(identity, "br-other-target")


def test_stored_candidate_verification_rejects_legal_fields_and_unpinned_payload():
    candidate = build_candidate_manifest()["candidates"][0]
    source_key = "git:" + "a" * 40 + ":" + "b" * 40
    stored = {"jurisdiction": candidate["jurisdiction"], "source_namespace": candidate["source_namespace"], "historical_rule_id": candidate["historical_rule_id"], "source_revision_key": source_key, "canonical_rule_id": None, "candidate_revision_number": None, "proposed_effective_from": None, "proposed_effective_to": None, "legal_source_ref": None, "legal_source_sha256": None, "definition_json": json.dumps(candidate["definition_json"]), "definition_canonical_text": candidate["definition_canonical_text"], "definition_sha256": candidate["definition_sha256"], "evaluator_name": None, "evaluator_version": None, "evaluator_artifact_sha256": None, "candidate_status": "SOURCE_CANDIDATE", "review_notes": candidate["review_notes"], "evidence_json": json.dumps(candidate["evidence_json"]), "candidate_sequence": 1, "created_by": "canonical-candidate-loader"}
    _assert_stored_candidate_matches(stored, candidate, source_key)
    stored["legal_source_ref"] = "invented://source"
    with pytest.raises(RuntimeError, match="legal_source_ref"):
        _assert_stored_candidate_matches(stored, candidate, source_key)



def test_loader_rejects_manifest_with_different_checked_out_commit(monkeypatch, tmp_path):
    _pin_git(monkeypatch, "a" * 40, "b" * 40)
    _pin_loader_git(monkeypatch, "c" * 40, "b" * 40)
    manifest = build_candidate_manifest()
    path = tmp_path / "candidates.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(RuntimeError, match="current checked-out HEAD"):
        _load_manifest(path)


def test_loader_rejects_manifest_with_different_committed_source_blob(monkeypatch, tmp_path):
    _pin_git(monkeypatch, "a" * 40, "b" * 40)
    _pin_loader_git(monkeypatch, "a" * 40, "c" * 40)
    manifest = build_candidate_manifest()
    path = tmp_path / "candidates.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(RuntimeError, match="source blob does not match"):
        _load_manifest(path)


def test_loader_selects_candidate_primary_key_for_append_only_guard_probes():
    source = Path(__file__).resolve().parents[2] / "scripts" / "load_canonical_revision_candidates.py"
    content = source.read_text(encoding="utf-8")
    assert "SELECT id, jurisdiction, source_namespace, historical_rule_id" in content
    assert "_verify_append_only_guards(connection, stored[0][\"id\"])" in content
