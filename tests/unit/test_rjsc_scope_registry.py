from datetime import date
from types import SimpleNamespace

import pytest
from canonical_architecture.rjsc_scope import (
    RJSC_DISABLED_RULE_IDS,
    RJSC_IN_SCOPE_RULE_IDS,
    RJSC_OUT_OF_SCOPE_RULE_IDS,
    RJSC_PARTIAL_RULE_IDS,
    RJSC_RULE_SCOPE,
    RJSC_SCOPE_VERSION,
    assert_rjsc_scope_parity,
    is_rjsc_rule_in_scope,
)
from canonical_architecture.statutory_rules import STATUTORY_RULE_REGISTRY

# Pin rule identities, not just counts: a cross-class swap can change decisions
# without changing the size of any group in this versioned contract.
EXPECTED_SCOPE_IDS = {
    "IN_SCOPE_RJSC": frozenset("""
        ACC-001 ACC-002 AGM-001 AGM-002 AGM-003 AGM-004 AR-001 AR-002 AR-003 AR-004
        AUD-001 CAP-002 CAP-004 CHG-001 DIR-001 DIR-002 DIR-003 DIR-004 DIR-007
        INC-001 INC-003 MEM-001 OFF-001 SH-001 SH-003 STR-001 STR-002 STR-003
    """.split()),
    "PARTIAL": frozenset("""
        ACC-003 AGM-005 AGM-006 AGM-007 AUD-002 AUD-003 AUD-004 AUD-005
        BNK-001 BNK-002 BNK-003 BOD-001 BOD-002 BOD-003 CAP-001 CAP-003 DEF-001 DEF-002
        DIR-005 DIR-006 DIR-008 DIR-010 ESC-001 ESC-002 ESC-003 ESC-004 ESC-005
        INC-004 INC-005 INC-006 INC-007 REG-001 REG-002 REG-003 SH-002
        TR-001 TR-002 TR-003 TR-004 TR-005 TR-006
    """.split()),
    "OUT_OF_SCOPE": frozenset("""
        BSEC-001 BSEC-002 BSEC-003 BSEC-004 FX-001 LBR-001 LBR-002 LBR-003
        TAX-001 TAX-002 TAX-003 TAX-004 TL-001 TL-002 VAT-002 VAT-003
    """.split()),
}
NON_CORE_RULE_IDS = EXPECTED_SCOPE_IDS["PARTIAL"] | EXPECTED_SCOPE_IDS["OUT_OF_SCOPE"]


def test_every_canonical_rule_has_exactly_one_versioned_rjsc_scope_classification():
    assert RJSC_SCOPE_VERSION == "RJSC_SCOPE_2026-12-11.3"
    assert len(RJSC_RULE_SCOPE) == 85
    assert_rjsc_scope_parity(STATUTORY_RULE_REGISTRY)
    assert RJSC_IN_SCOPE_RULE_IDS.isdisjoint(RJSC_PARTIAL_RULE_IDS)
    assert RJSC_IN_SCOPE_RULE_IDS.isdisjoint(RJSC_DISABLED_RULE_IDS)
    assert RJSC_PARTIAL_RULE_IDS.isdisjoint(RJSC_DISABLED_RULE_IDS)
    assert (
        RJSC_IN_SCOPE_RULE_IDS | RJSC_PARTIAL_RULE_IDS | RJSC_DISABLED_RULE_IDS
        == set(STATUTORY_RULE_REGISTRY)
    )
    assert RJSC_OUT_OF_SCOPE_RULE_IDS == RJSC_DISABLED_RULE_IDS
    assert (len(RJSC_IN_SCOPE_RULE_IDS), len(RJSC_PARTIAL_RULE_IDS), len(RJSC_DISABLED_RULE_IDS)) == (
        28, 41, 16
    )
    assert {
        "IN_SCOPE_RJSC": RJSC_IN_SCOPE_RULE_IDS,
        "PARTIAL": RJSC_PARTIAL_RULE_IDS,
        "OUT_OF_SCOPE": RJSC_DISABLED_RULE_IDS,
    } == EXPECTED_SCOPE_IDS


