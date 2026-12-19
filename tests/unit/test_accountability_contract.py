from datetime import date, datetime, timezone

import pytest

from app.rule_engine.accountability import (
    AccountabilityAssessment,
    AuditTransition,
    Dependency,
    DependencyInventory,
    DependencyAssessment,
    DependencyState,
    EvidenceState,
    HistoricalOutput,
    Interpretation,
    InterpretationState,
    LegalValidation,
    OutputStatus,
    ReviewProvenance,
    SourceAuthentication,
    TechnicalValidation,
    calculate_correction_impact,
    classify_assessment,
)


NOW = datetime(2026, 12, 9, tzinfo=timezone.utc)


def provenance():
    return ReviewProvenance(
        "reviewer-1", NOW, "independent-completeness-review",
        "review:123", "RJSC_COMPANY_COMPLIANCE", "reviewer-authority:1",
        "c" * 64
    )


def inventory(*dependency_ids):
    ids = tuple(dependency_ids)
    return DependencyInventory(
        scope_id="RJSC_COMPANY_COMPLIANCE",
        inventory_version="v1",
        universe_reference="dependency-universe:2026-12",
        universe_hash="c" * 64,
        candidate_dependency_ids=ids,
        reviewed_dependency_ids=ids,
        artifact_digest_verified=True,
        reviewer_authority_verified=True,
        artifact_dependency_ids=ids,
        verified_reviewer_id="reviewer-1",
        verified_authorization_reference="reviewer-authority:1",
    )


def dependency(**overrides):
    values = dict(
        dependency_id="DEP-1",
        material=True,
        state=DependencyState.RESOLVED,
        evidence_state=EvidenceState.ESTABLISHED,
        source_authentication=SourceAuthentication.AUTHENTICATED,
        effective_from=date(2020, 1, 1),
        source_version_id="SRC-V1",
        legal_revision_id="REV-1",
        source_hash="a" * 64,
    )
    values.update(overrides)
    return Dependency(**values)


def assessment(**overrides):
    values = dict(
        assessment_id="ASSESS-1",
        evaluated_on=date(2026, 12, 9),
        dependency_assessment=DependencyAssessment.ASSESSED_COMPLETE,
        completeness_review=provenance(),
        dependency_inventory=inventory("DEP-1"),
        applicable_scope_id="RJSC_COMPANY_COMPLIANCE",
        legal_validation=LegalValidation.AUTHORISED,
        technical_validation=TechnicalValidation.PASS,
        dependencies=(dependency(),),
        interpretations=(Interpretation(
            "INT-1", InterpretationState.APPROVED, "BD statutory scope", "memo:1"
        ),),
    )
    values.update(overrides)
    return AccountabilityAssessment(**values)


def test_all_gates_allow_definitive():
    assert classify_assessment(assessment()).status == OutputStatus.DEFINITIVE


def test_empty_dependency_list_without_explicit_completeness_assessment_requires_review():
    result = classify_assessment(assessment(
        dependencies=(),
        dependency_inventory=inventory(),
        dependency_assessment=DependencyAssessment.NOT_ASSESSED,
    ))
    assert result.status == OutputStatus.REVIEW_REQUIRED


def test_empty_dependency_list_cannot_be_declared_complete_without_inventory():
    result = classify_assessment(assessment(
        dependencies=(),
        dependency_inventory=None,
    ))
    assert result.status == OutputStatus.REVIEW_REQUIRED


def test_empty_dependency_list_requires_scope_bound_inventory_and_review():
    result = classify_assessment(assessment(
        dependencies=(),
        dependency_inventory=inventory(),
    ))
    assert result.status == OutputStatus.DEFINITIVE


def test_inventory_must_reconcile_exactly_with_supplied_dependencies():
    result = classify_assessment(assessment(
        dependency_inventory=inventory("DEP-1", "DEP-2"),
    ))
    assert result.status == OutputStatus.REVIEW_REQUIRED
    assert "DEPENDENCY_INVENTORY_RECONCILIATION_FAILED" in result.reasons[0]


def test_completeness_review_must_be_authorised_for_inventory_scope():
    wrong_scope = ReviewProvenance(
        "reviewer-1", NOW, "independent-completeness-review",
        "review:123", "OTHER_SCOPE", "reviewer-authority:1", "c" * 64
    )
    result = classify_assessment(assessment(completeness_review=wrong_scope))
    assert result.status == OutputStatus.REVIEW_REQUIRED


