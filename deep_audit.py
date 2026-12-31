#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
deep_audit.py (v2) - consistency audit for the NLC 85-rule legal register set.

v2 models the REAL schema (verified against origin):
  docs/legal/85_rule_source_hash_register_v1.json
      "sources": [ {"source_id", "sha256", "capture_status", "url", ...}, ... ]
      "rules":   [ [rule_id, source_id|null], ... ]        <-- source_id, NOT a sha256
  docs/legal/85_rule_consolidated_authority_register_v1.json
      per rule: source_hash (sha256), source_hash_source_id, source_hash_status,
      source_capture_* block (top level) mirrored in source_references (by design
      - scripts/propagate_source_hashes.py maintains both copies)
  docs/legal/85_rule_source_and_evidence_workpack_v1.json
      per rule: source_document_hash, source_hash_source_id, nested
      source_validation.source_capture_* fields
  artifacts/85-rule-source-hash-register-updates/hash_application_report.json
      with/missing rule-ID lists + counts + blockers

Artifacts note: capture byte files (artifacts/SRC-*.html etc.) are retained as
GitHub Actions run artifacts (90-day retention), NOT in the working tree. A
missing local artifact is reported as INFO and never demotes a rule.

Read-only. Writes deep_audit_report.json and prints a summary.
Exit codes: 0 = no ERROR findings, 1 = ERROR findings, 2 = usage/parse failure.

Run from the repo root:
    python deep_audit.py --root /e/NLC-FULL/nlc_platform
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

FILES = {
    "register": "docs/legal/85_rule_consolidated_authority_register_v1.json",
    "workpack": "docs/legal/85_rule_source_and_evidence_workpack_v1.json",
    "hash_register": "docs/legal/85_rule_source_hash_register_v1.json",
    "report": "artifacts/85-rule-source-hash-register-updates/hash_application_report.json",
}

CAPTURE_FIELDS = [
    "source_capture_sha256", "source_capture_status", "source_capture_source_id",
    "source_capture_url", "source_capture_bytes", "source_capture_content_type",
    "source_capture_retrieved_at_utc", "source_capture_artifact_path",
    "source_capture_workflow_id",
]

ERROR_CODES = {
    "REG_MISSING_RULE", "WP_MISSING_RULE", "SHR_MISSING_RULE",
    "PAIR_MALFORMED", "PAIR_DUPLICATE", "PAIR_SOURCE_UNKNOWN",
    "SHA_MISMATCH",        # rule.source_hash != sources[sid].sha256
    "SID_MISMATCH",       # rule.source_hash_source_id != pair source_id
    "WP_SHA_MISMATCH",    # workpack source_document_hash != sources[sid].sha256
    "WP_SID_MISMATCH",
    "HASH_NOT_CAPTURE_SHA", "SOURCE_ID_MISMATCH",
    "CAPTURE_DUP_DRIFT",  # nested mirror disagrees with top-level copy
    "STATUS_STALE",
    "ARTIFACT_HASH_MISMATCH", "ARTIFACT_SIZE_MISMATCH",
    "DUPLICATE_RULE",
}
WARN_CODES = {
    "NON_PRINT_URL", "NULL_BUT_HASHED", "MAPPED_BUT_NO_HASH", "SOURCE_STATUS",
    "WORKPACK_CAPTURE_DRIFT", "WORKPACK_URL_MISMATCH_FLAG",
    "REPORT_STALE_MISSING", "REPORT_STALE_WITH", "REPORT_COUNT",
}
INFO_CODES = {"ARTIFACT_NOT_LOCAL"}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def find_rule_list(doc, where):
    if not isinstance(doc, dict):
        return None, None
    for key, value in doc.items():
        if isinstance(value, list) and value and all(
                isinstance(x, dict) and "rule_id" in x for x in value):
            return key, value
    for key, value in doc.items():
        if isinstance(value, dict):
            k2, lst = find_rule_list(value, where)
            if lst is not None:
                return "%s.%s" % (key, k2), lst
    return None, None


def capture_blocks(rule_entry):
    """(top, nested, nested_key): source_capture_* fields at rule level and in
    the nested mirror (source_references or equivalent). Mirrors are by design."""
    top = {k: rule_entry[k] for k in CAPTURE_FIELDS if k in rule_entry}
    nested, nested_key = {}, None
    if isinstance(rule_entry, dict):
        for key, value in rule_entry.items():
            if isinstance(value, dict) and any(k in value for k in CAPTURE_FIELDS):
                nested = {k: value[k] for k in CAPTURE_FIELDS if k in value}
                nested_key = key
                break
    return top, nested, nested_key


