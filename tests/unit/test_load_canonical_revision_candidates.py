import json

import pytest

import scripts.build_canonical_revision_candidates as exporter
from scripts.build_canonical_revision_candidates import build_candidate_manifest
import scripts.load_canonical_revision_candidates as loader
from scripts.load_canonical_revision_candidates import _load_manifest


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
