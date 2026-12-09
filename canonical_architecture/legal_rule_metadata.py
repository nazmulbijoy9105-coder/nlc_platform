"""Structured legal-source and information-input metadata for the 85-rule NLC catalogue.

This module deliberately separates:
* the candidate citation already recorded in the canonical rule registry;
* authenticated legal-source metadata (which must be populated from official sources);
* structured information supplied by the company (no document upload dependency);
* rule/evaluator readiness and legal approval.

It is an information-contract layer, not a source of new legal conclusions. Missing
source dates, official URLs, provision text, or verified legal status remain explicit.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
from typing import Any, Literal

from canonical_architecture.applicability_model import APPLICABILITY_REGISTRY
from canonical_architecture.evidence_model import EVIDENCE_REGISTRY
from canonical_architecture.statutory_rules import (
    STATUTORY_RULE_REGISTRY,
)

EXPECTED_RULE_COUNT = 85
METADATA_SCHEMA_VERSION = "1.0.0"
METADATA_SPECIFICATION = "docs/legal/85_RULE_INFORMATION_INPUT_METADATA_SPEC.md"

SourceStatus = Literal["UNVERIFIED_CANDIDATE", "VERIFIED_PRIMARY_SOURCE", "CONFLICTED", "MISSING"]
InputKind = Literal["FACT", "PROVENANCE_REFERENCE", "EVIDENCE_STATUS"]
InputValueType = Literal["STRUCTURED_VALUE"]


@dataclass(frozen=True)
class LegalSourceMetadata:
    """A source identity and citation; nullable fields are never guessed."""
    jurisdiction: str
    instrument_title: str
    candidate_citation: str
    issuing_authority: str | None
    official_source_uri: str | None = None
    official_gazette_reference: str | None = None
    publication_date: date | None = None
    commencement_date: date | None = None
    effective_from: date | None = None
    effective_to: date | None = None
    source_text_sha256: str | None = None
    source_status: SourceStatus = "UNVERIFIED_CANDIDATE"
    source_notes: str = (
        "Candidate citation copied from the canonical registry; official source "
        "identity, text and temporal effect require verification."
    )


@dataclass(frozen=True)
class InformationInput:
    """One company-entered information field; never requires a file attachment."""
    key: str
    label: str
    kind: InputKind
    value_type: InputValueType
    required_for_assessment: bool
    collection_prompt: str
    validation_contract: str
    temporal_basis: str
    provenance_required: bool
    provenance_fields: tuple[str, ...]
    source_mapping_status: str


@dataclass(frozen=True)
class RuleLegalMetadata:
    schema_version: str
    rule_id: str
    legal_domain: str
    legal_requirement: str
    legal_source: LegalSourceMetadata
    applicability_company_classes: tuple[str, ...]
    applicability_conditions: tuple[str, ...]
    exception_conditions: tuple[str, ...]
    information_inputs: tuple[InformationInput, ...]
    legacy_evidence_categories: tuple[str, ...]
    evaluator_mapping_status: str
    legal_validation_status: str
    scoring_release_eligible: bool
    file_upload_required: bool = False


def _unique(values: list[str] | tuple[str, ...]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(value.strip() for value in values if isinstance(value, str) and value.strip()))


def _input_for(key: str, *, required: bool, rule_id: str, notes: str) -> InformationInput:
    normalized = key.strip()
    is_reference = normalized.lower().endswith(("_evidence_ref", "_reference", "_ref"))
    is_status = any(token in normalized.lower() for token in ("verified", "filed", "obtained", "maintained", "held"))
    kind: InputKind = "PROVENANCE_REFERENCE" if is_reference else ("EVIDENCE_STATUS" if is_status else "FACT")
    return InformationInput(
        key=normalized,
        label=normalized.replace("_", " ").strip().capitalize(),
        kind=kind,
        value_type="STRUCTURED_VALUE",
        required_for_assessment=required,
        collection_prompt=(
            f"Provide the {normalized.replace('_', ' ')} information for {rule_id}. "
            "Enter the value/status and applicable date; do not upload a document."
        ),
        validation_contract=(
            "Require a non-empty, correctly typed structured value; reject ambiguous "
            "or contradictory values; retain UNKNOWN when not supplied."
        ),
        temporal_basis="EVENT_DATE_OR_ASSESSMENT_DATE_TO_BE_RULE_DEFINED",
        provenance_required=True,
        provenance_fields=("source_type", "source_reference", "source_date", "verified_by", "verified_at"),
        source_mapping_status="DERIVED_FROM_EXISTING_RULE_OR_APPLICABILITY_DECLARATION",
    )


def build_legal_rule_metadata_registry() -> dict[str, RuleLegalMetadata]:
    """Build the 85 structured information contracts from existing canonical registries.

    The builder does not promote candidate legal citations to verified authority,
    infer effective dates, or infer an evaluator where the runtime registry has
    not established one.
    """
    result: dict[str, RuleLegalMetadata] = {}
    for rule_id, rule in STATUTORY_RULE_REGISTRY.items():
        applicability = APPLICABILITY_REGISTRY.get(rule_id)
        evidence_mapping = EVIDENCE_REGISTRY.get(rule_id)

        conditions = _unique(list(applicability.conditions)) if applicability else ()
        exceptions = _unique(list(applicability.exceptions)) if applicability else ()
        company_classes = _unique(list(applicability.applies_to)) if applicability else ()
        legacy_categories = _unique(list(rule.evidence_required))
        if evidence_mapping:
            legacy_categories = _unique(
                list(legacy_categories)
                + list(evidence_mapping.primary_evidence)
                + list(evidence_mapping.non_compliance_evidence)
            )

        # Existing registry facts are retained as user-entered values. Evidence
        # reference fields are provenance strings, not uploaded-file requirements.
        keys = _unique(
            list(conditions)
            + list(exceptions)
            + list(legacy_categories)
        )
        inputs = tuple(
            _input_for(
                key,
                required=(key in conditions or key in rule.evidence_required),
                rule_id=rule_id,
                notes=applicability.notes if applicability else "",
            )
            for key in keys
        )

        law = str(rule.law).strip()
        provision = str(rule.provision).strip()
        candidate_citation = provision or law
        instrument_title = law.split(",")[0].strip() if law else "UNRESOLVED LEGAL INSTRUMENT"
        # A registry verification flag alone is not proof that this metadata
        # contains an authenticated primary source. Until an official URI,
        # source digest and effective-date record are populated, keep the
        # source status explicitly unverified.
        source_status: SourceStatus = "UNVERIFIED_CANDIDATE"
        source = LegalSourceMetadata(
            jurisdiction="Bangladesh",
            instrument_title=instrument_title,
            candidate_citation=candidate_citation,
            issuing_authority=str(rule.authority).strip() or None,
            source_status=source_status,
        )
        result[rule_id] = RuleLegalMetadata(
            schema_version=METADATA_SCHEMA_VERSION,
            rule_id=rule_id,
            legal_domain=str(rule.legal_domain),
            legal_requirement=str(rule.requirement),
            legal_source=source,
            applicability_company_classes=company_classes,
            applicability_conditions=conditions,
            exception_conditions=exceptions,
            information_inputs=inputs,
            legacy_evidence_categories=legacy_categories,
            evaluator_mapping_status=(
                "DECLARED_APPLICABILITY_AND_EVIDENCE_MAPPING_PRESENT"
                if applicability is not None and evidence_mapping is not None
                else "MAPPING_GAP_REQUIRES_RULE_SPECIFIC_IMPLEMENTATION"
            ),
            legal_validation_status="UNVERIFIED_CANDIDATE_REQUIRES_SOURCE_VALIDATION",
            scoring_release_eligible=False,
            file_upload_required=False,
        )

    if len(result) != EXPECTED_RULE_COUNT:
        raise RuntimeError(
            f"Expected exactly {EXPECTED_RULE_COUNT} canonical rules; found {len(result)}"
        )
    if set(result) != set(STATUTORY_RULE_REGISTRY):
        raise RuntimeError("Legal metadata registry does not match canonical rule IDs")
    return result


LEGAL_RULE_METADATA_REGISTRY = build_legal_rule_metadata_registry()


def serialize_rule_metadata(rule_id: str) -> dict[str, Any]:
    """Return JSON-compatible metadata for an exact canonical rule ID."""
    metadata = LEGAL_RULE_METADATA_REGISTRY[rule_id]
    return asdict(metadata)


def validate_information_submission(rule_id: str, supplied: dict[str, Any]) -> dict[str, Any]:
    """Validate required structured fields without accepting or requiring files.

    This is a presence/type-neutral contract gate. Rule-specific semantic and
    temporal validators remain the evaluator's responsibility. Missing inputs
    produce NOT_EVALUATED; they never become compliance.
    """
    metadata = LEGAL_RULE_METADATA_REGISTRY[rule_id]
    missing = [
        item.key for item in metadata.information_inputs
        if item.required_for_assessment and (
            item.key not in supplied or supplied[item.key] is None or supplied[item.key] == ""
        )
    ]
    return {
        "rule_id": rule_id,
        "status": "NOT_EVALUATED" if missing else "INPUTS_PRESENT_PENDING_RULE_VALIDATION",
        "missing_required_inputs": missing,
        "file_upload_required": False,
        "scoring_release_eligible": False,
    }
