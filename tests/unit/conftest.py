"""Unit-test-only deadline registry fixtures.

These definitions exercise evaluator mechanics with synthetic source hashes.
They are never loaded by the application or used for production authorization.
"""Synthetic deadline registry for unit tests only.

These rows exercise deadline arithmetic and evaluator wiring. They are not
legal authority, are never loaded by API/worker runtime, and do not authorize
score release. Unresolved definitions remain disabled.
"""
from __future__ import annotations

import pytest

from app.rule_engine.deadlines import DeadlineDefinition, configure_deadline_registry


@pytest.fixture(autouse=True)
def _synthetic_deadline_registry_for_unit_tests():
    rows = [
        ("CAP-002", "FORM_XVIII", "charge_creation_date", 21, "Section 159(1)"),
        ("CHG-001", "FORM_XXVIII", "charge_satisfaction_date", 21, "Section 172(1)"),
        ("DIR-001", "FORM_XII", "director_appointment_date", 14, "Section 115(2)"),
        ("DIR-002", "FORM_XII", "director_cessation_date", 14, "Section 115(2)"),
        ("DIR-003", "FORM_XII", "director_appointment_date", 14, "Section 115(2)"),
        ("DIR-004", "FORM_XII", "director_cessation_date", 14, "Section 115(2)"),
        ("DIR-007", "FORM_IX", "director_appointment_date", 30, "Section 93(2)"),
        ("AR-001", "SCHEDULE_X", "agm_date", 21, "Section 36"),
        ("AR-002", "SCHEDULE_X", "agm_date", 21, "Section 36"),
        ("AR-003", "SCHEDULE_X", "agm_date", 21, "Section 36"),
        ("AR-004", "SCHEDULE_X", "agm_date", 21, "Section 36"),
        ("OFF-001", "FORM_VI", "registered_office_change_date", 28, "Section 77"),
        ("SH-001", "FORM_XV", "share_allotment_date", 60, "Section 151"),
        ("SH-002", "SHARE_CERTIFICATE_REGISTER", "share_allotment_date", 90, "Section 149"),
        ("SH-003", "FORM_IV", "capital_increase_date", 15, "Section 56"),
        ("CAP-001", "FORM_VIII", "resolution_date", 15, "Section 88(1)"),
        ("CAP-004", "FORM_VIII", "resolution_date", 15, "Section 88(1)"),
        ("STR-001", "FORM_VIII", "resolution_date", 15, "Section 88(1)"),
        ("STR-002", "FORM_VIII", "resolution_date", 15, "Section 88(1)"),
        ("STR-003", "FORM_VIII", "resolution_date", 15, "Section 88(1)"),
        ("ACC-001", "BALANCE_SHEET", "agm_date", 30, "Part V"),
        ("ACC-002", "PROFIT_AND_LOSS_ACCOUNT", "agm_date", 30, "Section 190"),
        ("AUD-001", "FORM_23B", "appointment_information_received_date", 30, "Section 210(2)"),
def synthetic_deadline_registry_for_unit_tests():
    rows = [
        # rule_id, form, anchor, unit, value, section, enabled, direction, counting
        ("ACC-001", "UNRESOLVED", "UNRESOLVED", "DAY", None, "Section 183", False, "AFTER_EVENT", "CALENDAR_DAYS"),
        ("ACC-002", "UNRESOLVED", "UNRESOLVED", "DAY", None, "Section 190", False, "AFTER_EVENT", "CALENDAR_DAYS"),
        ("AGM-001", "AGM_RECORD", "incorporation_date", "MONTH", 18, "Section 81(1)", True, "AFTER_EVENT", "CALENDAR_DAYS"),
        ("AGM-002", "AGM_RECORD", "last_agm_date", "MONTH", 15, "Section 81(1)", True, "AFTER_EVENT", "CALENDAR_DAYS"),
        ("AGM-003", "AGM_NOTICE", "agm_scheduled_date", "DAY", 21, "Section 85", True, "BEFORE_EVENT", "CLEAR_DAYS"),
        ("AGM-004", "AGM_NOTICE", "agm_scheduled_date", "DAY", 21, "Section 85", True, "BEFORE_EVENT", "CLEAR_DAYS"),
        ("AR-001", "UNRESOLVED", "UNRESOLVED", "DAY", None, "Section 36", False, "AFTER_EVENT", "CALENDAR_DAYS"),
        ("AR-002", "UNRESOLVED", "UNRESOLVED", "DAY", None, "Section 36", False, "AFTER_EVENT", "CALENDAR_DAYS"),
        ("AR-003", "UNRESOLVED", "UNRESOLVED", "DAY", None, "Section 36", False, "AFTER_EVENT", "CALENDAR_DAYS"),
        ("AR-004", "UNRESOLVED", "UNRESOLVED", "DAY", None, "Section 36", False, "AFTER_EVENT", "CALENDAR_DAYS"),
        ("AUD-001", "UNRESOLVED", "UNRESOLVED", "DAY", None, "Section 210", False, "AFTER_EVENT", "CALENDAR_DAYS"),
        ("CAP-002", "FORM_XVIII", "charge_creation_date", "DAY", 21, "Section 159(1)", True, "AFTER_EVENT", "CALENDAR_DAYS"),
        ("CAP-004", "FORM_VIII", "special_resolution_date", "DAY", 15, "Section 88(1)", True, "AFTER_EVENT", "CALENDAR_DAYS"),
        ("CHG-001", "FORM_XXVIII", "charge_satisfaction_date", "DAY", 21, "Section 172(1)", True, "AFTER_EVENT", "CALENDAR_DAYS"),
        ("DIR-001", "FORM_XII", "director_appointment_date", "DAY", 14, "Section 115(2)", True, "AFTER_EVENT", "CALENDAR_DAYS"),
        ("DIR-002", "FORM_XII", "director_cessation_date", "DAY", 14, "Section 115(2)", True, "AFTER_EVENT", "CALENDAR_DAYS"),
        ("DIR-003", "FORM_XII", "director_appointment_date", "DAY", 14, "Section 115(2)", True, "AFTER_EVENT", "CALENDAR_DAYS"),
        ("DIR-004", "FORM_XII", "director_cessation_date", "DAY", 14, "Section 115(2)", True, "AFTER_EVENT", "CALENDAR_DAYS"),
        ("DIR-007", "FORM_IX", "director_appointment_date", "DAY", 30, "Section 93(2)", True, "AFTER_EVENT", "CALENDAR_DAYS"),
        ("INC-001", "UNRESOLVED", "UNRESOLVED", "DAY", None, "Section 23", False, "AFTER_EVENT", "CALENDAR_DAYS"),
        ("INC-003", "UNRESOLVED", "UNRESOLVED", "DAY", None, "Sections 90(1)-(2)", False, "AFTER_EVENT", "CALENDAR_DAYS"),
        ("OFF-001", "FORM_VI", "registered_office_change_date", "DAY", 28, "Section 77", True, "AFTER_EVENT", "CALENDAR_DAYS"),
        ("SH-001", "FORM_XV", "share_allotment_date", "DAY", 60, "Section 151", True, "AFTER_EVENT", "CALENDAR_DAYS"),
        ("SH-003", "FORM_IV", "capital_increase_date", "DAY", 15, "Section 56", True, "AFTER_EVENT", "CALENDAR_DAYS"),
        ("STR-001", "FORM_VIII", "resolution_date", "DAY", 15, "Section 88(1)", True, "AFTER_EVENT", "CALENDAR_DAYS"),
        ("STR-002", "FORM_VIII", "resolution_date", "DAY", 15, "Section 88(1)", True, "AFTER_EVENT", "CALENDAR_DAYS"),
        ("STR-003", "FORM_VIII", "resolution_date", "DAY", 15, "Section 88(1)", True, "AFTER_EVENT", "CALENDAR_DAYS"),
    ]
    configure_deadline_registry(
        DeadlineDefinition(
            rule_id=rule_id,
            form=form,
            anchor_event=anchor,
            deadline_days=days,
            statutory_section=section,
            source_url="https://example.invalid/test-only-source",
            scope="RJSC_ONLY",
            definition_version="unit-test-only",
            enabled=True,
            source_sha256="a" * 64,
        )
        for rule_id, form, anchor, days, section in rows
            deadline_days=value if unit == "DAY" else None,
            deadline_unit=unit,
            deadline_value=value if unit == "MONTH" else None,
            deadline_direction=direction,
            counting_convention=counting,
            statutory_section=section,
            source_url="https://example.invalid/test-only",
            scope="RJSC_ONLY",
            definition_version="synthetic-unit-test-only",
            enabled=enabled,
            source_sha256="a" * 64 if enabled else None,
        )
        for rule_id, form, anchor, unit, value, section, enabled, direction, counting in rows
    )
    yield
    configure_deadline_registry(())
