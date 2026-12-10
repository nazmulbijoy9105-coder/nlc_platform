#!/usr/bin/env python3
"""Apply acquired byte hashes to NLC legal source records without legal promotion."""
from __future__ import annotations
import argparse, json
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
            return True
    return False

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--manifest", required=True, type=Path)
    p.add_argument("--interval-register", required=True, type=Path)
    p.add_argument("--workpack", required=True, type=Path)
    p.add_argument("--authority-register", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    a=p.parse_args()
    manifest=load(a.manifest); urls=records_by_url(manifest)
    interval=load(a.interval_register); workpack=load(a.workpack); authority=load(a.authority_register)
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
    save(a.out/"85_rule_operating_interval_register_v1.json",interval)
    save(a.out/"85_rule_source_and_evidence_workpack_v1.json",workpack)
    save(a.out/"85_rule_consolidated_authority_register_v1.json",authority)
    save(a.out/"hash_application_report.json",report)
    print(json.dumps(report,indent=2))
    return 0 if report["rules_with_primary_source_hash_count"]==85 else 2

if __name__=="__main__":
    raise SystemExit(main())
