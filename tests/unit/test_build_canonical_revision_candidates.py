import sys
from dataclasses import dataclass

import pytest

import scripts.build_canonical_revision_candidates as exporter
from app.rule_engine.canonical_identity import canonical_definition_hash
from scripts.build_canonical_revision_candidates import (
    SOURCE_NAMESPACE,
    _build_candidate_manifest_for_registry as build_candidate_manifest,
)


@dataclass(frozen=True)
class CandidateRule:
    rule_id: str
    law: str
    provision_status: str = "RECONCILE"


def _pin_git(monkeypatch, commit, blob):
    def fake_git(*args):
        if args == ("rev-parse", "HEAD"):
            return commit
        if len(args) == 2 and args[0] == "rev-parse" and args[1].startswith(f"{commit}:"):
            return blob
        if len(args) == 2 and args[0] == "hash-object" and args[1] in exporter.SOURCE_DEPENDENCY_PATHS:
            return blob
        if len(args) == 4 and args[:2] == ("status", "--porcelain") and args[2] == "--" and args[3] in exporter.SOURCE_DEPENDENCY_PATHS:
            return ""
        raise AssertionError(f"Unexpected git invocation: {args!r}")
    monkeypatch.setattr(exporter, "_git", fake_git)


def test_candidate_manifest_preserves_source_without_inventing_identity_or_dates(monkeypatch):
    _pin_git(monkeypatch, "a" * 40, "b" * 40)
    manifest = build_candidate_manifest(
        {
            "AGM-001": CandidateRule(
                rule_id="AGM-001",
                law="Companies Act 1994, section 81(1)",
            )
        },
        commit_sha="a" * 40,
        source_blob_sha="b" * 40,
    )
    assert manifest["candidate_count"] == 1
    assert set(manifest["source_blobs"]) == set(exporter.SOURCE_DEPENDENCY_PATHS)
    candidate = manifest["candidates"][0]
    assert candidate["source_namespace"] == SOURCE_NAMESPACE
    assert candidate["historical_rule_id"] == "AGM-001"
    assert candidate["canonical_rule_id"] is None
    assert candidate["proposed_effective_from"] is None
    assert candidate["proposed_effective_to"] is None
    assert candidate["legal_source_ref"] is None
    assert candidate["legal_source_sha256"] is None
    assert candidate["definition_canonical_text"]
    assert candidate["evidence_json"]["source_blob_sha"] == manifest["source_blob_sha"]
    assert candidate["evidence_json"]["source_blobs"] == manifest["source_blobs"]
    assert candidate["evidence_json"]["legal_effect"] == "NONE"
    assert candidate["evidence_json"]["score_eligibility"] is False


def test_candidate_manifest_is_sorted_and_hashes_each_definition(monkeypatch):
    _pin_git(monkeypatch, "c" * 40, "d" * 40)
    manifest = build_candidate_manifest(
        {
            "B": CandidateRule(rule_id="B", law="candidate"),
            "A": CandidateRule(rule_id="A", law="candidate"),
        },
        commit_sha="c" * 40,
        source_blob_sha="d" * 40,
    )
    assert [row["historical_rule_id"] for row in manifest["candidates"]] == ["A", "B"]
    assert len({row["definition_sha256"] for row in manifest["candidates"]}) == 2
    assert build_candidate_manifest(
        {
            "B": CandidateRule(rule_id="B", law="candidate"),
            "A": CandidateRule(rule_id="A", law="candidate"),
        },
        commit_sha="c" * 40,
        source_blob_sha="d" * 40,
    ) == manifest
    assert all(
        row["definition_sha256"] == canonical_definition_hash(row["definition_json"])
        for row in manifest["candidates"]
    )


def test_candidate_manifest_rejects_historical_commit_with_current_registry(monkeypatch):
    head = "a" * 40

    def fake_git(*args):
        if args == ("rev-parse", "HEAD"):
            return head
        raise AssertionError(f"Unexpected git invocation: {args!r}")

    monkeypatch.setattr(exporter, "_git", fake_git)
    with pytest.raises(ValueError, match="current checkout HEAD"):
        build_candidate_manifest(
            {"A": CandidateRule(rule_id="A", law="candidate")},
            commit_sha="b" * 40,
            source_blob_sha="c" * 40,
        )


def test_candidate_manifest_rejects_blob_from_another_commit(monkeypatch):
    _pin_git(monkeypatch, "e" * 40, "f" * 40)
    with pytest.raises(ValueError, match="does not belong"):
        build_candidate_manifest(
            {"A": CandidateRule(rule_id="A", law="candidate")},
            commit_sha="e" * 40,
            source_blob_sha="a" * 40,
        )


