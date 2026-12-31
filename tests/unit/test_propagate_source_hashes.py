from scripts.propagate_source_hashes import (
    UNRESOLVED,
    _populate_authority_rule,
    _populate_workpack_rule,
)


def test_unresolved_workpack_source_clears_all_capture_and_url_metadata():
    rule = {
        "source_document_hash": "a" * 64,
        "source_hash_source_id": "source-old",
        "source_hash_status": "CAPTURED",
        "source_validation": {
            "source_capture_sha256": "a" * 64,
            "source_capture_url": "https://old.example/source",
            "source_capture_bytes": 123,
            "source_capture_content_type": "application/pdf",
            "source_capture_retrieved_at_utc": "2026-01-01T00:00:00Z",
            "source_capture_source_id": "source-old",
            "source_capture_status": "CAPTURED",
            "source_url_mismatch": True,
            "source_url_declared": "https://declared.example/source",
            "source_url_captured": "https://old.example/source",
        },
    }

    assert _populate_workpack_rule(rule, None, None) == "unresolved"

    assert rule["source_document_hash"] is None
    assert rule["source_hash_source_id"] is None
    assert rule["source_hash_status"] == UNRESOLVED
    validation = rule["source_validation"]
    assert validation["source_capture_status"] == UNRESOLVED
    assert validation["source_url_mismatch"] is False
    for key in (
        "source_capture_sha256",
        "source_capture_url",
        "source_capture_bytes",
        "source_capture_content_type",
        "source_capture_retrieved_at_utc",
        "source_capture_source_id",
        "source_url_declared",
        "source_url_captured",
    ):
        assert key not in validation


def test_corrected_source_url_removes_old_mismatch_details():
    rule = {
        "source_validation": {
            "primary_source_url": "https://official.example/act.pdf",
            "source_url_mismatch": True,
            "source_url_declared": "https://official.example/act.pdf",
            "source_url_captured": "https://old.example/act.pdf",
        }
    }
    source = {
        "sha256": "b" * 64,
        "capture_status": "CAPTURED",
        "url": "https://official.example/act.pdf",
        "bytes": 10,
        "content_type": "application/pdf",
        "retrieved_at_utc": "2026-12-14T00:00:00Z",
    }

    assert _populate_workpack_rule(rule, "source-new", source) == "joined"
    validation = rule["source_validation"]
    assert validation["source_url_mismatch"] is False
    assert "source_url_declared" not in validation
    assert "source_url_captured" not in validation


def test_unresolved_authority_source_clears_nested_mirrors():
    authority_rule = {
        "source_hash": "c" * 64,
        "source_hash_source_id": "source-old",
        "source_hash_status": "CAPTURED",
        "source_references": {
            "source_capture_sha256": "c" * 64,
            "source_capture_url": "https://old.example/source",
            "source_capture_bytes": 12,
            "source_capture_content_type": "application/pdf",
            "source_capture_retrieved_at_utc": "2026-01-01T00:00:00Z",
            "source_capture_source_id": "source-old",
            "source_capture_status": "CAPTURED",
        },
    }

    _populate_authority_rule(authority_rule, None, None)

    assert authority_rule["source_hash"] is None
    assert authority_rule["source_hash_source_id"] is None
    assert authority_rule["source_hash_status"] == UNRESOLVED
    nested = authority_rule["source_references"]
    assert nested["source_capture_status"] == UNRESOLVED
    for key in (
        "source_capture_sha256",
        "source_capture_url",
        "source_capture_bytes",
        "source_capture_content_type",
        "source_capture_retrieved_at_utc",
        "source_capture_source_id",
    ):
        assert key not in nested
<<<<<<< HEAD
=======



def test_captured_bytes_propagate_without_promoting_legal_authentication():
    rule = {
        "source_validation": {
            "legal_authentication_status": "NOT_AUTHENTICATED",
            "legal_review_status": "PENDING",
            "operative_interval_status": "UNRESOLVED",
        }
    }
    source = {
        "sha256": "d" * 64,
        "capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
        "url": "https://official.example/act.pdf",
        "bytes": 256,
        "content_type": "application/pdf",
        "retrieved_at_utc": "2026-12-18T00:00:00Z",
    }

    assert _populate_workpack_rule(rule, "source-1", source) == "joined"

    validation = rule["source_validation"]
    assert validation["source_capture_sha256"] == "d" * 64
    assert validation["source_capture_status"] == "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED"
    assert validation["legal_authentication_status"] == "NOT_AUTHENTICATED"
    assert validation["legal_review_status"] == "PENDING"
    assert validation["operative_interval_status"] == "UNRESOLVED"


def test_unverified_or_invalid_digest_is_not_a_captured_source():
    from scripts.propagate_source_hashes import _source_index

    register = {
        "sources": [
            {
                "source_id": "failed-download",
                "sha256": "e" * 64,
                "capture_status": "DOWNLOAD_FAILED",
            },
            {
                "source_id": "malformed-digest",
                "sha256": "not-a-sha256",
                "capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
            },
        ]
    }

    assert _source_index(register) == {}
>>>>>>> origin/main
