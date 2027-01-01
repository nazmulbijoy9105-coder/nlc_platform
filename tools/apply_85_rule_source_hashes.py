#!/usr/bin/env python3
"""Apply acquired byte hashes to NLC legal source records without legal promotion."""
from __future__ import annotations
import argparse, hashlib, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.propagate_source_hashes import (  # noqa: E402
    _populate_authority_rule,
    _populate_workpack_rule,
)

def load(path):
    return json.loads(path.read_text(encoding="utf-8"))

def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

CAPTURED_BYTES = "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED"


def records_by_url(manifest, capture_dir):
    records = {}
    used_paths = set()
    root = (capture_dir / "artifacts").resolve()
    for row in manifest.get("records", []):
        url = row["url"]
        if url in records:
            raise ValueError(f"Duplicate source capture URL: {url}")
        records[url] = None
        digest = row.get("sha256")
        if not digest and row.get("status") != CAPTURED_BYTES:
            continue
        if row.get("status") != CAPTURED_BYTES or not re.fullmatch(r"[0-9a-f]{64}", digest or ""):
            raise ValueError(f"Invalid success status or digest for {url}")
        path = (capture_dir / row.get("artifact_path", "")).resolve()
        size = row.get("bytes")
        if not path.is_relative_to(root) or path in used_paths:
            raise ValueError(f"Invalid or shared capture path for {url}")
        if type(size) is not int or not 0 < size <= 50 * 1024 * 1024 or path.stat().st_size != size:
            raise ValueError(f"Capture size mismatch for {url}")
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError(f"Capture checksum mismatch for {url}")
        records[url] = row
        used_paths.add(path)
    return {url: row for url, row in records.items() if row is not None}


def by_rule(register):
    indexed = {}
    for row in register.get("rules", []):
        key = row.get("rule_id")
        if not key or key in indexed:
            raise ValueError(f"Missing or duplicate rule ID: {key!r}")
        indexed[key] = row
    return indexed


def rule_source_mapping_by_id(register, expected_rule_ids):
    """Read canonical source-hash rows encoded as [rule_id, source_id] pairs."""
    rows = register.get("rules")
    if not isinstance(rows, list):
        raise ValueError("Source-hash register rules must be a list of [rule_id, source_id] pairs")
    indexed = {}
    for row in rows:
        if not isinstance(row, list) or len(row) != 2:
            raise ValueError(f"Malformed source-hash mapping row: {row!r}")
        rule_id, source_id = row
        if not isinstance(rule_id, str) or not rule_id:
            raise ValueError(f"Invalid source-hash rule ID: {rule_id!r}")
        if source_id is not None and (not isinstance(source_id, str) or not source_id):
            raise ValueError(f"Invalid source ID for {rule_id}: {source_id!r}")
        if rule_id in indexed:
            raise ValueError(f"Duplicate source-hash mapping for rule ID: {rule_id}")
        indexed[rule_id] = source_id
    if set(indexed) != set(expected_rule_ids) or len(indexed) != 85:
        raise ValueError("Source-hash register must contain exactly one pair for each canonical rule ID")
    return indexed


def primary_capture_url(rule_id, interval_row, workpack_row, authority_row, urls):
    primary = interval_row.get("primary_instrument") or {}
    authority = authority_row.get("authority") or {}
    declared = (workpack_row.get("source_validation") or {}).get("primary_source_url")
    authority_url = (authority.get("source_validation") or {}).get("primary_source_url")
    source_fields = ("url", "official_document_url", "official_text_url", "gazette_artifact_url", "gazette_pdf_url", "primary_source_url")
    if not declared or declared != authority_url or not any(primary.get(key) == declared for key in source_fields):
        return None, "PRIMARY_SOURCE_DECLARATIONS_DO_NOT_MATCH"
    record = urls.get(declared)
    if record is None:
        return None, "DECLARED_PRIMARY_SOURCE_NOT_CAPTURED"
    if rule_id not in record.get("primary_rule_ids", []):
        return None, "URL_NOT_CAPTURED_AS_PRIMARY_FOR_THIS_RULE"
    return declared, None