def test_candidate_manifest_rejects_registry_key_mismatch(monkeypatch):
    _pin_git(monkeypatch, "1" * 40, "2" * 40)
    with pytest.raises(ValueError, match="registry key and definition ID differ"):
        build_candidate_manifest(
            {"A": CandidateRule(rule_id="B", law="candidate")},
            commit_sha="1" * 40,
            source_blob_sha="2" * 40,
        )


@pytest.mark.parametrize(
    "dirty_path",
    [
        "app/rule_engine/canonical_identity.py",
        "scripts/build_canonical_revision_candidates.py",
    ],
)
def test_candidate_manifest_rejects_dirty_definition_dependency(monkeypatch, dirty_path):
    commit = "9" * 40
    blob = "8" * 40

    def fake_git(*args):
        if args == ("rev-parse", "HEAD"):
            return commit
        if len(args) == 2 and args[0] == "rev-parse" and args[1].startswith(f"{commit}:"):
            return blob
        if len(args) == 2 and args[0] == "hash-object":
            return "7" * 40 if args[1] == dirty_path else blob
        if len(args) == 4 and args[:2] == ("status", "--porcelain") and args[2] == "--":
            return " M " + dirty_path if args[3] == dirty_path else ""
        raise AssertionError(f"Unexpected git invocation: {args!r}")

    monkeypatch.setattr(exporter, "_git", fake_git)
    with pytest.raises(RuntimeError, match=dirty_path):
        build_candidate_manifest(
            {"A": CandidateRule(rule_id="A", law="candidate")},
            commit_sha=commit,
            source_blob_sha=blob,
        )


@pytest.mark.parametrize("bad_commit", ["a" * 39, "g" * 40])
def test_candidate_manifest_rejects_malformed_commit_sha(monkeypatch, bad_commit):
    _pin_git(monkeypatch, "a" * 40, "b" * 40)
    with pytest.raises(ValueError, match="full 40-character Git SHA"):
        build_candidate_manifest(
            {"A": CandidateRule(rule_id="A", law="candidate")},
            commit_sha=bad_commit,
        )


def test_candidate_manifest_rejects_malformed_source_blob_sha(monkeypatch):
    _pin_git(monkeypatch, "c" * 40, "d" * 40)
    with pytest.raises(ValueError, match="full 40-character Git blob SHA"):
        build_candidate_manifest(
            {"A": CandidateRule(rule_id="A", law="candidate")},
            commit_sha="c" * 40,
            source_blob_sha="z" * 40,
        )


@pytest.mark.parametrize("failure_kind", ["dirty_worktree", "working_blob_mismatch"])
def test_candidate_manifest_checks_dirty_and_working_blob_independently(
    monkeypatch, failure_kind
):
    commit = "5" * 40
    blob = "6" * 40
    target = exporter.SOURCE_DEPENDENCY_PATHS[0]

    def fake_git(*args):
        if args == ("rev-parse", "HEAD"):
            return commit
        if len(args) == 2 and args[0] == "rev-parse" and args[1].startswith(f"{commit}:"):
            return blob
        if args == ("hash-object", target):
            return "7" * 40 if failure_kind == "working_blob_mismatch" else blob
        if len(args) == 2 and args[0] == "hash-object":
            return blob
        if len(args) == 4 and args[:2] == ("status", "--porcelain"):
            return " M " + target if failure_kind == "dirty_worktree" and args[3] == target else ""
        raise AssertionError(f"Unexpected git invocation: {args!r}")

    monkeypatch.setattr(exporter, "_git", fake_git)
    with pytest.raises(RuntimeError, match=target):
        build_candidate_manifest(
            {"A": CandidateRule(rule_id="A", law="candidate")},
            commit_sha=commit,
            source_blob_sha=blob,
        )


def test_main_rejects_candidate_manifest_with_non_85_count(monkeypatch, tmp_path):
    output = tmp_path / "candidates.json"
    monkeypatch.setattr(exporter, "build_candidate_manifest", lambda: {"candidate_count": 84})
    monkeypatch.setattr(sys, "argv", ["build_canonical_revision_candidates.py", "--output", str(output)])
    with pytest.raises(RuntimeError, match="exactly 85"):
        exporter.main()


def test_public_candidate_exporter_does_not_accept_registry_override():
    with pytest.raises(TypeError, match="unexpected keyword argument"):
        exporter.build_candidate_manifest(registry={"FAKE-001": CandidateRule(
            rule_id="FAKE-001", law="uncommitted"
        )})
