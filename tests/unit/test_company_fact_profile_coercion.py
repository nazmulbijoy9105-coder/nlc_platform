from datetime import date

import pytest

from app.compliance.fact_provenance import coerce_company_profile_fact_value


def test_date_fact_json_string_is_coerced_to_profile_date() -> None:
    value = coerce_company_profile_fact_value(
        "registered_office_change_date",
        "2026-11-01",
    )
    assert value == date(2026, 11, 1)


def test_invalid_date_fact_is_rejected_before_rule_evaluation() -> None:
    with pytest.raises(ValueError, match="ISO date"):
        coerce_company_profile_fact_value(
            "registered_office_change_date",
            "not-a-date",
        )


def test_null_is_rejected_for_non_nullable_profile_field() -> None:
    with pytest.raises(ValueError, match="cannot be null"):
        coerce_company_profile_fact_value("company_type", None)


def test_new_85_rule_fact_fields_are_exposed_as_typed_company_profile_inputs() -> None:
    assert coerce_company_profile_fact_value("agm_date", "2026-06-30") == date(2026, 6, 30)
    assert coerce_company_profile_fact_value("form_xviii_filed_date", "2026-07-10") == date(2026, 7, 10)
    assert coerce_company_profile_fact_value("director_appointed", "true") is True
    assert coerce_company_profile_fact_value("appointment_delay_days", "5") == 5
    assert coerce_company_profile_fact_value("director_name", "Example Director") == "Example Director"


def test_invalid_new_rule_input_fields_are_rejected() -> None:
    with pytest.raises(ValueError, match="ISO date"):
        coerce_company_profile_fact_value("agm_date", "not-a-date")
    with pytest.raises(ValueError, match="boolean"):
        coerce_company_profile_fact_value("director_appointed", "maybe")
