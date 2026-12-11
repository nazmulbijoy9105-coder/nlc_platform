#!/usr/bin/env python3
"""Apply acquired byte hashes to NLC legal source records without legal promotion."""
from __future__ import annotations
import argparse, hashlib, json
from pathlib import Path

def load(path):
    return json.loads(path.read_text(encoding="utf-8"))

def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

def records_by_url(manifest):
    return {r["url"]: r for r in manifest.get("records", []) if r.get("sha256")}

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
    manifest=load(a.manifest); urls=records_by_url(manifest)
    interval=load(a.interval_register); workpack=load(a.workpack); authority=load(a.authority_register)
    hash_register=load(a.hash_register)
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
        candidates=[source.get("primary_source_url"), primary.get("url"), primary.get("official_document_url"), primary.get("gazette"), primary.get("gazette_artifact_url")]
        url=next((candidate for candidate in candidates if candidate in urls), None)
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
        attach(primary,urls,("url","official_document_url","gazette_artifact_url","official_text_url"))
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
        candidates=[source.get("primary_source_url"), primary.get("url"), primary.get("official_document_url"), primary.get("gazette"), primary.get("gazette_artifact_url")]
        url=next((candidate for candidate in candidates if candidate in urls), None)
        if url:
            rec=urls[url]
            source["source_capture_sha256"]=rec["sha256"]
            source["source_capture_status"]="BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED"
            source["source_capture_url"]=url
            source["source_capture_bytes"]=rec.get("bytes")
            source["source_capture_retrieved_at_utc"]=rec.get("retrieved_at_utc")
        auth["source_validation"]=source
        row["authority"]=auth
        attach(primary,urls,("url","official_document_url","gazette_artifact_url","official_text_url"))
        attach(auth.get("commencement_instrument"),urls,("gazette_pdf_url","official_document_url","url"))
        for ev in auth.get("amendment_events",[]):
            attach(ev,urls,("gazette_evidence_url","official_text_url","url","official_document_url"))
        for ev in source.get("related_official_instruments",[]):
            attach(ev,urls,("gazette_artifact_url","official_text_url","url","official_document_url"))
    # Keep row-level completeness count sourced from the consolidated 85-row register.
    report["rules_with_primary_source_hash_count"]=len(set(report["rules_with_primary_source_hash"]))
    report["rules_missing_primary_source_hash_count"]=85-report["rules_with_primary_source_hash_count"]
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

    previous_rule_mappings = {
        pair[0]: pair[1]
        for pair in hash_register.get("rules", [])
        if isinstance(pair, list) and len(pair) == 2
    }
    hash_register["historical_rule_source_mappings"] = [
        [rule_id, source_id]
        for rule_id, source_id in sorted(previous_rule_mappings.items())
        if rule_id not in captured_primary_by_rule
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
    hash_register["rules"] = [
        [rule_id, captured_primary_by_rule[rule_id]]
        for rule_id in sorted(captured_primary_by_rule)
    ]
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
