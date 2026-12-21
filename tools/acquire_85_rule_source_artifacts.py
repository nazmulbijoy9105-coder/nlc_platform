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
import random
import threading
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
CONNECT_TIMEOUT_SECONDS = 25
READ_TIMEOUT_SECONDS = 90
DEFAULT_MAX_ATTEMPTS = 5
HOST_CONCURRENCY = 2
_HOST_SEMAPHORES: dict[str, threading.BoundedSemaphore] = {}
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
                    obj.get("source_id") or obj.get("primary_record_id") or obj.get("artifact_source_id")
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


def is_product_scope_required(item: dict, product_rule_ids: set[str]) -> bool:
    """Only rules explicitly classified IN_SCOPE_RJSC create product source gates."""
    return bool(set(item.get("rule_ids", [])) & product_rule_ids)


def safe_filename(source_id: str, url: str) -> str:
    suffix = Path(urlparse(url).path).suffix.lower()
    if suffix not in {".pdf", ".html", ".htm", ".doc", ".docx", ".zip"}:
        suffix = ".bin"
    clean = re.sub(r"[^A-Za-z0-9_.-]+", "_", source_id)[:72]
    url_key = hashlib.sha256(url.encode("utf-8")).hexdigest()[:12]
    return f"{clean}-{url_key}{suffix}"


def _retry_after_seconds(headers: object) -> float | None:
    raw = headers.get("Retry-After") if hasattr(headers, "get") else None
    if not raw:
        return None
    try:
        return max(0.0, min(float(raw), 120.0))
    except (TypeError, ValueError):
        return None


