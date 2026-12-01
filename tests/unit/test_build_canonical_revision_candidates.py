from scripts.build_canonical_revision_candidates import (
    SOURCE_NAMESPACE,
    build_candidate_manifest,
)


def test_candidate_manifest_preserves_source_without_inventing_identity_or_dates():
    manifest = build_candidate_manifest(
        {
            "AGM-001": type("Rule", (), {
                "rule_id": "AGM-001",
                "law": "Companies Act 1994, section 81(1)",
                "provision_status": "RECONCILE",
            })()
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
    assert candidate["evidence_json"]["legal_effect"] == "NONE"
    assert candidate["evidence_json"]["score_eligibility"] is False


def test_candidate_manifest_is_sorted_and_hashes_each_definition():
    first = type("Rule", (), {"rule_id": "B", "law": "candidate"})()
    second = type("Rule", (), {"rule_id": "A", "law": "candidate"})()
    manifest = build_candidate_manifest(
        {"B": first, "A": second},
        commit_sha="c" * 40,
        source_blob_sha="d" * 40,
    )
    assert [row["historical_rule_id"] for row in manifest["candidates"]] == ["A", "B"]
    assert all(len(row["definition_sha256"]) == 64 for row in manifest["candidates"])
