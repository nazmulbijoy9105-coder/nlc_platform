from datetime import date, datetime, timezone

import pytest

from app.compliance.fact_provenance import (
    CompanyFact, FactTrustLevel, FactVerificationStatus, fact_provenance_payload,
)


def test_user_asserted_fact_is_explicitly_unverified():
    fact = CompanyFact(
        fact_key="incorporation_date",
        value="2020-01-01",
        trust_level=FactTrustLevel.USER_ASSERTED,
        asserted_by="company-user-1",
        observed_on=date(2026, 11, 11),
    )
    assert fact.finding_disclosure.startswith("Based on user-asserted")
    assert fact.verification_status is FactVerificationStatus.UNVERIFIED


def test_user_asserted_fact_cannot_claim_document_verification():
    with pytest.raises(ValueError, match="cannot be marked verified"):
        CompanyFact(
            fact_key="incorporation_date",
            value="2020-01-01",
            trust_level=FactTrustLevel.USER_ASSERTED,
            asserted_by="company-user-1",
            observed_on=date(2026, 11, 11),
            verification_status=FactVerificationStatus.VERIFIED,
            verified_by="reviewer-1",
            verified_at=datetime.now(timezone.utc),
        )


def test_authorized_document_backed_fact_requires_full_upload_provenance():
    with pytest.raises(ValueError, match="require document"):
        CompanyFact(
            fact_key="incorporation_date",
            value="2020-01-01",
            trust_level=FactTrustLevel.AUTHORIZED_DOCUMENT_BACKED,
            asserted_by="company-user-1",
            observed_on=date(2026, 11, 11),
        )


def test_uploaded_document_is_not_automatically_verified():
    fact = CompanyFact(
        fact_key="incorporation_date",
        value="2020-01-01",
        trust_level=FactTrustLevel.AUTHORIZED_DOCUMENT_BACKED,
        asserted_by="company-user-1",
        observed_on=date(2026, 11, 11),
        source_reference="upload:certificate-1",
        document_id="document-1",
        authorized_uploader_id="company-admin-1",
        uploaded_at=datetime(2026, 11, 11, 10, tzinfo=timezone.utc),
    )
    assert not fact.is_verified_document_fact
    assert "not yet been verified" in fact.finding_disclosure


def test_verified_document_fact_requires_verifier_and_timestamp():
    with pytest.raises(ValueError, match="require verifier identity"):
        CompanyFact(
            fact_key="incorporation_date",
            value="2020-01-01",
            trust_level=FactTrustLevel.AUTHORIZED_DOCUMENT_BACKED,
            asserted_by="company-user-1",
            observed_on=date(2026, 11, 11),
            source_reference="upload:certificate-1",
            document_id="document-1",
            authorized_uploader_id="company-admin-1",
            uploaded_at=datetime(2026, 11, 11, 10, tzinfo=timezone.utc),
            verification_status=FactVerificationStatus.VERIFIED,
        )


def test_verified_document_fact_carries_verifier_and_finding_disclosure():
    fact = CompanyFact(
        fact_key="incorporation_date",
        value="2020-01-01",
        trust_level=FactTrustLevel.AUTHORIZED_DOCUMENT_BACKED,
        asserted_by="company-user-1",
        observed_on=date(2026, 11, 11),
        source_reference="upload:certificate-1",
        document_id="document-1",
        authorized_uploader_id="company-admin-1",
        uploaded_at=datetime(2026, 11, 11, 10, tzinfo=timezone.utc),
        verification_status=FactVerificationStatus.VERIFIED,
        verified_by="reviewer-1",
        verified_at=datetime(2026, 11, 12, 9, tzinfo=timezone.utc),
        verification_note="Certificate number and company name matched.",
    )
    assert fact.is_verified_document_fact
    payload = fact_provenance_payload(fact)
    assert payload["trust_level"] == "AUTHORIZED_DOCUMENT_BACKED"
    assert payload["fact_value"] == "2020-01-01"
    assert payload["verified_by"] == "reviewer-1"
    assert "checked by the recorded verifier" in payload["finding_disclosure"]


