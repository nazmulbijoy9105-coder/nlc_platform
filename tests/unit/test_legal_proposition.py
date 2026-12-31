import json
from dataclasses import replace
from datetime import date

from canonical_architecture.legal_proposition import (
    QUALIFIED_LEGAL_PROPOSITION_REGISTRY,
    assess_proposition_application,
    resolve_temporal_provision_version,
    temporal_resolution_for_company_evaluation,
    proposition_authorization_status,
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
        temporal=replace(item.temporal, interval_status="RESOLVED"),
        adjudication={
            **dict(item.adjudication),
            "amendment_chain_status": "COMPLETE",
        },
        temporal_versions=(
            {
                "version_id": "COMPANIES_ACT_1994_S190_ORIGINAL",
                "effective_from": "1994-12-01",
                "effective_to_exclusive": "2015-09-09",
                "transitional_status": "RESOLVED",
                "legal_effect_status": "CONFIRMED_APPLIES",
                "source_authentication_status": "AUTHENTICATED",
                "official_uri": "https://example.test/companies-act-1994",
                "source_sha256": "a" * 64,
            },
            {
                "version_id": "FINANCIAL_REPORTING_ACT_2015_S62B",
                "effective_from": "2015-09-09",
                "effective_to_exclusive": None,
                "transitional_status": "RESOLVED",
                "legal_effect_status": "CONFIRMED_APPLIES",
                "source_authentication_status": "AUTHENTICATED",
                "official_uri": "https://example.test/financial-reporting-act-2015",
                "source_sha256": "b" * 64,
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


def _fully_adjudicated_proposition(**overrides):
    from canonical_architecture.legal_proposition import (
        AuthorityReference,
        EvidenceLink,
        TemporalQualification,
    )

    item = QUALIFIED_LEGAL_PROPOSITION_REGISTRY["AGM-001"]
    values = {
        "validation_state": "VALIDATED",
        "proposition_text": "Synthetic test proposition; not a statement of Bangladesh law.",
        "authority": AuthorityReference(
            jurisdiction="BD",
            instrument_title="Synthetic Test Instrument",
            citation="Synthetic s.1",
            mapping_id="MAP-AGM-001",
            provision_citation="Synthetic s.1",
            official_uri="https://example.invalid/authority",
            source_record_ids=("test-source",),
            source_sha256="a" * 64,
            authentication_status="VERIFIED_PRIMARY_SOURCE",
        ),
        "applicability": {"mapping_status": "RESOLVED", "company_classes": ("PRIVATE",)},
        "conditions": ({"fact_key": "agm_held", "status": "ADJUDICATED"},),
        "exceptions": ({"fact_key": "court_order", "status": "ADJUDICATED"},),
        "dependency_mapping_status": "RESOLVED",
        "temporal": TemporalQualification(
            publication_date=date(1994, 1, 1),
            commencement_date=date(1994, 12, 1),
            effective_from=date(1994, 12, 1),
            effective_to_exclusive=None,
            interval_status="RESOLVED",
            rationale="Synthetic bounded test interval.",
        ),
        "temporal_versions": ({
            "version_id": "synthetic-v1",
            "source_record_id": "test-source-amendment",
            "official_uri": "https://example.invalid/provision",
            "source_sha256": "c" * 64,
            "effective_from": "1994-12-01",
            "effective_to_exclusive": None,
            "transitional_status": "RESOLVED",
            "legal_effect_status": "CONFIRMED_APPLIES",
            "source_authentication_status": "VERIFIED_PRIMARY_SOURCE",
        },),
        "event_date_mapping": {
            "status": "RESOLVED",
            "selected_fact_key": "agm_event_date",
            "adjudication_reference": "test-event-date-map",
        },
        "uncertainty_assessment_status": "RESOLVED",
        "contradiction_assessment_status": "ASSESSED",
        "adjudication": {
            "status": "APPROVED",
            "amendment_chain_status": "COMPLETE",
            "reviewer_id": "counsel-1",
            "rationale": "Synthetic test-only independent review.",
            "reviewer_qualification_verified": True,
            "reviewer_qualification_evidence_ref": "qualification:test",
            "reviewer_qualification_verified_by": "verifier-2",
            "reviewer_qualification_verified_at": "2026-12-01T00:00:00+00:00",
            "reviewer_qualification_source_sha256": "b" * 64,
            "approved_rule_id": "AGM-001",
            "approved_by": "counsel-1",
<<<<<<< HEAD
=======
            "approved_mapping_id": "MAP-AGM-001",
            "approved_provision_citation": "Synthetic s.1",
>>>>>>> origin/main
            "approved_source_sha256": "a" * 64,
            "approved_effective_from": "1994-12-01",
            "approved_effective_to_exclusive": None,
            "approved_temporal_versions": [{
                "version_id": "synthetic-v1",
                "source_record_id": "test-source-amendment",
                "source_sha256": "c" * 64,
                "effective_from": "1994-12-01",
                "effective_to_exclusive": None,
            }],
            "approval_reference": "legal-approval:AGM-001:synthetic-v1",
            "approved_at": "2026-12-01T00:00:00+00:00",
            "expires_at": "2099-12-31T23:59:59+00:00",
        },
        "required_fact_keys": ("agm_held", "agm_event_date"),
        "required_evidence_roles": ("OFFICIAL_FILINGS",),
        "evidence_links": (
            EvidenceLink(
                evidence_id="filing-1",
                evidence_kind="OFFICIAL_FILINGS",
                source_reference="test:filing",
                source_date=date(2026, 1, 1),
                issuer="TEST_ISSUER",
                verification_status="VERIFIED",
                polarity="SUPPORTS",
                notes="Synthetic test evidence.",
            ),
        ),
    }
    values.update(overrides)
    return replace(item, **values)


def test_validated_proposition_with_missing_authority_is_not_ready():
    item = _fully_adjudicated_proposition(
        authority=__import__(
            "canonical_architecture.legal_proposition",
            fromlist=["AuthorityReference"],
        ).AuthorityReference(
            jurisdiction="BD",
            instrument_title="Synthetic",
            citation="s.1",
            official_uri="not-a-uri",
            source_record_ids=(),
            source_sha256="z" * 64,
            authentication_status="VERIFIED_PRIMARY_SOURCE",
        )
    )
    result = assess_proposition_application(
        item,
        event_date=date(2026, 1, 1),
        required_fact_states={"agm_held": "VERIFIED", "agm_event_date": "VERIFIED"},
        qualified_counsel_ids=frozenset({"counsel-1"}),
    )
    assert result["status"] == "REVIEW_REQUIRED"


def test_missing_required_fact_keys_are_reported_and_block_readiness():
    item = _fully_adjudicated_proposition()
    result = assess_proposition_application(
        item,
        event_date=date(2026, 1, 1),
        required_fact_states={"agm_held": "VERIFIED"},
        qualified_counsel_ids=frozenset({"counsel-1"}),
    )
    assert result["status"] == "NOT_EVALUATED"
    assert result["missing_or_unverified_facts"] == ["agm_event_date"]


def test_conflicted_required_fact_is_reported_as_conflicted():
    item = _fully_adjudicated_proposition()
    result = assess_proposition_application(
        item,
        event_date=date(2026, 1, 1),
        required_fact_states={"agm_held": "CONFLICTED", "agm_event_date": "VERIFIED"},
        qualified_counsel_ids=frozenset({"counsel-1"}),
    )
    assert result["status"] == "CONFLICTED"
    assert result["conflicted_fact_keys"] == ["agm_held"]


def test_verified_contradictory_evidence_cannot_pass_readiness():
    from canonical_architecture.legal_proposition import EvidenceLink

    item = _fully_adjudicated_proposition(
        evidence_links=(
            EvidenceLink(
                evidence_id="contradictory-filing",
                evidence_kind="OFFICIAL_FILINGS",
                source_reference="test:contrary",
                source_date=date(2026, 1, 2),
                issuer="TEST_ISSUER",
                verification_status="VERIFIED",
                polarity="CONTRADICTS",
                notes="Synthetic contradiction.",
            ),
        )
    )
    result = assess_proposition_application(
        item,
        event_date=date(2026, 1, 1),
        required_fact_states={"agm_held": "VERIFIED", "agm_event_date": "VERIFIED"},
        qualified_counsel_ids=frozenset({"counsel-1"}),
    )
    assert result["status"] == "CONFLICTED"
    assert result["contradictory_evidence_count"] == 1


def test_stored_conflicted_evidence_is_not_ignored_when_argument_omitted():
    from canonical_architecture.legal_proposition import EvidenceLink

    item = _fully_adjudicated_proposition(
        contradictory_evidence=(
            EvidenceLink(
                evidence_id="stored-conflict",
                evidence_kind="COURT_ORDER",
                source_reference="test:conflict",
                source_date=date(2026, 1, 2),
                issuer="TEST_COURT",
                verification_status="CONFLICTED",
                polarity="CONTRADICTS",
                notes="Synthetic stored conflict.",
            ),
        )
    )
    result = assess_proposition_application(
        item,
        event_date=date(2026, 1, 1),
        required_fact_states={"agm_held": "VERIFIED", "agm_event_date": "VERIFIED"},
        qualified_counsel_ids=frozenset({"counsel-1"}),
    )
    assert result["status"] == "CONFLICTED"
    assert result["contradictory_evidence_count"] == 1


def test_required_evidence_roles_cannot_be_omitted():
    item = _fully_adjudicated_proposition(evidence_links=())
    result = assess_proposition_application(
        item,
        event_date=date(2026, 1, 1),
        required_fact_states={"agm_held": "VERIFIED", "agm_event_date": "VERIFIED"},
        qualified_counsel_ids=frozenset({"counsel-1"}),
    )
    assert result["status"] == "REVIEW_REQUIRED"
    assert result["missing_evidence_roles"] == ["OFFICIAL_FILINGS"]


def test_unbounded_or_invalid_temporal_interval_cannot_be_ready():
    from canonical_architecture.legal_proposition import TemporalQualification

    item = _fully_adjudicated_proposition(
        temporal=TemporalQualification(
            publication_date=None,
            commencement_date=None,
            effective_from=None,
            effective_to_exclusive=None,
            interval_status="RESOLVED",
            rationale="Synthetic invalid interval.",
        )
    )
    result = assess_proposition_application(
        item,
        event_date=date(2026, 1, 1),
        required_fact_states={"agm_held": "VERIFIED", "agm_event_date": "VERIFIED"},
        qualified_counsel_ids=frozenset({"counsel-1"}),
    )
    assert result["status"] == "REVIEW_REQUIRED"


def test_unregistered_counsel_cannot_authorize_validated_proposition():
    item = _fully_adjudicated_proposition()
    result = assess_proposition_application(
        item,
        event_date=date(2026, 1, 1),
        required_fact_states={"agm_held": "VERIFIED", "agm_event_date": "VERIFIED"},
        qualified_counsel_ids=frozenset({"another-counsel"}),
    )
    assert result["status"] == "REVIEW_REQUIRED"


def test_proposition_registry_and_nested_metadata_are_immutable():
    import pytest

    item = QUALIFIED_LEGAL_PROPOSITION_REGISTRY["AGM-001"]
    with pytest.raises(TypeError):
        QUALIFIED_LEGAL_PROPOSITION_REGISTRY["NEW-RULE"] = item
    with pytest.raises(TypeError):
        item.applicability["mapping_status"] = "RESOLVED"


def test_qualified_internal_legal_reviewer_does_not_require_external_counsel_signoff() -> None:
    from canonical_architecture.legal_proposition import (
        _qualified_legal_reviewer_adjudication,
    )

    reviewer_id = "internal-bangladesh-legal-practitioner"
    from datetime import UTC, datetime, timedelta

    now = datetime.now(UTC)
    versions = ({
        "version_id": "companies-act-1994-v1",
        "source_record_id": "source-1",
        "source_sha256": "b" * 64,
        "effective_from": "1994-09-12",
        "effective_to_exclusive": None,
    },)
    adjudication = {
        "status": "APPROVED",
        "reviewer_id": reviewer_id,
        "rationale": "Internal qualified legal reviewer disposition for this test.",
        "reviewer_qualification_verified": True,
        "reviewer_qualification_evidence_ref": "credential-record:test-only",
        "reviewer_qualification_verified_by": "authorised-product-owner",
        "reviewer_qualification_verified_at": now.isoformat(),
        "reviewer_qualification_source_sha256": "a" * 64,
        "approved_rule_id": "AGM-001",
        "approved_source_sha256": "b" * 64,
        "approved_effective_from": "1994-09-12",
        "approved_effective_to_exclusive": None,
        "approved_temporal_versions": list(versions),
        "approval_reference": "review-record:test-only",
        "approved_at": (now - timedelta(days=1)).isoformat(),
        "expires_at": (now + timedelta(days=30)).isoformat(),
    }
    assert _qualified_legal_reviewer_adjudication(
        adjudication,
        frozenset({reviewer_id}),
        rule_id="AGM-001",
        source_sha256="b" * 64,
        effective_from=date(1994, 9, 12),
        effective_to_exclusive=None,
        temporal_versions=versions,
    )
    assert not _qualified_legal_reviewer_adjudication(
        {**adjudication, "expires_at": (now - timedelta(seconds=1)).isoformat()},
        frozenset({reviewer_id}),
        rule_id="AGM-001",
        source_sha256="b" * 64,
        effective_from=date(1994, 9, 12),
        effective_to_exclusive=None,
        temporal_versions=versions,
    )
    assert not _qualified_legal_reviewer_adjudication(
        {**adjudication, "status": "REVOKED"},
        frozenset({reviewer_id}),
        rule_id="AGM-001",
        source_sha256="b" * 64,
        effective_from=date(1994, 9, 12),
        effective_to_exclusive=None,
        temporal_versions=versions,
    )
    assert not _qualified_legal_reviewer_adjudication(
        adjudication, frozenset({reviewer_id}), rule_id="AGM-002",
        source_sha256="b" * 64, effective_from=date(1994, 9, 12),
        effective_to_exclusive=None, temporal_versions=versions,
    )
    assert not _qualified_legal_reviewer_adjudication(
        adjudication, frozenset({reviewer_id}), rule_id="AGM-001",
        source_sha256="c" * 64, effective_from=date(1994, 9, 12),
        effective_to_exclusive=None, temporal_versions=versions,
    )
    assert not _qualified_legal_reviewer_adjudication(
        adjudication, frozenset({reviewer_id}), rule_id="AGM-001",
        source_sha256="b" * 64, effective_from=date(1994, 9, 13),
        effective_to_exclusive=None, temporal_versions=versions,
    )


def test_temporal_selector_never_rejects_an_unauthenticated_claimed_boundary(monkeypatch) -> None:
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
        temporal=replace(item.temporal, interval_status="RESOLVED"),
        adjudication={
            **dict(item.adjudication),
            "amendment_chain_status": "COMPLETE",
        },
        temporal_versions=({
            "version_id": "UNAUTHENTICATED_CLAIM",
            "effective_from": "2030-01-01",
            "effective_to_exclusive": None,
            "transitional_status": "RESOLVED",
            "legal_effect_status": "CONFIRMED_APPLIES",
            "source_authentication_status": "UNVERIFIED",
            "official_uri": "https://example.test/unverified",
            "source_sha256": "c" * 64,
        },),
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
    assert result["rejected_versions"] == []
    assert result["selected_versions"] == []
    assert any(
        issue.startswith("ORIGINAL_AUTHORITY_NOT_AUTHENTICATED")
        for issue in result["unresolved_temporal_issues"]
    )


def test_confirmed_no_effect_version_is_never_selected(monkeypatch) -> None:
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
        temporal=replace(item.temporal, interval_status="RESOLVED"),
        adjudication={
            **dict(item.adjudication),
            "amendment_chain_status": "COMPLETE",
        },
        temporal_versions=({
            "version_id": "NO_EFFECT_INSTRUMENT",
            "effective_from": "2015-01-01",
            "effective_to_exclusive": None,
            "transitional_status": "RESOLVED",
            "legal_effect_status": "CONFIRMED_NO_EFFECT",
            "source_authentication_status": "VERIFIED_PRIMARY_SOURCE",
            "official_uri": "https://example.test/no-effect",
            "source_sha256": "d" * 64,
        },),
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
    assert result["selected_versions"] == []
    assert result["rejected_versions"][0]["rejection_reason"] == (
        "AUTHENTICATED_INSTRUMENT_CONFIRMED_NO_EFFECT"
    )


def test_temporal_selection_trace_is_json_serializable() -> None:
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
    json.dumps(result)


def test_runtime_authorization_requires_persisted_latest_revision_and_database_proofs():
    from canonical_architecture.legal_proposition import proposition_authorization_status

    item = _fully_adjudicated_proposition(
        adjudication={
            **dict(_fully_adjudicated_proposition().adjudication),
            "amendment_chain_status": "COMPLETE",
        }
    )
    denied = proposition_authorization_status(
        item.rule_id,
        qualified_legal_reviewer_ids=frozenset({"counsel-1"}),
        proposition_registry={item.rule_id: item},
        require_persisted=True,
    )
    assert denied["authorized"] is False

    persisted = replace(
        item,
        adjudication={
            **dict(item.adjudication),
            "_runtime_persisted": True,
            "_runtime_latest_revision": True,
            "_runtime_reviewer_qualification_verified": True,
            "_runtime_source_artifacts_verified": True,
            "expires_at": "2099-12-31T23:59:59+00:00",
        },
    )
    authorized = proposition_authorization_status(
        persisted.rule_id,
        qualified_legal_reviewer_ids=frozenset({"counsel-1"}),
        proposition_registry={persisted.rule_id: persisted},
        require_persisted=True,
    )
    assert authorized["authorized"] is True
    assert authorized["status"] == "AUTHORIZED"


def test_confirmed_repeal_uses_adjudicated_exclusive_end_for_historical_event_dates():
    item = QUALIFIED_LEGAL_PROPOSITION_REGISTRY["ACC-002"]
    item = replace(
        item,
        temporal=replace(item.temporal, interval_status="RESOLVED"),
        adjudication={
            **dict(item.adjudication),
            "amendment_chain_status": "COMPLETE",
        },
        temporal_versions=(
            {
                "version_id": "ACT_1994_ORIGINAL",
                "source_record_id": "source-original",
                "official_uri": "https://example.test/original",
                "source_sha256": "e" * 64,
                "effective_from": "1994-12-01",
                "effective_to_exclusive": "2015-09-09",
                "transitional_status": "RESOLVED",
                "legal_effect_status": "CONFIRMED_REPEALED",
                "source_authentication_status": "VERIFIED_PRIMARY_SOURCE",
            },
            {
                "version_id": "ACT_2015_AMENDMENT",
                "source_record_id": "source-amendment",
                "official_uri": "https://example.test/amendment",
                "source_sha256": "f" * 64,
                "effective_from": "2015-09-09",
                "effective_to_exclusive": None,
                "transitional_status": "RESOLVED",
                "legal_effect_status": "CONFIRMED_APPLIES",
                "source_authentication_status": "VERIFIED_PRIMARY_SOURCE",
            },
        ),
    )
    common = {
        "event_date_fact_key": "financial_statement_event_date",
        "event_date_verification_status": "VERIFIED",
        "event_date_source_reference": "rjsc:filing:1",
        "event_date_source_issuer": "RJSC",
        "event_date_source_date": date(2020, 1, 2),
    }
    historical = resolve_temporal_provision_version(
        item, event_date=date(2010, 1, 1), **common
    )
    current = resolve_temporal_provision_version(
        item, event_date=date(2020, 1, 1), **common
    )
    assert historical["status"] == "SELECTED"
    assert historical["selected_versions"][0]["version_id"] == "ACT_1994_ORIGINAL"
    assert current["status"] == "SELECTED"
    assert current["selected_versions"][0]["version_id"] == "ACT_2015_AMENDMENT"


def test_tr002_candidate_preserves_unresolved_stamp_act_cross_reference_conflict():
    proposition = QUALIFIED_LEGAL_PROPOSITION_REGISTRY["TR-002"]
    assert proposition.validation_state == "CANDIDATE"
    assert proposition.scoring_release_eligible is False
    assert proposition.contradiction_assessment_status == "NOT_ASSESSED"
    assert {item.source_reference for item in proposition.contradictory_evidence} == {
        "https://bdlaws.minlaw.gov.bd/act-print-77.html",
        "https://www.dpp.gov.bd/upload_file/gazettes/45026_26037.pdf",
    }
    assert all(item.polarity == "CONTRADICTS" for item in proposition.contradictory_evidence)
    gate = proposition_authorization_status("TR-002")
    assert gate["authorized"] is False
    assert gate["status"] == "CANDIDATE"


def test_persisted_approval_cannot_be_reused_for_changed_rule_source_or_interval():
    item = _fully_adjudicated_proposition()
    base_adjudication = {
        **dict(item.adjudication),
        "_runtime_persisted": True,
        "_runtime_latest_revision": True,
        "_runtime_reviewer_qualification_verified": True,
        "_runtime_source_artifacts_verified": True,
    }
    mutations = (
        {"approved_rule_id": "AGM-002"},
        {"approved_by": "another-reviewer"},
        {"approved_source_sha256": "d" * 64},
        {"approved_effective_from": "2020-11-26"},
        {"approved_effective_to_exclusive": "2020-11-26"},
        {"approved_temporal_versions": [{
            "version_id": "synthetic-v1",
            "source_record_id": "test-source-amendment",
            "source_sha256": "d" * 64,
            "effective_from": "1994-12-01",
            "effective_to_exclusive": None,
        }]},
    )
    for mutation in mutations:
        persisted = replace(item, adjudication={**base_adjudication, **mutation})
        result = proposition_authorization_status(
            persisted.rule_id,
            qualified_legal_reviewer_ids=frozenset({"counsel-1"}),
            proposition_registry={persisted.rule_id: persisted},
            require_persisted=True,
        )
        assert result["authorized"] is False, mutation
<<<<<<< HEAD
=======




def test_shared_authorization_uses_real_qualified_internal_reviewer_without_external_counsel():
    from canonical_architecture.legal_proposition import proposition_authorization_status

    reviewer_id = "internal-bangladesh-legal-practitioner"
    item = _fully_adjudicated_proposition(
        adjudication={
            **dict(_fully_adjudicated_proposition().adjudication),
            "reviewer_id": reviewer_id,
            "approved_by": reviewer_id,
            "reviewer_qualification_verified_by": "authorised-product-owner",
        }
    )
    result = proposition_authorization_status(
        "AGM-001",
        qualified_legal_reviewer_ids=frozenset({reviewer_id}),
        proposition_registry={"AGM-001": item},
        require_persisted=False,
    )
    assert result["status"] == "AUTHORIZED"
    assert result["authorized"] is True

    unqualified = proposition_authorization_status(
        "AGM-001",
        qualified_legal_reviewer_ids=frozenset(),
        proposition_registry={"AGM-001": item},
        require_persisted=False,
    )
    assert unqualified["authorized"] is False
>>>>>>> origin/main
