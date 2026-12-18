from types import SimpleNamespace

import pytest

from app.compliance.rule_outcome_ledger import build_rule_outcomes_snapshot
from canonical_architecture.rjsc_scope import (
    RJSC_DEADLINE_RULE_IDS,
    RJSC_IN_SCOPE_RULE_IDS,
    RJSC_OUT_OF_SCOPE_RULE_IDS,
    RJSC_PARTIAL_RULE_IDS,
    RJSC_NO_DEADLINE_RULE_IDS,
    RJSC_RULE_SCOPE,
    filter_rjsc_informational_items,
    filter_rjsc_items,
)


EXPECTED_DISABLED = {
    "BSEC-001", "BSEC-002", "BSEC-003", "BSEC-004",
    "FX-001", "LBR-001", "LBR-002", "LBR-003",
    "TAX-001", "TAX-002", "TAX-003", "TAX-004",
    "TL-001", "TL-002", "VAT-002", "VAT-003",
}

EXPECTED_PARTIAL = {
    "ACC-003", "AGM-005", "AGM-006", "AGM-007",
    "AUD-002", "AUD-003", "AUD-004", "AUD-005",
    "BNK-001", "BNK-002", "BNK-003",
    "BOD-001", "BOD-002", "BOD-003",
    "CAP-001", "CAP-003", "DEF-001", "DEF-002",
    "DIR-005", "DIR-006", "DIR-008", "DIR-010",
    "ESC-001", "ESC-002", "ESC-003", "ESC-004", "ESC-005",
    "INC-004", "INC-005", "INC-006", "INC-007",
    "REG-001", "REG-002", "REG-003",
    "TR-001", "TR-002", "TR-003", "TR-004", "TR-005", "TR-006",
    "SH-002",
}


def test_tracker_has_exactly_85_rules_in_three_disjoint_scope_classes():
    assert len(RJSC_RULE_SCOPE) == 85
    assert all(row["scope"] == "RJSC_PRIVATE_LTD" for row in RJSC_RULE_SCOPE.values() if row["scope_class"] == "IN_SCOPE_RJSC")
    assert all(row["scope"] == "PARTIAL" for row in RJSC_RULE_SCOPE.values() if row["scope_class"] == "PARTIAL")
    assert all(row["scope"] == "DISABLED" for row in RJSC_RULE_SCOPE.values() if row["scope_class"] == "OUT_OF_SCOPE")
    assert len(RJSC_IN_SCOPE_RULE_IDS) == 28
    assert RJSC_PARTIAL_RULE_IDS == EXPECTED_PARTIAL
    assert RJSC_OUT_OF_SCOPE_RULE_IDS == EXPECTED_DISABLED
    assert len(RJSC_PARTIAL_RULE_IDS) == 41
    assert len(RJSC_OUT_OF_SCOPE_RULE_IDS) == 16
    assert RJSC_DEADLINE_RULE_IDS == {
        "ACC-001", "ACC-002", "AGM-001", "AGM-002", "AGM-003", "AGM-004",
        "AR-001", "AR-002", "AR-003", "AR-004", "AUD-001",
        "CAP-002", "CAP-004", "CHG-001",
        "DIR-001", "DIR-002", "DIR-003", "DIR-004", "DIR-007",
        "INC-001", "INC-003", "OFF-001", "SH-001", "SH-003",
        "STR-001", "STR-002", "STR-003",
    }
    assert len(RJSC_DEADLINE_RULE_IDS) == 27
    assert RJSC_DEADLINE_RULE_IDS.issubset(RJSC_IN_SCOPE_RULE_IDS)
    assert not (RJSC_DEADLINE_RULE_IDS & RJSC_NO_DEADLINE_RULE_IDS)
    assert not (RJSC_IN_SCOPE_RULE_IDS & RJSC_PARTIAL_RULE_IDS)
    assert not (RJSC_IN_SCOPE_RULE_IDS & RJSC_OUT_OF_SCOPE_RULE_IDS)
    assert not (RJSC_PARTIAL_RULE_IDS & RJSC_OUT_OF_SCOPE_RULE_IDS)


def test_only_core_rjsc_rules_can_enter_scoring_filter():
    items = [
        SimpleNamespace(rule_id="AGM-001"),
        SimpleNamespace(rule_id="ACC-003"),
        SimpleNamespace(rule_id="BSEC-001"),
        SimpleNamespace(rule_id="UNKNOWN-999"),
    ]
    assert [item.rule_id for item in filter_rjsc_items(items)] == ["AGM-001"]
    assert [item.rule_id for item in filter_rjsc_informational_items(items)] == ["ACC-003"]