def test_verification_metadata_cannot_be_attached_to_unverified_document():
    with pytest.raises(ValueError, match="only valid for VERIFIED"):
        CompanyFact(
            fact_key="incorporation_date",
            value="2020-01-01",
            trust_level=FactTrustLevel.AUTHORIZED_DOCUMENT_BACKED,
            asserted_by="company-user-1",
            observed_on=date(2026, 11, 11),
            source_reference="upload:certificate-1",
            document_id="document-1",
            authorized_uploader_id="company-admin-1",
            uploaded_at=datetime(2026, 11, 11, 10, tzinfo=timezone.utc),
            verified_by="reviewer-1",
            verified_at=datetime(2026, 11, 12, 9, tzinfo=timezone.utc),
        )



def test_current_status_fact_freshness_is_rule_key_specific():
    from datetime import date, timedelta

    from app.compliance.fact_provenance import fact_freshness_status

    today = date(2026, 11, 21)
    assert fact_freshness_status("member_count", today - timedelta(days=30), today) == "FRESH"
    assert fact_freshness_status("member_count", today - timedelta(days=31), today) == "STALE"
    assert fact_freshness_status("register_of_members_maintained", today - timedelta(days=90), today) == "FRESH"
    assert fact_freshness_status("register_of_members_maintained", today - timedelta(days=91), today) == "STALE"
    assert fact_freshness_status("last_agm_date", today - timedelta(days=900), today) == "STALE"
    assert fact_freshness_status("incorporation_date", today - timedelta(days=900), today) == "NOT_TIME_LIMITED"
    assert fact_freshness_status("member_count", today + timedelta(days=1), today) == "FUTURE_DATED"
    assert fact_freshness_status("unclassified_fact_key", today - timedelta(days=365), today) == "FRESH"
    assert fact_freshness_status("unclassified_fact_key", today - timedelta(days=366), today) == "STALE"


def test_only_fresh_verified_document_facts_authorize_scoring():
    from datetime import date, datetime, timedelta, timezone

    from app.compliance.fact_provenance import (
        CompanyFact,
        FactTrustLevel,
        FactVerificationStatus,
        verified_document_fact_keys,
    )

    today = date(2026, 11, 21)

    def verified_fact(key: str, observed_on: date) -> CompanyFact:
        return CompanyFact(
            fact_key=key,
            value=5,
            trust_level=FactTrustLevel.AUTHORIZED_DOCUMENT_BACKED,
            asserted_by="user-1",
            observed_on=observed_on,
            source_reference="document:123",
            document_id="doc-123",
            authorized_uploader_id="user-1",
            uploaded_at=datetime(2026, 11, 20, tzinfo=timezone.utc),
            verification_status=FactVerificationStatus.VERIFIED,
            verified_by="reviewer-1",
            verified_at=datetime(2026, 11, 21, tzinfo=timezone.utc),
        )

    facts = [
        verified_fact("member_count", today - timedelta(days=31)),
        verified_fact("last_agm_date", today - timedelta(days=900)),
        verified_fact("incorporation_date", today - timedelta(days=900)),
    ]
    assert verified_document_fact_keys(facts, as_of=today) == frozenset({"incorporation_date"})


def test_business_date_today_uses_a_date_value():
    from datetime import date

    from app.compliance.fact_provenance import business_date_today

    assert isinstance(business_date_today(), date)


