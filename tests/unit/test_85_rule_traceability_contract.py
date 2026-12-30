from __future__ import annotations

import json
import re
import uuid
from pathlib import Path

REGISTER = (
    Path(__file__).resolve().parents[2]
    / "docs"
    / "legal"
    / "85_rule_consolidated_authority_register_v1.json"
)
REQUIRED_SECTIONS = {
    "identity",
    "statutory_mapping",
    "primary_source",
    "legal_effect",
    "rule_proposition",
    "applicability",
    "fact_mapping",
    "evidence_mapping",
    "legal_approval",
}
UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-5[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
)


def load_register():
    return json.loads(REGISTER.read_text(encoding="utf-8"))


def test_all_85_rules_have_complete_traceability_sections_and_stable_uuids():
    register = load_register()
    rows = register["rules"]
    assert register["canonical_rule_count"] == 85
    assert len(rows) == 85
    assert len({row["rule_id"] for row in rows}) == 85

    uuids = []
    for row in rows:
        trace = row["traceability_contract"]
        assert REQUIRED_SECTIONS <= trace.keys(), row["rule_id"]
        assert trace["identity"]["canonical_rule_id"] == row["rule_id"]
        canonical_uuid = trace["identity"]["canonical_rule_uuid"]
        assert UUID_RE.fullmatch(canonical_uuid), row["rule_id"]
        assert canonical_uuid == str(
            uuid.uuid5(uuid.NAMESPACE_DNS, "nlc.bd.rule.v1:" + row["rule_id"])
        )
        uuids.append(canonical_uuid)
        assert trace["statutory_mapping"]["candidate_provisions"] is not None
        assert trace["primary_source"]["official_source_url"]
        assert "operative_interval_status" in trace["legal_effect"]
        assert "proposition_status" in trace["rule_proposition"]
        assert trace["applicability"]["scope_class"] in {
            "IN_SCOPE_RJSC", "PARTIAL", "OUT_OF_SCOPE"
        }
        assert isinstance(trace["fact_mapping"]["required_facts"], list)
        assert isinstance(trace["evidence_mapping"]["evidence_roles"], list)
        approval = trace["legal_approval"]
        if approval["approval_status"] == "APPROVED":
            assert approval["reviewer_id"]
            assert approval["reviewer_qualification"]
            assert approval["reviewed_at"]
            assert approval["reviewed_payload_sha256"]
            assert approval["approved_snapshot_digest"]
        else:
            assert approval["approved_snapshot_digest"] is None

    assert len(set(uuids)) == 85


def test_no_unapproved_rule_is_promoted_to_legally_resolved_or_score_eligible():
    register = load_register()
    assert register["legal_verification_status"] != "RESOLVED"
    assert register["legal_release_authorized"] is False
    assert register["scoring_release_authorized"] is False
    for row in register["rules"]:
        trace = row["traceability_contract"]
        if trace["legal_approval"]["approval_status"] != "APPROVED":
            assert row["record_status"] == "UNRESOLVED"
            assert row["release"]["score_eligible"] is False


def test_inc006_remains_conditional_and_non_scoring():
    register = load_register()
    row = next(row for row in register["rules"] if row["rule_id"] == "INC-006")
    trace = row["traceability_contract"]
    assert trace["applicability"]["scope_class"] == "PARTIAL"
    assert trace["applicability"]["conditional_module_only"] is True
    assert trace["applicability"]["scoring_eligible"] is False
    assert trace["legal_approval"]["approval_status"] == "NOT_APPROVED"


def test_source_hash_mismatches_are_explicit_not_silently_accepted():
    register = load_register()
    for row in register["rules"]:
        source = row["traceability_contract"]["primary_source"]
        if source["hash_consistency_status"] != "MATCHED":
            assert source["status"] == "SOURCE_EVIDENCE_RECONCILIATION_REQUIRED"
