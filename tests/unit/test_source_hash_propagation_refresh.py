from scripts.propagate_source_hashes import (
    UNRESOLVED,
    _populate_authority_rule,
    _populate_workpack_rule,
)


def test_workpack_source_metadata_refreshes_changed_capture_and_clears_stale_mismatch():
    rule = {
        "rule_id": "AGM-001",
        "source_document_hash": "a" * 64,
        "source_hash_source_id": "old-source",
        "source_hash_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
        "source_validation": {
            "primary_source_url": "https://example.test/current",
            "source_capture_sha256": "a" * 64,
            "source_capture_source_id": "old-source",
            "source_capture_url": "https://example.test/old",
            "source_capture_bytes": 12,
            "source_capture_content_type": "text/html",
            "source_capture_retrieved_at_utc": "2026-01-01T00:00:00Z",
            "source_url_mismatch": True,
            "source_url_declared": "https://example.test/current",
            "source_url_captured": "https://example.test/old",
        },
    }
    current = {
        "sha256": "b" * 64,
        "capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
        "url": "https://example.test/current",
        "bytes": 24,
        "content_type": "application/pdf",
        "retrieved_at_utc": "2026-12-19T00:00:00Z",
    }

    outcome = _populate_workpack_rule(rule, "current-source", current)

    assert outcome == "joined"
    assert rule["source_document_hash"] == "b" * 64
    assert rule["source_hash_source_id"] == "current-source"
    assert rule["source_validation"]["source_capture_sha256"] == "b" * 64
    assert rule["source_validation"]["source_capture_bytes"] == 24
    assert rule["source_validation"]["source_capture_content_type"] == "application/pdf"
    assert rule["source_validation"]["source_url_mismatch"] is False
    assert "source_url_declared" not in rule["source_validation"]
    assert "source_url_captured" not in rule["source_validation"]


def test_missing_mapping_clears_every_derived_workpack_capture_field():
    rule = {
        "rule_id": "INC-006",
        "source_document_hash": "a" * 64,
        "source_hash_source_id": "removed-source",
        "source_hash_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
        "source_validation": {
            "source_capture_sha256": "a" * 64,
            "source_capture_source_id": "removed-source",
            "source_capture_url": "https://example.test/removed",
            "source_capture_bytes": 10,
            "source_capture_content_type": "text/html",
            "source_capture_retrieved_at_utc": "2026-01-01T00:00:00Z",
            "source_url_mismatch": True,
            "source_url_declared": "https://example.test/current",
            "source_url_captured": "https://example.test/removed",
        },
    }

    outcome = _populate_workpack_rule(rule, None, None)

    assert outcome == "unresolved"
    assert rule["source_document_hash"] is None
    assert rule["source_hash_source_id"] is None
    assert rule["source_hash_status"] == UNRESOLVED
    assert rule["source_validation"]["source_capture_sha256"] is None
    assert rule["source_validation"]["source_capture_status"] == UNRESOLVED
    assert rule["source_validation"]["source_url_mismatch"] is False
    for key in (
        "source_capture_url", "source_capture_bytes",
        "source_capture_content_type", "source_capture_retrieved_at_utc",
        "source_url_declared", "source_url_captured",
    ):
        assert key not in rule["source_validation"]


def test_authority_source_reference_refreshes_and_clears_stale_metadata():
    authority = {
        "source_hash": "a" * 64,
        "source_hash_source_id": "old-source",
        "source_hash_status": "OLD",
        "source_references": {
            "source_capture_sha256": "a" * 64,
            "source_capture_status": "OLD",
            "source_capture_source_id": "old-source",
        },
    }
    _populate_authority_rule(authority, None, None)
    assert authority["source_hash"] is None
    assert authority["source_hash_source_id"] is None
    assert authority["source_hash_status"] == UNRESOLVED
    assert authority["source_references"] == {
        "source_capture_sha256": None,
        "source_capture_status": UNRESOLVED,
    }
