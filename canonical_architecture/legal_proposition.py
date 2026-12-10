"""Versioned, qualified legal propositions with fail-closed adjudication.

This layer deliberately distinguishes candidate source metadata from an
adjudicated legal proposition. It preserves qualifications as structured data
and never derives a definitive legal result from missing or contradictory
authority/facts.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Literal

from canonical_architecture.legal_rule_metadata import (
    EXPECTED_RULE_COUNT,
    LEGAL_RULE_METADATA_REGISTRY,
    RuleLegalMetadata,
)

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
    uncertainty = ({
        "issue": "RULE_LEVEL_INTERPRETATION_NOT_ADJUDICATED",
        "status": "OPEN",
        "rationale": "No approved rule-specific interpretive determination is recorded.",
    },)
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
        contradictory_evidence=(),
        contradiction_assessment_status="NOT_ASSESSED",
        adjudication={
            "status": "PENDING",
            "reviewer_id": None,
            "reviewed_at": None,
            "rationale": None,
            "approved_authority_refs": [],
        },
        scoring_release_eligible=False,
    )


def build_qualified_proposition_registry() -> dict[str, QualifiedLegalProposition]:
    registry = {
        rule_id: proposition_from_metadata(metadata)
        for rule_id, metadata in LEGAL_RULE_METADATA_REGISTRY.items()
    }
    if len(registry) != EXPECTED_RULE_COUNT:
        raise RuntimeError("Qualified legal proposition registry must contain exactly 85 canonical rules")
    if any(item.validation_state != "CANDIDATE" or item.scoring_release_eligible for item in registry.values()):
        raise RuntimeError("Candidate registry must not imply legal validation or scoring release")
    return registry


QUALIFIED_LEGAL_PROPOSITION_REGISTRY = build_qualified_proposition_registry()


def proposition_authorization_status(rule_id: str) -> dict[str, Any]:
    """Return the shared legal-authority gate consumed by compliance and rescue."""
    proposition = QUALIFIED_LEGAL_PROPOSITION_REGISTRY.get(rule_id)
    if proposition is None:
        return {
            "status": "MISSING_PROPOSITION",
            "revision": None,
            "authorized": False,
            "reason": "RULE_HAS_NO_CANONICAL_LEGAL_PROPOSITION",
        }
    authority_verified = (
        proposition.authority.authentication_status == "VERIFIED_PRIMARY_SOURCE"
        and bool(proposition.authority.official_uri)
        and bool(proposition.authority.source_sha256)
        and len(proposition.authority.source_sha256 or "") == 64
    )
    adjudication = proposition.adjudication
    conditions_resolved = all(
        item.get("status") == "ADJUDICATED" for item in proposition.conditions
    )
    exceptions_resolved = all(
        item.get("status") == "ADJUDICATED" for item in proposition.exceptions
    )
    required_fields_resolved = (
        bool(proposition.proposition_text)
        and authority_verified
        and proposition.applicability.get("mapping_status") == "RESOLVED"
        and conditions_resolved
        and exceptions_resolved
        and proposition.temporal.interval_status == "RESOLVED"
        and proposition.dependency_mapping_status == "RESOLVED"
        and proposition.uncertainty_assessment_status == "RESOLVED"
        and proposition.contradiction_assessment_status == "ASSESSED"
        and adjudication.get("status") == "APPROVED"
        and bool(adjudication.get("reviewer_id"))
        and bool(adjudication.get("rationale"))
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
    assessment_date: date | None,
    required_fact_states: dict[str, str],
    evidence: tuple[EvidenceLink, ...] = (),
) -> dict[str, Any]:
    """Gate rule evaluation; this function does not itself decide compliance."""
    if proposition.validation_state == "CONFLICTED" or any(
        item.verification_status == "CONFLICTED" for item in evidence
    ):
        state: AssessmentState = "CONFLICTED"
    elif proposition.validation_state != "VALIDATED":
        state = "REVIEW_REQUIRED"
    elif proposition.temporal.interval_status != "RESOLVED" or assessment_date is None:
        state = "NOT_EVALUATED"
    elif proposition.temporal.effective_from and assessment_date < proposition.temporal.effective_from:
        state = "OUT_OF_TEMPORAL_SCOPE"
    elif proposition.temporal.effective_to_exclusive and assessment_date >= proposition.temporal.effective_to_exclusive:
        state = "OUT_OF_TEMPORAL_SCOPE"
    elif proposition.dependency_mapping_status != "RESOLVED":
        state = "REVIEW_REQUIRED"
    elif proposition.uncertainty_assessment_status != "RESOLVED":
        state = "REVIEW_REQUIRED"
    elif proposition.contradiction_assessment_status != "ASSESSED":
        state = "REVIEW_REQUIRED"
    elif not proposition.proposition_text or not proposition.adjudication.get("reviewer_id") or not proposition.adjudication.get("rationale"):
        state = "REVIEW_REQUIRED"
    elif any(status != "VERIFIED" for status in required_fact_states.values()):
        state = "NOT_EVALUATED"
    elif any(item.verification_status != "VERIFIED" for item in evidence):
        state = "NOT_EVALUATED"
    else:
        state = "READY_FOR_RULE_EVALUATION"
    return {
        "status": state,
        "legal_compliance_conclusion": None,
        "scoring_release_eligible": False,
        "missing_or_unverified_facts": sorted(
            key for key, status in required_fact_states.items() if status != "VERIFIED"
        ),
        "contradictory_evidence_count": sum(
            item.polarity == "CONTRADICTS" for item in evidence
        ),
        "requires_human_adjudication": state in {"REVIEW_REQUIRED", "CONFLICTED"},
    }
