from dataclasses import replace
from datetime import date

from canonical_architecture.legal_proposition import (
    QUALIFIED_LEGAL_PROPOSITION_REGISTRY,
    assess_proposition_application,
)


def test_all_85_rules_have_versioned_qualified_candidate_objects() -> None:
    assert len(QUALIFIED_LEGAL_PROPOSITION_REGISTRY) == 85
    for rule_id, item in QUALIFIED_LEGAL_PROPOSITION_REGISTRY.items():
        assert item.rule_id == rule_id
        assert item.revision == 1
        assert item.validation_state == "CANDIDATE"
        assert item.proposition_text is None
        assert item.authority.authentication_status == "UNVERIFIED_CANDIDATE"
        assert item.dependency_mapping_status == "NOT_ADJUDICATED"
        assert item.uncertainty_assessment_status == "OPEN"
        assert item.contradiction_assessment_status == "NOT_ASSESSED"
        assert item.scoring_release_eligible is False


def test_candidate_or_missing_authority_never_yields_definitive_conclusion() -> None:
    item = QUALIFIED_LEGAL_PROPOSITION_REGISTRY["AGM-001"]
    result = assess_proposition_application(
        item, assessment_date=date(2026, 12, 10), required_fact_states={}
    )
    assert result["status"] == "REVIEW_REQUIRED"
    assert result["legal_compliance_conclusion"] is None
    assert result["scoring_release_eligible"] is False


def test_conflicting_evidence_forces_conflicted_state() -> None:
    item = QUALIFIED_LEGAL_PROPOSITION_REGISTRY["AGM-001"]
    contradictory = replace(
        item.evidence_links[0] if item.evidence_links else _evidence_fixture(),
        verification_status="CONFLICTED",
        polarity="CONTRADICTS",
    )
    result = assess_proposition_application(
        item, assessment_date=date(2026, 12, 10),
        required_fact_states={"agm_held": "VERIFIED"},
        evidence=(contradictory,),
    )
    assert result["status"] == "CONFLICTED"
    assert result["legal_compliance_conclusion"] is None
    assert result["contradictory_evidence_count"] == 1


def _evidence_fixture():
    from canonical_architecture.legal_proposition import EvidenceLink
    return EvidenceLink(
        evidence_id="test-conflict",
        evidence_kind="COURT_ORDER",
        source_reference="test-reference",
        source_date=date(2026, 1, 1),
        issuer="TEST_ISSUER",
        verification_status="UNVERIFIED",
        polarity="CONTEXT",
        notes="Test fixture only.",
    )



def test_shared_proposition_authorization_gate_rejects_all_unadjudicated_candidates() -> None:
    from canonical_architecture.legal_proposition import proposition_authorization_status

    for rule_id in QUALIFIED_LEGAL_PROPOSITION_REGISTRY:
        result = proposition_authorization_status(rule_id)
        assert result["authorized"] is False
        assert result["status"] == "CANDIDATE"
        assert result["reason"] == "SOURCE_OR_QUALIFICATION_ADJUDICATION_INCOMPLETE"
