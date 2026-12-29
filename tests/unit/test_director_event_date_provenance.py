from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_director_event_dates_have_independent_provenance_columns():
    model = (ROOT / "app/models/people.py").read_text(encoding="utf-8")
    # The consolidated 0146 migration creates these columns and constraints;
    # 0148 is intentionally a no-op terminal marker to avoid duplicate DDL.
    migration = (
        ROOT / "alembic/versions/0146_consolidated_deadline_provenance.py"
    ).read_text(encoding="utf-8")

    for prefix in ("appointment", "departure"):
        assert f"{prefix}_date_verified" in model
        assert f"{prefix}_date_evidence_ref" in model
        assert f"{prefix}_date_verified_at" in model
        assert f"{prefix}_date_verified_by" in model
    assert 'for prefix in ("appointment", "departure"):' in migration
    assert 'sa.Column(f"{prefix}_date_verified"' in migration
    assert 'sa.Column(f"{prefix}_date_evidence_ref"' in migration
    assert 'sa.Column(f"{prefix}_date_verified_at"' in migration
    assert 'sa.Column(f"{prefix}_date_verified_by"' in migration
    assert 'f"ck_directors_{prefix}_date_provenance"' in migration


def test_company_profile_builder_does_not_invent_missing_director_dates():
    source = (ROOT / "app/services/company_service.py").read_text(encoding="utf-8")

    assert "d.appointment_date or d.departure_date or date.today()" not in source
    assert '"ACTIVE": (' in source and '"appointment", d.appointment_date' in source
    assert '"RESIGNED": (' in source and '"resignation", d.departure_date' in source
    assert '"REMOVED": (' in source and '"removal", d.departure_date' in source
    assert '"DECEASED": (' in source and '"death", d.departure_date' in source
    assert '("other", None, False, None, None, None)' in source
    assert 'if event_date is not None:' in source
    assert "event_date_verified=event_date_verified" in source
    assert "event_date_evidence_ref if event_date_verified else None" in source


def test_profile_builder_accepts_the_same_injected_evaluation_date():
    source = (ROOT / "app/services/company_service.py").read_text(encoding="utf-8")

    assert "as_of_date: date | None = None" in source
    assert "assessment_date = as_of_date or business_date_today()" in source
    assert 'annual_list_anchor_row = agm_history[' in source
    assert '.get(assessment_date.year)' in source


def test_director_service_requires_evidence_for_verified_event_dates_and_avoids_static_deadlines():
    source = (ROOT / "app/services/people_service.py").read_text(encoding="utf-8")

    assert "appointment_date_verified_by: uuid.UUID | None = None" in source
    assert "departure_date_verified_by: uuid.UUID | None = None" in source
    assert "appointment_date_verified_at" in source
    assert "departure_date_verified_at" in source
    assert "datetime.now(UTC)" in source
    assert "appointment_date_evidence_ref" in source
    assert "departure_date_evidence_ref" in source
    assert "appointment_date + timedelta(days=14)" not in source
    assert "departure_date + timedelta(days=14)" not in source
    assert "departed_still_liable=False" not in source
    assert "verified appointment dates require a fact-evidence reference and reviewer" in source
    assert "verified departure dates require a fact-evidence reference and reviewer" in source
    company_source = (ROOT / "app/services/company_service.py").read_text(encoding="utf-8")
    assert "form_filed_date=d.form_xii_filed_date if form_xii_verified else None" in company_source


def test_first_annual_list_status_has_an_evidence_gated_api_write_path():
    source = (ROOT / "app/api/filings.py").read_text(encoding="utf-8")

    assert '"/annual-list/{company_id}/verify-first-filing-status"' in source
    assert "FirstAnnualListVerifyStatusRequest" in source
    assert "company.first_annual_list_status_verified_by = current_user.id" in source
    assert "company.first_annual_list_status_verified_at = datetime.now(UTC)" in source
    assert "company.first_annual_list_status_evidence_ref = evidence_ref" in source
    assert "await ensure_staff_company_scope(company_id, current_user, db)" in source
