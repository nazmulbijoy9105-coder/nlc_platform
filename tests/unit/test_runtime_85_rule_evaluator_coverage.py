"""Exercise every registered rule through the real NLCRuleEngine.evaluate path.

The seed/registry parser proves only that rule IDs are declared. This test
requires every rule that can run for NLC's private-limited assessment path to be
emitted by at least one deterministic CompanyProfile scenario. INC-007 is a
public-company-only partial rule and is excluded by the product's scope guard.
"""
from __future__ import annotations

import pytest

import app.rule_engine.engine as engine_module
from app.rule_engine.engine import NLCRuleEngine
from scripts.seed_rules import ILRMF_RULES
from canonical_architecture.rjsc_scope import (
    RJSC_IN_SCOPE_RULE_IDS,
    RJSC_PARTIAL_RULE_IDS,
    RJSC_OUT_OF_SCOPE_RULE_IDS,
)
from tools.engine_introspection import profiles, today


pytestmark = [pytest.mark.unit, pytest.mark.rule]


def test_all_private_limited_rules_are_emitted_by_runtime_evaluator() -> None:
    # Keep the production legal-score release gate closed. This test exercises
    # evaluator visibility only; it does not synthesize legal approvals.
    assert engine_module.legal_score_is_released() is False
    # Only the 28 core RJSC rules and 39 PARTIAL rules may appear in
    # public RJSC output. PARTIAL findings are informational-only and are
    # normalized to UNKNOWN by the engine. OUT_OF_SCOPE rules must never be
    # exposed by this RJSC evaluator, even if an internal legacy module ran.
    # INC-007 is public-company-only and ESC-003 is an internal score marker.
    expected = (set(RJSC_IN_SCOPE_RULE_IDS) | set(RJSC_PARTIAL_RULE_IDS)) - {
        "INC-007", "ESC-003"
    }
    canonical_ids = {rule["rule_id"] for rule in ILRMF_RULES}
    assert canonical_ids == (
        set(RJSC_IN_SCOPE_RULE_IDS)
        | set(RJSC_PARTIAL_RULE_IDS)
        | set(RJSC_OUT_OF_SCOPE_RULE_IDS)
    )
    emitted_by: dict[str, set[str]] = {}

    for profile_name, profile in profiles.items():
        output = NLCRuleEngine(today=today).evaluate(profile, today=today)
        for flag in output.flags:
            assert flag.detail["evidence_prerequisites"]["required_facts"], flag.rule_id
            assert flag.detail["evidence_prerequisites"]["evidence_types"], flag.rule_id
            assert flag.detail["evidence_prerequisites"]["mapping_status"] == (
                "CANDIDATE_ONLY_NOT_AUTHENTICATED"
            ), flag.rule_id
            assert flag.detail["evidence_prerequisites"]["legal_approval"] is False
            assert flag.detail["evidence_prerequisites"]["score_eligible"] is False
            assert flag.rule_id not in RJSC_OUT_OF_SCOPE_RULE_IDS, (
                f"{profile_name} exposed out-of-scope rule {flag.rule_id}"
            )
            if flag.rule_id in RJSC_PARTIAL_RULE_IDS:
                assert flag.state.value == "UNKNOWN", (
                    f"{profile_name} exposed an adverse public state for PARTIAL "
                    f"rule {flag.rule_id}: {flag.state}"
                )
                assert flag.eval_state == "UNKNOWN"
                assert flag.severity.value == "NOT_EVALUATED"
                assert flag.score_impact == 0
                assert flag.conditional_applies is False
                assert flag.is_black_override is False
                assert flag.detail["private_limited_applicability"]["status"] == (
                    "CONDITIONAL_CANDIDATE_UNVERIFIED"
                )
                assert flag.detail["private_limited_applicability"]["assessment_eligible"] is False
                assert flag.detail["private_limited_applicability"]["decision_status"] == (
                    "CONDITIONAL_CANDIDATE_UNVERIFIED"
                )
                assert flag.detail["score_eligible"] is False
                assert flag.detail["risk_eligible"] is False
                assert flag.detail["rescue_eligible"] is False
                assert flag.detail["release_eligible"] is False
            emitted_by.setdefault(flag.rule_id, set()).add(profile_name)

    emitted = set(emitted_by)
    missing = sorted(expected - emitted)
    unexpected = sorted(emitted - expected)

    assert not unexpected, (
        f"Runtime emitted IDs outside the canonical 85-rule catalogue: {unexpected}"
    )
    assert not missing, (
        "The private-limited runtime evaluator has no emitted finding for these IDs: "
        + ", ".join(missing)
        + ". Add a deterministic, rule-specific CompanyProfile scenario; do not "
        "satisfy this test with AST parsing, registry membership, or mocked flags."
    )
    assert len(emitted_by) == len(expected)
    assert all(emitted_by[rule_id] for rule_id in expected)
