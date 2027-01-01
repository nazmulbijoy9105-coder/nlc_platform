"""Reconciliation contract for deadline candidates against the pinned 85-rule catalogue.

Identity matching is not legal approval. These tests intentionally prevent a
nearby but different rule from being used as a convenient alias.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CANDIDATES = ROOT / "docs/legal/private_ltd_deadline_registry_candidate_v1.json"
RECON = ROOT / "docs/legal/private_ltd_deadline_canonical_reconciliation_v1.json"
AUTHORITY = ROOT / "docs/legal/85_rule_consolidated_authority_register_v1.json"
HASHES = ROOT / "docs/legal/85_rule_source_hash_register_v1.json"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_all_candidate_rule_ids_exist_in_the_canonical_85_rule_catalogue():
    candidates = load(CANDIDATES)
    authority = load(AUTHORITY)
    canonical = {row["rule_id"] for row in authority["rules"]}
    assert authority["canonical_rule_count"] == 85
    assert len(canonical) == 85
    for row in candidates["records"]:
        assert set(row["canonical_rule_ids"]) <= canonical
        assert row["ledger_population_status"].startswith("BLOCKED_")



def test_first_auditor_one_month_deadline_maps_to_aud001_not_form_23b():
    candidates = load(CANDIDATES)
    first_auditor = next(
        x for x in candidates["records"]
        if x["candidate_id"] == "AUDITOR-FIRST-APPOINTMENT-1M"
    )
    form_23b = next(
        x for x in candidates["records"]
        if x["candidate_id"] == "FORM-23B-AUDITOR-NOTICE"
    )
    assert first_auditor["canonical_rule_ids"] == ["AUD-001"]
    assert first_auditor["period"] == 1
    assert first_auditor["unit"] == "CALENDAR_MONTHS"
    assert form_23b["canonical_rule_ids"] == []
    assert first_auditor["event_fact_connection"]["trigger_fact_key"] == "incorporation_date"
    assert first_auditor["event_fact_connection"]["computation_allowed"] is False


def test_every_candidate_has_a_fail_closed_event_fact_connection():
    candidates = load(CANDIDATES)
    for row in candidates["records"]:
        connection = row["event_fact_connection"]
        assert connection["trigger_fact_key"]
        assert connection["trigger_fact_required_status"] == "INDEPENDENTLY_VERIFIED"
        assert connection["runtime_event_types"]
        assert connection["fallback_if_unverified"] == "UNKNOWN"
        assert connection["computation_allowed"] is False

    schedule_x = next(
        x for x in candidates["records"]
        if x["candidate_id"] == "SCHEDULE-X-ANNUAL-RETURN"
    )
    assert schedule_x["event_fact_connection"]["runtime_event_types"] == [
        "FIRST_ANNUAL_LIST",
        "ANNUAL_RETURN",
    ]


def test_source_capture_matrix_records_one_hash_verified_staging_original():
    matrix = load(ROOT / "docs/legal/private_ltd_deadline_source_authentication_matrix_v1.json")
    assert matrix["staging_integrity_snapshot"]["legal_source_artifacts_rows"] == 12
    assert matrix["staging_integrity_snapshot"]["captured_bytes_non_null_rows"] == 1
    assert matrix["staging_integrity_snapshot"]["legal_source_authentications_rows"] == 0
    gazette = next(
        x for x in matrix["sources"]
        if x["source_id"] == "SRC-COMPANIES-SECOND-AMENDMENT-2020"
    )
    assert gazette["staging_hash_matches"] is True
    assert gazette["staging_authentication_status"] == "NOT_AUTHENTICATED"
    assert matrix["release_policy"]["all_candidate_deadlines_enabled"] is False


def test_financial_statement_filing_is_acc_002_not_presentation_rule_acc_001():
    candidates = load(CANDIDATES)
    row = next(x for x in candidates["records"] if x["candidate_id"] == "FINANCIAL-STATEMENTS-AGM-30D")
    assert row["canonical_rule_ids"] == ["ACC-002"]
    assert "KEEP_SEPARATE_FROM_ACC-001" in row["identity_reconciliation_status"]


def test_form_23b_and_form_xix_are_not_forced_into_nearby_rules():
    candidates = load(CANDIDATES)
    candidate_ids = [x["candidate_id"] for x in candidates["records"]]
    assert len(candidate_ids) == len(set(candidate_ids)), "candidate IDs must be unique"
    rows = [x for x in candidates["records"] if x["candidate_id"] == "FORM-23B-AUDITOR-NOTICE"]
    assert len(rows) == 1
    assert rows[0]["canonical_rule_ids"] == []
    form_xix_rows = [x for x in candidates["records"] if x["candidate_id"] == "FORM-XIX-CHARGE-MODIFICATION"]
    assert len(form_xix_rows) == 1
    assert form_xix_rows[0]["canonical_rule_ids"] == []
    assert "AUD-004" not in rows[0]["canonical_rule_ids"]
    assert "AUD-001" not in rows[0]["canonical_rule_ids"]
    assert "CAP-002" not in form_xix_rows[0]["canonical_rule_ids"]




def test_submitted_penalty_anchors_do_not_override_canonical_rule_meanings():
    reconciliation = load(RECON)
    penalties = {x["penalty_id"]: x for x in reconciliation["penalty_reconciliation"]["records"]}
    assert penalties["PEN-AGM-001"]["mapping_status"] == "REJECTED_WRONG_CANONICAL_IDENTITY"
    assert penalties["PEN-AR-001"]["mapping_status"] == "REJECTED_WRONG_CANONICAL_IDENTITY"
    assert penalties["PEN-AUD-001"]["canonical_rule_name"] == (
        "AUD-002 = Audit Not Completed Before AGM"
    )
    assert penalties["PEN-AUD-001"]["mapping_status"] == "REJECTED_WRONG_CANONICAL_IDENTITY"
    assert penalties["PEN-CAP-001"]["canonical_rule_name"] == (
        "CAP-002 = Charge Not Registered With RJSC Within 21 Days"
    )
    assert all(row["enabled"] is False for row in penalties.values())
    assert penalties["PEN-RJSC-001"]["mapping_status"] == "NOT_A_STATUTORY_PENALTY"


def test_form_xxviii_maps_to_charge_satisfaction_chg001_under_s172_1():
    candidates = load(CANDIDATES)
    row = next(
        x for x in candidates["records"]
        if x["candidate_id"] == "FORM-XXVIII-CHARGE-SATISFACTION"
    )
    assert row["canonical_rule_ids"] == ["CHG-001"]
    assert row["identity_reconciliation_status"] == (
        "EXACT_IDENTITY_MATCH_STATUTORY_PROVISION_CORRECTED_TO_S172_1"
    )
    assert "s.172(1)" in row["authority"]


def test_2020_gazette_repository_bytes_hash_recomputed_and_matches():
    matrix = load(ROOT / "docs/legal/private_ltd_deadline_source_authentication_matrix_v1.json")
    gazette = next(
        x for x in matrix["sources"]
        if x["source_id"] == "SRC-COMPANIES-SECOND-AMENDMENT-2020"
    )
    artifact_path = ROOT / gazette["repository_artifact_path"]
    artifact_bytes = artifact_path.read_bytes()
    actual_sha256 = hashlib.sha256(artifact_bytes).hexdigest()
    assert len(artifact_bytes) == gazette["repository_artifact_bytes"] == 205042
    assert actual_sha256 == gazette["recorded_sha256"]
    assert actual_sha256 == gazette["recomputed_sha256"]
    assert gazette["hash_matches_existing_register"] is True
    assert "INDEPENDENT_LEGAL_AUTHENTICATION_PENDING" in gazette["source_authentication_status"]


def test_rjsc_private_company_faq_form_vi_scope_is_not_assumed():
    matrix = load(ROOT / "docs/legal/private_ltd_deadline_source_authentication_matrix_v1.json")
    faq = next(x for x in matrix["sources"] if x["source_id"] == "SRC-RJSC-EBRS-FAQ")
    assert any("Form VI" in issue and "legal review" in issue for issue in faq["private_company_deadline_claims"]["scope_discrepancies"])
    assert any("Form IX" in issue and "s.93(2)" in issue for issue in faq["private_company_deadline_claims"]["scope_discrepancies"])


def test_form_xii_has_separate_appointment_and_cessation_rule_identities():
    candidates = load(CANDIDATES)
    row = next(x for x in candidates["records"] if x["candidate_id"] == "FORM-XII-DIRECTOR-PARTICULARS")
    assert row["canonical_rule_ids"] == ["DIR-001", "DIR-002"]


def test_form_iii_related_capital_rule_is_not_misrepresented_as_exact_deadline_match():
    candidates = load(CANDIDATES)
    row = next(x for x in candidates["records"] if x["candidate_id"] == "FORM-III-SHARE-CAPITAL-REORGANISATION")
    assert row["canonical_rule_ids"] == ["CAP-001"]
    assert row["identity_reconciliation_status"] == "RELATED_CAPITAL_AUTHORITY_RULE_NOT_A_DEADLINE_EQUIVALENT"


def test_source_hashes_are_byte_integrity_only_not_legal_authentication():
    hashes = load(HASHES)
    candidates = load(CANDIDATES)
    base = next(x for x in hashes["sources"] if x["source_id"] == "SRC-618b6f0bce839c6c")
    assert base["sha256"] == candidates["source_policy"]["additional_captures"][0]["sha256"]
    assert base["capture_status"] == "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED"
    assert candidates["source_policy"]["source_bytes_sha256"] is None
    assert all(x["runtime_enabled"] is False for x in candidates["records"])


def test_2020_second_amendment_capture_is_traced_to_the_government_press_gazette():
    candidates = load(CANDIDATES)
    gazette = next(x for x in candidates["source_policy"]["additional_captures"] if x["source_id"] == "BD_BGPRESS_GAZETTE_ACT_24_2020")
    assert gazette["gazette_date"] == "2020-11-26"
    assert gazette["pages"] == "12417-12427"
    assert gazette["sha256"] == "66634fe8f2d520585f39e89a87346898fc2e39daaa4f5cb38343582e37cb5d13"
    assert "INDEPENDENT_LEGAL_AUTHENTICATION_PENDING" in gazette["status"]


def test_ledger_population_is_blocked_without_verified_effective_intervals():
    reconciliation = load(RECON)
    assert reconciliation["ledger_state"]["existing_table"] == "legal_deadline_definitions"
    assert reconciliation["ledger_state"]["new_migration_required"] is False
    assert reconciliation["ledger_state"]["definitions_inserted"] == 0
    assert "No fabricated interval" in reconciliation["ledger_state"]["reason"]
    assert all(x["ledger_population_status"].startswith("BLOCKED_") for x in load(CANDIDATES)["records"])


def test_staging_database_inspection_prevents_unsafe_synthetic_ledger_population():
    reconciliation = load(RECON)
    snapshot = reconciliation["database_inspection"]
    assert snapshot["mode"] == "CONTROLLED_STAGING_WRITE_FOR_SOURCE_ARTIFACT_ONLY"
    assert snapshot["observed_migration_revision"] == "0149_authoritative_rule_registry"
    assert len(snapshot["writes"]) == 1
    assert snapshot["writes"][0]["table"] == "legal_source_artifacts"
    assert snapshot["writes"][0]["authentication_status"] == "NOT_AUTHENTICATED"
    assert snapshot["canonical_legal_rule_rows"] == 86
    assert snapshot["active_rule_rows"] == 85
    assert snapshot["inactive_rule_rows"] == 1
    assert snapshot["legal_deadline_definitions"] == 0
    assert snapshot["legal_sources"] == 0
    assert snapshot["legal_rule_source_mappings"] == 0
    assert snapshot["legal_source_authentications"] == 0
    assert snapshot["legal_rule_release_events"] == 0
    assert snapshot["user_rows"] == 0
