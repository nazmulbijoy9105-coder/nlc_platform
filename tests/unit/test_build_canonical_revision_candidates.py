from dataclasses import dataclass

import pytest

import scripts.build_canonical_revision_candidates as exporter
from app.rule_engine.canonical_identity import canonical_definition_hash
from scripts.build_canonical_revision_candidates import (
    SOURCE_NAMESPACE,
    build_candidate_manifest,
)


@dataclass(frozen=True)
class CandidateRule:
    rule_id: str
    law: str
    provision_status: str = "RECONCILE"


def _pin_git(monkeypatch, commit, blob):
    def fake_git(*args):
        if args == ("rev-parse", f"{commit}:{exporter.SOURCE_PATH}"):
            return blob
        if args == ("hash-object", exporter.SOURCE_PATH):
            return blob
        if args == ("rev-parse", "HEAD"):
            return commit
        if args == ("status", "--porcelain", "--", exporter.SOURCE_PATH):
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
    candidate = manifest["candidates"][0]
    assert candidate["source_namespace"] == SOURCE_NAMESPACE
    assert candidate["historical_rule_id"] == "AGM-001"
    assert candidate["canonical_rule_id"] is None
    assert candidate["proposed_effective_from"] is None
    assert candidate["proposed_effective_to"] is None
    assert candidate["legal_source_ref"] is None
    assert candidate["legal_source_sha256"] is None
    assert candidate["definition_canonical_text"]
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
