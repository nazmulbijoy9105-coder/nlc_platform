from io import StringIO
from pathlib import Path
from runpy import run_path

from alembic.migration import MigrationContext
from alembic.operations import Operations

ROOT = Path(__file__).resolve().parents[2]


def test_director_event_dates_have_independent_provenance_columns():
    model = (ROOT / "app/models/people.py").read_text(encoding="utf-8")
    migration = run_path(str(ROOT / "alembic/versions/0146_consolidated_deadline_provenance.py"))
    output = StringIO()
    context = MigrationContext.configure(
        dialect_name="postgresql", opts={"as_sql": True, "output_buffer": output}
    )
    with Operations.context(context):
        migration["upgrade"]()
    statements = [" ".join(statement.split()) for statement in output.getvalue().split(";")]

    for prefix in ("appointment", "departure"):
        for suffix in ("verified", "evidence_ref", "verified_at", "verified_by"):
            column = f"{prefix}_date_{suffix}"
            assert column in model
            assert any(
                s.startswith(f"ALTER TABLE public.directors ADD COLUMN {column} ")
                for s in statements
            )
        constraint_prefix = (
            f"ALTER TABLE public.directors ADD CONSTRAINT ck_directors_{prefix}_date_provenance "
        )
        [constraint] = [s for s in statements if s.startswith(constraint_prefix)]
        assert f"NOT {prefix}_date_verified OR" in constraint
        for suffix in ("date", "date_evidence_ref", "date_verified_at", "date_verified_by"):
            assert f"{prefix}_{suffix} IS NOT NULL" in constraint
        assert f"btrim({prefix}_date_evidence_ref) <> ''" in constraint


def test_company_profile_builder_does_not_invent_missing_director_dates():
    source = (ROOT / "app/services/company_service.py").read_text(encoding="utf-8")

    assert "d.appointment_date or d.departure_date or date.today()" not in source
    assert '"ACTIVE": (' in source
    assert '"appointment", d.appointment_date, d.appointment_date_verified' in source
    assert '"RESIGNED": (' in source
    assert '"resignation", d.departure_date, d.departure_date_verified' in source
    assert '"REMOVED": (' in source
    assert '"removal", d.departure_date, d.departure_date_verified' in source
    assert '"DECEASED": (' in source
    assert '"death", d.departure_date, d.departure_date_verified' in source
    assert "event_date_verified=event_date_verified" in source
    assert "event_date_evidence_ref if event_date_verified else None" in source


def test_profile_builder_accepts_the_same_injected_evaluation_date():
    source = (ROOT / "app/services/company_service.py").read_text(encoding="utf-8")

    assert "as_of_date: date | None = None" in source
    assert "assessment_date = as_of_date or business_date_today()" in source
    assert "annual_list_meetings_by_calendar_year" in source
    assert ".get(assessment_date.year)" in source


def test_director_service_requires_evidence_for_verified_event_dates_and_avoids_static_deadlines():
    source = (ROOT / "app/services/people_service.py").read_text(encoding="utf-8")
    company_source = (ROOT / "app/services/company_service.py").read_text(encoding="utf-8")

    assert "appointment_date_verified_by: uuid.UUID | None = None" in source
    assert "departure_date_verified_by: uuid.UUID | None = None" in source
    assert "appointment_date_evidence_ref" in source
    assert "departure_date_evidence_ref" in source
    assert "appointment_date + timedelta(days=14)" not in source
    assert "departure_date + timedelta(days=14)" not in source
    assert "departed_still_liable=False" not in source
    assert "form_filed_date=d.form_xii_filed_date if form_xii_verified else None" in company_source
    assert "verified appointment dates require a fact-evidence reference" in source
    assert "verified departure dates require a fact-evidence reference" in source


def test_first_annual_list_status_has_an_evidence_gated_api_write_path():
    source = (ROOT / "app/api/filings.py").read_text(encoding="utf-8")

    assert '"/annual-list/{company_id}/verify-first-filing-status"' in source
    assert "FirstAnnualListVerifyStatusRequest" in source
    assert "company.first_annual_list_status_verified_by = current_user.id" in source
    assert "company.first_annual_list_status_verified_at = datetime.now(UTC)" in source
    assert "company.first_annual_list_status_evidence_ref = evidence_ref" in source
    assert "await ensure_staff_company_scope(company_id, current_user, db)" in source
