#!/usr/bin/env python3
"""Machine checks for the consolidated 85-rule legal authority register.

Default mode checks structural integrity and rejects premature legal/score
promotion. --release-check applies the full per-rule legal verification gate.
This tool does not itself authenticate legal sources or provide legal advice.
"""
from __future__ import annotations
import argparse, json, re, sys
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
REGISTER = ROOT / "docs/legal/85_rule_consolidated_authority_register_v1.json"
WORKPACK = ROOT / "docs/legal/85_rule_source_and_evidence_workpack_v1.json"
MANIFEST = ROOT / "docs/legal/85_rule_provenance_manifest.json"
HASH_REGISTER = ROOT / "docs/legal/85_rule_source_hash_register_v1.json"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

def _load(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle: return json.load(handle)

def _nonempty(value: Any) -> bool: return isinstance(value, str) and bool(value.strip())

def _sha(value: Any) -> bool: return isinstance(value, str) and bool(SHA256_RE.fullmatch(value))

def assess_scope_source_completeness(register: dict[str, Any], workpack: dict[str, Any], hash_register: dict[str, Any]) -> dict[str, Any]:
    """Check core scope/source mapping without requiring individual legal approvals."""
    boundary = register.get("scope_boundary") or {}
    core_ids = set(boundary.get("in_scope_rule_ids") or ())
    workpack_rows = {row.get("rule_id"): row for row in workpack.get("rules", [])}
    rule_sources = {pair[0]: pair[1] for pair in hash_register.get("rules", []) if isinstance(pair, list) and len(pair) == 2}
    sources = {row.get("source_id"): row for row in hash_register.get("sources", []) if isinstance(row, dict) and row.get("source_id")}
    missing = []
    integrity_status_counts: dict[str, int] = {}
    for rule_id in sorted(core_ids):
        row = workpack_rows.get(rule_id) or {}
        source = row.get("source_validation") or {}
        source_id = row.get("source_hash_source_id") or source.get("source_capture_source_id")
        digest = source.get("source_capture_sha256")
        candidate_provisions = source.get("candidate_exact_provisions") or []
        locator_check = source.get("captured_text_locator_verification") or {}
        locator_rows = locator_check.get("provision_locators") or []
        locators_verified = (
            locator_check.get("status") == "LOCATOR_FOUND_IN_CAPTURED_TEXT"
            and bool(locator_rows)
            and all(item.get("locator_found") is True for item in locator_rows)
        )
        source_url = source.get("primary_source_url")
        mapped_source_id = rule_sources.get(rule_id)
        captured = sources.get(mapped_source_id) if mapped_source_id else None
        status = source.get("source_capture_status")
        capture_present = bool(status) and status not in {"DOWNLOAD_FAILED", "NOT_CAPTURED", "MISSING", "REJECTED"}
        if status:
            integrity_status_counts[status] = integrity_status_counts.get(status, 0) + 1
        if not (candidate_provisions and locators_verified and _nonempty(source_url) and _sha(digest)
                and mapped_source_id == source_id and captured
                and captured.get("sha256") == digest and capture_present):
            missing.append(rule_id)
    return {
        "scope_class": "IN_SCOPE_RJSC",
        "expected_rule_count": 28,
        "checked_rule_count": len(core_ids),
        "complete": len(core_ids) == 28 and not missing,
        "missing_or_incomplete_rule_ids": missing,
        "capture_integrity_status_counts": integrity_status_counts,
        "provision_text_locator_checks_required": True,
        "legal_approval_records_required": False,
        "legal_authenticity_established": False,
        "legal_effect_established": False,
        "scoring_release_authorized": False,
    }



def assess_captured_source_bytes(hash_register: dict[str, Any], root: Path = ROOT) -> dict[str, Any]:
    """Verify actual artifact bytes; metadata hashes alone never prove capture integrity."""
    rows = hash_register.get("sources")
    if not isinstance(rows, list):
        return {"checked_source_count": 0, "verified_byte_count": 0, "complete": False,
                "errors": ["source hash register has no sources array"], "sources": []}
    errors: list[str] = []
    results: list[dict[str, Any]] = []
    seen: set[str] = set()
    verified = 0
    for row in rows:
        if not isinstance(row, dict):
            errors.append("source row is not an object")
            continue
        source_id = row.get("source_id")
        relative_path = row.get("artifact_path")
        expected_hash = row.get("sha256")
        expected_bytes = row.get("bytes")
        row_errors: list[str] = []
        if not _nonempty(source_id):
            row_errors.append("SOURCE_ID_MISSING")
        elif source_id in seen:
            row_errors.append("DUPLICATE_SOURCE_ID")
        else:
            seen.add(source_id)
        if not _nonempty(relative_path):
            row_errors.append("ARTIFACT_PATH_MISSING")
            artifact = None
        else:
            candidate = (root / relative_path).resolve()
            try:
                candidate.relative_to(root.resolve())
            except ValueError:
                row_errors.append("ARTIFACT_PATH_ESCAPES_REPOSITORY")
                candidate = None
            artifact = candidate
        if not _sha(expected_hash):
            row_errors.append("EXPECTED_SHA256_INVALID")
        if not isinstance(expected_bytes, int) or isinstance(expected_bytes, bool) or expected_bytes <= 0:
            row_errors.append("EXPECTED_BYTE_COUNT_INVALID")
        actual_hash = None
        actual_bytes = None
        if artifact is not None:
            try:
                payload = artifact.read_bytes()
                actual_bytes = len(payload)
                import hashlib
                actual_hash = hashlib.sha256(payload).hexdigest()
                if _sha(expected_hash) and actual_hash != expected_hash:
                    row_errors.append("CAPTURED_BYTES_SHA256_MISMATCH")
                if isinstance(expected_bytes, int) and not isinstance(expected_bytes, bool) and actual_bytes != expected_bytes:
                    row_errors.append("CAPTURED_BYTES_LENGTH_MISMATCH")
            except OSError:
                row_errors.append("CAPTURED_ARTIFACT_NOT_FOUND_OR_UNREADABLE")
        if row.get("capture_status") not in {"BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED", "CAPTURED"}:
            row_errors.append("CAPTURE_STATUS_NOT_CAPTURED")
        if not row_errors:
            verified += 1
        errors.extend(f"{source_id or '<unknown>'}:{item}" for item in row_errors)
        results.append({
            "source_id": source_id,
            "artifact_path": relative_path,
            "expected_sha256": expected_hash,
            "actual_sha256": actual_hash,
            "expected_bytes": expected_bytes,
            "actual_bytes": actual_bytes,
            "byte_integrity_verified": not row_errors,
            "errors": row_errors,
            "legal_authenticity_established": False,
            "legal_effect_approved": False,
        })
    # Reconcile the per-source byte inventory with the register's independent
    # URL-capture run summary. A successful check of the 11 retained source
    # records must not hide a failed URL (notably the distinct INC-006 BIDA
    # guideline URL) or a rule-to-source reference that points nowhere.
    latest = hash_register.get("latest_capture") or {}
    failed_records = latest.get("failed_source_records") or []
    recorded_urls = latest.get("unique_recorded_source_urls")
    captured_urls = latest.get("captured_source_urls")
    failed_urls = latest.get("failed_or_rejected_source_urls")
    rule_pairs = hash_register.get("rules")
    source_ids = {row.get("source_id") for row in rows if isinstance(row, dict)}
    mapping_errors: list[str] = []
    if not isinstance(rule_pairs, list) or len(rule_pairs) != 85:
        mapping_errors.append("RULE_SOURCE_MAPPING_COUNT_NOT_85")
    else:
        mapped_rule_ids: set[str] = set()
        for pair in rule_pairs:
            if not isinstance(pair, list) or len(pair) != 2 or not all(_nonempty(v) for v in pair):
                mapping_errors.append("MALFORMED_RULE_SOURCE_MAPPING")
                continue
            rule_id, source_id = pair
            if rule_id in mapped_rule_ids:
                mapping_errors.append(f"DUPLICATE_RULE_SOURCE_MAPPING:{rule_id}")
            mapped_rule_ids.add(rule_id)
            if source_id not in source_ids:
                mapping_errors.append(f"RULE_SOURCE_REFERENCE_NOT_IN_CAPTURE_INVENTORY:{rule_id}:{source_id}")
        if len(mapped_rule_ids) != 85:
            mapping_errors.append("RULE_SOURCE_MAPPING_IDENTITY_COUNT_NOT_85")
    url_summary_valid = (
        isinstance(recorded_urls, int) and not isinstance(recorded_urls, bool)
        and isinstance(captured_urls, int) and not isinstance(captured_urls, bool)
        and isinstance(failed_urls, int) and not isinstance(failed_urls, bool)
        and recorded_urls == captured_urls + failed_urls
        and failed_urls == len(failed_records)
    )
    if not url_summary_valid:
        errors.append("LATEST_CAPTURE_URL_SUMMARY_INCONSISTENT")
    url_capture_complete = url_summary_valid and failed_urls == 0
    if not url_capture_complete:
        errors.append("REGISTERED_SOURCE_URL_CAPTURE_INCOMPLETE")
    errors.extend(mapping_errors)
    byte_integrity_complete = bool(results) and verified == len(results) and not any(
        item for item in errors if not item.startswith("REGISTERED_SOURCE_URL_CAPTURE_INCOMPLETE")
    )
    return {
        "checked_source_count": len(results),
        "verified_byte_count": verified,
        "byte_integrity_complete_for_registered_artifacts": byte_integrity_complete,
        "registered_source_url_count": recorded_urls,
        "captured_source_url_count": captured_urls,
        "failed_source_url_count": failed_urls,
        "failed_source_records": failed_records,
        "source_url_capture_complete": url_capture_complete,
        "rule_source_mapping_count": len(rule_pairs) if isinstance(rule_pairs, list) else 0,
        "rule_source_mapping_errors": mapping_errors,
        "complete": byte_integrity_complete and url_capture_complete and not mapping_errors,
        "errors": errors,
        "sources": results,
        "policy": "BYTE_INTEGRITY_ONLY_NOT_LEGAL_AUTHENTICATION_OR_APPROVAL",
    }


def _date(value: Any) -> bool:
    if not _nonempty(value): return False
    try: date.fromisoformat(value[:10]); return True
    except (TypeError, ValueError): return False

def assess_rule(rule: dict[str, Any]) -> dict[str, Any]:
    identity=rule.get("canonical_identity") or {}
    authority=rule.get("authority") or {}
    source=authority.get("source_validation") or {}
    proposition=authority.get("current_source_claim") or {}
    scope=(rule.get("applicability") or {}).get("manifest_scope") or {}
    facts=(rule.get("fact_schema") or {}).get("required_facts") or []
    evidence=rule.get("evidence_contract") or {}
    temporal=rule.get("temporal") or {}
    interval=temporal.get("rule_interval") or {}
    runtime=rule.get("runtime_mapping") or {}
    evaluator=runtime.get("evaluator") or {}
    legal=rule.get("legal_review") or {}
    product=rule.get("product_decision") or {}
    fact_complete=bool(facts) and all(
        fact.get("mapping_status")=="VERIFIED"
        and bool(fact.get("candidate_evidence_contract"))
        and fact["candidate_evidence_contract"].get("issuer_status")=="VERIFIED"
        and fact["candidate_evidence_contract"].get("status")=="VERIFIED"
        and any(link.get("status")=="VERIFIED" for link in fact.get("evidence_links",[]))
        for fact in facts)
    evidence_complete=(evidence.get("collection_and_verification_status")=="VERIFIED"
        and evidence.get("evidence_role_status")=="VERIFIED" and bool(evidence.get("evidence_roles"))
        and all(role.get("issuer_status")=="VERIFIED" for role in evidence.get("evidence_roles",[])))
    scope_complete=(scope.get("status")=="ASSESSED" and
        (bool(scope.get("entity_types")) or bool(scope.get("conditions")) or bool(scope.get("exclusions"))))
    interval_complete=(interval.get("status")=="RESOLVED" and _date(interval.get("from"))
        and (interval.get("to") is None or _date(interval.get("to")))
        and authority.get("amendment_completeness")=="COMPLETE")
    primary=authority.get("primary_instrument") or {}
    authority_complete=(_nonempty(primary.get("title")) and _nonempty(primary.get("url"))
        and (bool(source.get("confirmed_exact_provisions")) or
             (source.get("approved_provision_exception") or {}).get("status")=="APPROVED")
        and source.get("exact_provision_verification_status")=="VERIFIED"
        and _sha(source.get("source_capture_sha256")))
    identity_complete=(identity.get("alias_resolution_status")=="RESOLVED"
        and _nonempty(identity.get("canonical_rule_uuid")) and _nonempty(identity.get("source_namespace"))
        and _nonempty(identity.get("identity_rationale")))
    proposition_complete=(_nonempty(proposition.get("requirement")) and
        proposition.get("verification_status")=="VERIFIED")
    runtime_complete=(_nonempty(runtime.get("evaluator_source")) and _nonempty(evaluator.get("source_commit"))
        and _sha(evaluator.get("artifact_sha256")) and evaluator.get("emitted_rule_ids_tested") is True)
    legal_complete=(legal.get("status")=="APPROVED" and _nonempty(legal.get("reviewer_id"))
        and _nonempty(legal.get("reviewer_qualification")) and _date(legal.get("reviewed_at"))
        and _nonempty(legal.get("review_basis")) and _sha(legal.get("reviewed_payload_sha256")))
    product_complete=(product.get("status")=="APPROVED" and _nonempty(product.get("decision_owner"))
        and _date(product.get("decided_at")) and _nonempty(product.get("decision_basis")))
    gates={"canonical_identity":identity_complete,"primary_authority_and_artifact":authority_complete,
        "legal_proposition":proposition_complete,"company_applicability":scope_complete,
        "fact_to_evidence_mapping":fact_complete,"evidence_issuer_authentication":evidence_complete,
        "operative_interval_and_amendment_history":interval_complete,"runtime_mapping_and_tests":runtime_complete,
        "qualified_legal_review":legal_complete,"product_owner_disposition":product_complete}
    return {"rule_id":rule.get("rule_id"),"gates":gates,"ready":all(gates.values())}

def validate(register: dict[str, Any], workpack: dict[str, Any], manifest: dict[str, Any]):
    errors=[]
    rules=register.get("rules")
    if register.get("canonical_rule_count") != 85 or register.get("jurisdiction") != "BD":
        errors.append("register metadata must declare canonical_rule_count=85 and jurisdiction=BD")
    if register.get("status_policy") != "FAIL_CLOSED_NO_INFERRED_LEGAL_VERIFICATION":
        errors.append("register status policy must remain fail-closed")
    if not isinstance(rules,list) or len(rules)!=85:
        return errors + [f"register must contain exactly 85 rows; found {len(rules) if isinstance(rules,list) else 'non-list'}"],[]
    ids=[row.get("rule_id") for row in rules]
    if len(set(ids))!=len(ids): errors.append("duplicate rule_id values in consolidated register")
    for label,source in (("workpack",workpack),("provenance manifest",manifest)):
        source_ids=[row.get("rule_id") for row in source.get("rules",[])]
        if len(source_ids)!=85 or set(source_ids)!=set(ids):
            errors.append(f"{label} rule identities do not match the consolidated 85-rule set")
    required=("rule_id","rule_name","recorded_statutory_basis","canonical_identity","authority",
        "applicability","fact_schema","evidence_contract","temporal","runtime_mapping",
        "legal_review","product_decision","release")
    for row in rules:
        missing=[key for key in required if key not in row]
        if missing: errors.append(f"{row.get('rule_id')}: missing register fields {', '.join(missing)}")
        result=assess_rule(row)
        if row.get("release",{}).get("score_eligible") is True and not result["ready"]:
            errors.append(f"{row.get('rule_id')}: score_eligible is true while one or more legal gates are incomplete")
        if row.get("record_status")=="VERIFIED" and not result["ready"]:
            errors.append(f"{row.get('rule_id')}: VERIFIED status lacks complete gates")
    all_ready=all(assess_rule(row)["ready"] for row in rules)
    any_score_eligible=any(row.get("release",{}).get("score_eligible") is True for row in rules)
    source_reconciled=(register.get("source_reconciliation",{}).get("discrepancy_status")=="RECONCILED" and register.get("source_reconciliation",{}).get("discrepancy_resolved") is True)
    if register.get("legal_release_authorized") is True and not (all_ready and source_reconciled):
        errors.append("legal release authorization is true while rule gates or source reconciliation remain incomplete")
    if register.get("scoring_release_authorized") is True and not (all_ready and source_reconciled):
        errors.append("scoring release authorization is true while rule gates or source reconciliation remain incomplete")
    if any_score_eligible and not (all_ready and source_reconciled and register.get("scoring_release_authorized") is True):
        errors.append("partial score eligibility is forbidden; all 85 gates and the global scoring release must be complete")
    if register.get("legal_verification_status") == "COMPLETE" and not all_ready:
        errors.append("legal_verification_status cannot be COMPLETE while one or more rule gates are incomplete")
    boundary=register.get("scope_boundary",{})
    if (boundary.get("expected_out_of_scope_rule_count") != 16 or boundary.get("expected_in_scope_rule_count") != 28 or boundary.get("expected_conditional_rule_count") != 41):
        errors.append("scope boundary must declare 28 core, 41 conditional and 16 excluded rules")
    scope_test=ROOT / boundary.get("runtime_invariance_test_path","")
    if not scope_test.is_file() or boundary.get("runtime_invariance_test_name","") not in scope_test.read_text(encoding="utf-8"):
        errors.append("conditional-rule inactivity / excluded-rule invariance test is missing")
    try:
        from canonical_architecture.rjsc_scope import RJSC_IN_SCOPE_RULE_IDS, RJSC_PARTIAL_RULE_IDS, RJSC_OUT_OF_SCOPE_RULE_IDS
        if (len(RJSC_OUT_OF_SCOPE_RULE_IDS), len(RJSC_PARTIAL_RULE_IDS), len(RJSC_IN_SCOPE_RULE_IDS)) != (16, 41, 28):
            errors.append("RJSC scope registry must contain exactly 28 core, 41 conditional and 16 excluded rules")
        if sorted(RJSC_OUT_OF_SCOPE_RULE_IDS) != boundary.get("out_of_scope_rule_ids"):
            errors.append("consolidated register excluded IDs do not match the versioned RJSC scope registry")
        if sorted(RJSC_PARTIAL_RULE_IDS) != boundary.get("conditional_rule_ids"):
            errors.append("consolidated register conditional IDs do not match the versioned RJSC scope registry")
        if sorted(RJSC_IN_SCOPE_RULE_IDS) != boundary.get("in_scope_rule_ids"):
            errors.append("consolidated register core IDs do not match the versioned RJSC scope registry")
    except Exception as exc:
        errors.append(f"unable to load RJSC scope registry: {exc}")
    return errors,[assess_rule(row) for row in rules]

def build_report(register, assessments, errors):
    counts={}
    for item in assessments:
        for gate,passed in item["gates"].items(): counts[gate]=counts.get(gate,0)+int(passed)
    ready=sum(item["ready"] for item in assessments)
    return {"register_id":register.get("register_id"),"as_of_date":register.get("as_of_date"),
        "canonical_rule_count":len(assessments),"legally_ready_rule_count":ready,
        "legal_verification_status":"COMPLETE" if ready==85 and not errors and register.get("source_reconciliation",{}).get("discrepancy_status")=="RECONCILED" and register.get("source_reconciliation",{}).get("discrepancy_resolved") is True else "NOT_ESTABLISHED",
        "legal_verification_complete":ready==85 and not errors and register.get("source_reconciliation",{}).get("discrepancy_status")=="RECONCILED" and register.get("source_reconciliation",{}).get("discrepancy_resolved") is True,
        "legal_release_authorized":ready==85 and not errors and register.get("source_reconciliation",{}).get("discrepancy_resolved") is True and register.get("legal_release_authorized") is True,
        "scoring_release_authorized":ready==85 and not errors and register.get("source_reconciliation",{}).get("discrepancy_resolved") is True and register.get("scoring_release_authorized") is True,
        "scope_out_of_scope_rule_count":register.get("scope_boundary",{}).get("expected_out_of_scope_rule_count"),
        "event_specific_guardrails":register.get("event_specific_guardrails",{}),
        "gate_pass_counts":counts,"unready_rule_ids":[x["rule_id"] for x in assessments if not x["ready"]],
        "structural_errors":errors,"source_reconciliation":register.get("source_reconciliation",{})}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--register",type=Path,default=REGISTER)
    parser.add_argument("--workpack",type=Path,default=WORKPACK)
    parser.add_argument("--manifest",type=Path,default=MANIFEST)
    parser.add_argument("--hash-register",type=Path,default=HASH_REGISTER)
    parser.add_argument("--scope-source-completeness-check",action="store_true",help="check 28 core source/provision mappings without individual legal-approval records")
    parser.add_argument("--captured-bytes-check",action="store_true",help="verify each hash-register artifact's actual bytes, length and SHA-256")
    parser.add_argument("--report",type=Path)
    parser.add_argument("--legal-completeness-check",action="store_true",
        help="exit non-zero unless all 85 legal gates and source reconciliation are complete")
    parser.add_argument("--release-check",action="store_true",
        help="exit non-zero unless legal completeness and explicit legal/score release dispositions are complete")
    args=parser.parse_args()
    register,workpack,manifest,hash_register=_load(args.register),_load(args.workpack),_load(args.manifest),_load(args.hash_register)
    errors,assessments=validate(register,workpack,manifest)
    report=build_report(register,assessments,errors)
    scope_source=assess_scope_source_completeness(register,workpack,hash_register)
    report["scope_source_completeness"]=scope_source
    captured_bytes=assess_captured_source_bytes(hash_register)
    report["captured_source_byte_integrity"]=captured_bytes
    if args.report:
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,indent=2))
    if errors: return 2
    if args.scope_source_completeness_check and not scope_source["complete"]:
        print("SCOPE/SOURCE COMPLETENESS BLOCKED: core RJSC source mappings are incomplete.",file=sys.stderr)
        return 1
    if args.captured_bytes_check and not captured_bytes["complete"]:
        print("SOURCE BYTE INTEGRITY BLOCKED: one or more registered artifacts are missing or do not match their recorded bytes/hash.",file=sys.stderr)
        return 1
    if args.legal_completeness_check and report["legal_verification_status"]!="COMPLETE":
        print("LEGAL COMPLETENESS BLOCKED: one or more legal verification gates remain incomplete.",file=sys.stderr)
        return 1
    if args.release_check and report["legal_verification_status"]!="COMPLETE":
        print("LEGAL RELEASE BLOCKED: one or more of the 85 rule-specific gates remain incomplete.",file=sys.stderr)
        return 1
    return 0

if __name__=="__main__": raise SystemExit(main())
