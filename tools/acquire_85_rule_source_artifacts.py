#!/usr/bin/env python3
"""Acquire every currently recorded 85-rule issuer/source candidate.

This captures exact response bytes and hashes them. It does not authenticate an
instrument, prove that a URL is the original Gazette, or determine legal effect.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
import urllib.error
import urllib.request
import ssl
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

ALLOWED_HOSTS = {
    "dpp.gov.bd", "www.dpp.gov.bd", "bdlaws.minlaw.gov.bd",
    "www.bdlaws.minlaw.gov.bd", "old.bdlaws.minlaw.gov.bd",
    "bsec.gov.bd", "www.bsec.gov.bd", "sec.gov.bd", "www.sec.gov.bd",
    "bb.org.bd", "www.bb.org.bd", "bangladesh-bank.org",
    "www.bangladesh-bank.org", "nbr.gov.bd", "www.nbr.gov.bd",
    "bida.gov.bd", "www.bida.gov.bd", "scs.ssd.gov.bd",
}
MAX_BYTES = 50 * 1024 * 1024
TIMEOUT_SECONDS = 30
URL_FIELDS = (
    "gazette_pdf_url", "gazette_artifact_url", "official_document_url",
    "official_text_url", "primary_source_url", "source_url", "url",
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def source_candidates(register: dict) -> list[dict]:
    by_url: dict[str, dict] = {}

    def add(obj: object, rule_id: str | None, role: str) -> None:
        if not isinstance(obj, dict):
            return
        title = obj.get("title") or obj.get("instrument_title") or obj.get("instrument") or "Untitled source"
        for field in URL_FIELDS:
            url = obj.get(field)
            if not isinstance(url, str) or not url.startswith("https://"):
                continue
            item = by_url.setdefault(url, {
                "url": url, "title": title, "source_id": (
                    obj.get("source_id") or obj.get("primary_record_id")
                    or "SRC-" + hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]
                ),
                "source_roles": [], "rule_ids": [], "metadata": [],
            })
            if role not in item["source_roles"]:
                item["source_roles"].append(role)
            if rule_id and rule_id not in item["rule_ids"]:
                item["rule_ids"].append(rule_id)
            meta = {k: obj[k] for k in (
                "publication_date", "claimed_effective_from", "claimed_effective_to",
                "commencement_or_effect_note", "amended_provisions",
                "amendment_clause_reference", "issuer", "instrument_type",
            ) if k in obj}
            if meta and meta not in item["metadata"]:
                item["metadata"].append(meta)

    for anchor in register.get("located_primary_record_anchors", []):
        add(anchor, None, "LOCATED_PRIMARY_RECORD_ANCHOR")
    for row in register.get("rules", []):
        rid = row.get("rule_id")
        add(row.get("primary_instrument"), rid, "RULE_PRIMARY_INSTRUMENT")
        add(row.get("commencement_instrument"), rid, "RULE_COMMENCEMENT_INSTRUMENT")
        for event in row.get("amendment_candidates", []):
            add(event, rid, "RULE_AMENDMENT_CANDIDATE")
    for candidate in register.get("unresolved_instrument_candidates", []):
        add(candidate, None, "UNRESOLVED_INSTRUMENT_CANDIDATE")
    return sorted(by_url.values(), key=lambda x: x["url"])


def safe_filename(source_id: str, url: str) -> str:
    suffix = Path(urlparse(url).path).suffix.lower()
    if suffix not in {".pdf", ".html", ".htm", ".doc", ".docx", ".zip"}:
        suffix = ".bin"
    clean = re.sub(r"[^A-Za-z0-9_.-]+", "_", source_id)[:90]
    return clean + suffix


def acquire(item: dict, out: Path) -> dict:
    url = item["url"]
    host = (urlparse(url).hostname or "").lower()
    if urlparse(url).scheme != "https" or host not in ALLOWED_HOSTS:
        return {**item, "status": "REJECTED_NON_ALLOWLISTED_ISSUER_HOST"}
    headers = {"User-Agent": "NLC-85-Rule-Source-Acquisition/1.0"}
    last_error = None
    for attempt in range(1, 4):
        try:
            request = urllib.request.Request(url, headers=headers)
            retrieved = datetime.now(timezone.utc).isoformat()
            if attempt == 1:
                context = ssl.create_default_context()
            else:
                # Some official issuer hosts reject the runner's default TLS
                # negotiation. Retry with an explicit TLS 1.2 context; keep
                # certificate verification enabled and never downgrade to HTTP.
                context = ssl.create_default_context()
                context.minimum_version = ssl.TLSVersion.TLSv1_2
                context.maximum_version = ssl.TLSVersion.TLSv1_2
            with urllib.request.urlopen(
                request, timeout=TIMEOUT_SECONDS, context=context
            ) as response:
                final_url = response.geturl()
                final_host = (urlparse(final_url).hostname or "").lower()
                if final_host not in ALLOWED_HOSTS:
                    return {**item, "status": "REJECTED_REDIRECT_HOST", "final_url": final_url}
                length = response.headers.get("Content-Length")
                if length and int(length) > MAX_BYTES:
                    return {**item, "status": "REJECTED_SIZE", "content_length": int(length)}
                data = response.read(MAX_BYTES + 1)
                if len(data) > MAX_BYTES:
                    return {**item, "status": "REJECTED_SIZE", "bytes_read": len(data)}
                path = out / "artifacts" / safe_filename(item["source_id"], url)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
                return {
                    **item, "status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
                    "retrieved_at_utc": retrieved, "http_status": response.status,
                    "final_url": final_url, "content_type": response.headers.get("Content-Type"),
                    "bytes": len(data), "sha256": sha256_bytes(data),
                    "artifact_path": str(path.relative_to(out)),
                }
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            last_error = str(exc)
            if attempt < 3:
                time.sleep(attempt * 2)
    return {**item, "status": "DOWNLOAD_FAILED", "error": last_error}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--register", required=True, type=Path)
    parser.add_argument("--scope-registry", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    register = json.loads(args.register.read_text(encoding="utf-8"))
    scope_registry = json.loads(args.scope_registry.read_text(encoding="utf-8"))
    if (
        scope_registry.get("schema") != "nlc.rule-assessment-scope"
        or scope_registry.get("assessment_scope") != "RJSC_ONLY"
    ):
        raise SystemExit("RJSC scope registry schema/scope mismatch; refusing source gate")
    scope_rows = scope_registry.get("rules")
    expected_count = scope_registry.get("expected_rule_count")
    if (
        not isinstance(scope_rows, list)
        or not isinstance(expected_count, int)
        or len(scope_rows) != expected_count
    ):
        raise SystemExit("RJSC scope registry count/shape mismatch; refusing source gate")
    scope_ids = [
        row.get("rule_id") if isinstance(row, dict) else None
        for row in scope_rows
    ]
    if (
        any(not isinstance(rule_id, str) or not rule_id.strip() for rule_id in scope_ids)
        or len(scope_ids) != len(set(scope_ids))
    ):
        raise SystemExit("RJSC scope registry has malformed or duplicate rule IDs")
    register_rows = register.get("rules")
    if not isinstance(register_rows, list):
        raise SystemExit("85-rule authority register has no rules list")
    register_ids = [
        row.get("rule_id") if isinstance(row, dict) else None
        for row in register_rows
    ]
    if (
        any(not isinstance(rule_id, str) or not rule_id.strip() for rule_id in register_ids)
        or len(register_ids) != len(set(register_ids))
        or set(register_ids) != set(scope_ids)
    ):
        raise SystemExit(
            "RJSC scope IDs do not exactly match the canonical 85-rule authority register"
        )
    expected_scope = {
        "IN_SCOPE_RJSC": "RJSC_PRIVATE_LTD",
        "PARTIAL": "PARTIAL",
        "OUT_OF_SCOPE": "DISABLED",
    }
    for row in scope_rows:
        scope_class = row.get("scope_class")
        if scope_class not in expected_scope or row.get("scope") != expected_scope[scope_class]:
            raise SystemExit("RJSC scope class/scope pair is invalid")
        expected_eligible = scope_class == "IN_SCOPE_RJSC"
        if any(
            row.get(gate) is not expected_eligible
            for gate in ("score_eligible", "risk_eligible", "rescue_eligible", "release_eligible")
        ):
            raise SystemExit(f"RJSC scope eligibility mismatch for {row['rule_id']}")
    product_rule_ids = {
        row["rule_id"] for row in scope_rows
        if row["scope_class"] == "IN_SCOPE_RJSC"
    }
    if not product_rule_ids or not product_rule_ids.issubset(set(register_ids)):
        raise SystemExit("RJSC product rule IDs are not a valid subset of the 85-rule register")
    args.out.mkdir(parents=True, exist_ok=True)
    candidates = source_candidates(register)
    for item in candidates:
        item["product_scope_required"] = (
            not item["rule_ids"] or bool(set(item["rule_ids"]) & product_rule_ids)
        )
    with ThreadPoolExecutor(max_workers=4) as pool:
        records = list(pool.map(lambda item: acquire(item, args.out), candidates))
    rule_ids = sorted(row["rule_id"] for row in register.get("rules", []))
    missing_url_by_rule: dict[str, list[dict]] = {rid: [] for rid in rule_ids}
    for row in register.get("rules", []):
        rid = row.get("rule_id")
        objects = [
            ("RULE_PRIMARY_INSTRUMENT", row.get("primary_instrument")),
            ("RULE_COMMENCEMENT_INSTRUMENT", row.get("commencement_instrument")),
        ]
        objects.extend(("RULE_AMENDMENT_CANDIDATE", item) for item in row.get("amendment_candidates", []))
        for role, obj in objects:
            if isinstance(obj, dict) and not any(isinstance(obj.get(key), str) and obj.get(key).startswith("https://") for key in URL_FIELDS):
                missing_url_by_rule.setdefault(rid, []).append({
                    "role": role,
                    "title": (obj or {}).get("title") or (obj or {}).get("instrument_title") or (obj or {}).get("instrument") or "Untitled source",
                })
    rule_map = {
        rid: [r["url"] for r in records if rid in r["rule_ids"]]
        for rid in rule_ids
    }
    captured_urls = {r["url"] for r in records if r.get("sha256")}
    per_rule = {
        rid: {
            "product_scope_required": rid in product_rule_ids,
            "candidate_source_count": len(urls),
            "captured_source_count": sum(url in captured_urls for url in urls),
            "missing_url_candidate_count": len(missing_url_by_rule.get(rid, [])),
            "missing_url_candidates": missing_url_by_rule.get(rid, []),
            "all_recorded_candidates_captured": bool(urls) and all(url in captured_urls for url in urls) and not missing_url_by_rule.get(rid),
        }
        for rid, urls in rule_map.items()
    }
    product_required_records = [r for r in records if r.get("product_scope_required")]
    product_failed_records = [r for r in product_required_records if not r.get("sha256")]
    product_missing_url_rules = [
        rid for rid in product_rule_ids if missing_url_by_rule.get(rid)
    ]
    manifest = {
        "manifest_type": "NLC_85_RULE_ISSUER_SOURCE_BYTE_ACQUISITION",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "register_as_of": register.get("as_of_date"),
        "canonical_rule_count": len(rule_ids),
        "unique_recorded_source_urls": len(candidates),
        "captured_source_urls": len(captured_urls),
        "failed_or_rejected_source_urls": len(candidates) - len(captured_urls),
        "product_scope_required_source_urls": len(product_required_records),
        "failed_or_rejected_product_scope_source_urls": len(product_failed_records),
        "rules_with_missing_source_urls": sum(bool(v) for v in missing_url_by_rule.values()),
        "product_scope_rules_with_missing_source_urls": len(product_missing_url_rules),
        "product_scope_rules_missing_source_urls": product_missing_url_rules,
        "missing_source_url_candidates": missing_url_by_rule,
        "per_rule_candidate_capture": per_rule,
        "records": records,
        "limitations": [
            "A SHA-256 proves byte integrity only; it does not prove issuer authenticity or legal validity.",
            "A consolidated issuer webpage is not represented as an original Gazette unless the artifact itself is the Gazette.",
            "The register's candidate source inventory may be incomplete; missing amendment or commencement sources are not discovered by this acquisition pass.",
            "No operative interval, provision mapping, legal interpretation or product-owner disposition is approved by this tool.",
        ],
    }
    path = args.out / "acquisition_manifest.json"
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"rules={len(rule_ids)} unique_urls={len(candidates)} captured={len(captured_urls)} failed={len(candidates)-len(captured_urls)}")
    print(path)
    return 0 if (
        candidates and len(rule_ids) == 85
        and not product_failed_records and not product_missing_url_rules
    ) else 2


if __name__ == "__main__":
    sys.exit(main())
