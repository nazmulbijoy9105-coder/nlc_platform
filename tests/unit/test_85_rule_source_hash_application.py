import hashlib
import json
import runpy
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tools/apply_85_rule_source_hashes.py"


def _write(path: Path, value: object) -> None:
    path.write_text(json.dumps(value), encoding="utf-8")


def test_partial_capture_is_persisted_and_stale_hashes_are_not_current(tmp_path, monkeypatch):
    captured_url = "https://issuer.example/act.pdf"
    artifact_path = "artifacts/NEW-SOURCE.pdf"
    artifact = tmp_path / artifact_path
    artifact.parent.mkdir()
    artifact.write_bytes(b"%PDF-1.7\nunit-test artifact\n")
    captured_digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    interval = {
        "located_primary_record_anchors": [],
        "rules": [
            {
                "rule_id": f"R-{index:03d}",
                "primary_instrument": {
                    "url": captured_url if index == 1 else f"https://issuer.example/{index}.pdf",
                    "artifact_sha256": "a" * 64,
                },
                "amendment_candidates": [],
            }
            for index in range(1, 86)
        ],
    }
    workpack = {
        "rules": [
            {
                "rule_id": f"R-{index:03d}",
                "statutory_chain": {
                    "primary_instrument": {
                        "url": captured_url if index == 1 else f"https://issuer.example/{index}.pdf"
                    }
                },
                "source_document_hash": "b" * 64,
                "source_validation": {
                    "primary_source_url": captured_url if index == 1 else f"https://issuer.example/{index}.pdf",
                    "source_capture_sha256": "b" * 64,
                },
            }
            for index in range(1, 86)
        ]
    }
    authority = {
        "legal_release_authorized": False,
        "scoring_release_authorized": False,
        "rules": [
            {
                "rule_id": row["rule_id"],
                "authority": {"source_validation": {
                    "primary_source_url": row["source_validation"]["primary_source_url"]
                }},
            }
            for row in workpack["rules"]
        ],
    }
    # An otherwise captured URL must not override a discrepancy or a hold.
    workpack["rules"][1]["source_validation"]["primary_source_url"] = captured_url
    interval["rules"][2]["primary_instrument"]["url"] = captured_url
    workpack["rules"][2]["source_validation"]["primary_source_url"] = captured_url
    authority["rules"][2]["authority"]["source_validation"]["primary_source_url"] = captured_url
    hash_register = {
        "canonical_rule_count": 85,
        "hash_coverage": "85/85",
        "current_rule_mapping_reconciliation": {"unmapped_rule_ids": ["R-003"]},
        "sources": [{
            "source_id": "OLD-SOURCE",
            "sha256": "b" * 64,
            "capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
        }],
        "related_sources": [],
        "rules": [[f"R-{index:03d}", "OLD-SOURCE"] for index in range(1, 86)],
        "limitations": [],
    }
    manifest = {
        "created_at_utc": "2026-12-11T12:00:00+00:00",
        "unique_recorded_source_urls": 85,
        "captured_source_urls": 1,
        "failed_or_rejected_source_urls": 84,
        "records": [{
            "url": captured_url,
            "title": "Synthetic issuer document",
            "source_id": "NEW-SOURCE",
            "status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
            "sha256": captured_digest,
            "bytes": artifact.stat().st_size,
            "content_type": "application/pdf",
            "retrieved_at_utc": "2026-12-11T12:00:00+00:00",
            "final_url": captured_url,
            "artifact_path": artifact_path,
            "source_roles": ["RULE_PRIMARY_INSTRUMENT"],
            "primary_rule_ids": ["R-001", "R-003"],
        }],
    }

    paths = {
        "manifest": tmp_path / "manifest.json",
        "interval": tmp_path / "interval.json",
        "workpack": tmp_path / "workpack.json",
        "authority": tmp_path / "authority.json",
        "hash": tmp_path / "hash.json",
        "out": tmp_path / "out",
    }
    for key, value in (
        ("manifest", manifest),
        ("interval", interval),
        ("workpack", workpack),
        ("authority", authority),
        ("hash", hash_register),
    ):
        _write(paths[key], value)

    monkeypatch.setattr(sys, "argv", [
        str(SCRIPT),
        "--manifest", str(paths["manifest"]),
        "--interval-register", str(paths["interval"]),
        "--workpack", str(paths["workpack"]),
        "--authority-register", str(paths["authority"]),
        "--hash-register", str(paths["hash"]),
        "--workflow-run-id", "12345",
        "--out", str(paths["out"]),
    ])
    with pytest.raises(SystemExit) as result:
        runpy.run_path(str(SCRIPT), run_name="__main__")
    assert result.value.code == 0

    report = json.loads((paths["out"] / "hash_application_report.json").read_text())
    updated_workpack = json.loads(
        (paths["out"] / "85_rule_source_and_evidence_workpack_v1.json").read_text()
    )
    updated_hashes = json.loads(
        (paths["out"] / "85_rule_source_hash_register_v1.json").read_text()
    )
    assert report["rules_with_primary_source_hash_count"] == 1
    assert report["rules_missing_primary_source_hash_count"] == 84
    assert report["primary_source_mapping_blockers"]["R-002"] == "PRIMARY_SOURCE_DECLARATIONS_DO_NOT_MATCH"
    assert report["primary_source_mapping_blockers"]["R-003"] == "SOURCE_MAPPING_REQUIRES_DOCUMENT_RECONCILIATION"
    assert updated_workpack["rules"][2]["source_validation"]["source_capture_sha256"] is None
    assert updated_workpack["rules"][0]["source_validation"]["source_capture_sha256"] == captured_digest
    assert updated_workpack["rules"][1]["source_validation"]["source_capture_sha256"] is None
    assert updated_workpack["rules"][1]["source_validation"]["historical_source_capture_sha256"] == "b" * 64
    assert updated_hashes["hash_coverage"] == "1/85"
    # Every canonical rule keeps a row; an unmapped rule is explicitly null.
    assert updated_hashes["rules"] == [["R-001", "NEW-SOURCE"]] + [
        [f"R-{index:03d}", None] for index in range(2, 86)
    ]
    # No stale digest may survive at any level, and the status is the
    # fail-closed value the workpack contract accepts.
    for row in updated_workpack["rules"][1:]:
        assert row["source_document_hash"] is None
        assert row["source_validation"]["source_capture_status"] == "SOURCE_NOT_ARCHIVED"
    assert updated_workpack["rules"][0]["source_document_hash"] == captured_digest
    assert len(updated_hashes["historical_rule_source_mappings"]) == 84
    assert updated_hashes["latest_capture"]["workflow_run_id"] == "12345"
    assert updated_hashes["latest_capture"]["status"] == "PRIMARY_SOURCE_HASH_CAPTURE_INCOMPLETE"


