"""The statutory-source review register tracks legal approval separately from product score eligibility."""

from __future__ import annotations

import csv
import re
from datetime import date
from pathlib import Path

import app.rule_engine.engine as engine_module
from app.rule_engine.engine import CompanyProfile, NLCRuleEngine, RuleState, Severity

ROOT = Path(__file__).resolve().parents[2]


def test_85_rule_catalogue_matches_source_review_register_and_engine_allowlist():
    with (ROOT / "docs/legal/NLC_BD_COMPANIES_LAW_RULES_v1.0.csv").open(
        encoding="utf-8", newline=""
    ) as handle:
        catalogue_ids = {
            row["rule_id"].strip()
            for row in csv.DictReader(handle)
            if row.get("rule_id")
        }

    register_text = (
        ROOT / "docs/legal/legal_approval_register.yaml"
    ).read_text(encoding="utf-8")
    register_rows = re.findall(
        r"(?m)^\s+- rule_id:\s*([A-Z][A-Z0-9]*-[0-9]+)\s*\n"
        r"\s+status:\s*([A-Z_]+)\s*\n"
        r"\s+score_eligible:\s*(true|false)\s*$",
        register_text,
    )
    register_ids = {rule_id for rule_id, _status, _eligible in register_rows}

    approved_match = re.search(
        r"(?m)^approved_rule_ids:\s*\[([^\]]*)\]\s*$", register_text
    )
    assert approved_match is not None, "approved_rule_ids must be explicit"
    assert (
        "approval_policy: qualified_bd_legal_practitioner_plus_product_owner_disposition"
        in register_text
    )
    assert "qualified_legal_reviewer_required: true" in register_text
    assert "external_counsel_required: false" in register_text
    assert "product-owner attestation alone is not sufficient legal verification" in register_text
    approved_ids = set(
        re.findall(r"[A-Z][A-Z0-9]*-[0-9]+", approved_match.group(1))
    )

    assert len(catalogue_ids) == 85
    assert catalogue_ids == register_ids
    assert set(engine_module.PRODUCT_SCORING_RULE_IDS) == catalogue_ids
    assert set(engine_module.VERIFIED_RULE_IDS) == approved_ids

    for rule_id, status, _legacy_score_eligible in register_rows:
        if rule_id in approved_ids:
            assert status == "VERIFIED"
        else:
            assert status == "REVIEW_REQUIRED"


def test_product_scoring_needs_qualified_reviewed_allowlist_but_no_external_counsel_gate(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AUD-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AUD-001"}))

    profile = CompanyProfile(
        company_id="product-owner-gate-test",
        company_name="Product Owner Gate Test Ltd",
        incorporation_date=date(2020, 1, 1),
        first_auditor_appointed=False,
        first_auditor_appointment_verified=True,
        first_auditor_appointment_evidence_ref="AUDITOR-SEARCH-001",
        first_auditor_appointment_verified_at=date(2026, 11, 1),
        first_auditor_appointment_verified_by="reviewer-1",
        verified_fact_keys=frozenset({"incorporation_date", "first_auditor_appointed"}),
    )

    # The proposition chain has its own dedicated suite. This test represents an
    # adjudicated, authorized proposition for the allowlisted rule so the
    # product-owner disposition contract is what decides scoring here.
    import canonical_architecture.legal_proposition as _lp_module

    _admitted = frozenset({"AUD-001"})
    _real_gate = _lp_module.proposition_authorization_status
    _real_temporal = _lp_module.temporal_resolution_for_company_evaluation
    _real_application = _lp_module.assess_proposition_application

    def _admit(rule_id_, **kwargs):
        if rule_id_ in _admitted:
            return {
                "status": "AUTHORIZED",
                "revision": 1,
                "authorized": True,
                "reason": "ALLOWLIST_PARITY_TEST_ADMISSION",
            }
        return _real_gate(rule_id_, **kwargs)

    def _temporal(proposition, company):
        if getattr(proposition, "rule_id", None) in _admitted:
            return {
                "status": "SELECTED",
                "event_date": "2026-11-15",
                "event_date_verification_status": "VERIFIED",
                "unresolved_temporal_issues": (),
            }
        return _real_temporal(proposition, company)

    def _application(proposition, **kwargs):
        if getattr(proposition, "rule_id", None) in _admitted:
            return {"status": "READY_FOR_RULE_EVALUATION"}
        return _real_application(proposition, **kwargs)

    monkeypatch.setattr(_lp_module, "proposition_authorization_status", _admit)
    monkeypatch.setattr(_lp_module, "temporal_resolution_for_company_evaluation", _temporal)
    monkeypatch.setattr(_lp_module, "assess_proposition_application", _application)

    output = NLCRuleEngine(today=date(2026, 11, 15)).evaluate(profile)
    matches = [flag for flag in output.flags if flag.rule_id == "AUD-001"]
    assert len(matches) == 1

    finding = matches[0]
    assert finding.severity == Severity.YELLOW
    assert finding.state == RuleState.NON_COMPLIANT
    assert finding.eval_state == "VIOLATION"
    assert finding.score_impact > 0
    assert engine_module.VERIFIED_RULE_IDS == frozenset({"AUD-001"})
    # This trusted VERIFIED_RULE_IDS fixture represents authenticated source
    # evidence, qualified Bangladesh practitioner review and a separate owner
    # disposition. No additional independent external-counsel approval is required.
    assert output.score_breakdown.category_deductions["AUD"] > 0


def test_unverified_candidate_remains_non_authoritative_without_counsel_gate(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AUD-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset())

    profile = CompanyProfile(
        company_id="unverified-candidate-test",
        company_name="Unverified Candidate Test Ltd",
        incorporation_date=date(2020, 1, 1),
        first_auditor_appointed=False,
        first_auditor_appointment_verified=True,
        first_auditor_appointment_evidence_ref="AUDITOR-SEARCH-001",
        first_auditor_appointment_verified_at=date(2026, 11, 1),
        first_auditor_appointment_verified_by="reviewer-1",
        verified_fact_keys=frozenset({"incorporation_date", "first_auditor_appointed"}),
    )
    output = NLCRuleEngine(today=date(2026, 11, 15)).evaluate(profile)
    finding = next(flag for flag in output.flags if flag.rule_id == "AUD-001")

    assert finding.detail["legal_validation_status"] == "PENDING_SOURCE_VERIFICATION_AND_OWNER_DISPOSITION"
    assert finding.detail["statutory_finding_authorized"] is False
    assert output.score_breakdown.category_deductions.get("AUD", 0) == 0
    assert output.score_breakdown.final_score == 100
