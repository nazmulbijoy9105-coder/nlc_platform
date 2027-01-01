"""Information-only, fail-closed legal metadata for NLC's canonical 85-rule catalogue.

Inputs are typed company facts and structured source/evidence information. This
module never requires a document attachment and never treats a user report as
independently verified legal proof.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
import hashlib
import json
from decimal import Decimal
from typing import Any, Literal

from canonical_architecture.applicability_model import APPLICABILITY_REGISTRY
from canonical_architecture.statutory_rules import STATUTORY_RULE_REGISTRY
from canonical_architecture.evidence_role_mapping_approvals import EVIDENCE_ROLE_MAPPING_APPROVALS
from canonical_architecture.legal_source_verification_approvals import LEGAL_SOURCE_VERIFICATION_APPROVALS
from canonical_architecture.evidence_role_fact_candidate_links import EVIDENCE_ROLE_FACT_CANDIDATE_LINKS
from canonical_architecture.legal_source_catalogue import (
    INTERVAL_REGISTER,
    INTERVAL_RULES,
    WORKPACK,
    WORKPACK_RULES,
    interval_rule_for,
    source_records_for_rule,
    source_revisions_for_rule,
    workpack_rule_for,
)

EXPECTED_RULE_COUNT = 85
METADATA_SCHEMA_VERSION = "1.3.0"
PROVENANCE_REQUIRED_FIELDS = (
    "source_type", "source_reference", "source_date", "source_issuer",
)
SYSTEM_MANAGED_PROVENANCE_FIELDS = (
    "asserted_by", "reported_at", "verification_status", "verified_by", "verified_at",
)
_PROVENANCE_VERIFICATION_VALUES = ("VERIFIED", "UNVERIFIED")


@dataclass(frozen=True)
class LegalSourceRevision:
    source_id: str | None
    instrument_title: str
    instrument_type: str | None
    official_uri: str | None
    publication_date: date | None
    effective_from: date | None
    effective_to: date | None
    source_claim_status: str
    rule_effect_status: str
    superseded_by: str | None
    source_notes: str


@dataclass(frozen=True)
class LegalSourceMetadata:
    jurisdiction: str
    instrument_title: str
    candidate_citation: str
    candidate_provisions: tuple[str, ...]
    candidate_provision_leads: tuple[str, ...]
    provision_mapping_status: str
    issuing_authority: str | None
    official_source_uri: str | None
    supplementary_source_uris: tuple[str, ...]
    source_record_ids: tuple[str, ...]
    source_revisions: tuple[LegalSourceRevision, ...]
    source_capture_status: str
    source_capture_sha256: str | None
    source_revision_sha256: str
    operative_interval_status: str
    operative_interval_from: date | None
    operative_interval_to_exclusive: date | None
    operative_interval_reason: str
    source_text_sha256: str | None
    source_status: Literal["UNVERIFIED_CANDIDATE", "VERIFIED_PRIMARY_SOURCE", "CONFLICTED", "MISSING"]
    source_verified_by: str | None
    source_verified_at: date | None
    source_verification_rationale: str | None
    legal_validation_status: str
    legal_review_status: str
    source_notes: str


@dataclass(frozen=True)
class FactInformationInput:
    key: str
    label: str
    value_type: Literal["BOOLEAN", "DATE", "INTEGER", "DECIMAL", "STRING", "JSON"]
    required_for_assessment: bool
    conditional_for_assessment: bool
    requiredness_status: str
    collection_prompt: str
    validation_contract: str
    source_mapping_status: str
    type_mapping_status: str
    input_channel: Literal["COMPANY_FACT_LEDGER", "DEDICATED_TYPED_WORKFLOW"]
    evidence_links: tuple[str, ...]
    verification_guidance: str
    temporal_basis: str
    provenance_required: bool = True
    provenance_fields: tuple[str, ...] = PROVENANCE_REQUIRED_FIELDS
    system_managed_provenance_fields: tuple[str, ...] = SYSTEM_MANAGED_PROVENANCE_FIELDS
    file_upload_required: bool = False


@dataclass(frozen=True)
class EvidenceInformationRequirement:
    evidence_type: str
    polarity: Literal["COMPLIANCE", "NON_COMPLIANCE", "UNSPECIFIED"]
    linked_fact_keys: tuple[str, ...]
    candidate_fact_keys: tuple[str, ...]
    mapping_status: str
    mapping_approval_status: str
    mapping_approved_by: str | None
    mapping_approved_at: date | None
    mapping_approval_rationale: str | None
    expected_issuer_class: str
    issuer_status: str
    collection_guidance: str
    verification_guidance: str
    source_mapping_status: str
    file_upload_required: bool = False


@dataclass(frozen=True)
class RuleLegalMetadata:
    schema_version: str
    rule_id: str
    rule_name: str
    legal_domain: str
    legal_requirement: str
    historical_statutory_basis: str
    current_canonical_citation: str
    legal_source: LegalSourceMetadata
    applicability_company_classes: tuple[str, ...]
    applicability_conditions: tuple[str, ...]
    exception_conditions: tuple[str, ...]
    applicability_mapping_status: str
    fact_inputs: tuple[FactInformationInput, ...]
    evidence_information_requirements: tuple[EvidenceInformationRequirement, ...]
    legacy_evidence_categories: tuple[str, ...]
    source_workpack_base_commit: str
    source_workpack_snapshot_status: str
    information_contract_status: str
    evaluator_mapping_status: str
    legal_validation_status: str
    scoring_release_eligible: bool = False
    file_upload_required: bool = False


_EXPLICIT_TYPES: dict[str, str] = {
    "agm_count": "INTEGER", "member_count": "INTEGER", "members_present_at_agm": "INTEGER",
    "quorum_required": "INTEGER", "current_director_count": "INTEGER",
    "unfiled_returns_count": "INTEGER", "appointment_delay_days": "INTEGER",
    "departure_delay_days": "INTEGER",
    "active_black_flags": "INTEGER", "active_red_flags": "INTEGER",
    "active_yellow_flags": "INTEGER", "pre_override_score": "INTEGER",
    "last_return_filed_year": "INTEGER", "penalty_notices_received": "INTEGER",
    "penalty_notices_resolved": "INTEGER",
    "authorized_capital_bdt": "DECIMAL", "paid_up_capital_bdt": "DECIMAL",
    "annual_turnover_bdt": "DECIMAL", "remittance_amount_usd": "DECIMAL",
    "last_agm_date": "DATE", "last_audit_signed_date": "DATE",
    "last_rjsc_compliance_date": "DATE", "last_tax_return_filed": "DATE",
    "last_vat_return_filed": "DATE", "factory_license_expiry": "DATE",
    "trade_license_expiry": "DATE", "incorporation_date": "DATE",
    "appointment_date": "DATE", "departure_date": "DATE", "cessation_date": "DATE",
    "notice_sent_date": "DATE", "instrument_lodged_date": "DATE",
    "capital_increase_date": "DATE", "special_resolution_date": "DATE",
    "effective_date": "DATE", "consent_verified_at": "DATE",
    "labour_license_scope_verified_at": "DATE", "labour_license_status_verified_at": "DATE",
    "advance_tax_q1_paid": "BOOLEAN", "advance_tax_q2_paid": "BOOLEAN",
    "advance_tax_q3_paid": "BOOLEAN", "advance_tax_q4_paid": "BOOLEAN",
    "tax_return_filed_for_current_fy": "BOOLEAN", "vat_annual_return_filed_for_fy": "BOOLEAN",
    "share_transfer": "BOOLEAN", "is_active": "BOOLEAN", "has_black_override": "BOOLEAN",
    "company_type": "STRING", "authority": "STRING", "director_name": "STRING",
    "articles_version_at_meeting": "STRING",
    "tin_number": "STRING", "rjsc_status": "STRING", "rjsc_registry_search_result": "STRING",
    "register_location": "STRING", "register_at_approved_location": "BOOLEAN",
    "disqualification_grounds": "JSON",
    "charges": "JSON", "share_transfers": "JSON", "director_changes": "JSON",
    "RJSC_form_version": "STRING", "agm_adjourned_without_notice": "BOOLEAN",
    "agm_extension_granted_until": "DATE", "agm_held_this_cycle": "BOOLEAN",
    "agm_minutes_prepared": "BOOLEAN", "agm_scheduled": "DATE",
    "alternative_location_notified": "BOOLEAN", "annual_return_content_complete": "BOOLEAN",
    "any_director_disqualified": "BOOLEAN", "aoa_alteration": "BOOLEAN",
    "aoa_alteration_pending": "BOOLEAN", "aoa_transfer_restriction": "BOOLEAN",
    "audit_committee_established": "BOOLEAN", "audit_complete": "BOOLEAN",
    "auditor_reappointed_at_agm": "BOOLEAN", "board_independent_director": "BOOLEAN",
    "board_meeting_notice_given": "BOOLEAN", "board_minutes_prepared": "BOOLEAN",
    "books_of_account_kept": "BOOLEAN", "bsec_listed": "BOOLEAN",
    "business_commenced": "BOOLEAN", "company_consent_given": "BOOLEAN",
    "declaration_filed": "BOOLEAN", "capital_increase": "BOOLEAN",
    "capital_increase_resolution": "BOOLEAN", "capital_reduction": "BOOLEAN",
    "capital_reduction_pending": "BOOLEAN", "continuing_status": "STRING",
    "court_ordered_winding_up": "BOOLEAN", "departed_director_on_register": "BOOLEAN",
    "director_appointed": "BOOLEAN", "director_change_unfiled_over_1_year": "BOOLEAN",
    "director_departed": "BOOLEAN", "director_holds_office_of_profit": "BOOLEAN",
    "director_office_of_profit": "BOOLEAN", "factory_license_required_by_direction": "BOOLEAN",
    "first_auditor_appointed": "BOOLEAN", "foreign_exchange_violation": "BOOLEAN",
    "has_foreign_shareholder": "BOOLEAN", "has_held_first_agm": "BOOLEAN",
    "instrument_category": "STRING", "instrument_recorded": "BOOLEAN",
    "investigation_order": "BOOLEAN", "is_irregular": "BOOLEAN",
    "is_private_subsidiary_of_public_company": "BOOLEAN",
    "labour_court_order_pending": "BOOLEAN", "labour_establishment_category": "STRING",
    "liquidator_appointed": "BOOLEAN", "maintained_registers": "JSON",
    "managing_director_appointed": "BOOLEAN", "name_change": "BOOLEAN",
    "name_change_pending": "BOOLEAN", "object_clause_change": "BOOLEAN",
    "object_clause_change_pending": "BOOLEAN", "on_rjsc_strike_off_list": "BOOLEAN",
    "register_of_contracts": "BOOLEAN", "register_of_directors_interests": "BOOLEAN",
    "registration_refused": "BOOLEAN", "shares_allotted": "BOOLEAN",
    "voluntary_winding_up": "BOOLEAN",
    "agm_date": "DATE", "agm_held": "BOOLEAN", "agm_quorum_required": "INTEGER",
    "articles_authority_evidence_ref": "STRING", "articles_clause_evidence_ref": "STRING",
    "board_approved": "BOOLEAN", "board_meeting_held": "BOOLEAN",
    "capital_increase_event_verified": "BOOLEAN", "charge_created": "BOOLEAN",
    "charge_creation_date": "DATE", "consent_evidence_ref": "STRING",
    "consent_filed": "BOOLEAN", "consent_filed_date": "DATE",
    "consent_verified": "BOOLEAN", "consent_verified_by": "STRING",
    "creation_date_evidence_ref": "STRING", "evidence_ref": "STRING",
    "form_117_filed": "BOOLEAN", "form_viii_filed": "BOOLEAN",
    "form_xii_evidence_ref": "STRING", "form_xii_filed": "BOOLEAN",
    "form_xii_status_verified": "BOOLEAN", "form_xii_verified_at": "DATE",
    "form_xii_verified_by": "STRING", "form_xviii_filed_date": "DATE",
    "form_xviii_filing_evidence_ref": "STRING", "instrument_evidence_ref": "STRING",
    "legal_review_required": "BOOLEAN", "refusal_notice_evidence_ref": "STRING",
    "refusal_notice_sent": "BOOLEAN", "registered_office_changed": "BOOLEAN",
    "registrability_evidence_ref": "STRING", "registrar_extension_evidence_ref": "STRING",
    "satisfaction_evidence_ref": "STRING", "satisfaction_filed_date": "DATE",
    "satisfaction_filing_evidence_ref": "STRING", "shareholder_resolution_evidence_ref": "STRING",
    "stamp_duty_applicability_verified": "BOOLEAN", "stamp_duty_evidence_ref": "STRING",
    "stamp_duty_paid": "BOOLEAN", "transfer_registered": "BOOLEAN",
}


def _unique(values: list[str] | tuple[str, ...]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(value.strip() for value in values if isinstance(value, str) and value.strip()))


def _infer_fact_type(key: str) -> tuple[str, str]:
    """Conservative field typing; fallback strings remain explicitly provisional."""
    if key in _EXPLICIT_TYPES:
        return _EXPLICIT_TYPES[key], "EXPLICIT_FIELD_TYPE_MAP"
    if key == "register_of_directors_interests":
        return "BOOLEAN", "EXPLICIT_FIELD_TYPE_MAP"
    k = key.lower()
    if k.endswith("_evidence_ref") or k.endswith("_ref") or k.endswith("_by") or k.endswith("_name"):
        return "STRING", "KEY_SUFFIX_TYPE_RULE"
    if k.endswith("_date") or k.endswith("_at") or k.endswith("_expiry") or k.endswith("_filed_date"):
        return "DATE", "KEY_SUFFIX_TYPE_RULE"
    if k.endswith(("_verified", "_obtained", "_filed", "_held", "_maintained", "_required",
                   "_registered", "_approved", "_consent", "_presented", "_sent", "_paid",
                   "_resolved", "_uploaded", "_issued", "_created", "_changed")):
        return "BOOLEAN", "KEY_SUFFIX_TYPE_RULE"
    if k.endswith(("_count", "_days", "_months", "_years", "_number")) or k.endswith("_delay_days"):
        return "INTEGER", "KEY_SUFFIX_TYPE_RULE"
    if k.endswith(("_bdt", "_usd", "_amount", "_capital", "_score")):
        return "DECIMAL", "KEY_SUFFIX_TYPE_RULE"
    if k in {"agm_count", "member_count", "quorum_required", "members_present_at_agm"}:
        return "INTEGER", "EXPLICIT_FIELD_TYPE_MAP"
    if k in {"director_changes", "share_transfers", "charges"}:
        return "JSON", "COMPOUND_FIELD_REQUIRES_DOMAIN_VALIDATION"
    return "STRING", "PROVISIONAL_STRING_FALLBACK_REQUIRES_DOMAIN_VALIDATION"


def _parse_date(value: Any) -> date | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _slug(value: str) -> str:
    import re
    slug = re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")
    return slug or "evidence"


def _fact_input(rule_id: str, fact: dict[str, Any]) -> FactInformationInput:
    key = str(fact["fact_key"])
    data_type, type_status = _infer_fact_type(key)
    candidate = fact.get("candidate_evidence_contract") or {}
    explicit_links = [
        str(link.get("evidence_type"))
        for link in fact.get("evidence_links", [])
        if link.get("evidence_type")
    ]
    candidate_links = [
        evidence_type
        for (candidate_rule_id, evidence_type), candidate in EVIDENCE_ROLE_FACT_CANDIDATE_LINKS.items()
        if candidate_rule_id == rule_id and key in candidate.get("fact_keys", [])
    ]
    links = _unique(explicit_links + candidate_links)
    source_mapping_status = str(
        fact.get("mapping_status")
        or fact.get("fact_status")
        or (
            "RULE_SPECIFIC_CANDIDATE_EVIDENCE_LINK_REQUIRES_REVIEW"
            if candidate_links and not explicit_links
            else "CANDIDATE_FACT_REQUIRES_DOMAIN_MAPPING"
        )
    )
    verification = str(candidate.get("verification_standard") or "No fact-specific verification standard is declared; mapping remains open.")
    collection = str(candidate.get("collection_procedure") or "Record the structured fact and its source reference; do not attach a file.")
    label = key.replace("_", " ").strip().capitalize()
    return FactInformationInput(
        key=key,
        label=label,
        value_type=data_type,  # type: ignore[arg-type]
        # Workpack inventory and seed/applicability candidates are not
        # mandatory merely because they are listed under required_facts.
        # Mandatory status requires an explicit, rule-specific approved record.
        required_for_assessment=(
            fact.get("required_for_assessment") is True
            and fact.get("requiredness_approval_status") == "APPROVED"
        ),
        conditional_for_assessment=not (
            fact.get("required_for_assessment") is True
            and fact.get("requiredness_approval_status") == "APPROVED"
        ),
        requiredness_status=(
            "APPROVED_RULE_SPECIFIC_MANDATORY_INPUT"
            if fact.get("required_for_assessment") is True
            and fact.get("requiredness_approval_status") == "APPROVED"
            else "CANDIDATE_OR_CONDITIONAL_INPUT_NOT_MANDATORY"
        ),
        collection_prompt=(
            f"Enter {label.lower()} for {rule_id} through the "
            + ("existing typed company-record workflow" if data_type == "JSON" else "company fact information form")
            + ". Provide the structured value and the source type, source reference, source date and issuing authority as information. File upload is not required."
        ),
        validation_contract=(
            f"Require {data_type}; reject malformed values and contradictions. "
            "A reported value without complete provenance remains NOT_EVALUATED."
        ),
        source_mapping_status=source_mapping_status,
        type_mapping_status=type_status,
        input_channel="DEDICATED_TYPED_WORKFLOW" if data_type == "JSON" else "COMPANY_FACT_LEDGER",
        evidence_links=links,
        verification_guidance=f"{collection} Verification guidance: {verification}",
        temporal_basis="EVENT_DATE_OR_TAX_PERIOD_WHEN_RELEVANT; ASSESSMENT_DATE_FOR_CURRENT_STATE",
    )


_EVIDENCE_TOKEN_STOP_WORDS = {
    "EVIDENCE", "RECORD", "RECORDS", "REQUIRED", "OFFICIAL", "COMPANY",
    "STATUTORY", "AUTHORITY", "SOURCE", "OR", "AND", "THE", "PRIMARY",
    "CANDIDATE", "DOCUMENT", "DOCUMENTS", "ORIGINAL", "CERTIFIED", "PROOF",
    "STATUS", "CURRENT", "OTHER", "RELATED", "EXTERNAL", "INTERNAL",
    "TYPE", "REFERENCE", "REFERENCES", "INFORMATION", "REPORT", "REPORTS",
    "PROCEDURE", "VERIFICATION",
}
_EVIDENCE_TOKEN_SYNONYMS = {
    "AUDITED": "AUDIT",
    "ACCOUNTS": "FINANCIAL_STATEMENTS",
    "FINANCIAL": "FINANCIAL_STATEMENTS",
    "ACKNOWLEDGEMENT": "ACK",
    "ACKNOWLEDGMENT": "ACK",
}
_HIGH_SIGNAL_EVIDENCE_TOKENS = {
    "RJSC", "AGM", "FORM_XII", "FORM_XVIII", "AUDIT", "FINANCIAL_STATEMENTS",
    "NBR", "VAT", "BSEC", "DIRECTOR", "SHARE", "CAPITAL", "CHARGE", "COURT",
    "REGISTER", "NOTICE", "RESOLUTION", "CONSENT", "BIN", "TAX", "RETURN",
    "MEETING", "QUORUM", "APPOINTMENT", "TRANSFER", "ARTICLES", "AUDITOR",
    "PAYMENT", "CHALLAN", "BOOKS", "LIQUIDATOR", "WINDING", "FACTORY",
    "LICENSE", "LABOUR", "EXPORT", "IMPORT", "FOREIGN", "EXCHANGE", "BANK",
    "MINUTES", "MEMBERS", "SHAREHOLDER",
}


def _evidence_tokens(value: str | None) -> set[str]:
    import re

    tokens = {
        token for token in re.split(r"[^A-Z0-9]+", str(value or "").upper())
        if token and token not in _EVIDENCE_TOKEN_STOP_WORDS
    }
    return {_EVIDENCE_TOKEN_SYNONYMS.get(token, token) for token in tokens}


def _candidate_fact_links(
    evidence_type: str,
    facts: list[dict[str, Any]],
) -> tuple[str, ...]:
    """Suggest semantic links for review; never promote them to approved mappings."""
    if evidence_type == "RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED":
        return ()
    role_tokens = _evidence_tokens(evidence_type)
    scored: list[tuple[str, float]] = []
    for fact in facts:
        candidate = fact.get("candidate_evidence_contract") or {}
        fact_tokens = _evidence_tokens(str(fact.get("fact_key") or ""))
        fact_tokens |= _evidence_tokens(candidate.get("evidence_type"))
        for link in fact.get("evidence_links", []):
            fact_tokens |= _evidence_tokens(link.get("evidence_type"))
        overlap = role_tokens & fact_tokens
        high_signal = overlap & _HIGH_SIGNAL_EVIDENCE_TOKENS
        score = len(overlap) + (0.75 * len(high_signal))
        if score >= 1.75:
            scored.append((str(fact["fact_key"]), score))
    if not scored:
        return ()
    best_score = max(score for _, score in scored)
    return tuple(sorted(key for key, score in scored if score == best_score))


def _evidence_requirement(
    rule_id: str,
    role: dict[str, Any],
    negative_types: set[str],
    linked_fact_keys: tuple[str, ...],
    facts: list[dict[str, Any]],
) -> EvidenceInformationRequirement:
    evidence_type = str(role.get("evidence_type") or "UNSPECIFIED_EVIDENCE")
    polarity = "NON_COMPLIANCE" if evidence_type in negative_types else "COMPLIANCE"
    curated_candidate = EVIDENCE_ROLE_FACT_CANDIDATE_LINKS.get((rule_id, evidence_type), {})
    curated_fact_keys = tuple(sorted({str(key) for key in curated_candidate.get("fact_keys", [])}))
    available_keys = {str(fact["fact_key"]) for fact in facts}
    if not set(curated_fact_keys) <= available_keys:
        raise RuntimeError(f"Rule-specific candidate mapping references unknown fact keys: {rule_id}/{evidence_type}")
    heuristic_fact_keys = () if linked_fact_keys or curated_fact_keys else _candidate_fact_links(evidence_type, facts)
    candidate_fact_keys = curated_fact_keys or heuristic_fact_keys
    suggested_fact_keys = linked_fact_keys or candidate_fact_keys
    approval = EVIDENCE_ROLE_MAPPING_APPROVALS.get((rule_id, evidence_type), {})
    approval_status = str(approval.get("status") or "PENDING").upper()
    if approval_status not in {"PENDING", "APPROVED", "REJECTED", "REQUIRES_REMAP"}:
        raise RuntimeError(f"Unsupported evidence mapping approval status for {rule_id}/{evidence_type}")
    approved_fact_keys: tuple[str, ...] = ()
    approved_by = None
    approved_at = None
    approval_rationale = None
    if approval_status == "APPROVED":
        raw_keys = approval.get("fact_keys")
        if (
            not isinstance(raw_keys, list)
            or not raw_keys
            or not all(isinstance(key, str) and key.strip() for key in raw_keys)
            or len(raw_keys) != len(set(raw_keys))
        ):
            raise RuntimeError(f"Approved evidence mapping requires an exact, unique fact-key list: {rule_id}/{evidence_type}")
        approved_fact_keys = tuple(sorted(raw_keys))
        available_keys = {str(fact["fact_key"]) for fact in facts}
        if not set(approved_fact_keys) <= available_keys:
            raise RuntimeError(f"Approved evidence mapping references unknown fact keys: {rule_id}/{evidence_type}")
        approved_by = str(approval.get("approved_by") or "").strip()
        approval_rationale = str(approval.get("rationale") or "").strip()
        approved_at_value = _parse_date(approval.get("approved_at"))
        if not approved_by or not approval_rationale or approved_at_value is None:
            raise RuntimeError(f"Approved evidence mapping requires reviewer, ISO date and rationale: {rule_id}/{evidence_type}")
        approved_at = approved_at_value
        linked_fact_keys = approved_fact_keys
        mapping_status = (
            "APPROVED_RULE_OWNER_MAPPING"
            if set(approved_fact_keys) == set(suggested_fact_keys)
            else "APPROVED_RULE_OWNER_MAPPING_OVERRIDE"
        )
    else:
        mapping_status = (
            "EXPLICIT_CANDIDATE_LINK_REQUIRES_REVIEW"
            if linked_fact_keys
            else "RULE_SPECIFIC_CANDIDATE_LINK_REQUIRES_REVIEW"
            if curated_fact_keys
            else "SEMANTIC_CANDIDATE_REQUIRES_REVIEW"
            if candidate_fact_keys
            else "UNMAPPED_REQUIRES_RULE_SPECIFIC_FACT_LINK"
        )
    return EvidenceInformationRequirement(
        evidence_type=evidence_type,
        polarity=polarity,  # type: ignore[arg-type]
        linked_fact_keys=linked_fact_keys,
        candidate_fact_keys=candidate_fact_keys,
        mapping_status=mapping_status,
        mapping_approval_status=approval_status,
        mapping_approved_by=approved_by,
        mapping_approved_at=approved_at,
        mapping_approval_rationale=approval_rationale,
        expected_issuer_class=str(role.get("expected_issuer_class") or "ISSUER_UNRESOLVED"),
        issuer_status=str(role.get("issuer_status") or "ISSUER_UNRESOLVED"),
        collection_guidance=(
            "The company user enters the source type, reference number, source date and issuer as typed information. "
            "No original, scan, PDF or other attachment is required from the user."
        ),
        verification_guidance=(
            str(role.get("verification_standard") or "Issuer and authenticity verification method unresolved.")
            + " Internal source retrieval guidance: "
            + str(role.get("collection_procedure") or "No separate retrieval procedure recorded.")
        ),
        source_mapping_status=str(role.get("status") or "CANDIDATE_EVIDENCE_ROLE_REQUIRES_VERIFICATION"),
    )


def _source_metadata(rule_id: str, rule: Any) -> LegalSourceMetadata:
    interval = interval_rule_for(rule_id)
    workpack_rule = workpack_rule_for(rule_id)
    primary = interval.get("primary_instrument") or {}
    source_validation = workpack_rule.get("source_validation") or {}
    anchors = source_records_for_rule(rule_id)
    anchor_by_id = {item.source_id: item for item in anchors}

    revisions: list[LegalSourceRevision] = []
    seen_revision_keys: set[tuple[str, str]] = set()
    for item in source_revisions_for_rule(rule_id):
        source_id = item.get("primary_record_id")
        anchor = anchor_by_id.get(source_id) if source_id else None
        title = str(item.get("instrument_title") or "UNNAMED_SOURCE_CANDIDATE")
        uri = item.get("official_text_url") or (anchor.official_uri if anchor else None)
        revision_key = (title, str(uri or ""))
        if revision_key in seen_revision_keys:
            continue
        seen_revision_keys.add(revision_key)
        revisions.append(LegalSourceRevision(
            source_id=source_id,
            instrument_title=title,
            instrument_type=item.get("instrument_type"),
            official_uri=uri,
            publication_date=_parse_date(item.get("publication_date")),
            effective_from=_parse_date(item.get("claimed_effective_from")),
            effective_to=_parse_date(item.get("claimed_effective_to")),
            source_claim_status=str(item.get("source_claim_status") or "SOURCE_CLAIM_NOT_CLASSIFIED"),
            rule_effect_status=str(item.get("rule_effect_status") or "RULE_EFFECT_UNRESOLVED"),
            superseded_by=item.get("superseded_by"),
            source_notes=str(item.get("commencement_or_effect_note") or item.get("current_status") or ""),
        ))

    # The source/evidence workpack may contain official related instruments
    # that pre-date the newer interval register. Merge them as source leads,
    # but do not let a stale workpack entry override a newer interval entry.
    for item in source_validation.get("related_official_instruments", []):
        title = str(item.get("title") or item.get("instrument") or "RELATED_OFFICIAL_INSTRUMENT")
        uri = item.get("url") or item.get("official_text_url") or item.get("gazette")
        revision_key = (title, str(uri or ""))
        if revision_key in seen_revision_keys:
            continue
        seen_revision_keys.add(revision_key)
        revisions.append(LegalSourceRevision(
            source_id=item.get("source_id") or item.get("primary_record_id"),
            instrument_title=title,
            instrument_type=item.get("instrument_type"),
            official_uri=uri,
            publication_date=_parse_date(item.get("publication_date") or item.get("date")),
            effective_from=_parse_date(item.get("effective_from")),
            effective_to=_parse_date(item.get("effective_to")),
            source_claim_status=str(item.get("status") or "RELATED_OFFICIAL_SOURCE_CANDIDATE"),
            rule_effect_status=str(item.get("rule_effect_status") or "RULE_EFFECT_REQUIRES_RULE_LEVEL_REVIEW"),
            superseded_by=item.get("superseded_by"),
            source_notes=str(item.get("note") or item.get("scope_note") or ""),
        ))

    source_ids = _unique(
        ([str(primary.get("official_primary_record_id"))] if primary.get("official_primary_record_id") else [])
        + [str(item.get("primary_record_id")) for item in source_revisions_for_rule(rule_id) if item.get("primary_record_id")]
        + [anchor.source_id for anchor in anchors]
    )
    supplementary = _unique(
        [str(item.get("official_text_url")) for item in source_revisions_for_rule(rule_id) if item.get("official_text_url")]
        + [str(item.get("url") or item.get("official_text_url") or item.get("gazette")) for item in source_validation.get("related_official_instruments", []) if item.get("url") or item.get("official_text_url") or item.get("gazette")]
        + [str(uri) for uri in primary.get("alternate_official_source_urls", []) if uri]
        + [
            str(item.get("official_source_uri"))
            for item in interval.get("related_provision_leads", [])
            if item.get("official_source_uri")
        ]
    )
    interval_primary_uri = primary.get("url") or primary.get("official_text_url")
    workpack_primary_uri = source_validation.get("primary_source_url")
    source_uri = interval_primary_uri or workpack_primary_uri
    source_status: Literal["UNVERIFIED_CANDIDATE", "VERIFIED_PRIMARY_SOURCE", "CONFLICTED", "MISSING"] = "UNVERIFIED_CANDIDATE"
    if interval_primary_uri:
        capture_status = "OFFICIAL_PRIMARY_SOURCE_LOCATED_NOT_FULLY_AUTHENTICATED"
    elif workpack_primary_uri:
        capture_status = "WORKPACK_PRIMARY_SOURCE_URL_CANDIDATE_NOT_AUTHENTICATED"
    else:
        capture_status = "OFFICIAL_PRIMARY_SOURCE_NOT_LOCATED"
    authority = (
        anchors[0].issuer if anchors
        else "Bangladesh Securities and Exchange Commission" if "sec.gov.bd" in str(source_uri)
        else "Bangladesh Bank" if "bb.org.bd" in str(source_uri)
        else "Government of Bangladesh / Ministry of Law" if "bdlaws.minlaw.gov.bd" in str(source_uri)
        else str(rule.authority).strip() or None
    )
    notes = " ".join(
        part for part in (
            str(primary.get("scope_note") or ""),
            str(primary.get("status") or ""),
            str(source_validation.get("historical_version_mapping_status") or ""),
            "Source anchors located: " + ", ".join(source_ids) if source_ids else "",
            "Exact provision, amendment completeness and operative interval remain subject to rule-level review.",
        ) if part
    )
    candidate_provisions = interval.get("candidate_provisions") or source_validation.get("candidate_exact_provisions") or []
    source_capture_sha256 = (
        source_validation.get("source_capture_sha256")
        or next((a.artifact_sha256 for a in anchors if a.artifact_sha256), None)
    )
    source_approval = LEGAL_SOURCE_VERIFICATION_APPROVALS.get(rule_id, {})
    source_approval_status = str(source_approval.get("status") or "PENDING").upper()
    # Approval binds not only the primary bytes and provision list, but the
    # exact candidate amendment-chain snapshot. Any catalogue edit invalidates
    # the approval until a reviewer rechecks and re-approves that chain.
    revision_payload = json.dumps(
        list(source_revisions_for_rule(rule_id)),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    source_revision_sha256 = hashlib.sha256(revision_payload).hexdigest()
    source_verified_by = str(source_approval.get("verified_by") or "").strip() or None
    source_verified_at = _parse_date(source_approval.get("verified_at"))
    source_verification_rationale = str(source_approval.get("rationale") or "").strip() or None
    approved_hash = str(source_approval.get("source_text_sha256") or "").lower()
    approved_uri = str(source_approval.get("official_source_uri") or "")
    capture_hash_is_valid = bool(
        source_capture_sha256
        and len(str(source_capture_sha256)) == 64
        and all(ch in "0123456789abcdef" for ch in str(source_capture_sha256).lower())
    )
    source_text_sha256 = None
    if source_approval_status == "VERIFIED":
        if (
            not source_uri
            or approved_uri != str(source_uri)
            or not capture_hash_is_valid
            or approved_hash != str(source_capture_sha256).lower()
            or source_approval.get("source_revision_sha256") != source_revision_sha256
            or not source_verified_by
            or source_verified_at is None
            or not source_verification_rationale
        ):
            raise RuntimeError(f"Invalid primary-source verification record for {rule_id}")
        raw_approved_provisions = source_approval.get("candidate_provisions")
        raw_approved_source_ids = source_approval.get("source_record_ids")
        if (
            not isinstance(raw_approved_source_ids, list)
            or not raw_approved_source_ids
            or not all(isinstance(item, str) and item.strip() for item in raw_approved_source_ids)
            or len(raw_approved_source_ids) != len(set(raw_approved_source_ids))
            or tuple(raw_approved_source_ids) != source_ids
        ):
            raise RuntimeError(f"Verified source approval must bind the exact ordered source-record chain for {rule_id}")
        if (
            not isinstance(raw_approved_provisions, list)
            or not raw_approved_provisions
            or not all(isinstance(item, str) and item.strip() for item in raw_approved_provisions)
            or len(raw_approved_provisions) != len(set(raw_approved_provisions))
            or not candidate_provisions
        ):
            raise RuntimeError(f"Verified source approval must contain the exact non-empty provision list for {rule_id}")
        approved_provisions = tuple(sorted(raw_approved_provisions))
        current_provisions = tuple(sorted(str(item) for item in candidate_provisions))
        if approved_provisions != current_provisions:
            raise RuntimeError(f"Verified source provisions do not exactly match the current candidate list for {rule_id}")
        source_status = "VERIFIED_PRIMARY_SOURCE"
        source_text_sha256 = approved_hash
        capture_status = "SOURCE_TEXT_HASH_LEGALLY_AUTHENTICATED"
    elif source_approval_status not in {"PENDING", "REJECTED", "REQUIRES_REVIEW"}:
        raise RuntimeError(f"Unsupported primary-source verification status for {rule_id}")
    if source_capture_sha256 and source_approval_status != "VERIFIED":
        capture_status = "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED"

    operative_interval = interval.get("operative_interval") or {}
    operative_interval_status = str(operative_interval.get("status") or "UNRESOLVED_RULE_SPECIFIC_INTERVAL")
    operative_interval_from = _parse_date(operative_interval.get("from"))
    operative_interval_to = _parse_date(operative_interval.get("to_exclusive"))
    approved_interval_status = str(source_approval.get("operative_interval_status") or "PENDING")
    approved_interval_from = _parse_date(source_approval.get("operative_interval_from"))
    approved_interval_to = _parse_date(source_approval.get("operative_interval_to_exclusive"))
    if source_status != "VERIFIED_PRIMARY_SOURCE":
        legal_validation_status = "SOURCE_AUTHENTICATION_PENDING"
    elif (
        operative_interval_status != "RESOLVED"
        or approved_interval_status != "RESOLVED"
        or operative_interval_from is None
        or approved_interval_from != operative_interval_from
        or approved_interval_to != operative_interval_to
        or not str(source_approval.get("temporal_rationale") or "").strip()
    ):
        legal_validation_status = "OPERATIVE_INTERVAL_VALIDATION_PENDING"
    else:
        legal_validation_status = "SOURCE_AND_TEMPORAL_VALIDATION_COMPLETE"

    return LegalSourceMetadata(
        jurisdiction="Bangladesh",
        instrument_title=str(primary.get("title") or rule.law),
        candidate_citation=str(rule.provision or rule.law),
        candidate_provisions=tuple(str(x) for x in candidate_provisions),
        candidate_provision_leads=tuple(
            f"{item.get('provision')}: {item.get('topic')} [{item.get('status')}]"
            for item in interval.get("related_provision_leads", [])
        ),
        provision_mapping_status=str(
            interval.get("provision_mapping_status")
            or ("EXACT_CANDIDATE_PROVISIONS_RECORDED" if candidate_provisions else "EXACT_PROVISION_CANDIDATE_MISSING")
        ),
        issuing_authority=authority,
        official_source_uri=str(source_uri) if source_uri else None,
        supplementary_source_uris=supplementary,
        source_record_ids=source_ids,
        source_revisions=tuple(revisions),
        source_capture_status=capture_status,
        source_capture_sha256=(str(source_capture_sha256) if source_capture_sha256 else None),
        source_revision_sha256=source_revision_sha256,
        operative_interval_status=operative_interval_status,
        operative_interval_from=operative_interval_from,
        operative_interval_to_exclusive=operative_interval_to,
        operative_interval_reason=str(operative_interval.get("reason") or "Rule-specific interval not validated."),
        source_text_sha256=str(source_text_sha256) if source_text_sha256 else None,
        source_status=source_status,
        source_verified_by=source_verified_by if source_status == "VERIFIED_PRIMARY_SOURCE" else None,
        source_verified_at=source_verified_at if source_status == "VERIFIED_PRIMARY_SOURCE" else None,
        source_verification_rationale=source_verification_rationale if source_status == "VERIFIED_PRIMARY_SOURCE" else None,
        legal_validation_status=legal_validation_status,
        legal_review_status=str(source_approval.get("rule_owner_review_status") or "RULE_OWNER_VALIDATION_PENDING"),
        source_notes=notes,
    )

def build_legal_rule_metadata_registry() -> dict[str, RuleLegalMetadata]:
    if WORKPACK.get("rule_count") != EXPECTED_RULE_COUNT or INTERVAL_REGISTER.get("canonical_rule_count") != EXPECTED_RULE_COUNT:
        raise RuntimeError("Legal workpack and operative interval register must each contain exactly 85 rules")
    if set(WORKPACK_RULES) != set(STATUTORY_RULE_REGISTRY):
        raise RuntimeError("Fact/evidence workpack rule IDs do not match the live statutory registry")
    if set(INTERVAL_RULES) != set(STATUTORY_RULE_REGISTRY):
        raise RuntimeError("Operative interval register rule IDs do not match the live statutory registry")

    result: dict[str, RuleLegalMetadata] = {}
    for rule_id, rule in STATUTORY_RULE_REGISTRY.items():
        workpack_rule = workpack_rule_for(rule_id)
        applicability = APPLICABILITY_REGISTRY.get(rule_id)
        workpack_applicability = workpack_rule.get("applicability") or {}

        fact_by_key: dict[str, dict[str, Any]] = {}
        for fact in workpack_applicability.get("required_facts", []):
            if fact.get("fact_key"):
                fact_by_key[str(fact["fact_key"])] = fact
        for key in workpack_rule.get("seed_rule_claim", {}).get("seed_fact_inputs", []):
            fact_by_key.setdefault(str(key), {"fact_key": str(key), "mapping_status": "SEED_FACT_CANDIDATE_REQUIRES_SEMANTIC_REVIEW"})
        if applicability:
            for key in list(applicability.conditions) + list(applicability.exceptions):
                fact_by_key.setdefault(str(key), {"fact_key": str(key), "mapping_status": "CURRENT_APPLICABILITY_INPUT_NOT_YET_IN_WORKPACK"})
        fact_inputs = tuple(_fact_input(rule_id, fact_by_key[key]) for key in sorted(fact_by_key))

        evidence_contract = workpack_rule.get("evidence_contract") or {}
        negative_types = set(evidence_contract.get("negative_evidence_candidates", []))
        roles = evidence_contract.get("evidence_roles", [])
        linked_fact_keys_by_type: dict[str, set[str]] = {}
        for fact in fact_by_key.values():
            for link in fact.get("evidence_links", []):
                evidence_type = link.get("evidence_type")
                if evidence_type:
                    linked_fact_keys_by_type.setdefault(str(evidence_type), set()).add(str(fact["fact_key"]))
        role_by_key: dict[tuple[str, str], dict[str, Any]] = {}
        for role in roles:
            evidence_type = str(role.get("evidence_type") or "UNSPECIFIED_EVIDENCE")
            polarity = "NON_COMPLIANCE" if evidence_type in negative_types else "COMPLIANCE"
            role_by_key.setdefault((evidence_type, polarity), role)
        evidence_requirements = tuple(
            _evidence_requirement(
                rule_id,
                role_by_key[key],
                negative_types,
                tuple(sorted(linked_fact_keys_by_type.get(key[0], set()))),
                list(fact_by_key.values()),
            )
            for key in sorted(role_by_key)
        )
        if not fact_inputs:
            raise RuntimeError(f"{rule_id} has no structured information facts")
        if not evidence_requirements:
            raise RuntimeError(f"{rule_id} has no candidate evidence information contract")

        source = _source_metadata(rule_id, rule)
        conditions = _unique(list(applicability.conditions)) if applicability else ()
        exceptions = _unique(list(applicability.exceptions)) if applicability else ()
        company_classes = _unique(list(applicability.applies_to)) if applicability else ()
        positive = _unique(list(evidence_contract.get("positive_evidence_candidates", [])))
        negative = _unique(list(evidence_contract.get("negative_evidence_candidates", [])))
        result[rule_id] = RuleLegalMetadata(
            schema_version=METADATA_SCHEMA_VERSION,
            rule_id=rule_id,
            rule_name=str(workpack_rule.get("rule_name") or rule_id),
            legal_domain=str(rule.legal_domain),
            legal_requirement=str(rule.requirement),
            historical_statutory_basis=str(workpack_rule.get("recorded_statutory_basis") or rule.law),
            current_canonical_citation=str(rule.provision or rule.law),
            legal_source=source,
            applicability_company_classes=company_classes,
            applicability_conditions=conditions,
            exception_conditions=exceptions,
            applicability_mapping_status=(
                "CURRENT_APPLICABILITY_REGISTRY_PRESENT_PENDING_LEGAL_VALIDATION"
                if applicability else "WORKPACK_FACT_CANDIDATES_PRESENT_SCOPE_SEMANTICS_UNRESOLVED"
            ),
            fact_inputs=fact_inputs,
            evidence_information_requirements=evidence_requirements,
            legacy_evidence_categories=_unique(list(positive) + list(negative)),
            source_workpack_base_commit=str(WORKPACK.get("generated_from", {}).get("base_commit") or ""),
            source_workpack_snapshot_status="HISTORICAL_CANDIDATE_SNAPSHOT_REQUIRES_REGENERATION_AGAINST_CURRENT_HEAD",
            information_contract_status="CANDIDATE_INFORMATION_ONLY_CONTRACT_DRAFT_NOT_APPROVED",
            evaluator_mapping_status=(
                "RUNTIME_EVALUATOR_COVERAGE_TEST_EXISTS; FACT_TO_EVIDENCE_AND_RULE_SEMANTICS_REQUIRE_VALIDATION"
            ),
            legal_validation_status=source.legal_validation_status,
            scoring_release_eligible=False,
            file_upload_required=False,
        )

    if len(result) != EXPECTED_RULE_COUNT or set(result) != set(STATUTORY_RULE_REGISTRY):
        raise RuntimeError("Information-only legal metadata registry does not match the pinned 85 rule IDs")
    return result


LEGAL_RULE_METADATA_REGISTRY = build_legal_rule_metadata_registry()


def _valid_fact_value(value_type: str, value: Any) -> bool:
    if value_type == "BOOLEAN":
        return isinstance(value, bool)
    if value_type == "INTEGER":
        return isinstance(value, int) and not isinstance(value, bool)
    if value_type == "DECIMAL":
        return (
            not isinstance(value, bool)
            and isinstance(value, (int, float, Decimal))
            and Decimal(str(value)).is_finite()
        )
    if value_type == "DATE":
        return isinstance(value, str) and _parse_date(value) is not None
    if value_type == "JSON":
        return isinstance(value, (dict, list))
    return isinstance(value, str) and bool(value.strip())


def _validate_provenance(field_key: str, provenance: Any) -> tuple[list[str], list[str], list[dict[str, str]]]:
    missing: list[str] = []
    errors: list[dict[str, str]] = []
    if not isinstance(provenance, dict):
        provenance = {}
    for key in PROVENANCE_REQUIRED_FIELDS:
        value = provenance.get(key)
        if not isinstance(value, str) or not value.strip():
            missing.append(f"{field_key}.{key}")
    source_date = provenance.get("source_date")
    if source_date and _parse_date(source_date) is None:
        errors.append({"field": f"{field_key}.source_date", "error": "Expected ISO-8601 date"})
    # Verification actor/status fields are server-managed. They are never
    # accepted as a substitute for an independent staff verification event.
    if any(key in provenance for key in SYSTEM_MANAGED_PROVENANCE_FIELDS):
        errors.append({
            "field": f"{field_key}.provenance",
            "error": "Verification and audit actor fields are server-managed, not user inputs.",
        })
    # User-entered source metadata is an assertion, not staff verification.
    # This pure submission validator has no trusted verification-event context,
    # so it must never promote the assertion to verified.
    unverified = [f"{field_key}.source_verification"]
    return missing, unverified, errors


def validate_information_submission(rule_id: str, supplied: dict[str, Any]) -> dict[str, Any]:
    """Validate facts and their structured source information; never emit a compliance PASS."""
    metadata = LEGAL_RULE_METADATA_REGISTRY[rule_id]
    if not isinstance(supplied, dict):
        raise TypeError("Information submission must be an object")
    missing: list[str] = []
    missing_provenance: list[str] = []
    unverified: list[str] = []
    errors: list[dict[str, str]] = []
    allowed_fact_keys = {item.key for item in metadata.fact_inputs}
    extra_fact_keys = set(supplied) - allowed_fact_keys - {"_provenance"}
    if extra_fact_keys:
        errors.append({
            "field": "facts",
            "error": f"Unsupported fact keys: {', '.join(sorted(extra_fact_keys))}",
        })
    provenance_map = supplied.get("_provenance", {})
    if not isinstance(provenance_map, dict):
        provenance_map = {}
        errors.append({"field": "_provenance", "error": "Expected object keyed by fact field"})
    extra_provenance_keys = set(provenance_map) - allowed_fact_keys
    if extra_provenance_keys:
        errors.append({
            "field": "_provenance",
            "error": f"Unsupported provenance keys: {', '.join(sorted(extra_provenance_keys))}",
        })

    for item in metadata.fact_inputs:
        value = supplied.get(item.key)
        if value is None or value == "":
            if item.required_for_assessment:
                missing.append(item.key)
            continue
        if not _valid_fact_value(item.value_type, value):
            errors.append({"field": item.key, "error": f"Expected {item.value_type}"})
            continue
        prov_missing, prov_unverified, prov_errors = _validate_provenance(
            item.key, provenance_map.get(item.key)
        )
        missing_provenance.extend(prov_missing)
        unverified.extend(prov_unverified)
        errors.extend(prov_errors)

    facts_without_evidence_links = [
        item.key for item in metadata.fact_inputs if not item.evidence_links
    ]
    if facts_without_evidence_links:
        errors.append({
            "field": "evidence_links",
            "error": "Every assessed fact must map to at least one candidate evidence role.",
        })
    pending_evidence_role_mappings = [
        item.evidence_type for item in metadata.evidence_information_requirements
        if item.mapping_approval_status != "APPROVED"
    ]
    pending_legal_authority = []
    if metadata.legal_source.source_status != "VERIFIED_PRIMARY_SOURCE":
        pending_legal_authority.append("PRIMARY_SOURCE_NOT_AUTHENTICATED")
    if not metadata.legal_source.source_text_sha256:
        pending_legal_authority.append("SOURCE_TEXT_SHA256_MISSING")
    if not metadata.legal_source.source_verified_by or not metadata.legal_source.source_verified_at:
        pending_legal_authority.append("SOURCE_VERIFIER_RECORD_MISSING")
    if metadata.legal_source.operative_interval_status != "RESOLVED":
        pending_legal_authority.append("OPERATIVE_INTERVAL_UNRESOLVED")
    if metadata.legal_source.legal_validation_status != "SOURCE_AND_TEMPORAL_VALIDATION_COMPLETE":
        pending_legal_authority.append("SOURCE_AND_TEMPORAL_VALIDATION_INCOMPLETE")
    if pending_legal_authority:
        errors.append({
            "field": "legal_authority",
            "error": "Legal authority/source and operative-interval verification remains incomplete: "
            + ", ".join(pending_legal_authority),
        })
    if pending_evidence_role_mappings:
        errors.append({
            "field": "evidence_role_mapping",
            "error": (
                f"{len(pending_evidence_role_mappings)} evidence-role mappings remain pending "
                "rule-specific verification and approval."
            ),
        })

    if missing or missing_provenance or unverified or errors:
        status = "NOT_EVALUATED"
    elif pending_evidence_role_mappings or pending_legal_authority:
        status = "NOT_EVALUATED"
    else:
        status = "INPUTS_PRESENT_PENDING_DETERMINISTIC_LEGAL_EVALUATOR"
    source_verification_status = (
        "VERIFIED_PRIMARY_SOURCE"
        if metadata.legal_source.source_status == "VERIFIED_PRIMARY_SOURCE"
        else "PENDING_AUTHORIZED_RULE_OWNER_VERIFICATION"
    )
    return {
        "rule_id": rule_id,
        "status": status,
        "missing_required_inputs": sorted(set(missing)),
        "missing_provenance_fields": sorted(set(missing_provenance)),
        "unverified_provenance_fields": sorted(set(unverified)),
        "validation_errors": errors,
        "required_source_information": list(PROVENANCE_REQUIRED_FIELDS),
        "system_managed_provenance_fields": list(SYSTEM_MANAGED_PROVENANCE_FIELDS),
        "source_verification_status": source_verification_status,
        "candidate_evidence_roles": [item.evidence_type for item in metadata.evidence_information_requirements],
        "pending_evidence_role_mappings": pending_evidence_role_mappings,
        "pending_legal_authority": pending_legal_authority,
        "file_upload_required": False,
        "scoring_release_eligible": False,
        "legal_compliance_conclusion": None,
    }


def serialize_rule_metadata(rule_id: str) -> dict[str, Any]:
    return asdict(LEGAL_RULE_METADATA_REGISTRY[rule_id])


def metadata_coverage_summary() -> dict[str, Any]:
    all_facts = [fact for rule in LEGAL_RULE_METADATA_REGISTRY.values() for fact in rule.fact_inputs]
    all_evidence = [
        item for rule in LEGAL_RULE_METADATA_REGISTRY.values()
        for item in rule.evidence_information_requirements
    ]
    return {
        "rules": len(LEGAL_RULE_METADATA_REGISTRY),
        "fact_input_records": len(all_facts),
        "unique_fact_keys": len({fact.key for fact in all_facts}),
        "facts_with_evidence_links": sum(bool(fact.evidence_links) for fact in all_facts),
        "facts_without_evidence_links": sum(not fact.evidence_links for fact in all_facts),
        "evidence_information_requirements": len(all_evidence),
        "evidence_roles_explicitly_linked": sum(bool(item.linked_fact_keys) for item in all_evidence),
        "evidence_roles_with_semantic_candidates": sum(
            bool(item.candidate_fact_keys) and item.mapping_status == "SEMANTIC_CANDIDATE_REQUIRES_REVIEW"
            for item in all_evidence
        ),
        "evidence_roles_with_rule_specific_candidate_links": sum(
            item.mapping_status == "RULE_SPECIFIC_CANDIDATE_LINK_REQUIRES_REVIEW"
            for item in all_evidence
        ),
        "evidence_roles_unmapped": sum(
            not item.linked_fact_keys and not item.candidate_fact_keys for item in all_evidence
        ),
        "evidence_role_mappings_approved": sum(
            item.mapping_approval_status == "APPROVED" for item in all_evidence
        ),
        "unique_evidence_types": len({item.evidence_type for item in all_evidence}),
        "facts_with_provisional_type_fallback": sum(
            fact.type_mapping_status == "PROVISIONAL_STRING_FALLBACK_REQUIRES_DOMAIN_VALIDATION"
            for fact in all_facts
        ),
        "rules_with_official_source_uri": sum(
            bool(rule.legal_source.official_source_uri)
            for rule in LEGAL_RULE_METADATA_REGISTRY.values()
        ),
        "rules_with_exact_candidate_provisions": sum(
            bool(rule.legal_source.candidate_provisions)
            for rule in LEGAL_RULE_METADATA_REGISTRY.values()
        ),
        "rules_missing_exact_candidate_provisions": sum(
            not bool(rule.legal_source.candidate_provisions)
            for rule in LEGAL_RULE_METADATA_REGISTRY.values()
        ),
        "rules_with_related_provision_leads": sum(
            bool(rule.legal_source.candidate_provision_leads)
            for rule in LEGAL_RULE_METADATA_REGISTRY.values()
        ),
        "rules_with_authenticated_primary_source": sum(
            rule.legal_source.source_status == "VERIFIED_PRIMARY_SOURCE"
            for rule in LEGAL_RULE_METADATA_REGISTRY.values()
        ),
        "rules_with_source_text_sha256": sum(
            bool(rule.legal_source.source_text_sha256)
            for rule in LEGAL_RULE_METADATA_REGISTRY.values()
        ),
        "rules_with_resolved_operative_interval": sum(
            rule.legal_source.operative_interval_status == "RESOLVED"
            for rule in LEGAL_RULE_METADATA_REGISTRY.values()
        ),
        "rules_with_complete_source_and_temporal_validation": sum(
            rule.legal_source.legal_validation_status == "SOURCE_AND_TEMPORAL_VALIDATION_COMPLETE"
            for rule in LEGAL_RULE_METADATA_REGISTRY.values()
        ),
        "legal_approved_rules": sum(
            rule.legal_validation_status == "SOURCE_AND_TEMPORAL_VALIDATION_COMPLETE"
            for rule in LEGAL_RULE_METADATA_REGISTRY.values()
        ),
        "score_release_eligible_rules": sum(
            rule.scoring_release_eligible
            for rule in LEGAL_RULE_METADATA_REGISTRY.values()
        ),
        "file_upload_required_rules": sum(
            rule.file_upload_required
            for rule in LEGAL_RULE_METADATA_REGISTRY.values()
        ),
        "source_workpack_snapshot_status": "HISTORICAL_CANDIDATE_SNAPSHOT_REQUIRES_REGENERATION_AGAINST_CURRENT_HEAD",
    }
