from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_85_rule_fact_evidence_contracts_are_complete_and_fail_closed() -> None:
    path = ROOT / "docs/legal/85_rule_fact_to_evidence_contracts_v1.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    rules = data["rules"]
    ids = [row["rule_id"] for row in rules]

    assert data["company_scope"] == "PRIVATE_LIMITED_ONLY"
    assert len(ids) == 85
    assert len(set(ids)) == 85
    assert data["unknown_policy"]["missing_or_unknown_fact"] == "NOT_EVALUATED"
    assert data["unknown_policy"]["unverified_or_missing_evidence"] == "NOT_EVALUATED"
    assert data["unknown_policy"]["verified_absence_required_for_adverse_finding"] is True
    assert data["unknown_policy"]["score_eligible_until_persisted_legal_approval"] is False
    assert data["unknown_policy"]["rescue_eligible_until_persisted_legal_approval"] is False

    for rule in rules:
        assert rule["required_facts"], rule["rule_id"]
        assert rule["evidence_roles"], rule["rule_id"]
        assert rule["missing_evidence_outcome"] == "NOT_EVALUATED"
        assert rule["score_eligible"] is False
        assert rule["rescue_eligible"] is False
        for fact in rule["required_facts"]:
            assert fact["fact_key"]
            assert fact["evidence_types"], (rule["rule_id"], fact["fact_key"])
