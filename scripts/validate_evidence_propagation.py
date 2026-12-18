import json
import sys
from pathlib import Path

BASE = Path("docs/legal")

def load(name):
    return json.loads((BASE / name).read_text(encoding="utf-8"))

def main():
    errors = []

    h = load("85_rule_source_hash_register_v1.json")
    w = load("85_rule_source_and_evidence_workpack_v1.json")
    a = load("85_rule_consolidated_authority_register_v1.json")

    records = {}
    for rec in h.get("sources", []) + h.get("related_sources", []):
        sid = rec.get("source_id")
        if sid and rec.get("sha256"):
            records[sid] = rec

    mapping = {}
    for pair in h.get("rules", []):
        if not isinstance(pair, list) or len(pair) != 2:
            errors.append(f"Invalid mapping row: {pair!r}")
            continue
        rid, sid = pair
        if rid in mapping:
            errors.append(f"Duplicate mapping: {rid}")
        mapping[rid] = sid

    work = {r["rule_id"]: r for r in w.get("rules", [])}
    authority = {r["rule_id"]: r for r in a.get("rules", [])}

    if len(work) != 85:
        errors.append(f"Expected 85 workpack rules; found {len(work)}")
    if len(authority) != 85:
        errors.append(f"Expected 85 authority rules; found {len(authority)}")

    if len(mapping) != 84:
        errors.append(f"Expected 84 explicit mappings; found {len(mapping)}")

    if set(mapping) - set(work):
        errors.append("Mapping contains unknown rule IDs")

    allowed = {
        "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED",
        "HISTORICAL_BYTES_CAPTURED_NOT_REVALIDATED_IN_LATEST_ARTIFACT",
        "SOURCE_NOT_ARCHIVED",
    }

    hashed = 0
    unresolved = []

    for rid, rule in work.items():
        sid = mapping.get(rid)
        rec = records.get(sid) if sid else None
        expected_hash = rec.get("sha256") if rec else None

        actual_hash = rule.get("source_document_hash")
        actual_sid = rule.get("source_hash_source_id")
        status = rule.get("source_hash_status")

        if status not in allowed:
            errors.append(f"{rid}: invalid/missing hash status {status!r}")

        if expected_hash:
            hashed += 1
            if actual_hash != expected_hash:
                errors.append(f"{rid}: propagated hash does not match mapped source")
            if actual_sid != sid:
                errors.append(f"{rid}: propagated source ID does not match mapping")
            if status != rec.get("capture_status"):
                errors.append(f"{rid}: capture status differs from source record")
            sv = rule.get("source_validation") or {}
            if sv.get("source_capture_sha256") != expected_hash:
                errors.append(f"{rid}: source_validation hash missing or mismatched")
        else:
            unresolved.append(rid)
            if actual_hash is not None:
                errors.append(f"{rid}: hash exists without a mapped captured source")
            if actual_sid is not None:
                errors.append(f"{rid}: source ID exists without a captured source")
            if status != "SOURCE_NOT_ARCHIVED":
                errors.append(f"{rid}: unresolved source status is incorrect")

        ar = authority.get(rid)
        if ar is None:
            errors.append(f"{rid}: missing authority rule")
        elif (
            ar.get("source_hash") != actual_hash
            or ar.get("source_hash_source_id") != actual_sid
            or ar.get("source_hash_status") != status
        ):
            errors.append(f"{rid}: authority/workpack hash fields differ")

    if hashed != 84:
        errors.append(f"Expected 84 propagated hashes; found {hashed}")
    if unresolved != ["INC-006"]:
        errors.append(f"Expected only INC-006 unresolved; found {unresolved!r}")

    for key in ("legal_release_authorized", "scoring_release_authorized"):
        if a.get(key) is not False:
            errors.append(f"Authority {key} must remain explicitly false")

    if errors:
        print("VALIDATION FAILED:")
        for error in errors:
            print(" -", error)
        return 1

    print("VALIDATION PASSED")
    print("Mapped and propagated hashes:", hashed, "/ 84")
    print("Unresolved:", unresolved)
    print("Legal release:", a["legal_release_authorized"])
    print("Scoring release:", a["scoring_release_authorized"])
    return 0

if __name__ == "__main__":
    sys.exit(main())
