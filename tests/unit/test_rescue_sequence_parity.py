"""Contract tests for finding-driven statutory rescue sequencing."""

from types import SimpleNamespace

import pytest

import app.rule_engine.engine as engine_module
from app.rule_engine.engine import (
    ComplianceFlag,
    NLCRuleEngine,
    RevenueTier,
    RuleState,
    Severity,
)


@pytest.fixture
def controlled_release(monkeypatch):
    # Explicitly opt these deterministic rescue-sequencing tests into a
    # controlled catalogue. This never changes the default-paused test state.
    rule_ids = frozenset({
        "AGM-001", "AGM-002", "AUD-001", "AR-002", "AGM-003",
    })
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(
        engine_module,
        "PRODUCT_SCORING_RULE_IDS",
        frozenset({
            "AGM-001", "AGM-002", "AUD-001", "AR-002", "AGM-003",
        }),
    )
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", engine_module.PRODUCT_SCORING_RULE_IDS)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", rule_ids)
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", rule_ids)


def _flag(
    rule_id,
    *,
    severity=Severity.RED,
    state=RuleState.NON_COMPLIANT,
    resolved=False,
    applies=True,
    detail=None,
):
    return ComplianceFlag(
        rule_id=rule_id,
        flag_code=f"{rule_id}_TEST",
        severity=severity,
        score_impact=1,
        revenue_tier=RevenueTier.COMPLIANCE_PACKAGE,
        description="test",
        statutory_basis="test",
        state=state,
        resolved=resolved,
        conditional_applies=applies,
        detail=detail if detail is not None else {"statutory_finding_authorized": True},
    )


def _seq(flags, band=Severity.RED):
    score = SimpleNamespace(risk_band=band)
    return NLCRuleEngine._generate_rescue_sequence(None, None, flags, score)


def _dispositions(flags, band=Severity.RED, steps=None):
    score = SimpleNamespace(risk_band=band)
    return NLCRuleEngine._build_rescue_dispositions(flags, score, steps or [])


def test_each_finding_gets_exactly_one_rescue_disposition(controlled_release):
    findings = [
        _flag("AGM-001"),
        _flag("AGM-002", state=RuleState.UNKNOWN),
        _flag("AUD-001", resolved=True),
        _flag("AGM-003", state=RuleState.COMPLIANT),
        _flag("AR-001", state=RuleState.NOT_APPLICABLE, applies=False),
    ]

    result = _dispositions(findings, steps=_seq([findings[0]]))

    assert len(result) == len(findings) == 5
    assert [item["rule_id"] for item in result] == [
        finding.rule_id for finding in findings
    ]
    assert result[0]["disposition"] == "ACTION_REQUIRED"
    assert result[0]["reason"] == "CONFIRMED_RESCUE_STEP"
    assert result[1]["disposition"] == "WAITING_EVIDENCE"
    assert result[1]["reason"] == "FINDING_STATE_UNKNOWN"
    assert result[2]["reason"] == "FINDING_RESOLVED"
    assert result[3]["reason"] == "FINDING_COMPLIANT"
    assert result[4]["reason"] == "RULE_NOT_APPLICABLE"