def test_review_must_bind_to_exact_inventory_hash():
    wrong_hash_review = ReviewProvenance(
        "reviewer-1", NOW, "independent-completeness-review",
        "review:123", "RJSC_COMPANY_COMPLIANCE", "reviewer-authority:1",
        "d" * 64
    )
    result = classify_assessment(assessment(completeness_review=wrong_hash_review))
    assert result.status == OutputStatus.REVIEW_REQUIRED


def test_inventory_artifact_digest_must_be_verified_by_ingestion_layer():
    unverified = DependencyInventory(
        "RJSC_COMPANY_COMPLIANCE", "v1", "dependency-universe:2026-12",
        "c" * 64, ("DEP-1",), ("DEP-1",),
        artifact_digest_verified=False, reviewer_authority_verified=True,
        artifact_dependency_ids=("DEP-1",),
        verified_reviewer_id="reviewer-1",
        verified_authorization_reference="reviewer-authority:1",
    )
    result = classify_assessment(assessment(dependency_inventory=unverified))
    assert result.status == OutputStatus.REVIEW_REQUIRED


def test_reviewer_authority_must_be_verified_by_ingestion_layer():
    unverified = DependencyInventory(
        "RJSC_COMPANY_COMPLIANCE", "v1", "dependency-universe:2026-12",
        "c" * 64, ("DEP-1",), ("DEP-1",),
        artifact_digest_verified=True, reviewer_authority_verified=False,
        artifact_dependency_ids=("DEP-1",),
        verified_reviewer_id="reviewer-1",
        verified_authorization_reference="reviewer-authority:1",
    )
    result = classify_assessment(assessment(dependency_inventory=unverified))
    assert result.status == OutputStatus.REVIEW_REQUIRED


def test_invalid_inventory_hash_requires_review():
    invalid = DependencyInventory(
        "RJSC_COMPANY_COMPLIANCE", "v1", "dependency-universe:2026-12",
        "not-a-sha256", ("DEP-1",), ("DEP-1",),
        artifact_digest_verified=True,
        reviewer_authority_verified=True,
        artifact_dependency_ids=("DEP-1",),
        verified_reviewer_id="reviewer-1",
        verified_authorization_reference="reviewer-authority:1",
    )
    result = classify_assessment(assessment(dependency_inventory=invalid))
    assert result.status == OutputStatus.REVIEW_REQUIRED


def test_wrong_assessment_scope_requires_review():
    assert classify_assessment(assessment(applicable_scope_id="OTHER_SCOPE")).status == OutputStatus.REVIEW_REQUIRED


def test_inventory_artifact_ids_must_match_reviewed_ids():
    invalid = DependencyInventory(
        "RJSC_COMPANY_COMPLIANCE", "v1", "dependency-universe:2026-12",
        "c" * 64, ("DEP-1",), ("DEP-1",),
        artifact_digest_verified=True, reviewer_authority_verified=True,
        artifact_dependency_ids=("DEP-2",),
        verified_reviewer_id="reviewer-1",
        verified_authorization_reference="reviewer-authority:1",
    )
    assert classify_assessment(assessment(dependency_inventory=invalid)).status == OutputStatus.REVIEW_REQUIRED


def test_review_identity_must_match_verified_reviewer():
    wrong_reviewer = ReviewProvenance(
        "other-reviewer", NOW, "independent-completeness-review",
        "review:123", "RJSC_COMPANY_COMPLIANCE", "reviewer-authority:1", "c" * 64
    )
    assert classify_assessment(assessment(completeness_review=wrong_reviewer)).status == OutputStatus.REVIEW_REQUIRED


def test_truthy_non_boolean_verification_flags_are_rejected():
    invalid = DependencyInventory(
        "RJSC_COMPANY_COMPLIANCE", "v1", "dependency-universe:2026-12",
        "c" * 64, ("DEP-1",), ("DEP-1",),
        artifact_digest_verified="false", reviewer_authority_verified=True,
        artifact_dependency_ids=("DEP-1",),
        verified_reviewer_id="reviewer-1",
        verified_authorization_reference="reviewer-authority:1",
    )
    assert classify_assessment(assessment(dependency_inventory=invalid)).status == OutputStatus.REVIEW_REQUIRED


def test_unknown_dependency_assessment_requires_review():
    result = classify_assessment(assessment(dependency_assessment="UNRECOGNIZED"))
    assert result.status == OutputStatus.REVIEW_REQUIRED


