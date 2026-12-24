from app.rule_engine.labour_applicability import (
    LabourEmploymentClass,
    LabourEstablishmentScope,
    LabourWorkerEvidence,
    LabourWorkerStatus,
    ServiceBookApplicability,
    classify_labour_worker,
    service_book_applicability,
)


def _evidence(**overrides):
    values = {
        "establishment_scope": LabourEstablishmentScope.COVERED,
        "establishment_scope_verified": True,
        "establishment_scope_evidence_ref": "company-record://covered-establishment",
        "work_for_wages_verified": True,
        "work_category": "CLERICAL",
        "work_category_verified": True,
        "employment_evidence_ref": "hr-file://person-001",
        "written_section_2_49_b_responsibility_verified": False,
        "written_responsibility_type": None,
        "written_responsibility_evidence_ref": "hr-file://delegation-record-review-001",
    }
    values.update(overrides)
    return LabourWorkerEvidence(**values)


def test_full_time_clerical_employee_is_worker_if_no_written_s249b_exclusion():
    result = classify_labour_worker(_evidence())
    assert result.status is LabourWorkerStatus.WORKER
    assert result.review_required is True
    assert result.evidence_references == (
        "company-record://covered-establishment",
        "hr-file://person-001",
    )


def test_manager_title_alone_does_not_exclude_worker():
    result = classify_labour_worker(_evidence(work_category="BUSINESS_DEVELOPMENT"))
    assert result.status is LabourWorkerStatus.WORKER


def test_absence_of_written_s249b_exclusion_requires_personnel_record_evidence():
    result = classify_labour_worker(_evidence(
        written_section_2_49_b_responsibility_verified=False,
        written_responsibility_evidence_ref=None,
    ))
    assert result.status is LabourWorkerStatus.UNKNOWN


def test_written_s249b_responsibility_requires_document_and_category():
    result = classify_labour_worker(_evidence(
        written_section_2_49_b_responsibility_verified=True,
        written_responsibility_type="MANAGER",
        written_responsibility_evidence_ref=None,
    ))
    assert result.status is LabourWorkerStatus.UNKNOWN


def test_verified_written_s249b_responsibility_is_non_scoring_exclusion_candidate():
    result = classify_labour_worker(_evidence(
        written_section_2_49_b_responsibility_verified=True,
        written_responsibility_type="SUPERVISORY",
        written_responsibility_evidence_ref="hr-file://written-delegation-001",
    ))
    assert result.status is LabourWorkerStatus.EXCLUDED_UNDER_SECTION_2_49_B
    assert result.review_required is True


def test_unverified_establishment_scope_never_defaults_to_covered():
    result = classify_labour_worker(_evidence(
        establishment_scope=LabourEstablishmentScope.UNKNOWN,
        establishment_scope_verified=False,
        establishment_scope_evidence_ref=None,
    ))
    assert result.status is LabourWorkerStatus.UNKNOWN


def test_missing_establishment_scope_value_is_unknown():
    result = classify_labour_worker(_evidence(establishment_scope=None))
    assert result.status is LabourWorkerStatus.UNKNOWN


def test_epz_establishment_routes_to_separate_regime():
    result = classify_labour_worker(_evidence(
        establishment_scope=LabourEstablishmentScope.EPZ,
    ))
    assert result.status is LabourWorkerStatus.EPZ_SEPARATE_REGIME


def test_section_1_4_exclusion_requires_review_not_worker_breach():
    result = classify_labour_worker(_evidence(
        establishment_scope=LabourEstablishmentScope.SECTION_1_4_EXCLUDED,
    ))
    assert result.status is LabourWorkerStatus.OUT_OF_SCOPE
    assert result.review_required is True


def test_missing_individual_employment_record_is_unknown():
    result = classify_labour_worker(_evidence(employment_evidence_ref=None))
    assert result.status is LabourWorkerStatus.UNKNOWN


def test_missing_wage_or_work_category_evidence_is_unknown():
    result = classify_labour_worker(_evidence(
        work_for_wages_verified=None,
        work_category_verified=False,
    ))
    assert result.status is LabourWorkerStatus.UNKNOWN


def test_unrecognised_work_category_is_not_guessed_from_title():
    result = classify_labour_worker(_evidence(work_category="CHIEF_EXECUTIVE"))
    assert result.status is LabourWorkerStatus.UNKNOWN


def test_service_book_is_exempt_for_apprentice_substitute_and_casual_workers():
    for worker_class in (
        LabourEmploymentClass.APPRENTICE,
        LabourEmploymentClass.SUBSTITUTE,
        LabourEmploymentClass.CASUAL,
    ):
        assert service_book_applicability(worker_class) is ServiceBookApplicability.EXEMPT_UNDER_SECTION_6_9


def test_service_book_applies_to_other_classified_workers():
    for worker_class in (
        LabourEmploymentClass.TEMPORARY,
        LabourEmploymentClass.PROBATIONER,
        LabourEmploymentClass.PERMANENT,
        LabourEmploymentClass.SEASONAL,
    ):
        assert service_book_applicability(worker_class) is ServiceBookApplicability.APPLIES


def test_unknown_worker_class_does_not_assume_service_book_duty_or_exemption():
    assert service_book_applicability(LabourEmploymentClass.UNKNOWN) is ServiceBookApplicability.UNKNOWN
