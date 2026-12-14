"""Data-integrity audit of source-hash propagation.

This script establishes ONE conclusion:
  Every field the propagation script writes matches the hash register's
  expectations, and every rule without an expected hash is explicitly
  unresolved (all null + SOURCE_NOT_ARCHIVED).

This script does NOT establish:
  - Legal authenticity of any captured source
  - Correct interpretation of any statutory provision
  - Operative interval or amendment completeness
  - Counsel approval (gate 9) or product-owner disposition (gate 10)
  - Readiness to enable any rule in the deadline registry

Those remain at 0/85 regardless of what this script reports.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from collections import defaultdict

BASE = Path("docs/legal")
EXPECTED_MAPPING_COUNT = 84   # per hash_register.latest_capture.rules_with_primary_source_hash_count
EXPECTED_RULE_COUNT = 85      # canonical_rule_count


def load(name: str) -> dict:
    return json.loads((BASE / name).read_text(encoding="utf-8"))


def parse_rule_mapping(register: dict) -> dict[str, str]:
    """Handle both mapping shapes: [rid, sid] pairs OR dicts."""
    rows = register.get("rules") or []
    out: dict[str, str] = {}
    for row in rows:
        if isinstance(row, (list, tuple)) and len(row) == 2:
            rid, sid = row
            if rid and sid:
                out[rid] = sid
        elif isinstance(row, dict):
            rid = row.get("rule_id")
            sid = row.get("source_id")
            if rid and sid:
                out[rid] = sid
        else:
            print(f"WARNING: unrecognized mapping row shape: {row!r}")
    return out


def source_index(register: dict) -> dict[str, dict]:
    idx: dict[str, dict] = {}
    for bucket in ("sources", "related_sources"):
        for rec in register.get(bucket) or []:
            sid = rec.get("source_id")
            if sid and rec.get("sha256"):
                idx[sid] = rec
    return idx


def check_rule(
    rule: dict,
    authority_rule: dict | None,
    expected_hash: str | None,
    expected_sid: str | None,
    expected_status: str | None,
) -> list[str]:
    """Return list of failure strings. Empty list = this rule is consistent."""
    fails: list[str] = []
    rid = rule["rule_id"]
    sv = rule.get("source_validation") or {}

    top_hash = rule.get("source_document_hash")
    top_sid  = rule.get("source_hash_source_id")
    top_status = rule.get("source_hash_status")

    # Nested required fields (per validate_evidence_propagation.py)
    nested_hash   = sv.get("source_capture_sha256")
    nested_status = sv.get("source_capture_status")
    nested_sid    = sv.get("source_capture_source_id")
    nested_url    = sv.get("source_capture_url")

    # Authority mirrors
    auth_hash   = (authority_rule or {}).get("source_hash")
    auth_status = (authority_rule or {}).get("source_hash_status")

    if expected_hash is None:
        # Case A: no captured source expected — every field MUST be null/None/STATUS
        for field, actual in [
            ("source_document_hash", top_hash),
            ("source_hash_source_id", top_sid),
            ("source_validation.source_capture_sha256", nested_hash),
            ("source_validation.source_capture_source_id", nested_sid),
            ("source_validation.source_capture_url", nested_url),
        ]:
            if actual is not None:
                fails.append(f"{rid}: expected None for {field}, got {actual!r}")
        if top_status != "SOURCE_NOT_ARCHIVED":
            fails.append(f"{rid}: status should be SOURCE_NOT_ARCHIVED, got {top_status!r}")
        if nested_status != "SOURCE_NOT_ARCHIVED":
            fails.append(f"{rid}: nested status should be SOURCE_NOT_ARCHIVED, got {nested_status!r}")
        if auth_hash is not None:
            fails.append(f"{rid}: authority hash should be None, got {auth_hash!r}")
        if auth_status != "SOURCE_NOT_ARCHIVED":
            fails.append(f"{rid}: authority status should be SOURCE_NOT_ARCHIVED, got {auth_status!r}")
        return fails

    # Case B: expected hash exists — every field MUST match
    if top_hash != expected_hash:
        fails.append(f"{rid}: source_document_hash mismatch")
    if nested_hash != expected_hash:
        fails.append(f"{rid}: nested source_capture_sha256 mismatch")
    if auth_hash != expected_hash:
        fails.append(f"{rid}: authority source_hash mismatch")

    if top_sid != expected_sid:
        fails.append(f"{rid}: source_hash_source_id mismatch (got {top_sid!r})")
    if nested_sid != expected_sid:
        fails.append(f"{rid}: nested source_capture_source_id mismatch (got {nested_sid!r})")

    if top_status != expected_status:
        fails.append(f"{rid}: source_hash_status mismatch (got {top_status!r})")
    if nested_status != expected_status:
        fails.append(f"{rid}: nested source_capture_status mismatch (got {nested_status!r})")
    if auth_status != expected_status:
        fails.append(f"{rid}: authority source_hash_status mismatch (got {auth_status!r})")

    if nested_url is None:
        fails.append(f"{rid}: nested source_capture_url is None")

    return fails


def main() -> int:
    h = load("85_rule_source_hash_register_v1.json")
    w = load("85_rule_source_and_evidence_workpack_v1.json")
    a = load("85_rule_consolidated_authority_register_v1.json")

    sources = source_index(h)
    rule_to_src = parse_rule_mapping(h)
    workpack_rules = w.get("rules", []) or []
    auth_by_rule = {r["rule_id"]: r for r in (a.get("rules") or [])}

    # ── FAIL-CLOSED MAPPING COVERAGE CHECK ─────────────────────────────
    workpack_ids = {r["rule_id"] for r in workpack_rules}
    missing = sorted(workpack_ids - set(rule_to_src))
    extra   = sorted(set(rule_to_src) - workpack_ids)

    print("═" * 100)
    print("MAPPING COVERAGE (fail-closed)")
    print("═" * 100)
    print(f"  register mappings:  {len(rule_to_src)} (expected {EXPECTED_MAPPING_COUNT})")
    print(f"  workpack rules:     {len(workpack_ids)} (expected {EXPECTED_RULE_COUNT})")
    print(f"  missing mappings:   {missing}")
    print(f"  extra mappings:     {extra}")

    if len(rule_to_src) != EXPECTED_MAPPING_COUNT:
        print(f"❌ FATAL: mapping count {len(rule_to_src)} != expected {EXPECTED_MAPPING_COUNT}")
        return 2
    if len(workpack_ids) != EXPECTED_RULE_COUNT:
        print(f"❌ FATAL: rule count {len(workpack_ids)} != expected {EXPECTED_RULE_COUNT}")
        return 2
    if len(missing) != 1 or missing != ["INC-006"]:
        print(f"❌ FATAL: expected missing == ['INC-006'], got {missing}")
        return 2
    if extra:
        print(f"❌ FATAL: extra mappings not in workpack: {extra}")
        return 2
    print("✅ Mapping coverage matches expected invariant (84 mapped, INC-006 unresolved)\n")

    # ── PER-RULE FIELD-CONSISTENCY CHECK ───────────────────────────────
    all_failures: list[str] = []
    per_rule_pass = 0
    for rule in workpack_rules:
        rid = rule["rule_id"]
        sid = rule_to_src.get(rid)
        src = sources.get(sid) if sid else None
        expected_hash = src.get("sha256") if src else None
        expected_status = src.get("capture_status") if src else "SOURCE_NOT_ARCHIVED"
        fails = check_rule(rule, auth_by_rule.get(rid), expected_hash, sid, expected_status)
        if fails:
            all_failures.extend(fails)
        else:
            per_rule_pass += 1

    print("═" * 100)
    print("PER-RULE CONSISTENCY (data-integrity only, NOT legal verification)")
    print("═" * 100)
    print(f"  rules passing all field checks: {per_rule_pass}/{len(workpack_rules)}")
    if all_failures:
        print(f"  failures ({len(all_failures)}):")
        for f in all_failures[:30]:
            print(f"    ❌ {f}")
        if len(all_failures) > 30:
            print(f"    ... and {len(all_failures) - 30} more")

    # ── RELEASE FLAG INVENTORY (broad) ─────────────────────────────────
    print("\n" + "═" * 100)
    print("RELEASE FLAG INVENTORY")
    print("═" * 100)
    # Every known release-related field across both files
    flag_paths = [
        (a, "legal_release_authorized"),
        (a, "scoring_release_authorized"),
        (a, "LEGAL_SCORE_RELEASED"),
        (a, "legally_ready_rule_count"),
        (w, "legal_release_authorized"),
        (w, "scoring_release_authorized"),
        (w, "LEGAL_SCORE_RELEASED"),
        (w, "legally_ready_rule_count"),
    ]
    bad_flags: list[str] = []
    for obj, key in flag_paths:
        if key in obj:
            v = obj[key]
            print(f"  {key:<32} = {v}")
            if key != "legally_ready_rule_count" and v not in (False, None):
                bad_flags.append(f"{key}={v}")
            if key == "legally_ready_rule_count" and v not in (0, None):
                bad_flags.append(f"{key}={v}")

    # ── NESTED LEGAL-REVIEW FIELDS (informational) ─────────────────────
    print("\n" + "═" * 100)
    print("LEGAL-REVIEW FIELDS (informational — requires counsel, not code)")
    print("═" * 100)
    legal_fields = (
        "reviewer", "reviewer_qualification", "reviewed_at",
        "reviewer_decision_reference", "confirmed_exact_provisions",
        "operative_interval_status", "legal_review_status",
    )
    for f in legal_fields:
        populated = sum(
            1 for r in workpack_rules
            if (r.get("source_validation") or {}).get(f)
        )
        print(f"  source_validation.{f:<30} {populated:>3}/85 populated")
    print("\n  These require qualified counsel sign-off (gate 9) and")
    print("  product-owner disposition (gate 10). Propagation cannot advance them.")

    # ── FINAL VERDICT ──────────────────────────────────────────────────
    print("\n" + "═" * 100)
    print("VERDICT")
    print("═" * 100)
    if all_failures:
        print(f"❌ DATA-INTEGRITY FAIL: {len(all_failures)} field mismatches")
        return 1
    if bad_flags:
        print(f"❌ RELEASE-FLAG FAIL: {bad_flags}")
        return 1
    print("✅ DATA-INTEGRITY PASS")
    print("   - all 84 mapped rules: every hash field consistent with register")
    print("   - INC-006: correctly SOURCE_NOT_ARCHIVED")
    print("   - release flags: all false / zero")
    print()
    print("⚠  This is NOT legal verification. Gates 2, 9, 10 remain at 0.")
    print("   Counsel sign-off required before any rule can be enabled.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
