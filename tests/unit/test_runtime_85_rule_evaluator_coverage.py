"""Exercise every registered rule through the real NLCRuleEngine.evaluate path.

The seed/registry parser proves only that rule IDs are declared. This test
requires each rule with an independent runtime evaluator to be emitted by a
 deterministic profile. INC-007 is public-company-only; ESC-003 is an internal
 escalation marker; REG-001 may appear only as a partial-scope informational signal.
"""
from __future__ import annotations

import pytest

import app.rule_engine.engine as engine_module
from app.rule_engine.engine import NLCRuleEngine
from canonical_architecture.rjsc_scope import RJSC_PARTIAL_RULE_IDS
from scripts.seed_rules import ILRMF_RULES
from tools.engine_introspection import profiles, today


pytestmark = [pytest.mark.unit, pytest.mark.rule]


def test_all_private_limited_rules_are_emitted_by_runtime_evaluator() -> None:
    # Keep the production legal-score release gate closed. This test exercises
    # evaluator visibility only; it does not synthesize legal approvals.
    assert engine_module.legal_score_is_released() is False
    expected = {rule["rule_id"] for rule in ILRMF_RULES} - {"INC-007", "ESC-003", "REG-001"}
    emitted_by: dict[str, set[str]] = {}
    emitted_flags = {}

    for profile_name, profile in profiles.items():
        output = NLCRuleEngine(today=today).evaluate(profile, today=today)
        for flag in output.flags:
            emitted_by.setdefault(flag.rule_id, set()).add(profile_name)
            emitted_flags.setdefault(flag.rule_id, []).append(flag)

    emitted = set(emitted_by)
    missing = sorted(expected - emitted)
    unexpected = sorted(emitted - expected - RJSC_PARTIAL_RULE_IDS)

    assert not unexpected, (
        f"Runtime emitted IDs outside the canonical 85-rule catalogue: {unexpected}"
    )
    assert not missing, (
        "The private-limited runtime evaluator has no emitted finding for these IDs: "
        + ", ".join(missing)
        + ". Add a deterministic, rule-specific CompanyProfile scenario; do not "
        "satisfy this test with AST parsing, registry membership, or mocked flags."
    )
    assert all(emitted_by[rule_id] for rule_id in expected)
    for rule_id in emitted & RJSC_PARTIAL_RULE_IDS:
        assert all(
            flag.state.value == "UNKNOWN"
            and flag.eval_state == "UNKNOWN"
            and flag.score_impact == 0
            and flag.detail.get("scope_gate") == "INFORMATIONAL_ONLY"
            and flag.detail.get("rescue_eligible") is False
            for flag in emitted_flags[rule_id]
        )
