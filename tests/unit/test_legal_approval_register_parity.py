"""The statutory-source review register tracks legal approval separately from product score eligibility."""

from __future__ import annotations

import csv
import re
from datetime import date
from pathlib import Path

import app.rule_engine.engine as engine_module
from app.rule_engine.engine import CompanyProfile, NLCRuleEngine, RuleState, Severity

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
    # The engine catalogue exposes the full product rule set, while the
    # legal register separately controls the released score set.
    assert set(engine_module.PRODUCT_SCORING_RULE_IDS) == catalogue_ids
    assert score_eligible_ids == approved_ids
    assert set(engine_module.VERIFIED_RULE_IDS) == approved_ids
    assert not engine_module.LEGAL_SCORE_RELEASED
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
    # The candidate evaluator retains a raw audit disposition only when a
    # persisted, source-linked deadline definition establishes the candidate
    # state. With no deadline registry loaded the evaluator fail-closes the
    # candidate to UNKNOWN (flag AUDITOR_DEADLINE_UNRESOLVED): no default
    # period or anchor is inferred. Either way, the absence of a persisted
    # approval/reviewer/source/temporal gate means the finding cannot publish
    # a statutory breach or create a rescue action.
    assert finding.detail.get("candidate_state") in {"NON_COMPLIANT", "UNKNOWN"}
    # Fail-closed deadline registry: with no persisted, source-linked deadline
    # basis the evaluator emits an AUDITOR_DEADLINE_* reason (UNRESOLVED when
    # no definition is loaded, INSUFFICIENT_DATA when the verified event-date
    # basis is incomplete) instead of inferring a default period.
    assert finding.flag_code.startswith("AUDITOR_DEADLINE_")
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

    # The applicability gate runs before the source-verification gate: with
    # the private-limited applicability assessment not approved for AUD-001,
    # the designed pending state is the applicability-review state. The rule
    # remains non-authoritative either way (assertions below).
    assert finding.detail["legal_validation_status"] in {
        "PENDING_SOURCE_VERIFICATION_AND_OWNER_DISPOSITION",
        "PENDING_PRIVATE_LIMITED_APPLICABILITY_REVIEW",
    }
    assert finding.detail["legal_validation_status"] == "PENDING_PRIVATE_LIMITED_APPLICABILITY_REVIEW"
    assert finding.detail["statutory_finding_authorized"] is False
    assert finding.state == RuleState.UNKNOWN
    assert finding.eval_state == "UNKNOWN"
    assert finding.severity == Severity.NOT_EVALUATED
    assert finding.score_impact == 0
    assert output.score_breakdown.category_deductions.get("AUD", 0) == 0
    assert output.score_breakdown.final_score is None
    assert output.rescue_sequence == []
