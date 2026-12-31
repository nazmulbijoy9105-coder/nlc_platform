"""Versioned, qualified legal propositions with fail-closed adjudication.

This layer deliberately distinguishes candidate source metadata from an
adjudicated legal proposition. It preserves qualifications as structured data
and never derives a definitive legal result from missing or contradictory
authority/facts.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from types import MappingProxyType
from typing import Any, Literal, Mapping
from urllib.parse import urlparse
import re

from canonical_architecture.legal_rule_metadata import (
    EXPECTED_RULE_COUNT,
    LEGAL_RULE_METADATA_REGISTRY,
    RuleLegalMetadata,
)
from canonical_architecture.legal_source_catalogue import interval_rule_for


def _plain_json_value(value: Any) -> Any:
    """Recursively convert immutable proposition metadata to JSON-safe values."""
    if isinstance(value, Mapping):
        return {str(key): _plain_json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain_json_value(item) for item in value]
    if isinstance(value, date):
        return value.isoformat()
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


ValidationState = Literal[
    "CANDIDATE", "VALIDATED", "CONFLICTED", "REVIEW_REQUIRED", "DEPRECATED"
]
AssessmentState = Literal[
    "NOT_EVALUATED", "REVIEW_REQUIRED", "CONFLICTED", "OUT_OF_TEMPORAL_SCOPE",
    "READY_FOR_RULE_EVALUATION",
]


@dataclass(frozen=True)
class AuthorityReference:
    jurisdiction: str
    instrument_title: str
    citation: str
    official_uri: str | None
    source_record_ids: tuple[str, ...]
    source_sha256: str | None
    authentication_status: str
    mapping_id: str | None = None
    provision_citation: str | None = None


@dataclass(frozen=True)
class TemporalQualification:
    publication_date: date | None
    commencement_date: date | None
    effective_from: date | None
    effective_to_exclusive: date | None
    interval_status: str
    rationale: str


@dataclass(frozen=True)
class EvidenceLink:
    evidence_id: str
    evidence_kind: str
    source_reference: str | None
    source_date: date | None
    issuer: str | None
    verification_status: str
    polarity: Literal["SUPPORTS", "CONTRADICTS", "CONTEXT"]
    notes: str


@dataclass(frozen=True)
class QualifiedLegalProposition:
    rule_id: str
    revision: int
    schema_version: str
    proposition_text: str | None
    validation_state: ValidationState
    authority: AuthorityReference
    applicability: dict[str, Any]
    conditions: tuple[dict[str, Any], ...]
    dependencies: tuple[dict[str, Any], ...]
    dependency_mapping_status: str
    temporal: TemporalQualification
    exceptions: tuple[dict[str, Any], ...]
    interpretive_uncertainty: tuple[dict[str, Any], ...]
    uncertainty_assessment_status: str
    evidence_links: tuple[EvidenceLink, ...]
    contradictory_evidence: tuple[EvidenceLink, ...]
    contradiction_assessment_status: str
    adjudication: dict[str, Any]
    scoring_release_eligible: bool = False
    temporal_versions: tuple[dict[str, Any], ...] = ()
    event_date_mapping: dict[str, Any] | None = None
    required_fact_keys: tuple[str, ...] = ()
    required_evidence_roles: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "applicability", _deep_freeze(self.applicability))
        object.__setattr__(self, "conditions", _deep_freeze(self.conditions))
        object.__setattr__(self, "dependencies", _deep_freeze(self.dependencies))
        object.__setattr__(self, "exceptions", _deep_freeze(self.exceptions))
        object.__setattr__(self, "interpretive_uncertainty", _deep_freeze(self.interpretive_uncertainty))
        object.__setattr__(self, "evidence_links", tuple(self.evidence_links))
        object.__setattr__(self, "contradictory_evidence", tuple(self.contradictory_evidence))
        object.__setattr__(self, "required_fact_keys", tuple(self.required_fact_keys))
        object.__setattr__(self, "required_evidence_roles", tuple(self.required_evidence_roles))
        object.__setattr__(self, "adjudication", _deep_freeze(self.adjudication))
        object.__setattr__(self, "temporal_versions", _deep_freeze(self.temporal_versions))
        object.__setattr__(self, "event_date_mapping", _deep_freeze(self.event_date_mapping or {}))


def _deep_freeze(value: Any) -> Any:
    if isinstance(value, Mapping):
        return MappingProxyType({key: _deep_freeze(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_deep_freeze(item) for item in value)
    if isinstance(value, set):
        return frozenset(_deep_freeze(item) for item in value)
    return value


def _authority_is_usable(authority: AuthorityReference) -> bool:
    try:
        uri = urlparse(authority.official_uri or "")
    except ValueError:
        return False
    digest = authority.source_sha256 or ""
    return bool(
        authority.authentication_status == "VERIFIED_PRIMARY_SOURCE"
        and uri.scheme in {"http", "https"}
        and uri.netloc
        and re.fullmatch(r"[0-9a-fA-F]{64}", digest)
    )


def nlc_rule_has_source(
    rule_id: str, proposition: QualifiedLegalProposition | None
) -> bool:
    """Require source records and independent authentication from the locked DB snapshot.

    The runtime loader sets the verification marker only after checking the
    linked sources and their latest independent authentications in PostgreSQL.
    A digest or an authentication label in proposition data is not sufficient.
    This predicate does not grant reviewer approval or release a score.
    """
    if not isinstance(proposition, QualifiedLegalProposition) or proposition.rule_id != rule_id:
        return False
    decision = proposition.adjudication
    authority = proposition.authority
    return bool(
        decision.get("_runtime_persisted") is True
        and decision.get("_runtime_latest_revision") is True
        and decision.get("_runtime_source_artifacts_verified") is True
        and authority.jurisdiction == "BD"
        and authority.source_record_ids
        and all(ref.strip() for ref in authority.source_record_ids)
        and _authority_is_usable(authority)
        and proposition.temporal_versions
        and all(str(version.get("source_record_id") or "").strip() for version in proposition.temporal_versions)
    )


def _temporal_versions_are_resolved(versions: tuple[Mapping[str, Any], ...]) -> bool:
    if not versions:
        return False
    for version in versions:
        start_raw = version.get("effective_from")
        end_raw = version.get("effective_to_exclusive")
        try:
            start = date.fromisoformat(str(start_raw))
            end = date.fromisoformat(str(end_raw)) if end_raw else None
        except (TypeError, ValueError):
            return False
        try:
            uri = urlparse(str(version.get("official_uri") or ""))
        except ValueError:
            return False
        if not (
            version.get("version_id")
            and uri.scheme in {"http", "https"}
            and uri.netloc
            and re.fullmatch(
                r"[0-9a-fA-F]{64}", str(version.get("source_sha256") or "")
            )
            and version.get("transitional_status") == "RESOLVED"
            and version.get("legal_effect_status") in {
                "CONFIRMED_APPLIES", "CONFIRMED_NO_EFFECT", "CONFIRMED_REPEALED"
            }
            and version.get("source_authentication_status") in {
                "VERIFIED_PRIMARY_SOURCE", "AUTHENTICATED"
            }
            and (end is None or end > start)
        ):
            return False
    return True


def _qualified_legal_reviewer_adjudication(
    adjudication: Mapping[str, Any],
    qualified_legal_reviewer_ids: frozenset[str] | None,
    *,
    rule_id: str,
    source_sha256: str,
    effective_from: date | None,
    effective_to_exclusive: date | None,
    temporal_versions: tuple[Mapping[str, Any], ...],
) -> bool:
    """Require a qualified reviewer and a current approval bound to this revision."""
    reviewer_id = str(adjudication.get("reviewer_id") or "")
    verifier_id = str(adjudication.get("reviewer_qualification_verified_by") or "")
    try:
        approved_at = datetime.fromisoformat(str(adjudication.get("approved_at") or "").replace("Z", "+00:00"))
        expires_at = datetime.fromisoformat(str(adjudication.get("expires_at") or "").replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return False
    if approved_at.tzinfo is None or expires_at.tzinfo is None:
        return False
    expected_versions = [
        {
            "version_id": version.get("version_id"),
            "source_record_id": version.get("source_record_id"),
            "source_sha256": str(version.get("source_sha256") or "").lower(),
            "effective_from": version.get("effective_from"),
            "effective_to_exclusive": version.get("effective_to_exclusive"),
        }
        for version in temporal_versions
    ]
    return bool(
        qualified_legal_reviewer_ids is not None
        and reviewer_id in qualified_legal_reviewer_ids
        and adjudication.get("reviewer_qualification_verified") is True
        and adjudication.get("reviewer_qualification_evidence_ref")
        and verifier_id
        and verifier_id != reviewer_id
        and adjudication.get("reviewer_qualification_verified_at")
        and re.fullmatch(r"[0-9a-fA-F]{64}", str(adjudication.get("reviewer_qualification_source_sha256") or ""))
        and adjudication.get("rationale")
        and adjudication.get("status") == "APPROVED"
        and not adjudication.get("revoked_at")
        and str(adjudication.get("revocation_status") or "").upper()
            in {"", "ACTIVE", "NOT_REVOKED"}
        and adjudication.get("approval_reference")
        and adjudication.get("approved_rule_id") == rule_id
        and str(adjudication.get("approved_source_sha256") or "").lower() == str(source_sha256 or "").lower()
        and re.fullmatch(r"[0-9a-fA-F]{64}", str(adjudication.get("approved_source_sha256") or ""))
        and str(adjudication.get("approved_effective_from") or "") == (effective_from.isoformat() if effective_from else "")
        and adjudication.get("approved_effective_to_exclusive") == (effective_to_exclusive.isoformat() if effective_to_exclusive else None)
        and _plain_json_value(adjudication.get("approved_temporal_versions")) == expected_versions
        and approved_at.astimezone(UTC) <= datetime.now(UTC) < expires_at.astimezone(UTC)
    )

def _qualification_items(keys: tuple[str, ...], kind: str) -> tuple[dict[str, Any], ...]:
    # Keys identify required facts; they are not silently promoted to legal
    # predicates. Each remains an unadjudicated candidate until sourced.
    return tuple({
        "fact_key": key,
        "qualification_kind": kind,
        "status": "FACT_MAPPING_CANDIDATE_REQUIRES_ADJUDICATION",
        "source_authority_ref": None,
    } for key in keys)


def proposition_from_metadata(rule: RuleLegalMetadata) -> QualifiedLegalProposition:
    source = rule.legal_source
    authority = AuthorityReference(
        jurisdiction=source.jurisdiction,
        instrument_title=source.instrument_title,
        citation=source.candidate_citation,
        official_uri=source.official_source_uri,
        source_record_ids=source.source_record_ids,
        source_sha256=source.source_text_sha256,
        authentication_status=source.source_status,
    )
    temporal = TemporalQualification(
        publication_date=None,
        commencement_date=None,
        effective_from=source.operative_interval_from,
        effective_to_exclusive=source.operative_interval_to_exclusive,
        interval_status=source.operative_interval_status,
        rationale=source.operative_interval_reason,
    )
    conditions = _qualification_items(rule.applicability_conditions, "CONDITION")
    exceptions = _qualification_items(rule.exception_conditions, "EXCEPTION")
    uncertainty_items = [{
        "issue": "RULE_LEVEL_INTERPRETATION_NOT_ADJUDICATED",
        "status": "OPEN",
        "rationale": "No approved rule-specific interpretive determination is recorded.",
    }]
    contradictory_evidence: tuple[EvidenceLink, ...] = ()
    if rule.rule_id == "TR-002":
        uncertainty_items.append({
            "issue": "STAMP_ACT_SECTION_29_SCHEDULE_I_CROSS_REFERENCE_CONFLICT",
            "status": "OPEN",
            "rationale": (
                "The BDLaws consolidated Stamp Act section 29 refers to Schedule I No.62(a) "
                "for share transfers, while Finance Act 2022 substituted Schedule I identifies "
                "Article 61(a) as transfer of shares and Article 62 as transfer of lease. "
                "Qualified Bangladesh counsel has not reconciled this source-text discrepancy."
            ),
        })
        contradictory_evidence = (
            EvidenceLink(
                evidence_id="TR-002-BDLAWS-SECTION-29-CROSS-REFERENCE",
                evidence_kind="STATUTORY_CROSS_REFERENCE_CONFLICT",
                source_reference="https://bdlaws.minlaw.gov.bd/act-print-77.html",
                source_date=None,
                issuer="Ministry of Law and Parliamentary Affairs / BDLaws",
                verification_status="VERIFIED",
                polarity="CONTRADICTS",
                notes=(
                    "The consolidated Stamp Act section 29 lists Schedule I No.62(a) "
                    "as transfer of shares. Retrieval and byte capture occurred on 2026-12-11; "
                    "the page's original publication/update date is not established here."
                ),
            ),
            EvidenceLink(
                evidence_id="TR-002-FINANCE-ACT-2022-SCHEDULE-I",
                evidence_kind="STATUTORY_CROSS_REFERENCE_CONFLICT",
                source_reference="https://www.dpp.gov.bd/upload_file/gazettes/45026_26037.pdf",
                source_date=date(2022, 6, 30),
                issuer="Government of Bangladesh / DPP Gazette",
                verification_status="VERIFIED",
                polarity="CONTRADICTS",
                notes=(
                    "Finance Act 2022 section 3 substitutes Schedule I; Article 61(a) "
                    "is transfer of shares and Article 62 is transfer of lease."
                ),
            ),
        )
    uncertainty = tuple(uncertainty_items)
    interval = interval_rule_for(rule.rule_id)
    primary = interval.get("primary_instrument") or {}
    temporal_versions: list[dict[str, Any]] = [{
        "version_id": primary.get("official_primary_record_id") or f"{rule.rule_id}:PRIMARY",
        "version_kind": "ORIGINAL_INSTRUMENT",
        "instrument_title": primary.get("title"),
        "official_uri": primary.get("url"),
        "publication_date": primary.get("publication_date"),
        "commencement_date": primary.get("commencement_date"),
        "effective_from": primary.get("commencement_date"),
        "effective_to_exclusive": None,
        "transitional_rule": primary.get("transitional_rule"),
        "transitional_status": primary.get("transitional_status", "NOT_ADJUDICATED"),
        "amendment_effect": "ORIGINAL_TEXT",
        "repeal_effect": "NOT_ASSESSED",
        "legal_effect_status": "NOT_AUTHENTICATED_OR_ADJUDICATED",
        "source_authentication_status": interval.get("issuer_document_authentication_status", "NOT_INDEPENDENTLY_VERIFIED"),
        "source_sha256": primary.get("source_sha256") or source.source_text_sha256,
    }]
    for revision_candidate in interval.get("amendment_candidates", []):
        temporal_versions.append({
            "version_id": revision_candidate.get("primary_record_id") or (
                f"{rule.rule_id}:AMENDMENT:{len(temporal_versions)}"
            ),
            "version_kind": revision_candidate.get("instrument_type", "AMENDMENT_CANDIDATE"),
            "instrument_title": revision_candidate.get("instrument_title"),
            "official_uri": revision_candidate.get("official_text_url"),
            "publication_date": revision_candidate.get("publication_date"),
            "commencement_date": None,
            "claimed_commencement_or_effective_date": revision_candidate.get("claimed_effective_from"),
            "effective_from": revision_candidate.get("claimed_effective_from"),
            "effective_to_exclusive": revision_candidate.get("claimed_effective_to"),
            "transitional_rule": revision_candidate.get("transitional_rule"),
            "transitional_status": revision_candidate.get("transitional_status", "NOT_ADJUDICATED"),
            "amendment_effect": {
                "clause": revision_candidate.get("amendment_clause_reference"),
                "provisions": revision_candidate.get("amended_provisions", []),
                "effect_note": revision_candidate.get("commencement_or_effect_note"),
            },
            "repeal_effect": revision_candidate.get("repeal_effect", "NOT_ASSESSED"),
            "legal_effect_status": revision_candidate.get("rule_effect_status", "RULE_EFFECT_UNRESOLVED"),
            "source_authentication_status": revision_candidate.get("source_claim_status", "SOURCE_CLAIM_NOT_CLASSIFIED"),
            "source_sha256": revision_candidate.get("source_sha256"),
        })
    return QualifiedLegalProposition(
        rule_id=rule.rule_id,
        revision=1,
        schema_version=rule.schema_version,
        proposition_text=None,
        validation_state="CANDIDATE",
        authority=authority,
        applicability={
            "company_classes": rule.applicability_company_classes,
            "mapping_status": rule.applicability_mapping_status,
        },
        conditions=conditions,
        dependencies=(),
        dependency_mapping_status="NOT_ADJUDICATED",
        temporal=temporal,
        exceptions=exceptions,
        interpretive_uncertainty=uncertainty,
        uncertainty_assessment_status="OPEN",
        evidence_links=(),
        contradictory_evidence=contradictory_evidence,
        contradiction_assessment_status="NOT_ASSESSED",
        adjudication={
            "status": "PENDING",
            "reviewer_id": None,
            "reviewed_at": None,
            "rationale": None,
            "approved_authority_refs": [],
        },
        scoring_release_eligible=False,
        temporal_versions=tuple(temporal_versions),
        event_date_mapping={
            "status": "NOT_ADJUDICATED",
            "candidate_fact_keys": [fact.key for fact in rule.fact_inputs if fact.value_type == "DATE"],
            "selected_fact_key": None,
            "adjudication_reference": None,
        },
        required_fact_keys=tuple(
            fact.key for fact in rule.fact_inputs if fact.required_for_assessment
        ),
        required_evidence_roles=tuple(
            requirement.evidence_type for requirement in rule.evidence_information_requirements
        ),
    )


def build_qualified_proposition_registry() -> Mapping[str, QualifiedLegalProposition]:
    registry = {
        rule_id: proposition_from_metadata(metadata)
        for rule_id, metadata in LEGAL_RULE_METADATA_REGISTRY.items()
    }
    if len(registry) != EXPECTED_RULE_COUNT:
        raise RuntimeError("Qualified legal proposition registry must contain exactly 85 canonical rules")
    if any(item.validation_state != "CANDIDATE" or item.scoring_release_eligible for item in registry.values()):
        raise RuntimeError("Candidate registry must not imply legal validation or scoring release")
    return MappingProxyType(registry)


QUALIFIED_LEGAL_PROPOSITION_REGISTRY = build_qualified_proposition_registry()


def _persisted_approval_is_current(
    adjudication: Mapping[str, Any], proposition: QualifiedLegalProposition
) -> bool:
    """Require a live approval bound to the exact rule, source and legal interval."""
    if adjudication.get("revoked_at") or adjudication.get("revocation_status") == "REVOKED":
        return False
    required_binding_fields = {
        "approved_rule_id",
        "approved_by",
        "approved_source_sha256",
        "approved_effective_from",
        "approved_effective_to_exclusive",
        "approved_temporal_versions",
        "approved_mapping_id",
        "approved_provision_citation",
        "approval_reference",
        "approved_at",
        "expires_at",
    }
    if (
        not required_binding_fields.issubset(adjudication)
        or adjudication.get("approved_rule_id") != proposition.rule_id
        or adjudication.get("approved_by") != adjudication.get("reviewer_id")
        or not str(adjudication.get("approval_reference") or "").strip()
        or adjudication.get("approved_mapping_id") != proposition.authority.mapping_id
        or adjudication.get("approved_provision_citation") != proposition.authority.provision_citation
        or not proposition.authority.mapping_id
        or not proposition.authority.provision_citation
    ):
        return False
    approved_source_hash = str(adjudication.get("approved_source_sha256") or "").lower()
    current_source_hash = str(proposition.authority.source_sha256 or "").lower()
    if not current_source_hash or approved_source_hash != current_source_hash:
        return False
    effective_from = proposition.temporal.effective_from
    effective_to = proposition.temporal.effective_to_exclusive
    expected_from = effective_from.isoformat() if effective_from else None
    expected_to = effective_to.isoformat() if effective_to else None
    if (
        adjudication.get("approved_effective_from") != expected_from
        or adjudication.get("approved_effective_to_exclusive") != expected_to
        or expected_from is None
    ):
        return False

    def _version_binding(value: Any) -> tuple[str, str, str, str, str] | None:
        if not isinstance(value, Mapping):
            return None
        version_id = str(value.get("version_id") or "")
        source_record_id = str(value.get("source_record_id") or "")
        source_sha256 = str(value.get("source_sha256") or "").lower()
        start = value.get("effective_from")
        end = value.get("effective_to_exclusive")
        start_text = start.isoformat() if isinstance(start, date) else str(start or "")
        end_text = end.isoformat() if isinstance(end, date) else (str(end) if end is not None else "")
        if not version_id or not source_record_id or not re.fullmatch(r"[0-9a-f]{64}", source_sha256) or not start_text:
            return None
        return version_id, source_record_id, source_sha256, start_text, end_text

    current_versions = [_version_binding(item) for item in proposition.temporal_versions]
    approved_versions = adjudication.get("approved_temporal_versions")
    if (
        not current_versions
        or any(item is None for item in current_versions)
        or not isinstance(approved_versions, (list, tuple))
    ):
        return False
    approved_bindings = [_version_binding(item) for item in approved_versions]
    if any(item is None for item in approved_bindings):
        return False
    # The None checks above establish complete five-string version bindings.
    current_complete: list[tuple[str, str, str, str, str]] = [
        item for item in current_versions if item is not None
    ]
    approved_complete: list[tuple[str, str, str, str, str]] = [
        item for item in approved_bindings if item is not None
    ]
    if (
        len(current_complete) != len(current_versions)
        or len(approved_complete) != len(approved_bindings)
        or sorted(current_complete) != sorted(approved_complete)
    ):
        return False

    approved_at_raw = adjudication.get("approved_at")
    raw_expiry = adjudication.get("expires_at")
    if not approved_at_raw or not raw_expiry:
        return False
    try:
        approved_at = datetime.fromisoformat(str(approved_at_raw).replace("Z", "+00:00"))
        expiry = datetime.fromisoformat(str(raw_expiry).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return False
    if approved_at.tzinfo is None or expiry.tzinfo is None:
        return False
    now = datetime.now(UTC)
    return approved_at <= now < expiry

def proposition_authorization_status(
    rule_id: str,
    *,
    qualified_legal_reviewer_ids: frozenset[str] | None = None,
    qualified_counsel_ids: frozenset[str] | None = None,
    proposition_registry: Mapping[str, QualifiedLegalProposition] | None = None,
    require_persisted: bool = False,
) -> dict[str, Any]:
    """Return the shared legal-authority gate consumed by compliance and rescue.

    A qualified Bangladesh legal practitioner may be an internal or external
    reviewer. There is no separate independent-external-counsel sign-off gate.
    `qualified_counsel_ids` remains as a backwards-compatible keyword alias.
    """
    if qualified_legal_reviewer_ids is None:
        qualified_legal_reviewer_ids = qualified_counsel_ids
    registry = (
        proposition_registry
        if proposition_registry is not None
        else QUALIFIED_LEGAL_PROPOSITION_REGISTRY
    )
    proposition = registry.get(rule_id)
    if proposition is None:
        return {
            "status": "MISSING_PROPOSITION",
            "revision": None,
            "authorized": False,
            "reason": "RULE_HAS_NO_CANONICAL_LEGAL_PROPOSITION",
        }
    authority_verified = _authority_is_usable(proposition.authority)
    adjudication = proposition.adjudication
    conditions_resolved = all(
        item.get("status") == "ADJUDICATED" for item in proposition.conditions
    )
    exceptions_resolved = all(
        item.get("status") == "ADJUDICATED" for item in proposition.exceptions
    )
    required_roles_resolved = all(
        any(
            item.evidence_kind == role and item.verification_status == "VERIFIED"
            and item.polarity != "CONTRADICTS"
            for item in proposition.evidence_links
        )
        for role in proposition.required_evidence_roles
    )
    all_stored_evidence = tuple(proposition.evidence_links) + tuple(proposition.contradictory_evidence)
    no_stored_contradictions = not any(
        item.polarity == "CONTRADICTS"
        or item.verification_status == "CONFLICTED"
        for item in all_stored_evidence
    ) and all(item.verification_status == "VERIFIED" for item in all_stored_evidence)
    required_fields_resolved = (
        bool(proposition.proposition_text)
        and authority_verified
        and proposition.applicability.get("mapping_status") == "RESOLVED"
        and conditions_resolved
        and exceptions_resolved
        and proposition.temporal.interval_status == "RESOLVED"
        and adjudication.get("amendment_chain_status") == "COMPLETE"
        and _temporal_versions_are_resolved(proposition.temporal_versions)
        and required_roles_resolved
        and no_stored_contradictions
        and proposition.temporal.effective_from is not None
        and (
            proposition.temporal.effective_to_exclusive is None
            or proposition.temporal.effective_to_exclusive > proposition.temporal.effective_from
        )
        and (proposition.event_date_mapping or {}).get("status") == "RESOLVED"
        and bool((proposition.event_date_mapping or {}).get("selected_fact_key"))
        and (proposition.event_date_mapping or {}).get("selected_fact_key") in proposition.required_fact_keys
        and proposition.dependency_mapping_status == "RESOLVED"
        and proposition.uncertainty_assessment_status == "RESOLVED"
        and proposition.contradiction_assessment_status == "ASSESSED"
        and adjudication.get("status") == "APPROVED"
        and (
            not require_persisted
            or (
                adjudication.get("_runtime_persisted") is True
                and adjudication.get("_runtime_reviewer_qualification_verified") is True
                and adjudication.get("_runtime_source_artifacts_verified") is True
                and adjudication.get("_runtime_latest_revision") is True
                and _persisted_approval_is_current(adjudication, proposition)
            )
        )
        and bool(adjudication.get("reviewer_id"))
        and bool(adjudication.get("rationale"))
        and _qualified_legal_reviewer_adjudication(
            adjudication,
            qualified_legal_reviewer_ids,
            rule_id=proposition.rule_id,
            source_sha256=str(proposition.authority.source_sha256 or ""),
            effective_from=proposition.temporal.effective_from,
            effective_to_exclusive=proposition.temporal.effective_to_exclusive,
            temporal_versions=proposition.temporal_versions,
        )
    )
    authorized = proposition.validation_state == "VALIDATED" and required_fields_resolved
    return {
        "status": "AUTHORIZED" if authorized else proposition.validation_state,
        "revision": proposition.revision,
        "authorized": authorized,
        "reason": (
            "SOURCE_BACKED_PROPOSITION_ADJUDICATED"
            if authorized else "SOURCE_OR_QUALIFICATION_ADJUDICATION_INCOMPLETE"
        ),
        "authority_authentication_status": proposition.authority.authentication_status,
        "dependency_mapping_status": proposition.dependency_mapping_status,
        "uncertainty_assessment_status": proposition.uncertainty_assessment_status,
        "contradiction_assessment_status": proposition.contradiction_assessment_status,
    }


def assess_proposition_application(
    proposition: QualifiedLegalProposition,
    *,
    event_date: date | None = None,
    assessment_date: date | None = None,
    required_fact_states: dict[str, str],
    evidence: tuple[EvidenceLink, ...] = (),
    qualified_legal_reviewer_ids: frozenset[str] | None = None,
    qualified_counsel_ids: frozenset[str] | None = None,
) -> dict[str, Any]:
    """Gate evaluation using the legal event date and a qualified internal/external reviewer.

    No separate external-counsel approval is required. The legacy
    `qualified_counsel_ids` keyword is accepted as an alias.
    """
    if qualified_legal_reviewer_ids is None:
        qualified_legal_reviewer_ids = qualified_counsel_ids
    _ = assessment_date  # Compatibility-only; never substitutes for event_date.
    supplied_states = required_fact_states or {}
    required_keys = set(proposition.required_fact_keys)
    missing_facts = sorted(
        key for key in required_keys if supplied_states.get(key) != "VERIFIED"
    )
    conflicted_facts = {
        key for key, status in supplied_states.items() if status == "CONFLICTED"
    }
    all_evidence = tuple(proposition.evidence_links) + tuple(
        proposition.contradictory_evidence
    ) + tuple(evidence)
    verified_contradictions = [
        item for item in all_evidence
        if item.polarity == "CONTRADICTS" and item.verification_status == "VERIFIED"
    ]
    unverified_contradictions = [
        item for item in all_evidence
        if item.polarity == "CONTRADICTS" and item.verification_status != "VERIFIED"
    ]
    stored_conflicts = [
        item for item in tuple(proposition.contradictory_evidence) + tuple(evidence)
        if item.verification_status == "CONFLICTED"
    ]
    authority_ready = _authority_is_usable(proposition.authority)
    qualifications_ready = _qualified_legal_reviewer_adjudication(
        proposition.adjudication,
        qualified_legal_reviewer_ids,
        rule_id=proposition.rule_id,
        source_sha256=str(proposition.authority.source_sha256 or ""),
        effective_from=proposition.temporal.effective_from,
        effective_to_exclusive=proposition.temporal.effective_to_exclusive,
        temporal_versions=proposition.temporal_versions,
    )
    conditions_ready = all(
        item.get("status") == "ADJUDICATED" for item in proposition.conditions
    )
    exceptions_ready = all(
        item.get("status") == "ADJUDICATED" for item in proposition.exceptions
    )
    interval_ready = bool(
        proposition.temporal.interval_status == "RESOLVED"
        and proposition.temporal.effective_from is not None
        and (
            proposition.temporal.effective_to_exclusive is None
            or proposition.temporal.effective_to_exclusive
            > proposition.temporal.effective_from
        )
    )
    roles_missing = [
        role for role in proposition.required_evidence_roles
        if not any(
            item.evidence_kind == role and item.verification_status == "VERIFIED"
            and item.polarity != "CONTRADICTS"
            for item in all_evidence
        )
    ]
    if (
        proposition.validation_state == "CONFLICTED"
        or conflicted_facts
        or stored_conflicts
        or verified_contradictions
    ):
        state: AssessmentState = "CONFLICTED"
    elif proposition.validation_state != "VALIDATED":
        state = "REVIEW_REQUIRED"
    elif (
        not authority_ready
        or not qualifications_ready
        or proposition.applicability.get("mapping_status") != "RESOLVED"
        or not conditions_ready
        or not exceptions_ready
        or not interval_ready
        or proposition.adjudication.get("amendment_chain_status") != "COMPLETE"
        or proposition.temporal.effective_from is None
        or proposition.dependency_mapping_status != "RESOLVED"
        or proposition.uncertainty_assessment_status != "RESOLVED"
        or proposition.contradiction_assessment_status != "ASSESSED"
        or not proposition.proposition_text
        or not proposition.event_date_mapping
        or proposition.event_date_mapping.get("status") != "RESOLVED"
        or not proposition.event_date_mapping.get("selected_fact_key")
        or not _temporal_versions_are_resolved(proposition.temporal_versions)
        or not proposition.adjudication.get("reviewer_id")
        or not proposition.adjudication.get("rationale")
    ):
        state = "REVIEW_REQUIRED"
    elif event_date is None:
        state = "NOT_EVALUATED"
    elif event_date < proposition.temporal.effective_from or (
        proposition.temporal.effective_to_exclusive
        and event_date >= proposition.temporal.effective_to_exclusive
    ):
        state = "OUT_OF_TEMPORAL_SCOPE"
    elif missing_facts:
        state = "NOT_EVALUATED"
    elif roles_missing or unverified_contradictions:
        state = "REVIEW_REQUIRED"
    elif any(item.verification_status != "VERIFIED" for item in all_evidence):
        state = "REVIEW_REQUIRED"
    else:
        state = "READY_FOR_RULE_EVALUATION"
    return {
        "status": state,
        "legal_compliance_conclusion": None,
        "scoring_release_eligible": False,
        "missing_or_unverified_facts": missing_facts,
        "conflicted_fact_keys": sorted(conflicted_facts),
        "missing_evidence_roles": sorted(roles_missing),
        "contradictory_evidence_count": sum(
            item.polarity == "CONTRADICTS" for item in all_evidence
        ),
        "requires_human_adjudication": state in {"REVIEW_REQUIRED", "CONFLICTED"},
    }


def resolve_temporal_provision_version(
    proposition: QualifiedLegalProposition,
    *,
    event_date: date | None,
    event_date_fact_key: str | None,
    event_date_verification_status: str,
    event_date_source_reference: str | None,
    event_date_source_issuer: str | None,
    event_date_source_date: date | None,
    event_date_fact_id: str | None = None,
    candidate_event_date_fact_keys: tuple[str, ...] = (),
) -> dict[str, Any]:
    """Resolve law in force for a legally relevant event without guessing.

    Unauthenticated source claims and unadjudicated interval boundaries remain
    unresolved. They are never used to reject a competing version.
    """
    versions = [_plain_json_value(item) for item in proposition.temporal_versions]
    unresolved: list[str] = []
    event_date_provenance_complete = bool(
        event_date is not None
        and event_date_fact_key
        and event_date_verification_status == "VERIFIED"
        and event_date_source_reference
        and event_date_source_issuer
        and event_date_source_date is not None
    )
    if event_date is None or not event_date_fact_key:
        unresolved.append("LEGAL_EVENT_DATE_NOT_IDENTIFIED")
    if candidate_event_date_fact_keys and not event_date_fact_key:
        unresolved.append("EVENT_DATE_FACT_KEY_MAPPING_NOT_ADJUDICATED")
    if event_date_verification_status != "VERIFIED":
        unresolved.append("LEGAL_EVENT_DATE_NOT_VERIFIED")
    if not event_date_source_reference or not event_date_source_issuer or event_date_source_date is None:
        unresolved.append("LEGAL_EVENT_DATE_PROVENANCE_INCOMPLETE")

    # The persisted, independently adjudicated proposition is the runtime
    # authority. The in-process source catalogue is a candidate register and
    # must not veto or silently replace a newer persisted revision.
    amendment_complete = (
        proposition.adjudication.get("amendment_chain_status") == "COMPLETE"
    )
    operative_interval_resolved = (
        proposition.temporal.interval_status == "RESOLVED"
    )
    if not amendment_complete:
        unresolved.append("AMENDMENT_CHAIN_NOT_PROVEN_COMPLETE")
    if not operative_interval_resolved:
        unresolved.append("RULE_OPERATIVE_INTERVAL_NOT_ADJUDICATED")
    if not versions:
        unresolved.append("NO_CANDIDATE_PROVISION_VERSIONS")
    if proposition.validation_state == "CONFLICTED":
        unresolved.append("PROPOSITION_OR_AUTHORITY_CONFLICTED")

    selected: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    candidate_records: list[dict[str, Any]] = []

    for version in versions:
        record = _plain_json_value(version)
        legal_status = str(version.get("legal_effect_status") or "")
        auth_status = str(version.get("source_authentication_status") or "")
        source_uri = urlparse(str(version.get("official_uri") or ""))
        source_digest = str(version.get("source_sha256") or "")
        source_authenticated = bool(
            (
                auth_status in {"VERIFIED_PRIMARY_SOURCE", "AUTHENTICATED"}
                or auth_status.startswith("AUTHENTICATED")
            )
            and source_uri.scheme in {"http", "https"}
            and source_uri.netloc
            and re.fullmatch(r"[0-9a-fA-F]{64}", source_digest)
        )
        record["event_date_test"] = "NOT_RUN"
        record["selection_status"] = "UNRESOLVED"

        # A verified no-effect instrument is recorded but is never selected as
        # the operative provision. It cannot displace the prior applicable text.
        if source_authenticated and legal_status == "CONFIRMED_NO_EFFECT":
            record["selection_status"] = "REJECTED"
            record["rejection_reason"] = "AUTHENTICATED_INSTRUMENT_CONFIRMED_NO_EFFECT"
            rejected.append(record)
            continue

        if not source_authenticated:
            unresolved.append(
                f"ORIGINAL_AUTHORITY_NOT_AUTHENTICATED:{version.get('version_id')}"
            )
            candidate_records.append(record)
            continue

        if legal_status not in {"CONFIRMED_APPLIES", "CONFIRMED_REPEALED"}:
            unresolved.append(
                f"AMENDMENT_OR_REPEAL_EFFECT_UNRESOLVED:{version.get('version_id')}"
            )
            candidate_records.append(record)
            continue
        if (
            legal_status == "CONFIRMED_REPEALED"
            and not version.get("effective_to_exclusive")
        ):
            unresolved.append(
                f"REPEAL_EFFECT_BOUNDARY_UNRESOLVED:{version.get('version_id')}"
            )
            candidate_records.append(record)
            continue

        if version.get("transitional_status") != "RESOLVED":
            unresolved.append(
                f"TRANSITIONAL_RULE_UNRESOLVED:{version.get('version_id')}"
            )
            candidate_records.append(record)
            continue

        # Claimed dates cannot reject or select a version unless the entire
        # rule interval and amendment chain have been legally adjudicated.
        if not amendment_complete or not operative_interval_resolved:
            candidate_records.append(record)
            continue

        start_raw = version.get("effective_from")
        end_raw = version.get("effective_to_exclusive")
        try:
            start = date.fromisoformat(start_raw) if isinstance(start_raw, str) and start_raw else None
            end = date.fromisoformat(end_raw) if isinstance(end_raw, str) and end_raw else None
        except ValueError:
            start = None
            end = None
            unresolved.append(
                f"INVALID_ADJUDICATED_INTERVAL_BOUNDARY:{version.get('version_id')}"
            )

        if start is None:
            unresolved.append(
                f"COMMENCEMENT_OR_EFFECTIVE_FROM_UNRESOLVED:{version.get('version_id')}"
            )
            candidate_records.append(record)
            continue
        if end is not None and end <= start:
            unresolved.append(
                f"INVALID_ADJUDICATED_INTERVAL_ORDER:{version.get('version_id')}"
            )
            candidate_records.append(record)
            continue

        # Even authenticated boundaries are not applied to an unverified
        # company event date.
        if not event_date_provenance_complete or event_date is None:
            candidate_records.append(record)
            continue

        if event_date < start:
            record["event_date_test"] = "BEFORE_EFFECTIVE_INTERVAL"
            record["selection_status"] = "REJECTED"
            record["rejection_reason"] = "EVENT_PRECEDES_EFFECTIVE_FROM"
            rejected.append(record)
        elif end is not None and event_date >= end:
            record["event_date_test"] = "AFTER_EFFECTIVE_INTERVAL"
            record["selection_status"] = "REJECTED"
            record["rejection_reason"] = "EVENT_ON_OR_AFTER_EXCLUSIVE_END"
            rejected.append(record)
        else:
            record["event_date_test"] = "WITHIN_ADJUDICATED_INTERVAL"
            record["selection_status"] = "CANDIDATE_NOT_SELECTED"
            candidate_records.append(record)

    status = "CONFLICTED" if proposition.validation_state == "CONFLICTED" else "REVIEW_REQUIRED"
    if not unresolved and len(candidate_records) == 1:
        selected = [dict(candidate_records[0], selection_status="SELECTED")]
        status = "SELECTED"
        candidate_records = []
    elif not unresolved and len(candidate_records) > 1:
        unresolved.append("MULTIPLE_PROVISION_VERSIONS_OVERLAP_EVENT_DATE")
    elif not unresolved and not candidate_records:
        status = "OUT_OF_TEMPORAL_SCOPE"

    return {
        "status": status,
        "rule_id": proposition.rule_id,
        "event_date": event_date.isoformat() if event_date else None,
        "event_date_fact_key": event_date_fact_key,
        "event_date_fact_id": event_date_fact_id,
        "candidate_event_date_fact_keys": list(candidate_event_date_fact_keys),
        "event_date_verification_status": event_date_verification_status,
        "event_date_provenance": {
            "source_reference": event_date_source_reference,
            "source_issuer": event_date_source_issuer,
            "source_date": event_date_source_date.isoformat() if event_date_source_date else None,
        },
        "candidate_provision_versions": versions,
        "selected_versions": selected,
        "rejected_versions": rejected,
        "unresolved_candidate_versions": candidate_records,
        "unresolved_temporal_issues": sorted(set(unresolved)),
        "selection_basis": "EVENT_DATE_WITH_AUTHENTICATED_COMMENCEMENT_TRANSITION_AMENDMENT_REPEAL_AND_INTERVAL_CHECKS",
        "scoring_release_eligible": False,
    }


def temporal_resolution_for_company_evaluation(
    proposition: QualifiedLegalProposition,
    company: Any,
) -> dict[str, Any]:
    """Attach a conservative event-date resolution trace to each rule evaluation."""
    mapping = proposition.event_date_mapping or {}
    candidate_keys = tuple(str(key) for key in mapping.get("candidate_fact_keys", []))
    context_map = getattr(company, "verified_fact_context", {}) or {}
    observed: list[dict[str, Any]] = []
    # A known company-profile event date is recorded as an observation candidate only;
    # this does not adjudicate the rule-to-fact mapping or select the date.
    if proposition.rule_id == "AGM-001" and "last_agm_date" not in candidate_keys:
        candidate_keys = (*candidate_keys, "last_agm_date")
    for key in candidate_keys:
        value = getattr(company, key, None)
        if value is None:
            continue
        context = context_map.get(key) or {}
        source_date = context.get("source_date")
        observed.append({
            "fact_key": key,
            "fact_id": context.get("fact_id"),
            "value": value.isoformat() if hasattr(value, "isoformat") else str(value),
            "verification_status": context.get("verification_status", "UNVERIFIED"),
            "source_reference": context.get("source_reference"),
            "source_issuer": context.get("source_issuer"),
            "source_date": (
                source_date.isoformat() if isinstance(source_date, date) else source_date
            ),
        })
    selected_key = (
        mapping.get("selected_fact_key")
        if mapping.get("status") == "RESOLVED" and mapping.get("selected_fact_key")
        else None
    )
    selected = next((item for item in observed if item["fact_key"] == selected_key), None)
    event_date_value = getattr(company, selected_key, None) if selected_key else None
    if isinstance(event_date_value, str):
        try:
            event_date_value = date.fromisoformat(event_date_value)
        except ValueError:
            event_date_value = None
    result = resolve_temporal_provision_version(
        proposition,
        event_date=event_date_value if isinstance(event_date_value, date) else None,
        event_date_fact_key=selected_key,
        event_date_verification_status=selected.get("verification_status", "UNVERIFIED") if selected else "UNVERIFIED",
        event_date_source_reference=selected.get("source_reference") if selected else None,
        event_date_source_issuer=selected.get("source_issuer") if selected else None,
        event_date_fact_id=selected.get("fact_id") if selected else None,
        event_date_source_date=(
            date.fromisoformat(selected["source_date"])
            if selected and isinstance(selected.get("source_date"), str)
            else selected.get("source_date") if selected else None
        ),
        candidate_event_date_fact_keys=candidate_keys,
    )
    result["event_date_mapping_status"] = mapping.get("status", "NOT_ADJUDICATED")
    result["observed_candidate_event_date_facts"] = observed
    return result