@pytest.mark.parametrize(
    ("scope_class", "scope", "eligible", "review_status"),
    [
        ("IN_SCOPE_RJSC", "RJSC_PRIVATE_LTD", True, "REQUIRES_INDEPENDENT_LEGAL_REVIEW"),
        ("PARTIAL", "PARTIAL", False, "REQUIRES_COUNSEL_DISPOSITION"),
        ("OUT_OF_SCOPE", "DISABLED", False, "REQUIRES_INDEPENDENT_LEGAL_REVIEW"),
    ],
)
def test_scope_controls_all_rjsc_decision_gates_but_is_not_legal_approval(
    scope_class, scope, eligible, review_status
):
    for rule_id in EXPECTED_SCOPE_IDS[scope_class]:
        row = RJSC_RULE_SCOPE[rule_id]
        assert row["scope_class"] == scope_class
        assert row["scope"] == scope
        assert row["legal_review_status"] == review_status
        for gate in ("score_eligible", "risk_eligible", "rescue_eligible", "release_eligible"):
            assert row[gate] is eligible
        assert is_rjsc_rule_in_scope(rule_id) is eligible


def test_unknown_rule_identity_fails_closed():
    assert is_rjsc_rule_in_scope("UNKNOWN-999") is False


def _enable_test_release_switches(monkeypatch, engine_module):
    for switch in ("LEGAL_RELEASE_AUTHORIZED", "SCORING_RELEASE_AUTHORIZED", "LEGAL_SCORE_RELEASED"):
        monkeypatch.setattr(engine_module, switch, True)


@pytest.mark.parametrize("rule_id", sorted(NON_CORE_RULE_IDS))
def test_adverse_non_core_candidate_cannot_change_any_engine_rjsc_decision(monkeypatch, rule_id):
    from canonical_architecture import legal_proposition

    import app.rule_engine.engine as engine_module
    from app.rule_engine.engine import (
        CompanyProfile,
        ComplianceFlag,
        NLCRuleEngine,
        RevenueTier,
        RuleState,
        Severity,
    )

    module_methods = (
        "_run_incorporation_rules",
        "_run_auditor_rules",
        "_run_agm_rules",
        "_run_annual_return_rules",
        "_run_director_rules",
        "_run_shareholder_rules",
        "_run_transfer_rules",
        "_run_register_rules",
        "_run_office_rules",
        "_run_capital_rules",
        "_run_insolvency_rules",
        "_run_labour_rules",
        "_run_companies_act_extended_rules",
        "_run_bsec_rules",
        "_run_fx_rules",
        "_run_tax_rules",
        "_run_board_meeting_rules",
        "_run_accounts_rules",
        "_run_structural_change_rules",
        "_run_escalation_rules",
    )
    for method_name in module_methods:
        monkeypatch.setattr(NLCRuleEngine, method_name, lambda self, company: None)

    core_id = "AGM-001"
    admitted = frozenset({core_id, rule_id})
    profile = CompanyProfile(
        company_id="scope-test-company",
        company_name="Scope Test Ltd",
        legal_proposition_registry={
            rid: SimpleNamespace(rule_id=rid, required_fact_keys=()) for rid in admitted
        },
    )

    # Keep scope as the barrier even if downstream admission gates accept the
    # candidate. Stub proposition evidence only; exercise the real release gate.
    _enable_test_release_switches(monkeypatch, engine_module)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", admitted)
    monkeypatch.setattr(engine_module, "SCORE_DEDUCTION_RULE_IDS", admitted)
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", admitted)
    monkeypatch.setattr(engine_module, "AUTHORIZED_BLACK_OVERRIDE_RULE_IDS", admitted)
    monkeypatch.setattr(
        legal_proposition,
        "proposition_authorization_status",
        lambda rid, **kw: {"status": "AUTHORIZED", "authorized": rid in admitted},
    )
    monkeypatch.setattr(
        legal_proposition,
        "temporal_resolution_for_company_evaluation",
        lambda proposition, company: {
            "status": "SELECTED",
            "event_date": "2026-12-11",
            "event_date_verification_status": "VERIFIED",
            "unresolved_temporal_issues": (),
        },
    )
    monkeypatch.setattr(
        legal_proposition,
        "assess_proposition_application",
        lambda proposition, **kw: {"status": "READY_FOR_RULE_EVALUATION"},
    )
    assert engine_module.legal_score_is_released() is True

    def candidate(rid, *, black):
        return ComplianceFlag(
            rule_id=rid,
            flag_code="INJECTED_ADVERSE_FINDING",
            severity=Severity.BLACK if black else Severity.RED,
            score_impact=100 if black else 15,
            revenue_tier=RevenueTier.CORPORATE_RESCUE,
            description="Adverse test finding",
            statutory_basis="Injected test-only basis",
            state=RuleState.NON_COMPLIANT,
            eval_state="VIOLATION",
            is_black_override=black,
            detail={"statutory_finding_authorized": True},
        )

    def evaluate(*flags):
        def emit(self, company):
            for flag in flags:
                self._add_flag(flag)

        monkeypatch.setattr(NLCRuleEngine, "_run_incorporation_rules", emit)
        return NLCRuleEngine(today=date(2026, 12, 11)).evaluate(profile)

    empty = evaluate()
    baseline = evaluate(candidate(core_id, black=False))
    assert [flag.rule_id for flag in baseline.flags] == [core_id]
    assert baseline.score_breakdown.final_score < empty.score_breakdown.final_score
    assert baseline.score_breakdown.risk_band is Severity.RED
    assert baseline.score_breakdown.override_applied is False
    assert baseline.rescue_sequence
    assert any(item["disposition"] == "ACTION_REQUIRED" for item in baseline.rescue_dispositions)
    assert baseline.informational_flags == []

    black_control = evaluate(candidate(core_id, black=True))
    assert black_control.score_breakdown.final_score == 0
    assert black_control.score_breakdown.risk_band is Severity.BLACK
    assert black_control.score_breakdown.override_applied is True

    actual = evaluate(candidate(core_id, black=False), candidate(rule_id, black=True))
    assert actual.flags == baseline.flags
    assert actual.score_breakdown == baseline.score_breakdown  # Includes counts and score hash.
    assert actual.rescue_sequence == baseline.rescue_sequence
    assert actual.rescue_dispositions == baseline.rescue_dispositions
    if rule_id in EXPECTED_SCOPE_IDS["PARTIAL"]:
        [prompt] = actual.informational_flags
        assert set(prompt) == {"rule_id", "scope", "evaluation_state", "reason", "description"}
        assert prompt["rule_id"] == rule_id
        assert prompt["scope"] == "PARTIAL"
        assert prompt["evaluation_state"] == "REQUIRES_LEGAL_REVIEW"
        assert prompt["reason"] == "PARTIAL_SCOPE_NON_SCORING"
        assert "information-only" in prompt["description"]
        assert "Adverse test finding" not in prompt["description"]
    else:
        assert actual.informational_flags == []


