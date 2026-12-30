"""The statutory-source review register tracks legal approval separately from product score eligibility."""

from __future__ import annotations

import csv
import re
from datetime import date
from pathlib import Path

import app.rule_engine.engine as engine_module
from app.rule_engine.engine import CompanyProfile, NLCRuleEngine, RuleState, Severity
from canonical_architecture.rjsc_scope import (
    RJSC_IN_SCOPE_RULE_IDS,
    RJSC_OUT_OF_SCOPE_RULE_IDS,
    RJSC_PARTIAL_RULE_IDS,
)

ROOT = Path(__file__).resolve().parents[2]


def test_85_rule_catalogue_matches_register_and_candidate_catalogue_not_approval():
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
    score_eligible_ids = {
        rule_id
        for rule_id, _status, score_eligible in register_rows
        if score_eligible == "true"
    }
    # The product allowlist is the immutable 28-rule RJSC core scope, not
    # the legal-approval register's score_eligible field. That field remains
    # false until each rule has persisted legal approval and owner disposition.
    assert score_eligible_ids == approved_ids == set()
    assert set(engine_module.PRODUCT_SCORING_RULE_IDS) == set(RJSC_IN_SCOPE_RULE_IDS)
    assert set(engine_module.SCORE_DEDUCTION_RULE_IDS) == set(RJSC_IN_SCOPE_RULE_IDS)
    assert set(engine_module.PRODUCT_SCORING_RULE_IDS).issubset(catalogue_ids)
    # This is the candidate catalogue, not the legal eligibility register.
    # Candidates may remain visible for evaluation while every score gate is closed.
    assert set(engine_module.PRODUCT_SCORING_RULE_IDS) == catalogue_ids
    assert score_eligible_ids == set()
    assert set(engine_module.VERIFIED_RULE_IDS) == approved_ids
    assert approved_ids == set()
    assert engine_module.legal_score_is_released() is False

    for rule_id, status, score_eligible in register_rows:
        if rule_id in approved_ids:
            assert status == "VERIFIED"
            assert score_eligible == "true"
        else:
            assert status == "REVIEW_REQUIRED"
            assert score_eligible == "false"


def test_verified_rule_id_allowlist_does_not_replace_runtime_proposition_authorization(monkeypatch):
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
    output = NLCRuleEngine(today=date(2026, 11, 15)).evaluate(profile)
    matches = [flag for flag in output.flags if flag.rule_id == "AUD-001"]
    assert len(matches) == 1

    finding = matches[0]
    # Without persisted approval/reviewer/source/temporal authorization, even
    # an adverse-looking candidate must remain unknown and non-actionable.
    assert finding.detail.get("candidate_state") == "UNKNOWN"
    assert finding.detail.get("statutory_finding_authorized") is not True
    assert finding.detail.get("legal_finding_disposition") == "UNVERIFIED_CANDIDATE_NOT_A_BREACH"
    assert finding.severity == Severity.NOT_EVALUATED
    assert finding.state == RuleState.UNKNOWN
    assert finding.eval_state == "UNKNOWN"
    assert finding.score_impact == 0
    assert engine_module.VERIFIED_RULE_IDS == frozenset({"AUD-001"})
    assert output.score_breakdown.category_deductions.get("AUD", 0) == 0
    assert output.rescue_sequence == []


def test_unverified_candidate_remains_non_authoritative_pending_applicability_review(monkeypatch):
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

    assert finding.detail["legal_validation_status"] == "PENDING_PRIVATE_LIMITED_APPLICABILITY_REVIEW"
    assert finding.detail["statutory_finding_authorized"] is False
    assert finding.state == RuleState.UNKNOWN
    assert finding.eval_state == "UNKNOWN"
    assert finding.severity == Severity.NOT_EVALUATED
    assert finding.score_impact == 0
    assert output.score_breakdown.category_deductions.get("AUD", 0) == 0
    assert output.score_breakdown.final_score is None
    assert output.rescue_sequence == []


def test_customer_output_is_limited_to_private_limited_rjsc_scope():
    private_profile = CompanyProfile(
        company_id="rjsc-private-scope-output",
        company_name="RJSC Private Scope Ltd",
        company_type="PRIVATE_LIMITED",
    )
    private_output = NLCRuleEngine(today=date(2026, 12, 1)).evaluate(private_profile)
    visible_ids = {flag.rule_id for flag in private_output.flags}

    assert visible_ids.isdisjoint(RJSC_OUT_OF_SCOPE_RULE_IDS)
    assert visible_ids.issubset(
        RJSC_IN_SCOPE_RULE_IDS | RJSC_PARTIAL_RULE_IDS
    )
    assert private_output.fdi_module_active is False
    assert private_output.tax_module_active is False

    public_profile = CompanyProfile(
        company_id="rjsc-public-scope-output",
        company_name="Public Company Outside Product Ltd",
        company_type="PUBLIC_LIMITED",
    )
    public_output = NLCRuleEngine(today=date(2026, 12, 1)).evaluate(public_profile)
    assert public_output.flags == []
    assert public_output.score_breakdown.final_score is None