def attach(obj, urls, key_names):
    if not isinstance(obj, dict):
        return False
    for key in key_names:
        url = obj.get(key)
        if url in urls:
            rec = urls[url]
            obj["artifact_sha256"] = rec["sha256"]
            obj["artifact_capture_status"] = "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED"
            obj["artifact_bytes"] = rec.get("bytes")
            obj["artifact_content_type"] = rec.get("content_type")
            obj["artifact_retrieved_at_utc"] = rec.get("retrieved_at_utc")
            obj["artifact_final_url"] = rec.get("final_url")
            obj["artifact_source_id"] = rec.get("source_id")
            return True
    return False

def reset_capture_markers(value):
    """Move prior-run hashes to history before applying the current manifest."""
    if isinstance(value, dict):
        if value.get("artifact_sha256"):
            value["historical_artifact_sha256"] = value["artifact_sha256"]
            value["artifact_sha256"] = None
            value["artifact_capture_status"] = "NOT_CAPTURED_IN_LATEST_RUN"
        if value.get("source_capture_sha256"):
            value["historical_source_capture_sha256"] = value["source_capture_sha256"]
            value["source_capture_sha256"] = None
            value["source_capture_status"] = "NOT_CAPTURED_IN_LATEST_RUN"
        for item in value.values():
            reset_capture_markers(item)
    elif isinstance(value, list):
        for item in value:
            reset_capture_markers(item)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--manifest", required=True, type=Path)
    p.add_argument("--interval-register", required=True, type=Path)
    p.add_argument("--workpack", required=True, type=Path)
    p.add_argument("--authority-register", required=True, type=Path)
    p.add_argument("--hash-register", required=True, type=Path)
    p.add_argument("--workflow-run-id", default=None)
    p.add_argument("--out", required=True, type=Path)
    a=p.parse_args()
    manifest=load(a.manifest); urls=records_by_url(manifest, a.manifest.parent)
    interval=load(a.interval_register); workpack=load(a.workpack); authority=load(a.authority_register)
    hash_register=load(a.hash_register)
    interval_by_rule, workpack_by_rule, authority_by_rule = map(by_rule, (interval, workpack, authority))
    if len(workpack_by_rule) != 85 or workpack_by_rule.keys() != interval_by_rule.keys() or workpack_by_rule.keys() != authority_by_rule.keys():
        raise ValueError("The three source registers must contain the same 85 unique rule IDs")
    previous_rule_mappings = rule_source_mapping_by_id(
        hash_register, set(workpack_by_rule)
    )
    reconciliation = hash_register.get("current_rule_mapping_reconciliation") or {}
    held_rule_ids = reconciliation.get("unmapped_rule_ids", [])
    if not isinstance(held_rule_ids, list) or any(
        not isinstance(rid, str) or rid not in workpack_by_rule for rid in held_rule_ids
    ):
        raise ValueError("Invalid rule IDs in the explicit source-mapping reconciliation hold")
    # INC-006 remains held until its exact declared Guideline2023.pdf bytes
    # are acquired and reconciled; another BIDA Gazette is not a substitute.
    held_rule_ids = set(held_rule_ids) | {"INC-006"}
    primary_urls = {}
    mapping_blocks = {}
    for rid, row in workpack_by_rule.items():
        if rid in held_rule_ids:
            mapping_blocks[rid] = "SOURCE_MAPPING_REQUIRES_DOCUMENT_RECONCILIATION"
            continue
        url, reason = primary_capture_url(rid, interval_by_rule[rid], row, authority_by_rule[rid], urls)
        if reason:
            mapping_blocks[rid] = reason
        elif url:
            primary_urls[rid] = url
    # Prevent hashes from a prior run being mistaken for hashes captured in
    # this run. Previous values remain in explicit historical_* fields.
    reset_capture_markers(interval)
    reset_capture_markers(workpack)
    reset_capture_markers(authority)
    report={"captured_unique_source_urls":len(urls),"canonical_rule_count":85,"rules_with_primary_source_hash":[],"rules_missing_primary_source_hash":[],"anchor_hashes_recorded":0}
    for anchor in interval.get("located_primary_record_anchors",[]):
        if attach(anchor,urls,("gazette_pdf_url","official_document_url","official_text_url","url")):
            anchor["artifact_sha256"]=anchor["artifact_sha256"]
            report["anchor_hashes_recorded"]+=1
    for row in interval.get("rules",[]):
        attach(row.get("primary_instrument"),urls,("url","official_document_url","gazette_artifact_url","official_text_url"))
        attach(row.get("commencement_instrument"),urls,("gazette_pdf_url","official_document_url","url"))
        for ev in row.get("amendment_candidates",[]):
            attach(ev,urls,("gazette_artifact_url","official_text_url","url","official_document_url"))
    for row in workpack.get("rules",[]):
        rid=row.get("rule_id")
        chain=row.get("statutory_chain") or {}
        primary=chain.get("primary_instrument") or {}
        source=(row.get("source_validation") or {})
        url = primary_urls.get(rid)
        if url:
            rec=urls[url]
            source["source_capture_sha256"]=rec["sha256"]
            source["source_capture_status"]="BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED"
            source["source_capture_url"]=url
            source["source_capture_bytes"]=rec.get("bytes")
            source["source_capture_retrieved_at_utc"]=rec.get("retrieved_at_utc")
            report["rules_with_primary_source_hash"].append(rid)
        else:
            report["rules_missing_primary_source_hash"].append(rid)
        row["source_validation"]=source
        if url:
            attach(primary, {url: urls[url]}, ("url", "official_document_url", "gazette_artifact_url", "official_text_url"))
        attach(chain.get("commencement_instrument"),urls,("gazette_pdf_url","official_document_url","url"))
        for ev in chain.get("amendment_events",[]):
            attach(ev,urls,("gazette_evidence_url","official_text_url","url","official_document_url"))
        for ev in chain.get("related_instruments",[]):
            attach(ev,urls,("gazette_artifact_url","official_text_url","url","official_document_url"))
    for row in authority.get("rules",[]):
        rid=row.get("rule_id")
        auth=row.get("authority") or {}
        primary=auth.get("primary_instrument") or {}
        source=auth.get("source_validation") or {}
        url = primary_urls.get(rid)
        if url:
            rec=urls[url]
            source["source_capture_sha256"]=rec["sha256"]
            source["source_capture_status"]="BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED"
            source["source_capture_url"]=url
            source["source_capture_bytes"]=rec.get("bytes")
            source["source_capture_retrieved_at_utc"]=rec.get("retrieved_at_utc")
        auth["source_validation"]=source
        row["authority"]=auth
        if url:
            attach(primary, {url: urls[url]}, ("url", "official_document_url", "gazette_artifact_url", "official_text_url"))
        attach(auth.get("commencement_instrument"),urls,("gazette_pdf_url","official_document_url","url"))
        for ev in auth.get("amendment_events",[]):
            attach(ev,urls,("gazette_evidence_url","official_text_url","url","official_document_url"))
        for ev in source.get("related_official_instruments",[]):
            attach(ev,urls,("gazette_artifact_url","official_text_url","url","official_document_url"))
    # Keep row-level completeness count sourced from the consolidated 85-row register.
    report["rules_with_primary_source_hash_count"]=len(set(report["rules_with_primary_source_hash"]))
    report["rules_missing_primary_source_hash_count"]=85-report["rules_with_primary_source_hash_count"]
    report["primary_source_mapping_blockers"] = mapping_blocks
    report["hashes_are_not_authenticity_or_legal_effect_approval"]=True
    report["legal_release_authorized"]=authority.get("legal_release_authorized",False)
    report["scoring_release_authorized"]=authority.get("scoring_release_authorized",False)

    # Rebuild the rule-to-primary-source mapping from the exact workpack URL
    # captured in this run. Do not preserve historical hashes for a rule whose
    # current primary source was not captured.
    captured_primary_by_rule = {}
    captured_primary_sources = {}
    workpack_by_rule = {row.get("rule_id"): row for row in workpack.get("rules", [])}
    for rule_id in report["rules_with_primary_source_hash"]:
        row = workpack_by_rule.get(rule_id, {})
        source = row.get("source_validation") or {}
        source_url = source.get("source_capture_url")
        record = urls.get(source_url)
        if not record:
            continue
        source_id = record.get("source_id") or f"SRC-{hashlib.sha256(source_url.encode()).hexdigest()[:16]}"
        previous = captured_primary_sources.get(source_id)
        if previous is not None and previous["url"] != source_url:
            raise ValueError(f"Primary source ID is bound to more than one URL: {source_id}")
        captured_primary_by_rule[rule_id] = source_id
        captured_primary_sources[source_id] = {
            "source_id": source_id,
            "title": record.get("title"),
            "url": source_url,
            "sha256": record.get("sha256"),
            "bytes": record.get("bytes"),
            "content_type": record.get("content_type"),
            "retrieved_at_utc": record.get("retrieved_at_utc"),
            "capture_status": "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
            "final_url": record.get("final_url"),
            "artifact_path": record.get("artifact_path"),
            "source_roles": record.get("source_roles", []),
        }

    hash_register["historical_rule_source_mappings"] = [
        [rule_id, source_id]
        for rule_id, source_id in sorted(previous_rule_mappings.items())
        if source_id and rule_id not in captured_primary_by_rule
    ]
    previous_related = {
        row.get("source_id"): row
        for row in hash_register.get("related_sources", [])
        if row.get("source_id")
    }
    for source_id, source_record in captured_primary_sources.items():
        previous_related.pop(source_id, None)
    for source_record in hash_register.get("sources", []):
        source_id = source_record.get("source_id")
        if source_id not in captured_primary_sources:
            source_record.setdefault(
                "capture_status", "HISTORICAL_METADATA_NOT_REVALIDATED_IN_LATEST_CAPTURE"
            )
            previous_related[source_id] = source_record

    hash_register["sources"] = sorted(
        captured_primary_sources.values(), key=lambda row: row["source_id"]
    )
    hash_register["related_sources"] = sorted(
        previous_related.values(), key=lambda row: row["source_id"]
    )
    # One row per canonical rule. None means unmapped, never a dropped rule.
    hash_register["rules"] = [
        [rule_id, captured_primary_by_rule.get(rule_id)]
        for rule_id in sorted(workpack_by_rule)
    ]
    # Refresh rule-level and nested capture fields from this run's mapping so
    # that no digest from an earlier run survives at either level.
    authority_rows = by_rule(authority)
    for rule_id, row in workpack_by_rule.items():
        source_id = captured_primary_by_rule.get(rule_id)
        source_record = captured_primary_sources.get(source_id)
        _populate_workpack_rule(row, source_id, source_record)
        _populate_authority_rule(authority_rows[rule_id], source_id, source_record)
    hash_register["canonical_rule_count"] = 85
    hash_register["unique_primary_source_count"] = len(captured_primary_sources)
    hash_register["hash_coverage"] = (
        f'{report["rules_with_primary_source_hash_count"]}/85'
    )
    manifest_bytes = a.manifest.read_bytes()
    hash_register["as_of_date"] = str(manifest.get("created_at_utc", ""))[:10]
    hash_register["latest_capture"] = {
        "workflow_run_id": a.workflow_run_id,
        "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "manifest_created_at_utc": manifest.get("created_at_utc"),
        "unique_recorded_source_urls": manifest.get("unique_recorded_source_urls"),
        "captured_source_urls": manifest.get("captured_source_urls"),
        "failed_or_rejected_source_urls": manifest.get("failed_or_rejected_source_urls"),
        "rules_with_primary_source_hash_count": report["rules_with_primary_source_hash_count"],
        "rules_missing_primary_source_hash_count": report["rules_missing_primary_source_hash_count"],
        "missing_rule_ids": sorted(set(report["rules_missing_primary_source_hash"])),
        "status": (
            "PRIMARY_SOURCE_HASH_CAPTURE_COMPLETE"
            if report["rules_with_primary_source_hash_count"] == 85
            else "PRIMARY_SOURCE_HASH_CAPTURE_INCOMPLETE"
        ),
        "hashes_are_not_legal_authenticity_or_effect_approval": True,
        "artifact_name": "85-rule-source-capture",
        "artifact_retention_days": 90,
    }
    hash_register.setdefault("limitations", [])
    if report["rules_with_primary_source_hash_count"] != 85:
        limitation = (
            "Latest acquisition did not produce a primary-source byte hash for every rule; "
            "missing rule IDs are recorded in latest_capture.missing_rule_ids."
        )
        if limitation not in hash_register["limitations"]:
            hash_register["limitations"].append(limitation)
    save(a.out/"85_rule_operating_interval_register_v1.json",interval)
    save(a.out/"85_rule_source_and_evidence_workpack_v1.json",workpack)
    save(a.out/"85_rule_consolidated_authority_register_v1.json",authority)
    save(a.out/"85_rule_source_hash_register_v1.json",hash_register)
    save(a.out/"hash_application_report.json",report)
    print(json.dumps(report,indent=2))
    # Completeness is enforced by the workflow's final gate. Return success
    # after writing partial evidence so it can be reviewed and retained.
    return 0

if __name__=="__main__":
    raise SystemExit(main())
