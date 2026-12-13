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
        "rules": [],
    }
    hash_register = {
        "canonical_rule_count": 85,
        "hash_coverage": "85/85",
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
            "sha256": "c" * 64,
            "bytes": 123,
            "content_type": "application/pdf",
            "retrieved_at_utc": "2026-12-11T12:00:00+00:00",
            "final_url": captured_url,
            "artifact_path": "artifacts/NEW-SOURCE.pdf",
            "source_roles": ["RULE_PRIMARY_INSTRUMENT"],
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
    assert updated_workpack["rules"][0]["source_validation"]["source_capture_sha256"] == "c" * 64
    assert updated_workpack["rules"][1]["source_validation"]["source_capture_sha256"] is None
    assert updated_workpack["rules"][1]["source_validation"]["historical_source_capture_sha256"] == "b" * 64
    assert updated_hashes["hash_coverage"] == "1/85"
    assert updated_hashes["rules"] == [["R-001", "NEW-SOURCE"]]
    assert len(updated_hashes["historical_rule_source_mappings"]) == 84
    assert updated_hashes["latest_capture"]["workflow_run_id"] == "12345"
    assert updated_hashes["latest_capture"]["status"] == "PRIMARY_SOURCE_HASH_CAPTURE_INCOMPLETE"