def parse_hash_register(doc):
    """Return (pairs, sources, findings). pairs: rule_id -> source_id|None.
    sources: source_id -> record. findings: (code, detail) for structural errors."""
    findings = []
    sources = {}
    for row in doc.get("sources", []) or []:
        if not isinstance(row, dict):
            findings.append(("PAIR_MALFORMED", "non-object row in sources: %r" % (row,)))
            continue
        sid = row.get("source_id")
        if not isinstance(sid, str) or not sid:
            findings.append(("PAIR_MALFORMED", "source row without source_id"))
            continue
        if sid in sources:
            findings.append(("PAIR_DUPLICATE", "duplicate source_id in sources: %s" % sid))
            continue
        sources[sid] = row
    pairs = {}
    rules = doc.get("rules")
    if not isinstance(rules, list):
        findings.append(("PAIR_MALFORMED", "'rules' is not a list"))
        return pairs, sources, findings
    for row in rules:
        if not (isinstance(row, (list, tuple)) and len(row) == 2):
            findings.append(("PAIR_MALFORMED", "rule pair is not 2 elements: %r" % (row,)))
            continue
        rid, sid = row
        if not isinstance(rid, str) or not rid:
            findings.append(("PAIR_MALFORMED", "rule pair with non-string rule_id: %r" % (rid,)))
            continue
        if rid in pairs:
            findings.append(("PAIR_DUPLICATE", "duplicate rule_id in hash register: %s" % rid))
            continue
        if sid is not None and not isinstance(sid, str):
            findings.append(("PAIR_MALFORMED",
                             "pair for %s has non-string source_id: %r" % (rid, sid)))
            continue
        pairs[rid] = sid
    return pairs, sources, findings


def url_is_print_view(url):
    return not (isinstance(url, str) and "bdlaws.minlaw.gov.bd" in url
                and "/act-" in url and "act-print-" not in url)