def test_hash_application_rejects_mutated_capture_bytes(tmp_path):
    records_by_url = runpy.run_path(str(SCRIPT))["records_by_url"]
    path = tmp_path / "artifacts" / "source.pdf"
    path.parent.mkdir()
    path.write_bytes(b"%PDF-1.7\none")
    manifest = {"records": [{
        "url": "https://issuer.example/source.pdf",
        "status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "bytes": path.stat().st_size,
        "artifact_path": "artifacts/source.pdf",
    }]}
    path.write_bytes(b"%PDF-1.7\ntwo")
    with pytest.raises(ValueError, match="Capture checksum mismatch"):
        records_by_url(manifest, tmp_path)


def test_acquisition_keeps_distinct_artifacts_and_rejects_non_pdf_responses():
    capture = runpy.run_path(str(ROOT / "tools/acquire_85_rule_source_artifacts.py"))
    first = "https://www.dpp.gov.bd/source-a.pdf"
    second = "https://www.dpp.gov.bd/source-b.pdf"
    assert capture["safe_filename"]("SOURCE", first) != capture["safe_filename"]("SOURCE", second)
    assert not capture["allowed_issuer_url"]("http://www.dpp.gov.bd/source-a.pdf")
    assert not capture["allowed_issuer_url"]("https://www.dpp.gov.bd.example.invalid/source-a.pdf")
    assert capture["response_rejection"](b"<html>Error</html>", first, first, "text/html") == "REJECTED_NON_PDF_RESPONSE"
    assert capture["response_rejection"](b"", first, first, "application/pdf") == "REJECTED_EMPTY_RESPONSE"
    assert capture["response_rejection"](b"%PDF-1.7\n", first, first, "application/pdf") is None