def test_verified_reference_backed_fact_needs_no_document_and_is_score_authoritative():
    fact = CompanyFact(
        fact_key="incorporation_date",
        value="2020-01-01",
        trust_level=FactTrustLevel.AUTHORIZED_REFERENCE_BACKED,
        asserted_by="company-user-1",
        observed_on=date(2026, 11, 11),
        source_reference="RJSC:INC-CERT:2020-001",
        source_type="RJSC_PORTAL",
        source_date=date(2020, 1, 15),
        source_issuer="Registrar of Joint Stock Companies and Firms",
        verification_status=FactVerificationStatus.VERIFIED,
        verified_by="independent-reviewer-1",
        verified_at=datetime(2026, 11, 12, 9, tzinfo=timezone.utc),
        verification_note="RJSC portal record and company identifier were checked.",
    )

    assert fact.is_verified_authoritative_fact is True
    assert fact.is_verified_document_fact is False
    assert fact.document_id is None
    assert "no document upload was required" in fact.finding_disclosure
    payload = fact_provenance_payload(fact)
    assert payload["source_type"] == "RJSC_PORTAL"
    assert payload["source_date"] == "2020-01-15"
    assert payload["source_issuer"] == "Registrar of Joint Stock Companies and Firms"


def test_reference_backed_fact_rejects_missing_structured_source_metadata():
    with pytest.raises(ValueError, match="require source type, reference, date and issuer"):
        CompanyFact(
            fact_key="incorporation_date",
            value="2020-01-01",
            trust_level=FactTrustLevel.AUTHORIZED_REFERENCE_BACKED,
            asserted_by="company-user-1",
            observed_on=date(2026, 11, 11),
            source_reference="RJSC:INC-CERT:2020-001",
            verification_status=FactVerificationStatus.VERIFIED,
            verified_by="reviewer-1",
            verified_at=datetime(2026, 11, 12, 9, tzinfo=timezone.utc),
        )


def test_reference_backed_verified_facts_authorize_fresh_scoring_without_documents():
    from datetime import timedelta
    from app.compliance.fact_provenance import verified_document_fact_keys

    today = date(2026, 11, 21)
    fact = CompanyFact(
        fact_key="incorporation_date",
        value="2020-01-01",
        trust_level=FactTrustLevel.AUTHORIZED_REFERENCE_BACKED,
        asserted_by="company-user-1",
        observed_on=today - timedelta(days=1),
        source_reference="RJSC:INC-CERT:2020-001",
        source_type="RJSC_PORTAL",
        source_date=date(2020, 1, 15),
        source_issuer="RJSC",
        verification_status=FactVerificationStatus.VERIFIED,
        verified_by="reviewer-1",
        verified_at=datetime(2026, 11, 21, 9, tzinfo=timezone.utc),
    )
    assert verified_document_fact_keys([fact], as_of=today) == frozenset({"incorporation_date"})


def test_user_asserted_fact_can_record_source_information_without_claiming_verification():
    fact = CompanyFact(
        fact_key="incorporation_date",
        value="2020-01-01",
        trust_level=FactTrustLevel.USER_ASSERTED,
        asserted_by="company-user-1",
        observed_on=date(2026, 11, 11),
        source_reference="RJSC:INC-CERT:2020-001",
        source_type="RJSC_PORTAL",
        source_date=date(2020, 1, 15),
        source_issuer="RJSC",
    )
    assert fact.verification_status is FactVerificationStatus.UNVERIFIED
    assert fact.is_verified_authoritative_fact is False
    assert "source reference" in fact.finding_disclosure


def test_boolean_fact_provenance_preserves_false_as_json_boolean():
    from app.compliance.fact_provenance import (
        _json_safe_fact_value,
        coerce_company_profile_fact_value,
    )

    assert _json_safe_fact_value(False) is False
    assert _json_safe_fact_value(True) is True
    assert coerce_company_profile_fact_value("agm_history_verified", False) is False
    assert coerce_company_profile_fact_value("agm_history_verified", "false") is False
    assert coerce_company_profile_fact_value("agm_history_verified", "true") is True
    with pytest.raises(ValueError, match="must be a boolean"):
        coerce_company_profile_fact_value("agm_history_verified", "no")