@pytest.mark.parametrize("rule_id", sorted(NON_CORE_RULE_IDS))
def test_adverse_non_core_inputs_cannot_enter_persisted_rjsc_findings(rule_id):
    from app.compliance.rule_outcome_ledger import (
        build_rule_outcomes_snapshot,
        hash_rule_outcomes_snapshot,
    )

    core_rule = SimpleNamespace(
        rule_id="AGM-001",
        rule_version="1",
        statutory_basis="Companies Act 1994, Section 81(1)",
        verification_status="PENDING",
        verified_by=None,
        verified_at=None,
    )
    adverse = {
        "rule_id": rule_id,
        "flag_code": "INJECTED_NON_CORE_BREACH",
        "state": "NON_COMPLIANT",
        "eval_state": "VIOLATION",
        "evaluation_state": "VIOLATION",
        "severity": "BLACK",
        "score_impact": 100,
        "description": "Injected adverse finding",
        "statutory_basis": "Injected external basis",
    }
    contaminated_catalogue = [core_rule, SimpleNamespace(**adverse, rule_version="injected")]
    applicability = {
        rule_id: {
            "status": "APPLICABLE",
            "reason": "injected applicability",
            "fact_evidence": [{"fact": "external"}],
        }
    }
    conflicts = {rule_id: {"binding_reason": "STATUTORY_BASIS_MISMATCH"}}
    flags = [SimpleNamespace(**adverse)]

    baseline = build_rule_outcomes_snapshot([core_rule], [])
    raw_injection = build_rule_outcomes_snapshot(
        contaminated_catalogue, flags, applicability, conflicts
    )
    assert raw_injection == baseline
    assert hash_rule_outcomes_snapshot(raw_injection) == hash_rule_outcomes_snapshot(baseline)

    persisted = build_rule_outcomes_snapshot(
        contaminated_catalogue, flags, applicability, conflicts, informational_flags=[adverse]
    )
    row = next(item for item in persisted if item["rule_id"] == rule_id)
    assert row["rule_version"] is None
    assert row["statutory_basis"] is None
    assert row["applicability_fact_evidence"] == []
    assert row["identity_conflicts"] == []
    if rule_id in EXPECTED_SCOPE_IDS["PARTIAL"]:
        assert [item for item in persisted if item["rule_id"] != rule_id] == [
            item for item in baseline if item["rule_id"] != rule_id
        ]
        assert row["scope_class"] == "PARTIAL"
        assert row["outcome_state"] == "REQUIRES_LEGAL_REVIEW"
        assert row["applicability_status"] == "UNKNOWN"
        assert row["assessment_source"] == "PARTIAL_INFORMATION_ONLY"
        [finding] = row["findings"]
        assert set(finding) == {"scope", "evaluation_state", "reason", "description"}
        assert finding["scope"] == "PARTIAL"
        assert finding["evaluation_state"] == "REQUIRES_LEGAL_REVIEW"
        assert finding["reason"] == "PARTIAL_SCOPE_NON_SCORING"
        assert "information only" in finding["description"]
        assert "Injected adverse finding" not in finding["description"]
        assert hash_rule_outcomes_snapshot(persisted) != hash_rule_outcomes_snapshot(baseline)
    else:
        assert persisted == baseline
        assert hash_rule_outcomes_snapshot(persisted) == hash_rule_outcomes_snapshot(baseline)
        assert row["scope_class"] == "OUT_OF_SCOPE"
        assert row["outcome_state"] == "OUT_OF_SCOPE"
        assert row["applicability_status"] == "OUT_OF_SCOPE"
        assert row["findings"] == []


