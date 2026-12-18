"""Unit-test-only deadline registry fixtures.

These definitions exercise evaluator mechanics with synthetic source hashes.
They are never loaded by the application or used for production authorization.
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
            exclude_trigger_day=True,
            source_sha256="a" * 64,
        )
        for rule_id, form, anchor, days, section in rows
    )
    yield
    configure_deadline_registry(())
