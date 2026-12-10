from dataclasses import replace
from datetime import date

from canonical_architecture.legal_proposition import (
    QUALIFIED_LEGAL_PROPOSITION_REGISTRY,
    assess_proposition_application,
    resolve_temporal_provision_version,
    temporal_resolution_for_company_evaluation,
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
        item, event_date=date(2020, 1, 1), assessment_date=date(2026, 12, 10), required_fact_states={}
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



def test_each_rule_retains_all_candidate_provision_versions_for_temporal_selection() -> None:
    for rule_id, item in QUALIFIED_LEGAL_PROPOSITION_REGISTRY.items():
        assert item.temporal_versions
        assert all(version.get("version_id") for version in item.temporal_versions)
        assert all("legal_effect_status" in version for version in item.temporal_versions)


def test_temporal_selector_records_event_date_and_all_unresolved_version_issues() -> None:
    item = QUALIFIED_LEGAL_PROPOSITION_REGISTRY["ACC-002"]
    result = resolve_temporal_provision_version(
        item,
        event_date=date(2020, 1, 1),
        event_date_fact_key="financial_statement_event_date",
        event_date_verification_status="VERIFIED",
        event_date_source_reference="rjsc:filing-record:123",
        event_date_source_issuer="RJSC",
        event_date_source_date=date(2020, 1, 2),
    )
    assert result["status"] == "REVIEW_REQUIRED"
    assert result["event_date"] == "2020-01-01"
    assert result["event_date_fact_key"] == "financial_statement_event_date"
    assert result["candidate_provision_versions"]
    assert result["selected_versions"] == []
    assert result["scoring_release_eligible"] is False
    assert any("AMENDMENT_CHAIN_NOT_PROVEN_COMPLETE" == issue for issue in result["unresolved_temporal_issues"])
    assert result["unresolved_candidate_versions"] or result["rejected_versions"]


def test_temporal_selector_refuses_unverified_or_unprovenanced_event_dates() -> None:
    item = QUALIFIED_LEGAL_PROPOSITION_REGISTRY["AGM-001"]
    result = resolve_temporal_provision_version(
        item,
        event_date=date(2025, 6, 1),
        event_date_fact_key="last_agm_date",
        event_date_verification_status="USER_ASSERTED",
        event_date_source_reference=None,
        event_date_source_issuer=None,
        event_date_source_date=None,
    )
    assert result["status"] == "REVIEW_REQUIRED"
    assert "LEGAL_EVENT_DATE_NOT_VERIFIED" in result["unresolved_temporal_issues"]
    assert "LEGAL_EVENT_DATE_PROVENANCE_INCOMPLETE" in result["unresolved_temporal_issues"]
    assert result["selected_versions"] == []



def test_company_evaluation_requires_adjudicated_event_date_fact_mapping() -> None:
    from types import SimpleNamespace

    proposition = QUALIFIED_LEGAL_PROPOSITION_REGISTRY["AGM-001"]
    company = SimpleNamespace(
        last_agm_date=date(2025, 6, 1),
        verified_fact_context={
            "last_agm_date": {
                "verification_status": "VERIFIED",
                "source_reference": "rjsc:agm:2025",
                "source_issuer": "RJSC",
                "source_date": date(2025, 6, 2),
            }
        },
    )
    result = temporal_resolution_for_company_evaluation(proposition, company)
    assert result["status"] == "REVIEW_REQUIRED"
    assert result["event_date"] is None
    assert result["event_date_mapping_status"] == "NOT_ADJUDICATED"
    assert "EVENT_DATE_FACT_KEY_MAPPING_NOT_ADJUDICATED" in result["unresolved_temporal_issues"]
    assert result["observed_candidate_event_date_facts"]
    assert result["selected_versions"] == []



def test_temporal_selector_records_exact_selected_and_rejected_versions(monkeypatch) -> None:
    import canonical_architecture.legal_proposition as proposition_module

    item = QUALIFIED_LEGAL_PROPOSITION_REGISTRY["ACC-002"]
    monkeypatch.setattr(
        proposition_module,
        "interval_rule_for",
        lambda _rule_id: {
            "amendment_completeness": "COMPLETE",
            "operative_interval": {"status": "RESOLVED"},
        },
    )
    item = replace(
        item,
        temporal_versions=(
            {
                "version_id": "COMPANIES_ACT_1994_S190_ORIGINAL",
                "effective_from": "1994-12-01",
                "effective_to_exclusive": "2015-09-09",
                "transitional_status": "RESOLVED",
                "legal_effect_status": "CONFIRMED_APPLIES",
                "source_authentication_status": "AUTHENTICATED",
            },
            {
                "version_id": "FINANCIAL_REPORTING_ACT_2015_S62B",
                "effective_from": "2015-09-09",
                "effective_to_exclusive": None,
                "transitional_status": "RESOLVED",
                "legal_effect_status": "CONFIRMED_APPLIES",
                "source_authentication_status": "AUTHENTICATED",
            },
        ),
    )
    result = resolve_temporal_provision_version(
        item,
        event_date=date(2020, 1, 1),
        event_date_fact_key="financial_statement_event_date",
        event_date_verification_status="VERIFIED",
        event_date_source_reference="rjsc:filing-record:123",
        event_date_source_issuer="RJSC",
        event_date_source_date=date(2020, 1, 2),
    )
    assert result["status"] == "SELECTED"
    assert [v["version_id"] for v in result["selected_versions"]] == [
        "FINANCIAL_REPORTING_ACT_2015_S62B"
    ]
    assert [v["version_id"] for v in result["rejected_versions"]] == [
        "COMPANIES_ACT_1994_S190_ORIGINAL"
    ]
    assert result["unresolved_temporal_issues"] == []
    assert result["scoring_release_eligible"] is False



def test_evaluation_date_is_never_substituted_for_missing_legal_event_date() -> None:
    item = QUALIFIED_LEGAL_PROPOSITION_REGISTRY["AGM-001"]
    result = assess_proposition_application(
        item,
        assessment_date=date(2026, 12, 10),
        required_fact_states={"last_agm_date": "VERIFIED"},
    )
    assert result["status"] == "REVIEW_REQUIRED"
    assert result["legal_compliance_conclusion"] is None
