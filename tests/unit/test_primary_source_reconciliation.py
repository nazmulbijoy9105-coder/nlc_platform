from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from app.rule_engine.deadlines import DeadlineDefinition, deadline_due_date_for_rule, evaluate_company_deadline, get_deadline_definition, use_deadline_registry
from canonical_architecture.primary_source_controls import (
    calculate_rjsc_late_fee,
    deadline_blocked_by_source_conflict,
    late_fee_calculation_enabled,
    primary_source_register_ready_for_scoring,
)

ROOT = Path(__file__).resolve().parents[2]


def test_primary_source_register_covers_all_85_canonical_identities_with_fact_contracts():
    path = ROOT / "docs/legal/primary_source_reconciliation_v1.json"
    register = json.loads(path.read_text(encoding="utf-8"))
    assert register["canonical_rule_count"] == 85
    assert len(register["rules"]) == 85
    assert len({row["rule_id"] for row in register["rules"]}) == 85
    assert all(row["candidate_fact_keys"] for row in register["rules"])
    assert all(row["candidate_evidence_roles"] for row in register["rules"])
    assert all(row["score_eligible"] is False for row in register["rules"])
    assert all(row["disposition"] == "NOT_EVALUATED" for row in register["rules"])
    assert register["release"]["legal_release_authorized"] is False
    assert register["release"]["scoring_release_authorized"] is False


def test_form_ix_and_form_xxviii_source_conflicts_block_deadline_evaluation():
    assert deadline_blocked_by_source_conflict("DIR-007") is True
    assert deadline_blocked_by_source_conflict("CHG-001") is True
    assert deadline_blocked_by_source_conflict("AGM-001") is False


def test_rjsc_late_fee_calculation_remains_disabled_while_official_pages_conflict():
    assert late_fee_calculation_enabled() is False
    with pytest.raises(RuntimeError, match="official eBRS fee sources conflict"):
        calculate_rjsc_late_fee("SCHEDULE_X", 30)


def test_source_capture_hashes_are_not_misrepresented_as_all_authenticated():
    path = ROOT / "docs/legal/primary_source_reconciliation_v1.json"
    register = json.loads(path.read_text(encoding="utf-8"))
    artifacts = {row["source_id"]: row for row in register["source_artifacts"]}
    assert artifacts["BD_BDLAWS_COMPANIES_ACT_1994"]["sha256"]
    assert artifacts["BD_BDLAWS_COMPANIES_ACT_1994"]["capture_status"] == "HISTORICAL_BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED"
    assert artifacts["BD_DPP_COMPANIES_SECOND_AMENDMENT_2020_ACT_24"]["sha256"] is None
    assert artifacts["RJSC_EBRS_PUBLIC_FAQ"]["sha256"] is None
    assert artifacts["RJSC_EBRS_PUBLIC_FEES"]["sha256"] is None

def test_unresolved_form_cross_reference_blocks_deadline_definition_and_due_date():
    definition = DeadlineDefinition(
        rule_id="CHG-001",
        form="FORM_XXVIII",
        anchor_event="satisfaction_date",
        deadline_days=21,
        statutory_section="Section 172(1)",
        source_url="https://bdlaws.minlaw.gov.bd/act-788.html",
        scope="RJSC_PRIVATE_LTD",
        definition_version="conflicted-source-test",
        enabled=True,
        source_sha256="e" * 64,
        event_type="CHARGE_SATISFACTION",
    )
    with use_deadline_registry([definition]):
        assert get_deadline_definition("CHG-001", date(2026, 1, 1), event_type="CHARGE_SATISFACTION") is None
        assert deadline_due_date_for_rule("CHG-001", date(2026, 1, 1), event_type="CHARGE_SATISFACTION") is None

def test_company_deadline_requires_verified_private_company_classification_and_trigger_evidence():
    definition = DeadlineDefinition(
        rule_id="DIR-001", form="FORM_XII", anchor_event="appointment_date",
        deadline_days=14, statutory_section="Section 115(2)",
        source_url="https://bdlaws.minlaw.gov.bd/act-print-788.html",
        scope="RJSC_PRIVATE_LTD", definition_version="strict-context-test",
        enabled=True, source_sha256="a" * 64, event_type="FORM_XII",
    )
    kwargs = dict(
        company_type="PRIVATE_LIMITED", company_type_verified=True,
        event_date_verified=True, event_date_evidence_ref="BOARD-RESOLUTION-1",
        statutory_trigger_verified=True, filing_status_verified=True,
        filing_status_evidence_ref="RJSC-ACK-1",
        evaluation_timestamp=date(2026, 2, 1), event_type="FORM_XII",
        definitions=[definition],
    )
    assert evaluate_company_deadline("DIR-001", date(2026, 1, 1), date(2026, 1, 20), **kwargs).value == "VIOLATION"
    assert evaluate_company_deadline("DIR-001", date(2026, 1, 1), date(2026, 1, 20), **{**kwargs, "company_type_verified": False}).value == "INSUFFICIENT_DATA"
    assert evaluate_company_deadline("DIR-001", date(2026, 1, 1), date(2026, 1, 20), **{**kwargs, "event_date_evidence_ref": None}).value == "INSUFFICIENT_DATA"
    assert evaluate_company_deadline("DIR-001", date(2026, 1, 1), date(2026, 1, 20), **{**kwargs, "statutory_trigger_verified": False}).value == "INSUFFICIENT_DATA"
    assert evaluate_company_deadline("DIR-001", date(2026, 1, 1), date(2026, 1, 20), **{**kwargs, "company_type": "PUBLIC_LIMITED"}).value == "INSUFFICIENT_DATA"


def test_primary_source_register_blocks_release_until_all_primary_artifacts_and_rule_protocols_are_authenticated():
    assert primary_source_register_ready_for_scoring() is False

def test_all_candidate_facts_have_complete_evidence_collection_and_verification_protocols():
    path = ROOT / "docs/legal/primary_source_reconciliation_v1.json"
    register = json.loads(path.read_text(encoding="utf-8"))
    protocols = [p for row in register["rules"] for p in row["fact_evidence_protocols"]]
    assert len(protocols) == 292
    assert all(p["fact_id"] and p["candidate_evidence_links"] for p in protocols)
    assert all(p["evidence_type"] and p["expected_issuer_class"] for p in protocols)
    assert all(p["collection_procedure"] and p["verification_standard"] for p in protocols)
    assert all(p["protocol_status"] == "PROTOCOL_DEFINED_AUTHENTICATION_REQUIRED" for p in protocols)
    assert register["fact_evidence_protocol_summary"]["verified_fact_evidence_mappings"] == 0