def test_confirmed_finding_is_action_required_when_legal_score_release_is_closed(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", False)
    finding = _flag("AGM-001")

    result = _dispositions([finding], steps=_seq([finding]))

    assert result[0]["disposition"] == "ACTION_REQUIRED"
    assert result[0]["reason"] == "CONFIRMED_RESCUE_STEP"


def test_unverified_rule_does_not_suppress_authorized_rescue_action(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset())
    finding = _flag("AGM-001")
    steps = _seq([finding])
    assert len(steps) == 1  # candidate remains available for professional review
    result = _dispositions([finding], steps=steps)
    assert result[0]["disposition"] == "ACTION_REQUIRED"
    assert result[0]["reason"] == "CONFIRMED_RESCUE_STEP"


@pytest.mark.parametrize("released", [False, True], ids=["paused", "unverified"])
def test_candidate_without_generated_step_is_blocked_not_review_required(monkeypatch, released):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", released)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset())
    finding = _flag("AGM-001")

    result = _dispositions([finding], steps=[])

    assert result[0]["disposition"] == "BLOCKED"
    assert result[0]["reason"] == "RESCUE_STEP_NOT_GENERATED"


def test_yellow_finding_has_explicit_no_action_reason_in_red_plan(controlled_release):
    finding = _flag("AGM-001", severity=Severity.YELLOW)

    result = _dispositions([finding], band=Severity.RED)

    assert result[0]["disposition"] == "NO_ACTION"
    assert result[0]["reason"] == "FINDING_SEVERITY_BELOW_RESCUE_THRESHOLD"


def test_red_finding_has_no_rescue_when_company_band_is_below_red(controlled_release):
    finding = _flag("AGM-001")

    result = _dispositions([finding], band=Severity.YELLOW)

    assert result[0]["disposition"] == "NO_ACTION"
    assert result[0]["reason"] == "RISK_BAND_BELOW_RESCUE_THRESHOLD"


@pytest.mark.parametrize(
    "rule_id",
    ["AUD-002", "AUD-003", "TR-001", "TR-004", "TR-005", "TR-006"],
)
def test_partial_scope_findings_never_receive_rescue_actions(rule_id, controlled_release):
    finding = _flag(rule_id, severity=Severity.BLACK)
    assert _seq([finding], Severity.BLACK) == []
    assert _dispositions([finding], Severity.BLACK, steps=[]) == []


def test_out_of_scope_tax004_never_receives_rjsc_rescue_disposition(controlled_release):
    finding = _flag("TAX-004", detail={"quarters": ["Q1", "Q2"]})
    assert _seq([finding]) == []
    assert _dispositions([finding], steps=[]) == []


def test_gate_returns_empty_below_red(controlled_release):
    for band in (Severity.GREEN, Severity.YELLOW, Severity.NOT_EVALUATED):
        assert _seq([_flag("AGM-001")], band) == []


def test_no_flags_returns_empty_even_for_black(controlled_release):
    assert _seq([], Severity.BLACK) == []


def test_output_shape_and_metadata_come_from_canonical_registry(controlled_release):
    from canonical_architecture.statutory_rescue import STATUTORY_RESCUE_REGISTRY

    rescue = STATUTORY_RESCUE_REGISTRY["AGM-002"]
    steps = _seq([_flag("AGM-002")])

    assert len(steps) == 1
    step = steps[0]
    assert set(step) == {
        "title", "description", "related_rules", "priority",
        "min_days", "max_days", "rescue_id", "authority",
        "closure_condition", "statutory_basis", "complexity",
        "estimated_days_min", "estimated_days_max",
    }
    assert step["title"] == rescue.get("objective")
    assert step["rescue_id"] == rescue.get("rescue_id")
    assert step["authority"] == rescue.get("authority")
    assert step["closure_condition"] == rescue.get("closure_condition")
    assert step["related_rules"] == ["AGM-002"]
    assert step["priority"] == "HIGH"


@pytest.mark.parametrize(
    "rule_id",
    ["AGM-001", "AGM-002", "AUD-001", "AR-002", "AGM-003"],
)
def test_registered_actionable_finding_yields_one_step(rule_id, controlled_release):
    steps = _seq([_flag(rule_id)])
    assert len(steps) == 1
    assert steps[0]["related_rules"] == [rule_id]


@pytest.mark.parametrize(
    "finding",
    [
        _flag("AGM-001", resolved=True),
        _flag("AGM-001", applies=False),
        _flag("AGM-001", state=RuleState.UNKNOWN),
        _flag("AGM-001", state=RuleState.COMPLIANT),
        _flag("AGM-001", severity=Severity.YELLOW),
    ],
)
def test_inactive_or_non_actionable_findings_produce_no_step(finding, controlled_release):
    assert _seq([finding]) == []


def test_ESC003_is_not_a_score_bearing_rescue_rule(controlled_release):
    assert _seq([_flag("ESC-003")]) == []


def test_tax004_quarters_never_create_rjsc_rescue_steps(controlled_release):
    steps = _seq([
        _flag("TAX-004", detail={"quarters": ["Q1", "Q2"]}),
        _flag("TAX-004", detail={"quarters": ["Q2", "Q4"]}),
    ])
    assert steps == []


def test_tax004_without_established_quarters_adds_no_step(controlled_release):
    assert _seq([
        _flag("TAX-004"),
        _flag("TAX-004", detail={"quarters": []}),
    ]) == []


def test_out_of_scope_tax004_quarters_are_inert_for_rjsc_rescue(controlled_release):
    assert _seq([
        _flag("TAX-004", detail={"quarters": ["Q1"]}),
        _flag("TAX-004", resolved=True, detail={"quarters": ["Q2"]}),
        _flag("TAX-004", applies=False, detail={"quarters": ["Q3"]}),
    ]) == []


def test_resolved_and_inapplicable_flags_are_ignored(controlled_release):
    assert _seq([
        _flag("AGM-001", resolved=True),
        _flag("AUD-002", applies=False),
    ]) == []


def test_black_findings_sort_before_red_findings(controlled_release):
    steps = _seq([
        _flag("AGM-001", severity=Severity.BLACK),
        _flag("AGM-002"),
        _flag("AUD-001"),
    ], Severity.BLACK)

    assert [step["related_rules"] for step in steps] == [
        ["AGM-001"], ["AGM-002"], ["AUD-001"]
    ]
    assert steps[0]["priority"] == "CRITICAL"
    assert all(step["priority"] == "HIGH" for step in steps[1:])


def test_missing_mapping_for_in_scope_actionable_finding_is_explicit(monkeypatch):
    from canonical_architecture.statutory_rescue import STATUTORY_RESCUE_REGISTRY

    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine_module, "PRODUCT_SCORING_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.setattr(engine_module, "VERIFIED_RULE_IDS", frozenset({"AGM-001"}))
    monkeypatch.delitem(STATUTORY_RESCUE_REGISTRY, "AGM-001")
    with pytest.raises(ValueError, match="Missing statutory rescue mapping"):
        _seq([_flag("AGM-001")])

def test_explicitly_paused_release_keeps_confirmed_rescue_action_authorized(monkeypatch):
    monkeypatch.setattr(engine_module, "LEGAL_SCORE_RELEASED", False)
    assert engine_module.legal_score_is_released() is False
    finding = _flag("AGM-001")
    steps = _seq([finding])
    assert len(steps) == 1
    result = _dispositions([finding], steps=steps)
    assert result[0]["disposition"] == "ACTION_REQUIRED"
    assert result[0]["reason"] == "CONFIRMED_RESCUE_STEP"



def test_catalogue_identity_conflict_is_blocked_before_not_applicable_disposition():
    finding = _flag(
        "AGM-001",
        state=RuleState.UNKNOWN,
        applies=False,
        detail={"rule_catalogue_binding": "STATUTORY_BASIS_MISMATCH"},
    )
    result = _dispositions([finding])
    assert result[0]["disposition"] == "BLOCKED"
    assert result[0]["reason"] == "CATALOGUE_IDENTITY_CONFLICT"


def test_post_evaluation_identity_reconciliation_removes_rescue_step_and_rebuilds_disposition():
    from app.services.compliance_service import _reconcile_engine_output_identity_conflicts

    finding = _flag(
        "AGM-001",
        state=RuleState.NON_COMPLIANT,
        detail={},
    )
    output = SimpleNamespace(
        flags=[finding],
        score_breakdown=SimpleNamespace(risk_band=Severity.RED),
        rescue_sequence=[{"related_rules": ["AGM-001"], "rescue_id": "RES-AGM-001"}],
        rescue_dispositions=[],
    )
    conflicts = {
        "AGM-001": {
            "rule_id": "AGM-001",
            "resolution_status": "UNRESOLVED_STATUTORY_IDENTITY_MISMATCH",
            "binding_reason": "STATUTORY_BASIS_MISMATCH",
            "engine_statutory_basis": "Section 23",
            "catalogue_statutory_basis": "Section 9",
        }
    }

    _reconcile_engine_output_identity_conflicts(output, conflicts)

    assert output.rescue_sequence == []
    assert output.rescue_dispositions[0]["disposition"] == "BLOCKED"
    assert output.rescue_dispositions[0]["reason"] == "CATALOGUE_IDENTITY_CONFLICT"