def audit(root):
    findings = []
    inventory = {}
    capture_index = {}

    def add(file, rule, code, detail):
        sev = "ERROR" if code in ERROR_CODES else \
              "WARNING" if code in WARN_CODES else "INFO"
        findings.append({"file": file, "rule": rule, "code": code,
                         "severity": sev, "detail": detail})

    paths = {k: root / v for k, v in FILES.items()}
    docs = {}
    for name, path in paths.items():
        if not path.exists():
            add(name, "-", "FILE_MISSING", "expected file not found: %s" % path)
            return findings, inventory, capture_index
        try:
            docs[name] = load_json(path)
        except Exception as exc:
            add(name, "-", "FILE_UNPARSEABLE", str(exc))
            return findings, inventory, capture_index

    rule_maps = {}
    for name in ("register", "workpack"):
        key, lst = find_rule_list(docs[name], name)
        if lst is None:
            add(name, "-", "RULE_LIST_NOT_FOUND", "no rule array in %s" % paths[name])
            return findings, inventory, capture_index
        m = {}
        for entry in lst:
            rid = entry.get("rule_id")
            if rid in m:
                add(name, rid, "DUPLICATE_RULE", "rule_id appears more than once")
            m[rid] = entry
        rule_maps[name] = m
        inventory[name] = sorted(m)

    pairs, sources, struct = parse_hash_register(docs["hash_register"])
    for code, detail in struct:
        add("hash_register", "-", code, detail)
    inventory["hash_register"] = sorted(pairs)
    inventory["sources"] = sorted(sources)

    reg_ids = set(rule_maps["register"])
    wp_ids = set(rule_maps["workpack"])
    for rid in sorted(reg_ids - wp_ids):
        add("workpack", rid, "WP_MISSING_RULE", "rule present in register, absent in workpack")
    for rid in sorted(wp_ids - reg_ids):
        add("register", rid, "REG_MISSING_RULE", "rule present in workpack, absent in register")
    for rid in sorted(reg_ids - set(pairs)):
        add("hash_register", rid, "SHR_MISSING_RULE", "rule absent from hash register pairs")

    report = docs.get("report", {})
    rep_missing = set(report.get("rules_missing_primary_source_hash") or []) & reg_ids
    rep_with = set(report.get("rules_with_primary_source_hash") or []) & reg_ids

    artifact_cache = {}

    def artifact_info(rel):
        if rel is None:
            return ("NO_PATH", None, None)
        p = root / rel
        if not p.exists():
            return ("NOT_LOCAL", None, None)
        if rel not in artifact_cache:
            artifact_cache[rel] = (sha256_file(p), p.stat().st_size)
        sha, size = artifact_cache[rel]
        return ("OK", sha, size)

    for rid in sorted(reg_ids):
        rentry = rule_maps["register"][rid]
        wentry = rule_maps["workpack"].get(rid)
        top, nested, _nkey = capture_blocks(rentry)
        cap = top or nested
        if cap:
            capture_index[rid] = cap
        pair_sid = pairs.get(rid)

        # ---- pair ↔ sources index
        if pair_sid is not None and pair_sid not in sources:
            add("hash_register", rid, "PAIR_SOURCE_UNKNOWN",
                "pair references source_id %r not present in the sources index" % pair_sid)
        src = sources.get(pair_sid) if pair_sid else None

        # ---- rule hash / source id agreement
        sh = rentry.get("source_hash")
        rsid = rentry.get("source_hash_source_id")
        if pair_sid is not None and rsid is not None and rsid != pair_sid:
            add("register", rid, "SID_MISMATCH",
                "source_hash_source_id=%s but hash-register pair has %s" % (rsid, pair_sid))
        if src is not None:
            sha = src.get("sha256")
            if sh and sh != sha:
                add("register", rid, "SHA_MISMATCH",
                    "source_hash=%s but sources[%s].sha256=%s" % (short(sh), pair_sid, short(sha)))
            if sh is None:
                add("register", rid, "MAPPED_BUT_NO_HASH",
                    "pair maps to %s but the rule has no source_hash" % pair_sid)
            if not str(src.get("capture_status", "")).startswith("BYTES_CAPTURED"):
                add("hash_register", rid, "SOURCE_STATUS",
                    "mapped source %s has capture_status %r" % (pair_sid, src.get("capture_status")))
        if pair_sid is None and sh:
            add("hash_register", rid, "NULL_BUT_HASHED",
                "pair is null (unmapped) but the rule still carries source_hash %s" % short(sh))

        # ---- capture block internal consistency
        if cap:
            if sh and sh != cap.get("source_capture_sha256"):
                add("register", rid, "HASH_NOT_CAPTURE_SHA",
                    "source_hash=%s but source_capture_sha256=%s"
                    % (short(sh), short(cap.get("source_capture_sha256"))))
            if pair_sid is not None and cap.get("source_capture_source_id") != pair_sid:
                add("register", rid, "SOURCE_ID_MISMATCH",
                    "capture source_id=%s but hash-register pair has %s"
                    % (cap.get("source_capture_source_id"), pair_sid))
            if top and nested:
                diff = [k for k in CAPTURE_FIELDS
                        if k in top and k in nested and top[k] != nested[k]]
                if diff:
                    add("register", rid, "CAPTURE_DUP_DRIFT",
                        "nested mirror disagrees with top-level copy on: %s"
                        % ", ".join(sorted(diff)))

        # ---- status staleness
        status = rentry.get("source_hash_status")
        if cap and status == "HISTORICAL_HASH_RECORDED_NOT_RECAPTURED":
            add("register", rid, "STATUS_STALE",
                "status still HISTORICAL_HASH_RECORDED_NOT_RECAPTURED although a capture "
                "block is present (captured %s)" % cap.get("source_capture_retrieved_at_utc"))

        # ---- artifact verification (local presence is optional!)
        if cap and sh == cap.get("source_capture_sha256") and pair_sid is not None:
            rel = cap.get("source_capture_artifact_path")
            state, actual_sha, size = artifact_info(rel)
            if state == "OK":
                if actual_sha != cap.get("source_capture_sha256"):
                    add("register", rid, "ARTIFACT_HASH_MISMATCH",
                        "artifact %s actual sha %s != recorded %s"
                        % (rel, short(actual_sha), short(cap.get("source_capture_sha256"))))
                rec_bytes = cap.get("source_capture_bytes")
                if rec_bytes is not None and size != rec_bytes:
                    add("register", rid, "ARTIFACT_SIZE_MISMATCH",
                        "artifact %s actual size %d != recorded %s" % (rel, size, rec_bytes))
            elif state == "NOT_LOCAL":
                add("register", rid, "ARTIFACT_NOT_LOCAL",
                    "%s not in working tree (retained in CI run artifacts); "
                    "verify in CI or extract the artifact zip" % rel)

        # ---- URL sanity
        if cap:
            url = cap.get("source_capture_url")
            if not url_is_print_view(url):
                add("register", rid, "NON_PRINT_URL",
                    "captured URL is not the act-print view: %s" % url)

        # ---- workpack cross-checks
        if wentry is not None:
            wdoc = wentry.get("source_document_hash")
            if src is not None and wdoc and wdoc != src.get("sha256"):
                add("workpack", rid, "WP_SHA_MISMATCH",
                    "source_document_hash=%s but sources[%s].sha256=%s"
                    % (short(wdoc), pair_sid, short(src.get("sha256"))))
            if pair_sid is not None and wentry.get("source_hash_source_id") \
                    and wentry["source_hash_source_id"] != pair_sid:
                add("workpack", rid, "WP_SID_MISMATCH",
                    "source_hash_source_id=%s but pair has %s"
                    % (wentry["source_hash_source_id"], pair_sid))
            wtop, wnest, _ = capture_blocks(wentry)
            wcap = wtop or wnest or {}
            if cap and wcap:
                for fld in ("source_capture_artifact_path", "source_capture_content_type",
                            "source_capture_sha256"):
                    a, b = cap.get(fld), wcap.get(fld)
                    if a is not None and b is not None and a != b:
                        add("workpack", rid, "WORKPACK_CAPTURE_DRIFT",
                            "workpack %s=%r != register %r" % (fld, b, a))
            if wcap.get("source_url_mismatch") is True:
                add("workpack", rid, "WORKPACK_URL_MISMATCH_FLAG",
                    "workpack marks source_url_mismatch=true for this rule's capture")

        # ---- report staleness vs pair mapping (NOT vs local artifacts)
        pair_mapped = pair_sid is not None and pair_sid in sources
        if rid in rep_with and not pair_mapped:
            add("report", rid, "REPORT_STALE_WITH",
                "report lists rule as having primary-source hash, but the hash-register "
                "pair does not map it to a known source")
        if rid in rep_missing and pair_mapped:
            add("report", rid, "REPORT_STALE_MISSING",
                "report lists rule as missing primary-source hash, but the pair maps it "
                "to captured source %s (blocker %s is resolvable by refresh)"
                % (pair_sid, (report.get("primary_source_mapping_blockers") or {}).get(rid, "n/a")))

    with_count = report.get("rules_with_primary_source_hash_count")
    if isinstance(with_count, int) and with_count != len(rep_with):
        add("report", "-", "REPORT_COUNT",
            "rules_with_primary_source_hash_count=%s but list has %d entries"
            % (with_count, len(rep_with)))
    miss_count = report.get("rules_missing_primary_source_hash_count")
    if isinstance(miss_count, int) and miss_count != len(rep_missing):
        add("report", "-", "REPORT_COUNT",
            "rules_missing_primary_source_hash_count=%s but list has %d entries"
            % (miss_count, len(rep_missing)))

    return findings, inventory, capture_index


