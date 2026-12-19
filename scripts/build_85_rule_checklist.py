#!/usr/bin/env python3
"""Generate a 85-rule checklist and assert exact identity parity across five registers.
This validates register structure only; it does not authenticate law or authorize release.
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.validate_85_rule_authority_register import assess_rule, validate
LEGAL=ROOT/"docs/legal"
FILES={
 "authority":LEGAL/"85_rule_consolidated_authority_register_v1.json",
 "workpack":LEGAL/"85_rule_source_and_evidence_workpack_v1.json",
 "manifest":LEGAL/"85_rule_provenance_manifest.json",
 "intervals":LEGAL/"85_rule_operating_interval_register_v1.json",
 "hashes":LEGAL/"85_rule_source_hash_register_v1.json",
}
GATES={
 "canonical_identity":"Canonical rule identity resolved",
 "primary_authority_and_artifact":"Primary authority and captured artifact verified",
 "legal_proposition":"Rule proposition legally verified",
 "company_applicability":"Company applicability assessed",
 "fact_to_evidence_mapping":"Required facts mapped to evidence",
 "evidence_issuer_authentication":"Evidence issuer and collection authenticated",
 "operative_interval_and_amendment_history":"Operative interval and amendment chain resolved",
 "runtime_mapping_and_tests":"Runtime evaluator mapping and emitted IDs tested",
 "qualified_legal_review":"Qualified Bangladesh legal review approved",
 "product_owner_disposition":"Separate product-owner disposition approved",
}
def load(path):
 with path.open(encoding="utf-8") as f: return json.load(f)
def inventory(rows,label,errors):
 if not isinstance(rows,list):
  errors.append(f"{label}: rules must be an array"); return set()
 if label == "hashes":
  vals=[]
  for row in rows:
   if not isinstance(row,list) or len(row)!=2 or not isinstance(row[0],str):
    errors.append("hashes: malformed rule-to-source mapping row")
    continue
   vals.append(row[0])
 else:
  vals=[r.get("rule_id") for r in rows if isinstance(r,dict)]
  if len(vals)!=len(rows): errors.append(f"{label}: malformed row")
 duplicates=sorted({x for x in vals if vals.count(x)>1})
 if duplicates: errors.append(f"{label}: duplicate IDs {duplicates}")
 return {x for x in vals if isinstance(x,str) and x}
def assert_parity(data):
 errors=[]
 sets={k:inventory(v.get("rules"),k,errors) for k,v in data.items()}
 base=sets["authority"]
 for name,ids in sets.items():
  if len(ids)!=85: errors.append(f"{name}: expected 85 unique IDs, found {len(ids)}")
  if ids!=base: errors.append(f"{name}: missing={sorted(base-ids)} extra={sorted(ids-base)}")
 return {"assertion":"authority == workpack == manifest == intervals == source_hash_mapping",
         "expected_rule_count":85,"counts":{k:len(v) for k,v in sets.items()},
         "exact_id_parity":not errors,"errors":errors,"rule_ids":sorted(base)}
def build(data):
 auth=data["authority"]
 work={r["rule_id"]:r for r in data["workpack"]["rules"]}
 intervals={r["rule_id"]:r for r in data["intervals"]["rules"]}
 pairs=data["hashes"].get("rules",[])
 mapping={p[0]:p[1] for p in pairs if isinstance(p,list) and len(p)==2}
 sources={s.get("source_id"):s for s in data["hashes"].get("sources",[]) if isinstance(s,dict)}
 rows=[]
 for rule in sorted(auth["rules"],key=lambda r:r["rule_id"]):
  rid=rule["rule_id"]; gates=assess_rule(rule)["gates"]
  sv=(rule.get("authority") or {}).get("source_validation") or {}
  locator=sv.get("captured_text_locator_verification") or {}
  interval=intervals.get(rid,{})
  operative=interval.get("operative_interval") or {}
  source_id=mapping.get(rid); source=sources.get(source_id,{})
  checks=[{"key":k,"label":label,"passed":gates.get(k) is True,
           "status":"PASS" if gates.get(k) is True else "OPEN"} for k,label in GATES.items()]
  extras=[
   ("workpack_row",rid in work,"Matching workpack row exists"),
   ("interval_row",rid in intervals,"Matching operative-interval row exists"),
   ("source_hash_mapping",bool(source_id),"Rule-to-source hash mapping exists"),
   ("source_hash_record",bool(source),"Mapped source record exists"),
   ("source_digest_match",bool(sv.get("source_capture_sha256")) and sv.get("source_capture_sha256")==source.get("sha256"),"Rule and source SHA-256 agree"),
   ("candidate_locator",locator.get("status")=="LOCATOR_FOUND_IN_CAPTURED_TEXT" and bool(locator.get("provision_locators")) and all(x.get("locator_found") is True for x in locator.get("provision_locators",[])),"Candidate provision locator found in captured text"),
   ("operative_interval",operative.get("status")=="RESOLVED" and bool(operative.get("from")),"Rule-specific operative interval resolved"),
   ("amendment_chain",interval.get("amendment_completeness")=="COMPLETE","Amendment chain complete"),
   ("legal_authenticity",source.get("capture_status")=="LEGALLY_AUTHENTICATED","Source legally authenticated"),
  ]
  checks += [{"key":k,"label":label,"passed":bool(ok),"status":"PASS" if ok else "OPEN"} for k,ok,label in extras]
  rows.append({
   "rule_id":rid,"rule_name":rule.get("rule_name"),
   "recorded_statutory_basis":rule.get("recorded_statutory_basis"),
   "record_status":rule.get("record_status"),
   "candidate_provisions":(rule.get("authority") or {}).get("candidate_provisions",[]),
   "confirmed_provisions":sv.get("confirmed_exact_provisions",[]),
   "source_id":source_id,"source_sha256":source.get("sha256"),
   "source_capture_status":source.get("capture_status"),
   "operative_interval_status":operative.get("status"),
   "amendment_completeness":interval.get("amendment_completeness"),
   "legal_review_status":(rule.get("legal_review") or {}).get("status"),
   "product_decision_status":(rule.get("product_decision") or {}).get("status"),
   "score_eligible":(rule.get("release") or {}).get("score_eligible") is True,
   "checks":checks,"passed_check_count":sum(c["passed"] for c in checks),
   "total_check_count":len(checks),"legal_gate_ready":all(gates.values())})
 return {"checklist_schema_version":"1.0.0","source_register_id":auth.get("register_id"),
  "as_of_date":auth.get("as_of_date"),"canonical_rule_count":len(rows),
  "parity_assertion":assert_parity(data),
  "release_policy":"CHECKLIST_ONLY_NO_LEGAL_OR_SCORING_RELEASE_AUTHORITY",
  "legal_release_authorized":False,"scoring_release_authorized":False,"rules":rows}
def render_md(report):
 out=["# NLC 85-rule per-rule checklist","",f"- Register date: {report['as_of_date']}",
  f"- Rules: {report['canonical_rule_count']}/85",
  f"- Exact five-register ID parity: {report['parity_assertion']['exact_id_parity']}",
  "- Legal release: NOT AUTHORIZED","- Scoring release: NOT AUTHORIZED","",
  "A matching hash or found text locator does not establish legal authenticity, legal effect, or proposition fit.","",
  "| Rule | Statutory basis | Record | Legal gates | All checks | Capture | Interval |",
  "|---|---|---|---:|---:|---|---|"]
 for r in report["rules"]:
  basis=(r.get("recorded_statutory_basis") or "").replace("|","/")
  out.append(f"| {r['rule_id']} — {r['rule_name']} | {basis} | {r['record_status']} | {sum(c['passed'] for c in r['checks'][:10])}/10 | {r['passed_check_count']}/{r['total_check_count']} | {r.get('source_capture_status') or 'MISSING'} | {r.get('operative_interval_status') or 'MISSING'} |")
 out += ["","## Detailed per-rule checklist",""]
 for r in report["rules"]:
  out += [f"### {r['rule_id']} — {r['rule_name']}",
   f"- Basis: {r.get('recorded_statutory_basis') or 'NOT RECORDED'}",
   f"- Candidate provisions: {', '.join(r.get('candidate_provisions') or []) or 'NONE'}",
   f"- Confirmed provisions: {', '.join(r.get('confirmed_provisions') or []) or 'NONE'}",
   f"- Source ID: {r.get('source_id') or 'UNMAPPED'}; SHA-256: {r.get('source_sha256') or 'MISSING'}"]
  out += [f"- [{'x' if c['passed'] else ' '}] {c['label']} — {c['status']}" for c in r["checks"]]
  out.append("")
 return "\n".join(out)
def main():
 p=argparse.ArgumentParser()
 for k,v in FILES.items(): p.add_argument("--"+k,type=Path,default=v)
 p.add_argument("--check-only",action="store_true")
 p.add_argument("--json-out",type=Path,default=LEGAL/"85_rule_per_rule_checklist_v1.json")
 p.add_argument("--markdown-out",type=Path,default=LEGAL/"85_rule_per_rule_checklist_v1.md")
 a=p.parse_args(); data={k:load(getattr(a,k)) for k in FILES}
 parity=assert_parity(data)
 if not parity["exact_id_parity"]:
  print(json.dumps(parity,indent=2),file=sys.stderr); return 2
 errors,_=validate(data["authority"],data["workpack"],data["manifest"])
 if errors: print(json.dumps({"structural_errors":errors},indent=2),file=sys.stderr); return 2
 report=build(data)
 ids=[r["rule_id"] for r in report["rules"]]
 if len(ids)!=85 or len(set(ids))!=85: print("FAIL: checklist must contain exactly 85 unique rule IDs",file=sys.stderr); return 2
 if not a.check_only:
  a.json_out.parent.mkdir(parents=True,exist_ok=True); a.markdown_out.parent.mkdir(parents=True,exist_ok=True)
  a.json_out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
  a.markdown_out.write_text(render_md(report)+"\n",encoding="utf-8")
 print(json.dumps({"result":"PASS","rule_count":85,"exact_id_parity":True,
  "legal_gate_ready_count":sum(r["legal_gate_ready"] for r in report["rules"]),
  "legal_release_authorized":False,"scoring_release_authorized":False,
  "outputs":None if a.check_only else [str(a.json_out),str(a.markdown_out)]},indent=2))
 return 0
if __name__=="__main__": raise SystemExit(main())
