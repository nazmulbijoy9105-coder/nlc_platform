from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_0153_reconciles_company_fact_default_and_calendar_enum_additively():
    source = (
        ROOT
        / "alembic"
        / "versions"
        / "0153_reconcile_company_fact_calendar_schema.py"
    ).read_text(encoding="utf-8")

    assert 'revision = "0153_reconcile_company_fact_calendar_schema"' in source
    assert 'down_revision = "0152_immutable_rjsc_filing_verification"' in source
    assert "ALTER COLUMN id SET DEFAULT uuid_generate_v4()" in source
    assert "ADD VALUE IF NOT EXISTS 'FIRST_ANNUAL_LIST'" in source
    assert "def downgrade() -> None:" in source
    assert "forward-only" in source


def test_orm_declares_unique_constraints_already_present_in_initial_schema():
    from app.models.company import CompanyUserAccess
    from app.models.rescue import RescueStep

    company_access_constraints = {
        constraint.name for constraint in CompanyUserAccess.__table__.constraints
    }
    rescue_step_constraints = {
        constraint.name for constraint in RescueStep.__table__.constraints
    }

    assert "uq_company_user_access" in company_access_constraints
    assert "uq_rescue_step_number" in rescue_step_constraints