def test_duplicate_dependency_ids_require_review():
    result = classify_assessment(assessment(
        dependencies=(dependency(), dependency()),
        dependency_inventory=inventory("DEP-1"),
    ))
    assert result.status == OutputStatus.REVIEW_REQUIRED


def test_invalid_effective_interval_requires_review():
    invalid = dependency(
        effective_from=date(2025, 1, 1),
        effective_to=date(2024, 1, 1),
    )
    result = classify_assessment(assessment(
        dependencies=(invalid,),
        dependency_inventory=inventory("DEP-1"),
    ))
    assert result.status == OutputStatus.REVIEW_REQUIRED


def test_unassessed_dependencies_require_review():
    result = classify_assessment(assessment(
        dependency_assessment=DependencyAssessment.NOT_ASSESSED
    ))
    assert result.status == OutputStatus.REVIEW_REQUIRED


def test_incomplete_dependency_set_requires_review():
    result = classify_assessment(assessment(
        dependency_assessment=DependencyAssessment.ASSESSED_INCOMPLETE
    ))
    assert result.status == OutputStatus.REVIEW_REQUIRED


def test_missing_review_provenance_requires_review():
    result = classify_assessment(assessment(completeness_review=None))
    assert result.status == OutputStatus.REVIEW_REQUIRED


@pytest.mark.parametrize("state", [
    DependencyState.UNRESOLVED, DependencyState.MISSING, DependencyState.DISPUTED
])
def test_unresolved_material_dependency_is_withheld(state):
    result = classify_assessment(assessment(dependencies=(dependency(state=state),)))
    assert result.status == OutputStatus.WITHHELD


@pytest.mark.parametrize("state", [
    EvidenceState.MISSING, EvidenceState.DISPUTED, EvidenceState.CONTRADICTED
])
def test_defective_material_evidence_is_withheld(state):
    result = classify_assessment(assessment(
        dependencies=(dependency(evidence_state=state),)
    ))
    assert result.status == OutputStatus.WITHHELD


@pytest.mark.parametrize("state", [
    SourceAuthentication.UNAUTHENTICATED,
    SourceAuthentication.CONFLICTING,
    SourceAuthentication.UNAVAILABLE,
])
def test_unauthenticated_source_is_withheld(state):
    result = classify_assessment(assessment(
        dependencies=(dependency(source_authentication=state),)
    ))
    assert result.status == OutputStatus.WITHHELD


def test_competing_interpretations_require_review():
    second = Interpretation("INT-2", InterpretationState.APPROVED, "scope", "memo:2")
    result = classify_assessment(assessment(interpretations=(
        assessment().interpretations[0], second
    )))
    assert result.status == OutputStatus.REVIEW_REQUIRED


def test_legal_validation_is_not_substituted_by_technical_pass():
    result = classify_assessment(assessment(legal_validation=LegalValidation.PENDING))
    assert result.status == OutputStatus.REVIEW_REQUIRED


def test_technical_failure_withholds():
    result = classify_assessment(assessment(technical_validation=TechnicalValidation.FAIL))
    assert result.status == OutputStatus.WITHHELD


def test_not_tested_technical_state_requires_review():
    result = classify_assessment(assessment(technical_validation=TechnicalValidation.NOT_TESTED))
    assert result.status == OutputStatus.REVIEW_REQUIRED


def test_explicit_assumptions_produce_conditional_not_definitive():
    result = classify_assessment(assessment(
        conditional_assumptions=("Assume the filed AGM date is accurate.",)
    ))
    assert result.status == OutputStatus.CONDITIONAL



def test_asserted_evidence_requires_review_unless_explicitly_conditional():
    result = classify_assessment(assessment(
        dependencies=(dependency(evidence_state=EvidenceState.ASSERTED),)
    ))
    assert result.status == OutputStatus.REVIEW_REQUIRED

    conditional = classify_assessment(assessment(
        dependencies=(dependency(evidence_state=EvidenceState.ASSERTED),),
        conditional_assumptions=("Treat the client assertion as unverified.",),
    ))
    assert conditional.status == OutputStatus.CONDITIONAL


def test_missing_versioned_source_identity_prevents_definitive_output():
    result = classify_assessment(assessment(
        dependencies=(dependency(source_version_id="", legal_revision_id=""),)
    ))
    assert result.status == OutputStatus.WITHHELD


def test_invalid_source_hash_prevents_definitive_output():
    result = classify_assessment(assessment(
        dependencies=(dependency(source_hash="not-a-sha256"),)
    ))
    assert result.status == OutputStatus.WITHHELD