@pytest.mark.parametrize("rule_id", sorted(NON_CORE_RULE_IDS))
def test_non_core_profile_catalogue_and_allowlist_injection_cannot_change_score_hash(
    monkeypatch, rule_id
):
    import app.rule_engine.engine as engine_module
    from app.rule_engine.engine import CompanyProfile, NLCRuleEngine

    baseline_profile = CompanyProfile(company_id="scope-hash-company", company_name="Scope Hash Ltd")
    injected_profile = CompanyProfile(
        company_id="scope-hash-company",
        company_name="Scope Hash Ltd",
        trade_license_obtained=True,
        tin_obtained=True,
        vat_registered=True,
        is_manufacturing=True,
        bsec_listed=True,
        foreign_exchange_violation=True,
        verified_fact_keys=frozenset({
            "trade_license_obtained", "tin_obtained", "vat_registered", "is_manufacturing",
        }),
        catalogue_rule_versions={rule_id: "attacker-version"},
        catalogue_rule_active={rule_id: True},
        catalogue_rule_bases={rule_id: "external-regulator basis"},
        catalogue_identity_conflicts={
            rule_id: {
                "rule_id": rule_id,
                "binding_reason": "STATUTORY_BASIS_MISMATCH",
                "catalogue_is_active": True,
            }
        },
    )
    baseline = NLCRuleEngine(today=date(2026, 12, 11))._calculate_score([], baseline_profile)
    for allowlist in (
        "PRODUCT_SCORING_RULE_IDS",
        "VERIFIED_RULE_IDS",
        "SCORE_DEDUCTION_RULE_IDS",
        "AUTHORIZED_BLACK_OVERRIDE_RULE_IDS",
    ):
        monkeypatch.setattr(engine_module, allowlist, getattr(engine_module, allowlist) | {rule_id})

    injected = NLCRuleEngine(today=date(2026, 12, 11))._calculate_score([], injected_profile)
    assert injected == baseline  # Includes score hash, risk and score breakdown.


@pytest.mark.parametrize("rule_id", sorted(NON_CORE_RULE_IDS))
def test_non_core_allowlist_entry_cannot_open_rjsc_release_gate(monkeypatch, rule_id):
    import app.rule_engine.engine as engine_module

    _enable_test_release_switches(monkeypatch, engine_module)
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001", rule_id}))
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({rule_id}))
    assert engine_module.legal_score_is_released() is False

    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    assert engine_module.legal_score_is_released() is True
