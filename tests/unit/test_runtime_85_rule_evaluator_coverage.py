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
from tools.engine_introspection import profiles, today


pytestmark = [pytest.mark.unit, pytest.mark.rule]


def test_all_private_limited_rules_are_emitted_by_runtime_evaluator() -> None:
    # Keep the production legal-score release gate closed. This test exercises
    # evaluator visibility only; it does not synthesize legal approvals.
    assert engine_module.legal_score_is_released() is False
    # INC-007 is a public-company-only partial rule; ESC-003 is an
    # internal escalation marker, not a statutory source finding. Both remain
    # represented in the 85-rule catalogue but are not emitted as private-
    # limited statutory findings.
    expected = {rule["rule_id"] for rule in ILRMF_RULES} - {"INC-007", "ESC-003"}
    emitted_by: dict[str, set[str]] = {}

    for profile_name, profile in profiles.items():
        output = NLCRuleEngine(today=today).evaluate(profile, today=today)
        for flag in output.flags:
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
