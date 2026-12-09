"""Fail-closed legal-accountability decision contract (M27.1).

This module is deliberately pure and is not wired into production scoring.
It provides a deterministic shadow-mode contract for dependency assessment,
legal/technical validation, evidence, interpretation, audit transitions and
correction impact. Database persistence and API integration require a later
migration and independent review.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from enum import Enum
from typing import Iterable


class DependencyAssessment(str, Enum):
    NOT_ASSESSED = "NOT_ASSESSED"
    ASSESSED_INCOMPLETE = "ASSESSED_INCOMPLETE"
    ASSESSED_COMPLETE = "ASSESSED_COMPLETE"


class DependencyState(str, Enum):
    RESOLVED = "RESOLVED"
    UNRESOLVED = "UNRESOLVED"
    MISSING = "MISSING"
    DISPUTED = "DISPUTED"


class EvidenceState(str, Enum):
    ESTABLISHED = "ESTABLISHED"
    ASSERTED = "ASSERTED"
    DISPUTED = "DISPUTED"
    MISSING = "MISSING"
    CONTRADICTED = "CONTRADICTED"


class SourceAuthentication(str, Enum):
    AUTHENTICATED = "AUTHENTICATED"
    UNAUTHENTICATED = "UNAUTHENTICATED"
    CONFLICTING = "CONFLICTING"
    UNAVAILABLE = "UNAVAILABLE"


class LegalValidation(str, Enum):
    AUTHORISED = "AUTHORISED"
    PENDING = "PENDING"
    DISPUTED = "DISPUTED"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"


class TechnicalValidation(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    NOT_TESTED = "NOT_TESTED"


class InterpretationState(str, Enum):
    APPROVED = "APPROVED"
    DISPUTED = "DISPUTED"
    UNDER_REVIEW = "UNDER_REVIEW"
    REJECTED = "REJECTED"


class OutputStatus(str, Enum):
    DEFINITIVE = "DEFINITIVE"
    CONDITIONAL = "CONDITIONAL"
    WITHHELD = "WITHHELD"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"


class CandidateDisposition(str, Enum):
    INCLUDED_MATERIAL = "INCLUDED_MATERIAL"
    INCLUDED_NON_MATERIAL = "INCLUDED_NON_MATERIAL"
    EXCLUDED_OUT_OF_SCOPE = "EXCLUDED_OUT_OF_SCOPE"
    UNRESOLVED = "UNRESOLVED"
    SOURCE_UNAVAILABLE = "SOURCE_UNAVAILABLE"
    CONFLICTING_SOURCE = "CONFLICTING_SOURCE"


class CoverageConclusion(str, Enum):
    CANDIDATES_IDENTIFIED = "CANDIDATES_IDENTIFIED"
    ZERO_MATERIAL_DEPENDENCIES = "ZERO_MATERIAL_DEPENDENCIES"


class SourceDisposition(str, Enum):
    INCLUDED = "INCLUDED"
    EXCLUDED_OUT_OF_SCOPE = "EXCLUDED_OUT_OF_SCOPE"
    UNAVAILABLE = "UNAVAILABLE"
    CONFLICTING = "CONFLICTING"


class ConflictDisclosure(str, Enum):
    DISCLOSED_NONE = "DISCLOSED_NONE"
    DISCLOSED_MANAGED = "DISCLOSED_MANAGED"
    UNDISCLOSED = "UNDISCLOSED"
    UNRESOLVED = "UNRESOLVED"


@dataclass(frozen=True)
class BoundedScope:
    scope_id: str
    version: str
    jurisdiction: str
    legal_domain: str
    entity_class: str
    triggering_event: str
    output_type: str
    evaluation_from: date
    evaluation_to: date
    source_cutoff: date
    factual_assumptions: tuple[str, ...] = ()
    explicit_exclusions: tuple[str, ...] = ()

    def valid_for(self, evaluated_on: date) -> bool:
        return bool(
            self.scope_id.strip()
            and self.version.strip()
            and self.jurisdiction.strip()
            and self.legal_domain.strip()
            and self.entity_class.strip()
            and self.triggering_event.strip()
            and self.output_type.strip()
            and self.evaluation_from <= evaluated_on <= self.evaluation_to
            and self.source_cutoff >= evaluated_on
            and all(item.strip() for item in self.factual_assumptions)
            and all(item.strip() for item in self.explicit_exclusions)
        )


@dataclass(frozen=True)
class CandidateDispositionRecord:
    candidate_id: str
    disposition: CandidateDisposition
    rationale: str = ""

    def valid(self) -> bool:
        return bool(
            self.candidate_id.strip()
            and self.rationale.strip()
            and isinstance(self.disposition, CandidateDisposition)
            and self.disposition not in {
                CandidateDisposition.UNRESOLVED,
                CandidateDisposition.SOURCE_UNAVAILABLE,
                CandidateDisposition.CONFLICTING_SOURCE,
            }
        )


@dataclass(frozen=True)
class SourceDispositionRecord:
    source_id: str
    disposition: SourceDisposition
    rationale: str

    def valid(self) -> bool:
        return bool(
            self.source_id.strip()
            and self.rationale.strip()
            and isinstance(self.disposition, SourceDisposition)
            and self.disposition not in {
                SourceDisposition.UNAVAILABLE,
                SourceDisposition.CONFLICTING,
            }
        )


@dataclass(frozen=True)
class SourceCoverageEvidence:
    scope_id: str
    scope_version: str
    coverage_reference: str
    coverage_hash: str
    source_classes_searched: tuple[str, ...]
    repositories_searched: tuple[str, ...]
    source_dispositions: tuple[SourceDispositionRecord, ...]
    retrieval_protocol: str
    source_cutoff: date
    discovered_candidate_ids: tuple[str, ...]
    dispositions: tuple[CandidateDispositionRecord, ...]
    amendment_history_checked: bool
    commencement_checked: bool
    repeal_transitional_checked: bool
    coverage_artifact_digest_verified: bool
    conclusion: CoverageConclusion
    zero_dependency_rationale: str = ""
    unresolved_material_sources: tuple[str, ...] = ()
    unresolved_conflicts: tuple[str, ...] = ()

    def valid(
        self,
        scope: BoundedScope,
        expected_candidate_ids: tuple[str, ...],
    ) -> bool:
        digest_valid = (
            len(self.coverage_hash) == 64
            and all(char in "0123456789abcdef" for char in self.coverage_hash)
        )
        candidate_ids = self.discovered_candidate_ids
        source_ids = tuple(item.source_id for item in self.source_dispositions)
        disposition_ids = tuple(item.candidate_id for item in self.dispositions)
        zero_case_valid = bool(
            candidate_ids
            or (
                self.conclusion is CoverageConclusion.ZERO_MATERIAL_DEPENDENCIES
                and self.zero_dependency_rationale.strip()
            )
        )
        return bool(
            self.scope_id == scope.scope_id
            and self.scope_version == scope.version
            and isinstance(self.conclusion, CoverageConclusion)
            and self.source_cutoff == scope.source_cutoff
            and self.coverage_reference.strip()
            and digest_valid
            and self.coverage_artifact_digest_verified is True
            and self.source_classes_searched
            and all(item.strip() for item in self.source_classes_searched)
            and self.repositories_searched
            and all(item.strip() for item in self.repositories_searched)
            and source_ids
            and len(source_ids) == len(set(source_ids))
            and all(item.valid() for item in self.source_dispositions)
            and any(
                item.disposition is SourceDisposition.INCLUDED
                for item in self.source_dispositions
            )
            and self.retrieval_protocol.strip()
            and len(candidate_ids) == len(set(candidate_ids))
            and set(candidate_ids) == set(expected_candidate_ids)
            and len(disposition_ids) == len(set(disposition_ids))
            and set(disposition_ids) == set(candidate_ids)
            and all(item.valid() for item in self.dispositions)
            and self.amendment_history_checked is True
            and self.commencement_checked is True
            and self.repeal_transitional_checked is True
            and not self.unresolved_material_sources
            and not self.unresolved_conflicts
            and zero_case_valid
            and (
                self.conclusion is not CoverageConclusion.ZERO_MATERIAL_DEPENDENCIES
                or not candidate_ids
            )
        )


@dataclass(frozen=True)
class ReviewProvenance:
    reviewer_id: str
    reviewed_at: datetime
    review_method: str
    evidence_reference: str
    authority_scope: str = ""
    authorization_reference: str = ""
    reviewed_inventory_hash: str = ""
    reviewed_scope_version: str = ""
    reviewed_coverage_hash: str = ""
    competence_reference: str = ""
    independence_confirmed: bool = False
    conflict_disclosure: ConflictDisclosure = ConflictDisclosure.UNDISCLOSED

    def valid(
        self,
        required_scope: str | None = None,
        required_inventory_hash: str | None = None,
        required_reviewer_id: str | None = None,
        required_authorization_reference: str | None = None,
        required_scope_version: str | None = None,
        required_coverage_hash: str | None = None,
    ) -> bool:
        hash_valid = (
            len(self.reviewed_inventory_hash) == 64
            and all(char in "0123456789abcdef" for char in self.reviewed_inventory_hash)
        )
        return bool(
            self.reviewer_id.strip()
            and self.review_method.strip()
            and self.evidence_reference.strip()
            and self.authority_scope.strip()
            and self.authorization_reference.strip()
            and self.competence_reference.strip()
            and self.independence_confirmed is True
            and self.conflict_disclosure in {
                ConflictDisclosure.DISCLOSED_NONE,
                ConflictDisclosure.DISCLOSED_MANAGED,
            }
            and hash_valid
            and (required_scope is None or self.authority_scope == required_scope)
            and (
                required_inventory_hash is None
                or self.reviewed_inventory_hash == required_inventory_hash
            )
            and (required_reviewer_id is None or self.reviewer_id == required_reviewer_id)
            and (
                required_authorization_reference is None
                or self.authorization_reference == required_authorization_reference
            )
            and (
                required_scope_version is None
                or self.reviewed_scope_version == required_scope_version
            )
            and (
                required_coverage_hash is None
                or self.reviewed_coverage_hash == required_coverage_hash
            )
            and self.reviewed_at.tzinfo is not None
        )


@dataclass(frozen=True)
class Interpretation:
    interpretation_id: str
    state: InterpretationState
    authority_scope: str
    rationale_reference: str


@dataclass(frozen=True)
class Dependency:
    dependency_id: str
    material: bool
    state: DependencyState
    evidence_state: EvidenceState
    source_authentication: SourceAuthentication
    effective_from: date
    effective_to: date | None = None
    source_version_id: str = ""
    legal_revision_id: str = ""
    source_hash: str = ""

    def applies_on(self, evaluated_on: date) -> bool:
        return self.effective_from <= evaluated_on and (
            self.effective_to is None or evaluated_on < self.effective_to
        )


@dataclass(frozen=True)
class DependencyInventory:
    """Scope-bound inventory attestation; IDs must reconcile exactly.

    universe_reference points to the controlled dependency-universe artifact.
    universe_hash is the claimed SHA-256 digest bound to the review attestation.
    This pure contract validates its shape and binding only; a persistence or
    ingestion layer must set artifact_digest_verified only after recomputing
    the digest from retrieved bytes, and reviewer_authority_verified only
    after authenticating the reviewer's credential and scope. This pure
    contract does not perform either verification itself.
    """
    scope_id: str
    inventory_version: str
    universe_reference: str
    universe_hash: str
    candidate_dependency_ids: tuple[str, ...]
    reviewed_dependency_ids: tuple[str, ...]
    artifact_digest_verified: bool = False
    reviewer_authority_verified: bool = False
    # Trusted-ingestion outputs: populate only from parsed artifact bytes and
    # the authenticated reviewer record, never from caller/request payloads.
    artifact_dependency_ids: tuple[str, ...] = ()
    verified_reviewer_id: str = ""
    verified_authorization_reference: str = ""
    scope_version: str = ""
    source_coverage: SourceCoverageEvidence | None = None

    def valid(self, scope: BoundedScope | None = None) -> bool:
        digest_valid = (
            len(self.universe_hash) == 64
            and all(char in "0123456789abcdef" for char in self.universe_hash)
        )
        candidates = self.candidate_dependency_ids
        reviewed = self.reviewed_dependency_ids
        return bool(
            self.scope_id.strip()
            and self.inventory_version.strip()
            and self.universe_reference.strip()
            and self.scope_version.strip()
            and scope is not None
            and scope.scope_id == self.scope_id
            and scope.version == self.scope_version
            and scope.valid_for(scope.evaluation_from)
            and self.source_coverage is not None
            and self.source_coverage.valid(scope, candidates)
            and self.artifact_digest_verified is True
            and self.reviewer_authority_verified is True
            and bool(self.verified_reviewer_id.strip())
            and bool(self.verified_authorization_reference.strip())
            and digest_valid
            and len(candidates) == len(set(candidates))
            and len(reviewed) == len(set(reviewed))
            and len(self.artifact_dependency_ids) == len(set(self.artifact_dependency_ids))
            and set(candidates) == set(reviewed)
            and set(candidates) == set(self.artifact_dependency_ids)
            and all(item.strip() for item in candidates)
            and all(item.strip() for item in reviewed)
            and all(item.strip() for item in self.artifact_dependency_ids)
        )


@dataclass(frozen=True)
class AccountabilityAssessment:
    assessment_id: str
    evaluated_on: date
    dependency_assessment: DependencyAssessment
    completeness_review: ReviewProvenance | None
    dependency_inventory: DependencyInventory | None
    applicable_scope_id: str
    legal_validation: LegalValidation
    technical_validation: TechnicalValidation
    dependencies: tuple[Dependency, ...] = ()
    interpretations: tuple[Interpretation, ...] = ()
    conditional_assumptions: tuple[str, ...] = ()
    bounded_scope: BoundedScope | None = None


@dataclass(frozen=True)
class Decision:
    status: OutputStatus
    reasons: tuple[str, ...]


def classify_assessment(assessment: AccountabilityAssessment) -> Decision:
    """Classify without upgrading missing, disputed or unauthenticated inputs."""
    reasons: list[str] = []

    if assessment.dependency_assessment is not DependencyAssessment.ASSESSED_COMPLETE:
        return Decision(OutputStatus.REVIEW_REQUIRED, ("DEPENDENCY_SET_NOT_EXPLICITLY_COMPLETE",))

    inventory = assessment.dependency_inventory
    scope = assessment.bounded_scope
    if (
        scope is None
        or not scope.valid_for(assessment.evaluated_on)
        or scope.scope_id != assessment.applicable_scope_id
        or inventory is None
        or not inventory.valid(scope=scope)
        or not assessment.applicable_scope_id.strip()
        or inventory.scope_id != assessment.applicable_scope_id
    ):
        return Decision(OutputStatus.REVIEW_REQUIRED, ("DEPENDENCY_INVENTORY_INVALID_OR_WRONG_SCOPE",))
    source_coverage = inventory.source_coverage
    if source_coverage is None:
        return Decision(OutputStatus.REVIEW_REQUIRED, ("SOURCE_COVERAGE_EVIDENCE_MISSING",))

    if (
        assessment.completeness_review is None
        or not assessment.completeness_review.valid(
            required_scope=assessment.applicable_scope_id,
            required_inventory_hash=inventory.universe_hash,
            required_reviewer_id=inventory.verified_reviewer_id,
            required_authorization_reference=inventory.verified_authorization_reference,
            required_scope_version=scope.version,
            required_coverage_hash=source_coverage.coverage_hash,
        )
    ):
        return Decision(OutputStatus.REVIEW_REQUIRED, ("COMPLETENESS_REVIEW_PROVENANCE_MISSING_OR_OUT_OF_SCOPE",))

    supplied_ids = tuple(dep.dependency_id for dep in assessment.dependencies)
    if len(supplied_ids) != len(set(supplied_ids)):
        return Decision(OutputStatus.REVIEW_REQUIRED, ("DUPLICATE_DEPENDENCY_IDENTIFIERS",))
    if set(supplied_ids) != set(inventory.candidate_dependency_ids):
        return Decision(OutputStatus.REVIEW_REQUIRED, ("DEPENDENCY_INVENTORY_RECONCILIATION_FAILED",))

    disposition_by_id = {
        item.candidate_id: item
        for item in source_coverage.dispositions
    }
    for dep in assessment.dependencies:
        if dep.effective_to is not None and dep.effective_to <= dep.effective_from:
            return Decision(OutputStatus.REVIEW_REQUIRED, (f"INVALID_EFFECTIVE_INTERVAL:{dep.dependency_id}",))
        disposition = disposition_by_id.get(dep.dependency_id)
        if disposition is None:
            return Decision(OutputStatus.REVIEW_REQUIRED, (f"DEPENDENCY_DISPOSITION_MISSING:{dep.dependency_id}",))
        if (disposition.disposition is CandidateDisposition.INCLUDED_MATERIAL) != dep.material:
            return Decision(OutputStatus.REVIEW_REQUIRED, (f"DEPENDENCY_MATERIALITY_DISPOSITION_MISMATCH:{dep.dependency_id}",))

    active = tuple(
        dep for dep in assessment.dependencies
        if dep.material and dep.applies_on(assessment.evaluated_on)
    )

    for dep in active:
        if dep.state != DependencyState.RESOLVED:
            reasons.append(f"DEPENDENCY_{dep.state.value}:{dep.dependency_id}")
        if dep.evidence_state in {
            EvidenceState.MISSING, EvidenceState.DISPUTED, EvidenceState.CONTRADICTED
        }:
            reasons.append(f"EVIDENCE_{dep.evidence_state.value}:{dep.dependency_id}")
        elif dep.evidence_state == EvidenceState.ASSERTED:
            reasons.append(f"EVIDENCE_ASSERTED_REQUIRES_REVIEW:{dep.dependency_id}")
        if not dep.source_version_id or not dep.legal_revision_id or not dep.source_hash:
            reasons.append(f"VERSIONED_SOURCE_REFERENCE_MISSING:{dep.dependency_id}")
        if dep.source_hash and (
            len(dep.source_hash) != 64
            or any(char not in "0123456789abcdef" for char in dep.source_hash)
        ):
            reasons.append(f"INVALID_SOURCE_HASH:{dep.dependency_id}")
        if dep.source_authentication != SourceAuthentication.AUTHENTICATED:
            reasons.append(f"SOURCE_{dep.source_authentication.value}:{dep.dependency_id}")

    if reasons:
        asserted_only = all(
            reason.startswith("EVIDENCE_ASSERTED_REQUIRES_REVIEW:")
            for reason in reasons
        )
        if asserted_only and assessment.conditional_assumptions:
            return Decision(OutputStatus.CONDITIONAL, tuple(sorted(reasons)))
        if asserted_only:
            return Decision(OutputStatus.REVIEW_REQUIRED, tuple(sorted(reasons)))
        return Decision(OutputStatus.WITHHELD, tuple(sorted(reasons)))

    approved = [item for item in assessment.interpretations
                if item.state == InterpretationState.APPROVED]
    unresolved_interpretations = [
        item for item in assessment.interpretations
        if item.state in {InterpretationState.DISPUTED, InterpretationState.UNDER_REVIEW}
    ]
    if unresolved_interpretations or len(approved) != 1:
        return Decision(
            OutputStatus.REVIEW_REQUIRED,
            ("INTERPRETATION_NOT_UNIQUELY_APPROVED",),
        )

    if assessment.legal_validation != LegalValidation.AUTHORISED:
        return Decision(OutputStatus.REVIEW_REQUIRED, (
            f"LEGAL_VALIDATION_{assessment.legal_validation.value}",
        ))
    if assessment.technical_validation == TechnicalValidation.FAIL:
        return Decision(OutputStatus.WITHHELD, ("TECHNICAL_VALIDATION_FAILED",))
    if assessment.technical_validation != TechnicalValidation.PASS:
        return Decision(OutputStatus.REVIEW_REQUIRED, ("TECHNICAL_VALIDATION_NOT_PASSED",))

    if assessment.conditional_assumptions:
        return Decision(OutputStatus.CONDITIONAL, ("EXPLICIT_ASSUMPTIONS",))
    return Decision(OutputStatus.DEFINITIVE, ("ALL_GATES_SATISFIED",))


@dataclass(frozen=True)
class AuditTransition:
    event_id: str
    aggregate_id: str
    actor_id: str
    action: str
    from_status: str
    to_status: str
    reason: str
    occurred_at: datetime
    correlation_id: str
    source_reference: str

    def valid(self) -> bool:
        return all((
            self.event_id.strip(), self.aggregate_id.strip(),
            self.actor_id.strip(), self.action.strip(), self.reason.strip(),
            self.correlation_id.strip(), self.source_reference.strip(),
            self.occurred_at.tzinfo is not None,
        ))


@dataclass(frozen=True)
class HistoricalOutput:
    output_id: str
    dependency_ids: frozenset[str]
    original_status: OutputStatus
    original_snapshot_hash: str
    evaluated_at: datetime


@dataclass(frozen=True)
class CorrectionImpact:
    corrected_dependency_id: str
    affected_output_ids: tuple[str, ...]
    historical_outputs_preserved: bool
    follow_up_status: OutputStatus


def calculate_correction_impact(
    corrected_dependency_id: str,
    outputs: Iterable[HistoricalOutput],
) -> CorrectionImpact:
    """Identify affected outputs; never mutate or rewrite historical snapshots."""
    affected = tuple(sorted(
        output.output_id for output in outputs
        if corrected_dependency_id in output.dependency_ids
    ))
    return CorrectionImpact(
        corrected_dependency_id=corrected_dependency_id,
        affected_output_ids=affected,
        historical_outputs_preserved=True,
        follow_up_status=OutputStatus.REVIEW_REQUIRED if affected else OutputStatus.WITHHELD,
    )