def short(v):
    return str(v)[:16] if v else "None"


def main(argv=None):
    ap = argparse.ArgumentParser(description="85-rule register set consistency audit")
    ap.add_argument("--root", default=".", help="repo root (default: current directory)")
    ap.add_argument("--out", default="deep_audit_report.json",
                    help="path for the JSON audit report")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    if not root.exists():
        print("root does not exist: %s" % root, file=sys.stderr)
        return 2

    findings, inventory, capture_index = audit(root)
    errors = [f for f in findings if f["severity"] == "ERROR"]
    warns = [f for f in findings if f["severity"] == "WARNING"]
    infos = [f for f in findings if f["severity"] == "INFO"]

    out = {
        "root": str(root),
        "kit_version": 2,
        "schema": "hash-register pairs are [rule_id, source_id]; sha256 lives in sources[]",
        "rule_inventory": inventory,
        "summary": {
            "rules_in_register": len(inventory.get("register", [])),
            "rules_in_workpack": len(inventory.get("workpack", [])),
            "rules_in_hash_register": len(inventory.get("hash_register", [])),
            "sources_indexed": len(inventory.get("sources", [])),
            "errors": len(errors), "warnings": len(warns), "infos": len(infos),
        },
        "findings": findings,
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
        f.write("\n")

    print("deep_audit v2: register=%s workpack=%s hash_register=%s sources=%s"
          % (len(inventory.get("register", [])), len(inventory.get("workpack", [])),
             len(inventory.get("hash_register", [])), len(inventory.get("sources", []))))
    for f in findings:
        print("  [%-7s] %-13s %-9s %-26s %s"
              % (f["severity"], f["file"], f["rule"], f["code"], f["detail"]))
    print("summary: %d errors, %d warnings, %d infos -> %s"
          % (len(errors), len(warns), len(infos), args.out))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