def test_partial_rules_are_neutral_information_only_and_disabled_rules_have_no_findings():
    active_rules = [
        SimpleNamespace(
            rule_id=rule_id,
            rule_version="candidate",
            statutory_basis="Candidate basis pending review",
            verification_status="NOT_VERIFIED",
            verified_by=None,
            verified_at=None,
        )
        for rule_id in sorted(RJSC_IN_SCOPE_RULE_IDS)
    ]
    snapshot = build_rule_outcomes_snapshot(
        active_rules,
        [],
        informational_flags=[{"rule_id": "ACC-003", "evaluation_state": "REQUIRES_LEGAL_REVIEW"}],
    )
    assert len(snapshot) == 85
    assert len({row["rule_id"] for row in snapshot}) == 85
    partial = next(row for row in snapshot if row["rule_id"] == "ACC-003")
    assert partial["scope_class"] == "PARTIAL"
    assert partial["assessment_source"] == "PARTIAL_INFORMATION_ONLY"
    assert partial["outcome_state"] == "REQUIRES_LEGAL_REVIEW"
    assert partial["findings"] == [{
        "scope": "PARTIAL",
        "evaluation_state": "REQUIRES_LEGAL_REVIEW",
        "reason": "PARTIAL_SCOPE_NON_SCORING",
        "description": (
            "Partial-scope rule retained for information only; no breach "
            "or compliance conclusion is determined."
        ),
    }]
    assert "VIOLATION" not in repr(partial)
    disabled = [row for row in snapshot if row["scope_class"] == "OUT_OF_SCOPE"]
    assert len(disabled) == 16
    assert all(row["assessment_source"] == "OUT_OF_SCOPE" and row["findings"] == [] for row in disabled)


def test_legal_and_scoring_authorization_are_independent_fail_closed_controls(monkeypatch):
    import app.rule_engine.engine as engine

    monkeypatch.setattr(engine, "LEGAL_SCORE_RELEASED", True)
    monkeypatch.setattr(engine, "LEGAL_RELEASE_AUTHORIZED", False)
    monkeypatch.setattr(engine, "SCORING_RELEASE_AUTHORIZED", False)
    assert engine.legal_score_is_released() is False

    monkeypatch.setattr(engine, "LEGAL_RELEASE_AUTHORIZED", True)
    assert engine.legal_score_is_released() is False

    monkeypatch.setattr(engine, "SCORING_RELEASE_AUTHORIZED", True)
    # Satisfy the verified-rule predicate so the positive branch cannot pass
    # while release remains permanently disabled.
    monkeypatch.setattr(
        engine,
        "VERIFIED_RULE_IDS",
        frozenset(engine.PRODUCT_SCORING_RULE_IDS.intersection(engine.RJSC_IN_SCOPE_RULE_IDS)),
    )
    assert engine.legal_score_is_released() is True


def test_no_deadline_tracker_rules_cannot_enter_deadline_registry():
    from app.rule_engine.deadlines import (
        DeadlineDefinition,
        evaluate,
        validate_deadline_registry,
    )

    assert RJSC_NO_DEADLINE_RULE_IDS == {
        "TR-001", "MEM-001", "REG-001", "REG-002", "REG-003",
        "BOD-001", "BOD-002", "BOD-003",
    }
    for rule_id in RJSC_NO_DEADLINE_RULE_IDS:
        with pytest.raises(ValueError, match="no-deadline rule"):
            evaluate(rule_id, None, None, definitions=[])

    row = DeadlineDefinition(
        rule_id="MEM-001", form="INTERNAL", anchor_event="member_count_change",
        deadline_days=30, statutory_section="Section 222",
        source_url="https://bdlaws.minlaw.gov.bd/act-788.html",
        scope="RJSC_PRIVATE_LTD", definition_version="invalid-no-deadline",
        enabled=False,
    )
    with pytest.raises(RuntimeError, match="no deadline"):
        validate_deadline_registry([row], in_scope_deadline_rule_ids=[])


def test_engine_has_no_reachable_blanket_deadline_day_constants():
    import app.rule_engine.engine as engine

    assert not [name for name in vars(engine) if name.endswith("_DEADLINE_DAYS")]


def test_score_stays_on_100_point_base_when_only_partial_or_disabled_rules_exist():
    from canonical_architecture.scoring_spec import (
        category_deductions_from_flags,
        score_from_category_deductions,
    )

    candidate_items = [("ACC-003", 20), ("BSEC-001", 15), ("TAX-001", 10)]
    score_items = filter_rjsc_items(
        candidate_items, rule_id_getter=lambda item: item[0]
    )
    assert score_items == []
    deductions = category_deductions_from_flags(score_items)
    assert score_from_category_deductions(deductions) == 100


def test_engine_output_never_emits_partial_or_disabled_rules_as_findings():
    from datetime import date

    from app.rule_engine.engine import CompanyProfile, NLCRuleEngine

    profile = CompanyProfile(
        company_id="scope-fixture",
        company_name="Scope Fixture Ltd",
        company_type="PRIVATE_LIMITED",
        has_foreign_shareholder=True,
        is_fdi_registered=True,
        tin_obtained=False,
        vat_registered=False,
    )
    result = NLCRuleEngine(today=date(2026, 1, 1)).evaluate(
        profile, today=date(2026, 1, 1)
    )
    emitted_ids = {flag.rule_id for flag in result.flags}
    assert not (emitted_ids & (RJSC_PARTIAL_RULE_IDS | RJSC_OUT_OF_SCOPE_RULE_IDS))
    assert all(item["scope"] == "PARTIAL" for item in result.informational_flags)
    assert not ({item["rule_id"] for item in result.informational_flags} & RJSC_OUT_OF_SCOPE_RULE_IDS)
