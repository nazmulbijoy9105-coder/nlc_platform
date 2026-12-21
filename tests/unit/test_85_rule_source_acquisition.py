from __future__ import annotations

import hashlib
import urllib.error
from pathlib import Path
from types import SimpleNamespace

from tools.acquire_85_rule_source_artifacts import (
    acquire,
    fallback_urls,
    source_candidates,
)


def test_official_host_fallbacks_remain_https_and_allowlisted() -> None:
    urls = fallback_urls("https://bdlaws.minlaw.gov.bd/act-print-788.html")
    assert urls == [
        "https://www.bdlaws.minlaw.gov.bd/act-print-788.html",
        "https://old.bdlaws.minlaw.gov.bd/act-print-788.html",
    ]
    assert all(url.startswith("https://") for url in urls)


def test_source_inventory_preserves_existing_capture_identity() -> None:
    register = {
        "located_primary_record_anchors": [{
            "source_id": "SRC-COMPANIES-ACT",
            "instrument": "Companies Act 1994",
            "gazette_pdf_url": "https://dpp.gov.bd/companies-act-1994.pdf",
        }],
        "rules": [{
            "rule_id": "ACC-001",
            "primary_instrument": {
                "title": "Companies Act 1994",
                "url": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
                "artifact_source_id": "SRC-COMPANIES-ACT",
            },
            "amendment_candidates": [],
        }],
    }
    candidates = source_candidates(register)
    companies = next(
        item for item in candidates
        if item["url"] == "https://bdlaws.minlaw.gov.bd/act-print-788.html"
    )
    assert companies["source_id"] == "SRC-COMPANIES-ACT"
    assert companies["rule_ids"] == ["ACC-001"]


def test_failed_primary_url_uses_official_host_alias_without_disabling_tls(
    tmp_path: Path, monkeypatch
) -> None:
    import tools.acquire_85_rule_source_artifacts as module

    class Response:
        status = 200
        headers = {"Content-Type": "application/pdf", "Content-Length": "4"}
        fp = None

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def geturl(self):
            return "https://www.bdlaws.minlaw.gov.bd/act-print-788.html"

        def read(self, _limit):
            return b"PDF!"

    attempted = []

    def fake_urlopen(request, **_kwargs):
        attempted.append(request.full_url)
        if request.full_url == "https://bdlaws.minlaw.gov.bd/act-print-788.html":
            raise urllib.error.URLError("simulated primary-host timeout")
        return Response()

    monkeypatch.setattr(module.urllib.request, "urlopen", fake_urlopen)
    result = acquire({
        "url": "https://bdlaws.minlaw.gov.bd/act-print-788.html",
        "source_id": "SRC-COMPANIES-ACT",
        "title": "Companies Act 1994",
        "rule_ids": ["ACC-001"],
        "source_roles": ["RULE_PRIMARY_INSTRUMENT"],
        "metadata": [],
    }, tmp_path, max_attempts=1)

    assert result["status"] == "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED"
    assert result["fallback_used"] is True
    assert result["attempted_urls"] == attempted
    assert len(attempted) == 2
    assert result["sha256"] == hashlib.sha256(b"PDF!").hexdigest()
    assert result["final_url"].startswith("https://www.bdlaws.minlaw.gov.bd/")
    assert (tmp_path / result["artifact_path"]).read_bytes() == b"PDF!"
