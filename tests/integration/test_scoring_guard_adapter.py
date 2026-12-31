"""The persisted scoring guard adapter: complete evidence passes, any gap blocks.

All approvals and attestations here are synthetic. Production has no loader
that sets the two runtime markers, so nothing here releases a real score.
"""
from types import SimpleNamespace

import pytest
from canonical_architecture import legal_proposition
from canonical_architecture.rjsc_scope import RJSC_RULE_SCOPE

import app.rule_engine.engine as engine
from app.rule_engine import nlc_scoring_guard as guard

RULE_ID = "AGM-001"
MARKERS = ("_runtime_scoring_guard_approval_verified", "_runtime_ci_logic_tests_verified")


@pytest.fixture
def company(monkeypatch):
    monkeypatch.setattr(engine, "PRODUCT_SCORING_RULE_IDS", frozenset({RULE_ID}))
    monkeypatch.setattr(legal_proposition, "nlc_rule_has_source", lambda *_: True)
    monkeypatch.setattr(
        legal_proposition, "proposition_authorization_status",
        lambda *_a, **_k: {"authorized": True},
    )
    monkeypatch.setattr(
        legal_proposition, "temporal_resolution_for_company_evaluation",
        lambda *_: {
            "status": "SELECTED", "event_date": "2026-01-01",
            "event_date_verification_status": "VERIFIED",
            "selected_versions": [{
                "version_id": "v1", "effective_from": "2020-01-01",
                "effective_to_exclusive": None, "source_sha256": "a" * 64,
            }],
        },
    )
    adjudication = {
        "status": "APPROVED", "reviewer_id": "reviewer", "rationale": "synthetic",
        "source_type": "STATUTE", "source_support_attested": True,
        **{marker: True for marker in MARKERS},
    }
    proposition = SimpleNamespace(
        proposition_text="synthetic proposition",
        authority=SimpleNamespace(citation="s. 81(1)"),
        adjudication=adjudication,
        applicability={"company_type": "PRIVATE_LIMITED"},
        conditions=(), exceptions=(), dependencies=(),
        required_fact_keys=(), required_evidence_roles=(), event_date_mapping={},
    )
    company = SimpleNamespace(
        catalogue_rule_versions={rule_id: "1" for rule_id in RJSC_RULE_SCOPE},
        catalogue_rule_active={RULE_ID: True},
        legal_proposition_registry={RULE_ID: proposition},
        qualified_legal_reviewer_ids=frozenset({"reviewer"}),
        adjudication=adjudication,
    )

    # Capture the rule the adapter builds, then bind approval and tests to it.
    built = []
    real_score_rules = guard.score_rules

    def capture(rules, *args, **kwargs):
        built[:] = rules
        return real_score_rules(rules, *args, **kwargs)

    monkeypatch.setattr(guard, "score_rules", capture)
    assert engine.persisted_scoring_guard_complete(company) is False
    digest = guard.canonical_hash(built[0])
    adjudication["scoring_guard_approval_hash"] = digest
    adjudication["scoring_guard_logic_test_attestations"] = [
        {
            "type": case, "passed": True, "hash": digest, "ci_run_id": "1",
            "ci_commit_sha": "b" * 40, "logic_build_sha256": built[0]["logic"],
        }
        for case in sorted(guard.REQUIRED_CASES)
    ]
    return company


def test_complete_evidence_passes(company):
    assert engine.persisted_scoring_guard_complete(company) is True


@pytest.mark.parametrize(
    "key",
    (*MARKERS, "scoring_guard_approval_hash", "scoring_guard_logic_test_attestations",
     "source_support_attested", "rationale"),
)
def test_any_missing_evidence_blocks(company, key):
    del company.adjudication[key]
    assert engine.persisted_scoring_guard_complete(company) is False


@pytest.mark.parametrize(
    "attribute",
    ("catalogue_rule_versions", "catalogue_rule_active",
     "legal_proposition_registry", "qualified_legal_reviewer_ids"),
)
def test_missing_company_snapshot_blocks(company, attribute):
    setattr(company, attribute, None)
    assert engine.persisted_scoring_guard_complete(company) is False


def test_content_change_invalidates_approval(company):
    company.legal_proposition_registry[RULE_ID].proposition_text = "changed"
    assert engine.persisted_scoring_guard_complete(company) is False
