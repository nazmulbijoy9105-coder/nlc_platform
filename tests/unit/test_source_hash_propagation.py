"""Source-hash propagation refreshes and clears every derived capture field."""

from scripts.propagate_source_hashes import (
    UNRESOLVED,
    _populate_authority_rule,
    _populate_workpack_rule,
)


CAPTURE_FIELDS = (
    "source_capture_sha256",
    "source_capture_status",
    "source_capture_source_id",
    "source_capture_url",
    "source_capture_bytes",
    "source_capture_content_type",
    "source_capture_retrieved_at_utc",
    "source_capture_artifact_path",
    "source_capture_workflow_id",
)


def _source(**overrides):
    record = {
        "sha256": "new-digest",
        "capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
        "url": "https://example.invalid/new-source.pdf",
        "bytes": 456,
        "content_type": "application/pdf",
        "retrieved_at_utc": "2026-12-19T00:00:00+00:00",
        "artifact_path": "artifacts/legal/new-source.pdf",
        "workflow_id": "capture-run-20261219",
    }
    record.update(overrides)
    return record


def test_authority_capture_metadata_is_refreshed_as_one_snapshot():
    authority = {
        "source_hash": "old-digest",
        "source_hash_source_id": "OLD-SOURCE",
        "source_hash_status": "OLD",
        "source_references": {
            "legacy_evidence_path": "docs/legacy.csv",
            **{field: "stale-value" for field in CAPTURE_FIELDS},
        },
        **{field: "stale-value" for field in CAPTURE_FIELDS},
    }

    _populate_authority_rule(authority, "NEW-SOURCE", _source())

    expected = {
        "source_capture_sha256": "new-digest",
        "source_capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
        "source_capture_source_id": "NEW-SOURCE",
        "source_capture_url": "https://example.invalid/new-source.pdf",
        "source_capture_bytes": 456,
        "source_capture_content_type": "application/pdf",
        "source_capture_retrieved_at_utc": "2026-12-19T00:00:00+00:00",
        "source_capture_artifact_path": "artifacts/legal/new-source.pdf",
        "source_capture_workflow_id": "capture-run-20261219",
    }
    for field, value in expected.items():
        assert authority[field] == value
        assert authority["source_references"][field] == value
    assert authority["source_hash"] == "new-digest"
    assert authority["source_hash_source_id"] == "NEW-SOURCE"
    assert authority["source_references"]["legacy_evidence_path"] == "docs/legacy.csv"


def test_authority_capture_metadata_is_cleared_when_mapping_is_removed():
    authority = {
        "source_hash": "old-digest",
        "source_hash_source_id": "OLD-SOURCE",
        "source_hash_status": "OLD",
        "source_references": {field: "stale-value" for field in CAPTURE_FIELDS},
        **{field: "stale-value" for field in CAPTURE_FIELDS},
    }

    _populate_authority_rule(authority, None, None)

    assert authority["source_hash"] is None
    assert authority["source_hash_source_id"] is None
    assert authority["source_hash_status"] == "SOURCE_NOT_ARCHIVED"
    for field in CAPTURE_FIELDS:
        assert field not in authority
        if field == "source_capture_sha256":
            assert authority["source_references"][field] is None
        elif field == "source_capture_status":
            assert authority["source_references"][field] == UNRESOLVED
        else:
            assert field not in authority["source_references"]


def test_workpack_capture_artifact_and_workflow_metadata_refresh_and_clear():
    rule = {
        "rule_id": "AGM-001",
        "source_validation": {
            "primary_source_url": "https://example.invalid/new-source.pdf",
            "source_capture_artifact_path": "stale-artifact",
            "source_capture_workflow_id": "stale-workflow",
        },
    }

    _populate_workpack_rule(rule, "NEW-SOURCE", _source())
    validation = rule["source_validation"]
    assert validation["source_capture_artifact_path"] == "artifacts/legal/new-source.pdf"
    assert validation["source_capture_workflow_id"] == "capture-run-20261219"

    _populate_workpack_rule(rule, None, None)
    assert "source_capture_artifact_path" not in validation
    assert "source_capture_workflow_id" not in validation