def fallback_urls(url: str) -> list[str]:
    """Return official-host aliases only; never downgrade TLS or leave issuer hosts."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    aliases = {
        "bdlaws.minlaw.gov.bd": ("www.bdlaws.minlaw.gov.bd", "old.bdlaws.minlaw.gov.bd"),
        "www.bdlaws.minlaw.gov.bd": ("bdlaws.minlaw.gov.bd", "old.bdlaws.minlaw.gov.bd"),
        "old.bdlaws.minlaw.gov.bd": ("bdlaws.minlaw.gov.bd", "www.bdlaws.minlaw.gov.bd"),
        "dpp.gov.bd": ("www.dpp.gov.bd",),
        "www.dpp.gov.bd": ("dpp.gov.bd",),
        "bb.org.bd": ("www.bb.org.bd",),
        "www.bb.org.bd": ("bb.org.bd",),
        "bsec.gov.bd": ("www.bsec.gov.bd",),
        "www.bsec.gov.bd": ("bsec.gov.bd",),
        "sec.gov.bd": ("www.sec.gov.bd",),
        "www.sec.gov.bd": ("sec.gov.bd",),
        "nbr.gov.bd": ("www.nbr.gov.bd",),
        "www.nbr.gov.bd": ("nbr.gov.bd",),
        "bida.gov.bd": ("www.bida.gov.bd",),
        "www.bida.gov.bd": ("bida.gov.bd",),
    }
    return [
        parsed._replace(netloc=alias).geturl()
        for alias in aliases.get(host, ())
        if alias in ALLOWED_HOSTS
    ]


def acquire(
    item: dict,
    out: Path,
    *,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
) -> dict:
    requested_url = item["url"]
    attempts_by_url = [requested_url, *fallback_urls(requested_url)]
    last_error = None
    last_http_status = None
    attempt_count = 0
    attempted_urls: list[str] = []
    for attempt_url in attempts_by_url:
        host = (urlparse(attempt_url).hostname or "").lower()
        if urlparse(attempt_url).scheme != "https" or host not in ALLOWED_HOSTS:
            continue
        attempted_urls.append(attempt_url)
        semaphore = _HOST_SEMAPHORES.setdefault(
            host, threading.BoundedSemaphore(HOST_CONCURRENCY)
        )
        headers = {
            "User-Agent": "NLC-85-Rule-Source-Acquisition/2.1",
            "Accept": "application/pdf,text/html,application/xhtml+xml,*/*;q=0.5",
        }
        for attempt in range(1, max_attempts + 1):
            attempt_count += 1
            retry_after = None
            try:
                request = urllib.request.Request(attempt_url, headers=headers)
                retrieved = datetime.now(timezone.utc).isoformat()
                context = ssl.create_default_context()
                if attempt > 1:
                    # TLS 1.2 compatibility retry; certificate verification remains enabled.
                    context.minimum_version = ssl.TLSVersion.TLSv1_2
                    context.maximum_version = ssl.TLSVersion.TLSv1_2
                with semaphore:
                    with urllib.request.urlopen(
                        request, timeout=CONNECT_TIMEOUT_SECONDS, context=context
                    ) as response:
                        final_url = response.geturl()
                        final_host = (urlparse(final_url).hostname or "").lower()
                        if final_host not in ALLOWED_HOSTS:
                            last_error = f"Rejected redirect to non-allowlisted host: {final_host}"
                            break
                        length = response.headers.get("Content-Length")
                        if length and int(length) > MAX_BYTES:
                            return {
                                **item, "status": "REJECTED_SIZE",
                                "content_length": int(length),
                                "attempts": attempt_count,
                                "attempted_urls": attempted_urls,
                            }
                        sock = getattr(
                            getattr(getattr(response, "fp", None), "raw", None),
                            "_sock", None,
                        )
                        if sock is not None:
                            sock.settimeout(READ_TIMEOUT_SECONDS)
                        data = response.read(MAX_BYTES + 1)
                        if len(data) > MAX_BYTES:
                            return {
                                **item, "status": "REJECTED_SIZE",
                                "bytes_read": len(data),
                                "attempts": attempt_count,
                                "attempted_urls": attempted_urls,
                            }
                        path = out / "artifacts" / safe_filename(item["source_id"], requested_url)
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_bytes(data)
                        return {
                            **item,
                            "status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
                            "attempts": attempt_count,
                            "attempted_urls": attempted_urls,
                            "requested_url": requested_url,
                            "retrieved_at_utc": retrieved,
                            "http_status": response.status,
                            "final_url": final_url,
                            "fallback_used": attempt_url != requested_url,
                            "content_type": response.headers.get("Content-Type"),
                            "bytes": len(data),
                            "sha256": sha256_bytes(data),
                            "artifact_path": str(path.relative_to(out)),
                        }
            except urllib.error.HTTPError as exc:
                last_http_status = exc.code
                retry_after = _retry_after_seconds(exc.headers)
                last_error = f"HTTP {exc.code}: {exc.reason}"
                if exc.code not in {408, 425, 429} and exc.code < 500:
                    break
            except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
                last_error = str(exc)
            if attempt < max_attempts:
                delay = retry_after if retry_after is not None else min(45.0, 2 ** (attempt - 1))
                time.sleep(min(120.0, delay + random.uniform(0.0, min(2.0, delay * 0.25))))
    return {
        **item,
        "status": "DOWNLOAD_FAILED",
        "attempts": attempt_count,
        "attempted_urls": attempted_urls,
        "http_status": last_http_status,
        "failure_class": "RETRY_AND_OFFICIAL_ALIAS_FALLBACK_EXHAUSTED",
        "error": last_error,
    }

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--register", required=True, type=Path)
    parser.add_argument("--scope-registry", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--max-attempts", type=int, default=DEFAULT_MAX_ATTEMPTS)
    args = parser.parse_args()
    register = json.loads(args.register.read_text(encoding="utf-8"))
    scope_registry = json.loads(args.scope_registry.read_text(encoding="utf-8"))
    product_rule_ids = {
        row["rule_id"] for row in scope_registry.get("rules", [])
        if row.get("scope_class") == "IN_SCOPE_RJSC"
    }
    if not product_rule_ids:
        raise SystemExit("RJSC scope registry has no IN_SCOPE_RJSC rules; refusing source gate")
    args.out.mkdir(parents=True, exist_ok=True)
    if args.max_attempts < 1 or args.max_attempts > 10:
        raise SystemExit("--max-attempts must be between 1 and 10")
    candidates = source_candidates(register)
    for item in candidates:
        # Unmapped anchors and sources mapped only to out-of-scope rules do
        # not become RJSC product requirements merely because they are anchors.
        item["product_scope_required"] = is_product_scope_required(item, product_rule_ids)
    with ThreadPoolExecutor(max_workers=4) as pool:
        records = list(pool.map(
            lambda item: acquire(item, args.out, max_attempts=args.max_attempts),
            candidates,
        ))
    captured_by_source_id: dict[str, list[dict]] = {}
    for record in records:
        if record.get("sha256"):
            captured_by_source_id.setdefault(record["source_id"], []).append({
                "url": record["url"], "sha256": record["sha256"],
                "artifact_path": record["artifact_path"],
            })
    captured_by_instrument: dict[str, list[dict]] = {}
    for record in records:
        if record.get("sha256"):
            captured_by_instrument.setdefault(record["source_id"], []).append({
                "url": record["url"], "sha256": record["sha256"],
                "artifact_path": record["artifact_path"],
            })
    for record in records:
        alternatives = [
            captured for captured in captured_by_source_id.get(record["source_id"], [])
            if captured["url"] != record["url"]
        ]
        record["alternate_captured_source_records"] = alternatives
        record["instrument_bytes_available_via_alternate_url"] = bool(
            not record.get("sha256") and alternatives
        )
        record["instrument_capture_status"] = (
            "BYTES_CAPTURED_AT_RECORDED_URL" if record.get("sha256")
            else "BYTES_CAPTURED_VIA_ALTERNATE_OFFICIAL_URL" if alternatives
            else "UNRESOLVED_SOURCE_BYTES"
        )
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
    product_unresolved_records = [
        r for r in product_failed_records
        if not r.get("instrument_bytes_available_via_alternate_url")
    ]
    product_missing_url_rules = [
        rid for rid in product_rule_ids if missing_url_by_rule.get(rid)
    ]
    manifest = {
        "manifest_type": "NLC_85_RULE_ISSUER_SOURCE_BYTE_ACQUISITION",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "register_as_of": register.get("as_of_date"),
        "canonical_rule_count": len(rule_ids),
        "product_scope_rule_ids": sorted(product_rule_ids),
        "acquisition_max_attempts": args.max_attempts,
        "unique_recorded_source_urls": len(candidates),
        "captured_source_urls": len(captured_urls),
        "failed_or_rejected_source_urls": len(candidates) - len(captured_urls),
        "product_scope_required_source_urls": len(product_required_records),
        "failed_or_rejected_product_scope_source_urls": len(product_failed_records),
        "product_scope_source_urls_resolved_via_alternate_official_url": len(product_failed_records) - len(product_unresolved_records),
        "unresolved_product_scope_source_urls": len(product_unresolved_records),
        "unresolved_product_scope_source_ids": sorted({r["source_id"] for r in product_unresolved_records}),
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
            "A failed URL remains failed even when bytes for the same instrument were captured from a different official URL; alternate captures are linked but do not rewrite URL-level status.",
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