def test_expired_dependency_is_not_applied_to_later_date():
    old = dependency(effective_from=date(2010, 1, 1), effective_to=date(2020, 1, 1))
    result = classify_assessment(assessment(
        dependencies=(old,), dependency_inventory=inventory("DEP-1")
    ))
    assert result.status == OutputStatus.DEFINITIVE


def test_audit_transition_requires_actor_reason_and_timezone():
    event = AuditTransition(
        "EV-1", "ASSESS-1", "reviewer-1", "STATUS_CHANGED",
        "REVIEW_REQUIRED", "DEFINITIVE", "all gates independently satisfied",
        NOW, "CORR-1", "review:123",
    )
    assert event.valid()
    assert not AuditTransition(
        "EV-2", "ASSESS-1", "", "STATUS_CHANGED", "PENDING", "PASS",
        "", NOW, "CORR-2", "review:124",
    ).valid()


def test_correction_identifies_affected_outputs_without_rewriting_history():
    outputs = (
        HistoricalOutput("OUT-1", frozenset({"DEP-1"}), OutputStatus.DEFINITIVE,
                         "a" * 64, NOW),
        HistoricalOutput("OUT-2", frozenset({"DEP-2"}), OutputStatus.CONDITIONAL,
                         "b" * 64, NOW),
    )
    result = calculate_correction_impact("DEP-1", outputs)
    assert result.affected_output_ids == ("OUT-1",)
    assert result.historical_outputs_preserved is True
    assert result.follow_up_status == OutputStatus.REVIEW_REQUIRED
    assert outputs[0].original_status == OutputStatus.DEFINITIVE


def test_correction_with_no_affected_outputs_is_withheld():
    result = calculate_correction_impact(
        "DEP-3",
        (HistoricalOutput("OUT-1", frozenset({"DEP-1"}), OutputStatus.DEFINITIVE, "a" * 64, NOW),),
    )
    assert result.affected_output_ids == ()
    assert result.follow_up_status == OutputStatus.WITHHELD



def test_malformed_inventory_digest_returns_review_required():
    invalid = DependencyInventory(
        "RJSC_COMPANY_COMPLIANCE", "v1", "dependency-universe:2026-12",
        None, ("DEP-1",), ("DEP-1",),
        artifact_digest_verified=True, reviewer_authority_verified=True,
        artifact_dependency_ids=("DEP-1",),
        verified_reviewer_id="reviewer-1",
        verified_authorization_reference="reviewer-authority:1",
    )
    assert classify_assessment(assessment(dependency_inventory=invalid)).status == OutputStatus.REVIEW_REQUIRED


def test_unhashable_dependency_ids_return_review_required():
    invalid = DependencyInventory(
        "RJSC_COMPANY_COMPLIANCE", "v1", "dependency-universe:2026-12",
        "c" * 64, (["DEP-1"],), ("DEP-1",),
        artifact_digest_verified=True, reviewer_authority_verified=True,
        artifact_dependency_ids=("DEP-1",),
        verified_reviewer_id="reviewer-1",
        verified_authorization_reference="reviewer-authority:1",
    )
    assert classify_assessment(assessment(dependency_inventory=invalid)).status == OutputStatus.REVIEW_REQUIRED


def test_unknown_interpretation_state_requires_review():
    invalid = Interpretation("INT-2", "UNRECOGNIZED", "scope", "memo:2")
    result = classify_assessment(assessment(interpretations=(
        assessment().interpretations[0], invalid
    )))
    assert result.status == OutputStatus.REVIEW_REQUIRED
    assert result.reasons == ("INTERPRETATION_STATE_UNRECOGNIZED",)



def test_malformed_review_provenance_digest_returns_review_required():
    invalid = ReviewProvenance(
        "reviewer-1", NOW, "independent-completeness-review",
        "review:123", "RJSC_COMPANY_COMPLIANCE", "reviewer-authority:1",
        None,
    )
    assert classify_assessment(assessment(completeness_review=invalid)).status == OutputStatus.REVIEW_REQUIRED


def test_unhashable_supplied_dependency_id_returns_review_required():
    invalid = dependency(dependency_id=["DEP-1"])
    result = classify_assessment(assessment(
        dependencies=(invalid,),
        dependency_inventory=inventory("DEP-1"),
    ))
    assert result.status == OutputStatus.REVIEW_REQUIRED
    assert result.reasons == ("DEPENDENCY_IDENTIFIER_INVALID",)
