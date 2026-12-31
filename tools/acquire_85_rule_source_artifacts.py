#!/usr/bin/env python3
"""Acquire every currently recorded 85-rule issuer/source candidate.

This captures exact response bytes and hashes them. It does not authenticate an
instrument, prove that a URL is the original Gazette, or determine legal effect.
"""
from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import re
import socket
import sys
import tempfile
import threading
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
    "roc.gov.bd", "www.roc.gov.bd", "app.roc.gov.bd", "app1.roc.gov.bd",
    "ebrs.roc.gov.bd", "rjsc.gov.bd", "www.rjsc.gov.bd",
    "docs.rjsc.gov.bd",
}
MAX_BYTES = 50 * 1024 * 1024
TIMEOUT_SECONDS = 20
MAX_ATTEMPTS = 5
# Serialize requests per issuer host: several official hosts rate-limit or reset
# simultaneous connections from hosted CI runners. The lock covers the full
# response read, not merely TCP connection establishment.
_HOST_REQUEST_LOCKS: dict[str, threading.Lock] = {}
URL_FIELDS = (
    "gazette_pdf_url", "gazette_artifact_url", "official_document_url",
    "official_text_url", "primary_source_url", "source_url", "url",
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_atomically(path: Path, data: bytes) -> None:
    """Publish a complete file with a same-directory rename."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".source-", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(data)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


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
                "source_roles": [], "rule_ids": [], "primary_rule_ids": [], "metadata": [],
            })
            if role not in item["source_roles"]:
                item["source_roles"].append(role)
            if rule_id and rule_id not in item["rule_ids"]:
                item["rule_ids"].append(rule_id)
            if role == "RULE_PRIMARY_INSTRUMENT" and rule_id and rule_id not in item["primary_rule_ids"]:
                item["primary_rule_ids"].append(rule_id)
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
    # Distinct URLs may carry the same catalogue source ID. Never let one
    # download overwrite the bytes or file reference of another.
    url_key = hashlib.sha256(url.encode("utf-8")).hexdigest()[:24]
    return f"{clean}-{url_key}{suffix}"


def allowed_issuer_url(url: str) -> bool:
    parsed = urlparse(url)
    return (
        parsed.scheme == "https"
        and (parsed.hostname or "").lower() in ALLOWED_HOSTS
        and parsed.username is None
        and parsed.password is None
    )


class RejectedIssuerRedirect(urllib.error.HTTPError):
    """A redirect target outside the registered HTTPS issuer hosts."""


class IssuerRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed_issuer_url(newurl):
            raise RejectedIssuerRedirect(newurl, code, "Rejected issuer redirect", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def build_issuer_opener():
    return urllib.request.build_opener(
        IssuerRedirect(), urllib.request.HTTPSHandler(context=ssl.create_default_context())
    )


def response_rejection(data: bytes, requested_url: str, final_url: str, content_type: str | None) -> str | None:
    if not data.strip():
        return "REJECTED_EMPTY_RESPONSE"
    media_type = (content_type or "").split(";", 1)[0].strip().lower()
    if (media_type == "application/pdf" or any(
        urlparse(url).path.lower().endswith(".pdf") for url in (requested_url, final_url)
    )) and not data.startswith(b"%PDF-"):
        return "REJECTED_NON_PDF_RESPONSE"
    return None


def acquire(item: dict, out: Path) -> dict:
    url = item["url"]
    if not allowed_issuer_url(url):
        return {**item, "status": "REJECTED_NON_ALLOWLISTED_ISSUER_HOST"}
    # Use a conventional browser User-Agent and explicit content negotiation.
    # Some official issuer sites reset requests carrying automation-specific
    # User-Agent strings. This changes neither the URL nor TLS verification.
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml,application/pdf,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9,bn;q=0.8",
        "Accept-Encoding": "identity",
        "Connection": "close",
        "Cache-Control": "no-cache",
    }
    failure = {"status": "DOWNLOAD_FAILED"}
    opener = build_issuer_opener()
    host = (urlparse(url).hostname or "").lower()
    host_lock = _HOST_REQUEST_LOCKS.setdefault(host, threading.Lock())
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            request = urllib.request.Request(url, headers=headers)
            retrieved = datetime.now(timezone.utc).isoformat()
            with host_lock, opener.open(request, timeout=TIMEOUT_SECONDS) as response:
                final_url = response.geturl()
                if not allowed_issuer_url(final_url):
                    return {**item, "status": "REJECTED_REDIRECT_HOST", "final_url": final_url}
                if response.status != 200:
                    return {**item, "status": "REJECTED_INCOMPLETE_RESPONSE", "http_status": response.status}
                if response.headers.get("Content-Range") is not None:
                    return {**item, "status": "REJECTED_INCOMPLETE_RESPONSE", "http_status": 200}
                lengths = response.headers.get_all("Content-Length", [])
                if lengths and (
                    len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,20}", lengths[0].strip())
                    or response.headers.get("Transfer-Encoding") is not None
                ):
                    return {**item, "status": "REJECTED_INVALID_CONTENT_LENGTH"}
                length = int(lengths[0]) if lengths else None
                if length is not None and length > MAX_BYTES:
                    return {**item, "status": "REJECTED_SIZE", "content_length": length}
                data = response.read(MAX_BYTES + 1)
                if len(data) > MAX_BYTES:
                    return {**item, "status": "REJECTED_SIZE", "bytes_read": len(data)}
                if length is not None and len(data) != length:
                    raise http.client.IncompleteRead(data, length - len(data))
                content_type = response.headers.get("Content-Type")
                rejection = response_rejection(data, url, final_url, content_type)
                if rejection:
                    return {**item, "status": rejection, "final_url": final_url}
                path = out / "artifacts" / safe_filename(item["source_id"], url)
                try:
                    write_atomically(path, data)
                except OSError as exc:
                    return {**item, "status": "ARTIFACT_WRITE_FAILED", "error": str(exc)}
                return {
                    **item, "status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
                    "retrieved_at_utc": retrieved, "http_status": response.status,
                    "final_url": final_url, "content_type": response.headers.get("Content-Type"),
                    "bytes": len(data), "sha256": sha256_bytes(data), "attempts": attempt,
                    "artifact_path": str(path.relative_to(out)),
                }
        except http.client.IncompleteRead as exc:
            failure = {"status": "REJECTED_INCOMPLETE_RESPONSE", "error": str(exc)}
        except RejectedIssuerRedirect as exc:
            exc.close()
            return {**item, "status": "REJECTED_REDIRECT_HOST", "http_status": exc.code,
                    "final_url": exc.geturl(), "attempts": attempt}
        except urllib.error.HTTPError as exc:
            failure = {"status": "HTTP_REQUEST_FAILED", "error": str(exc), "http_status": exc.code}
            exc.close()
            if 400 <= exc.code < 500 and exc.code not in {408, 429}:
                return {**item, **failure, "attempts": attempt}
        except (http.client.HTTPException, urllib.error.URLError, OSError, ValueError) as exc:
            failure = {"status": "DOWNLOAD_FAILED", "error": str(exc)}
        if attempt < MAX_ATTEMPTS:
            time.sleep(min(2 ** attempt, 16))
    return {**item, **failure, "attempts": MAX_ATTEMPTS}




def diagnose_host_transport(host: str) -> dict:
    """Probe issuer-host reachability without retrieving or substituting legal text.

    A HEAD request to the host root follows the same urllib proxy/TLS path as
    acquisition, but it is diagnostic only: its response bytes are never
    archived, hashed, or used to satisfy a source requirement.
    """
    proxies = urllib.request.getproxies()
    https_proxy = proxies.get("https") or proxies.get("all")
    proxy_host = None
    if https_proxy:
        parsed_proxy = urlparse(https_proxy if "://" in https_proxy else "//" + https_proxy)
        proxy_host = parsed_proxy.hostname

    diagnostic = {
        "host": host,
        "https_proxy_configured": bool(https_proxy),
        "https_proxy_host": proxy_host,
    }
    try:
        addresses = sorted({
            row[4][0]
            for row in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        })
        diagnostic["dns_addresses"] = addresses
    except OSError as exc:
        diagnostic["dns_error"] = str(exc)
        return diagnostic

    request = urllib.request.Request(
        f"https://{host}/",
        headers={"User-Agent": "Mozilla/5.0 NLC-source-transport-diagnostic"},
        method="HEAD",
    )
    try:
        with build_issuer_opener().open(request, timeout=8) as response:
            diagnostic.update({
                "http_status": response.status,
                "final_host": (urlparse(response.geturl()).hostname or "").lower(),
                "tls_reachable": True,
            })
    except urllib.error.HTTPError as exc:
        # An HTTP response, including 403/404/405, proves DNS/TCP/TLS reached
        # the issuer. It does not prove the legal source URL was acquired.
        diagnostic.update({"http_status": exc.code, "tls_reachable": True})
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        diagnostic.update({"tls_reachable": False, "transport_error": str(exc)})
    return diagnostic

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--register", required=True, type=Path)
    parser.add_argument("--scope-registry", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    register_bytes = args.register.read_bytes()
    scope_registry_bytes = args.scope_registry.read_bytes()
    register = json.loads(register_bytes)
    scope_registry = json.loads(scope_registry_bytes)
    product_rule_ids = {
        row["rule_id"] for row in scope_registry.get("rules", [])
        if row.get("scope_class") == "IN_SCOPE_RJSC"
    }
    if not product_rule_ids:
        raise SystemExit("RJSC scope registry has no IN_SCOPE_RJSC rules; refusing source gate")
    args.out.mkdir(parents=True, exist_ok=True)
    candidates = source_candidates(register)
    for item in candidates:
        item["product_scope_required"] = (
            not item["rule_ids"] or bool(set(item["rule_ids"]) & product_rule_ids)
        )
    with ThreadPoolExecutor(max_workers=3) as pool:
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
    failed_hosts = sorted({
        (urlparse(row["url"]).hostname or "").lower()
        for row in records if not row.get("sha256")
    })
    # Diagnose each failed issuer host once. This never supplies source bytes,
    # changes the declared URL, or relaxes the 85/85 acquisition gate.
    transport_diagnostics = {
        host: diagnose_host_transport(host) for host in failed_hosts
    }
    product_missing_url_rules = sorted(
        rid for rid in product_rule_ids if missing_url_by_rule.get(rid)
    )
    manifest = {
        "manifest_type": "NLC_85_RULE_ISSUER_SOURCE_BYTE_ACQUISITION",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "register_as_of": register.get("as_of_date"),
        "interval_register_sha256": sha256_bytes(register_bytes),
        "scope_registry_sha256": sha256_bytes(scope_registry_bytes),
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
        "failed_host_transport_diagnostics": transport_diagnostics,
        "limitations": [
            "Host transport diagnostics use a non-content HEAD request and are never accepted as source artifacts or hashes.",
            "A SHA-256 proves byte integrity only; it does not prove issuer authenticity or legal validity.",
            "A consolidated issuer webpage is not represented as an original Gazette unless the artifact itself is the Gazette.",
            "The register's candidate source inventory may be incomplete; missing amendment or commencement sources are not discovered by this acquisition pass.",
            "No operative interval, provision mapping, legal interpretation or product-owner disposition is approved by this tool.",
        ],
    }
    path = args.out / "acquisition_manifest.json"
    write_atomically(path, (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    print(f"rules={len(rule_ids)} unique_urls={len(candidates)} captured={len(captured_urls)} failed={len(candidates)-len(captured_urls)}")
    for record in records:
        if not record.get("sha256"):
            print(json.dumps({
                "url": record["url"], "status": record["status"],
                "required_for_rjsc": record.get("product_scope_required", False),
                "error": record.get("error"),
                "http_status": record.get("http_status"),
                "attempts": record.get("attempts"),
            }, ensure_ascii=False))
    for host, diagnostic in transport_diagnostics.items():
        print(json.dumps({"transport_diagnostic": diagnostic}, ensure_ascii=False))
    print(path)
    return 0 if (
        candidates and len(rule_ids) == 85
        and not product_failed_records and not product_missing_url_rules
    ) else 2


if __name__ == "__main__":
    sys.exit(main())
