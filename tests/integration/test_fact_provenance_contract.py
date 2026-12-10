"""Integration-level regressions for shared company-fact trust and chain resolution."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from enum import Enum
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.compliance.fact_provenance import (
    CompanyFact,
    FactTrustLevel,
    FactVerificationStatus,
    coerce_company_profile_fact_value,
    fact_freshness_max_age_days,
    fact_freshness_status,
    fact_provenance_payload,
    is_internal_profile_fact_key,
    resolve_company_fact_tips,
    verified_document_fact_keys,
)

pytestmark = pytest.mark.integration
AS_OF = date(2026, 12, 10)


def document_fact(
    key: str,
    *,
    status: FactVerificationStatus = FactVerificationStatus.VERIFIED,
    observed_on: date = AS_OF,
    value=None,
) -> CompanyFact:
    return CompanyFact(
        fact_key=key,
        value=value if value is not None else {"source": "verified"},
        trust_level=FactTrustLevel.AUTHORIZED_DOCUMENT_BACKED,
        asserted_by="company-user-1",
        observed_on=observed_on,
        source_reference="document:source-1",
        document_id="document-1",
        authorized_uploader_id="authorized-uploader-1",
        uploaded_at=datetime(2026, 12, 9, 10, tzinfo=timezone.utc),
        verification_status=status,
        verified_by="independent-reviewer-1" if status is FactVerificationStatus.VERIFIED else None,
        verified_at=datetime(2026, 12, 10, 9, tzinfo=timezone.utc) if status is FactVerificationStatus.VERIFIED else None,
    )


def test_fact_trust_contract_rejects_blank_identity_and_untrusted_document_claims():
    with pytest.raises(ValueError, match="fact_key and asserted_by are required"):
        CompanyFact(
            fact_key=" ",
            value=True,
            trust_level=FactTrustLevel.USER_ASSERTED,
            asserted_by="actor-1",
            observed_on=AS_OF,
        )

    with pytest.raises(ValueError, match="cannot claim document provenance"):
        CompanyFact(
            fact_key="member_count",
            value=5,
            trust_level=FactTrustLevel.USER_ASSERTED,
            asserted_by="actor-1",
            observed_on=AS_OF,
            document_id="forged-document",
        )

    with pytest.raises(ValueError, match="require document, authorized uploader"):
        CompanyFact(
            fact_key="member_count",
            value=5,
            trust_level=FactTrustLevel.AUTHORIZED_DOCUMENT_BACKED,
            asserted_by="actor-1",
            observed_on=AS_OF,
            document_id="document-1",
        )


def test_disclosure_and_verification_freshness_states_are_explicit():
    assert document_fact(
        "member_count", status=FactVerificationStatus.REJECTED
    ).finding_disclosure.startswith("Supporting document was reviewed and rejected")
    assert document_fact(
        "member_count", status=FactVerificationStatus.SUPERSEDED
    ).finding_disclosure.startswith("Supporting document was superseded")
    assert document_fact(
        "member_count", status=FactVerificationStatus.UNVERIFIED
    ).finding_disclosure.startswith("Based on an authorized upload")
    assert document_fact("member_count").is_verified_document_fact is True

    assert fact_freshness_max_age_days("incorporation_date") is None
    assert fact_freshness_max_age_days("unknown_product_fact") == 365
    assert fact_freshness_status("member_count", AS_OF - timedelta(days=30), AS_OF) == "FRESH"
    assert fact_freshness_status("member_count", AS_OF - timedelta(days=31), AS_OF) == "STALE"
    assert fact_freshness_status("incorporation_date", AS_OF - timedelta(days=5000), AS_OF) == "NOT_TIME_LIMITED"
    assert fact_freshness_status("member_count", AS_OF + timedelta(days=1), AS_OF) == "FUTURE_DATED"
    assert fact_freshness_status("member_count", "2026-12-01", AS_OF) == "FUTURE_DATED"


def test_only_fresh_verified_external_facts_authorize_scoring():
    facts = [
        document_fact("member_count"),
        document_fact("member_count", observed_on=AS_OF - timedelta(days=31)),
        document_fact("incorporation_date", observed_on=AS_OF - timedelta(days=5000)),
        document_fact("catalogue_rule_version"),
        document_fact("agm_court_order_evidence"),
        document_fact("last_agm_date", status=FactVerificationStatus.REJECTED),
    ]
    result = verified_document_fact_keys(facts, as_of=AS_OF)
    assert result == frozenset({
        "member_count", "incorporation_date",
        "agm_court_order_evidence",
    })
    assert is_internal_profile_fact_key("catalogue_rule_version")
    assert is_internal_profile_fact_key("member_count_verified_at")
    assert is_internal_profile_fact_key("verified_fact_context")
    assert is_internal_profile_fact_key("catalogue_custom_metadata") is True
    assert is_internal_profile_fact_key("member_count") is False


def test_fact_snapshot_recursively_serializes_nested_dates_uuids_and_enums():
    class EvidenceState(Enum):
        ACCEPTED = "ACCEPTED"

    source_id = uuid4()
    observed_at = datetime(2026, 12, 10, 11, 30, tzinfo=timezone.utc)
    fact = document_fact(
        "agm_history_verified",
        value={
            "source_id": source_id,
            "observed_at": observed_at,
            "effective_date": AS_OF,
            "state": EvidenceState.ACCEPTED,
            "nested": [AS_OF, (source_id, EvidenceState.ACCEPTED)],
        },
    )
    payload = fact_provenance_payload(fact)
    assert payload["fact_value"] == {
        "source_id": str(source_id),
        "observed_at": observed_at.isoformat(),
        "effective_date": AS_OF.isoformat(),
        "state": "ACCEPTED",
        "nested": [AS_OF.isoformat(), [str(source_id), "ACCEPTED"]],
    }
    assert payload["disclosure"] == payload["finding_disclosure"]
    assert payload["document_id"] == "document-1"


def test_profile_fact_coercion_enforces_scalar_types_and_structured_fact_validators():
    assert coerce_company_profile_fact_value("incorporation_date", "2020-01-02") == date(2020, 1, 2)
    assert coerce_company_profile_fact_value("incorporation_date", None) is None
    assert coerce_company_profile_fact_value("agm_count", "3") == 3
    assert coerce_company_profile_fact_value("agm_history_verified", "true") is True
    assert coerce_company_profile_fact_value("agm_history_verified", "FALSE") is False
    assert coerce_company_profile_fact_value("auditor_name", "Auditor Ltd") == "Auditor Ltd"

    with pytest.raises(ValueError, match="Unsupported CompanyProfile fact key"):
        coerce_company_profile_fact_value("not_a_profile_field", "value")
    with pytest.raises(ValueError, match="must be a boolean"):
        coerce_company_profile_fact_value("agm_history_verified", "unknown")
    with pytest.raises(ValueError, match="must be an integer"):
        coerce_company_profile_fact_value("agm_count", 3.5)
    with pytest.raises(ValueError, match="must be an integer"):
        coerce_company_profile_fact_value("agm_count", True)
    with pytest.raises(ValueError, match="must be a string"):
        coerce_company_profile_fact_value("auditor_name", 123)
    with pytest.raises(ValueError, match="must be an ISO date"):
        coerce_company_profile_fact_value("incorporation_date", "not-a-date")
    with pytest.raises(ValueError, match="must be an object"):
        coerce_company_profile_fact_value("agm_court_order_evidence", "not-an-object")
    with pytest.raises(ValueError, match="Invalid agm_court_order_evidence"):
        coerce_company_profile_fact_value("agm_court_order_evidence", {"untrusted": True})


def fact_row(key, *, supersedes=None, status="VERIFIED", row_id=None):
    return SimpleNamespace(
        id=row_id or uuid4(),
        fact_key=key,
        supersedes_fact_id=supersedes,
        verification_status=status,
    )


def test_shared_fact_tip_resolver_selects_single_tip_and_rejects_profile_ambiguity():
    old = fact_row("member_count")
    current = fact_row("member_count", supersedes=old.id, status="UNVERIFIED")
    selected = resolve_company_fact_tips(
        [old, current], profile_field_names={"member_count"}
    )
    assert selected == {"member_count": current}

    first = fact_row("member_count")
    second = fact_row("member_count")
    with pytest.raises(ValueError, match="version chain.*ambiguous"):
        resolve_company_fact_tips(
            [first, second], profile_field_names={"member_count"}
        )

    # Ambiguous non-profile facts are ignored only when the caller supplies
    # the authoritative profile field set; court-order evidence always fails closed.
    ignored = resolve_company_fact_tips(
        [fact_row("unknown_extension"), fact_row("unknown_extension")],
        profile_field_names={"member_count"},
    )
    assert ignored == {}
    with pytest.raises(ValueError, match="version chain.*ambiguous"):
        resolve_company_fact_tips(
            [fact_row("agm_court_order_evidence"), fact_row("agm_court_order_evidence")],
            profile_field_names=set(),
        )


def test_pending_court_order_successor_cannot_remove_verified_operative_hold():
    verified_hold = fact_row("agm_court_order_evidence", status="VERIFIED")
    pending_successor = fact_row(
        "agm_court_order_evidence",
        supersedes=verified_hold.id,
        status="UNVERIFIED",
    )
    resolved = resolve_company_fact_tips(
        [verified_hold, pending_successor],
        profile_field_names={"agm_court_order_evidence"},
    )
    assert resolved["agm_court_order_evidence"] is verified_hold

    rejected = fact_row("member_count", status="REJECTED")
    superseded = fact_row("annual_return_filed", status="SUPERSEDED")
    assert resolve_company_fact_tips(
        [rejected, superseded], profile_field_names={"member_count", "annual_return_filed"}
    ) == {}
