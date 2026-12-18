from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from app.rule_engine.deadline_repository import _deadline_activation_is_authorized


ROOT = Path(__file__).resolve().parents[2]


def _fixture():
    rule_id = "AGM-001"
    definition_id, source_id, mapping_id, actor_id = (uuid4() for _ in range(4))
    definition = SimpleNamespace(
        id=definition_id,
        rule_id=rule_id,
        source_id=source_id,
        mapping_id=mapping_id,
        enabled=True,
        effective_from=date(2020, 1, 1),
        effective_to=None,
        event_type="FIRST_AGM",
        anchor_event="incorporation_date",
        form="FORM_XII",
        scope="RJSC_PRIVATE_LTD",
        offset=18,
        unit="MONTHS",
        deadline_direction="AFTER_EVENT",
        counting_convention="CALENDAR_DAYS",
        deadline_days=None,
        exclude_trigger_day=True,
        adjustment="NONE",
        weekend_days=[],
        holidays=[],
        holiday_calendar_complete=False,
        holiday_calendar_start=None,
        holiday_calendar_end=None,
        holiday_calendar_version=None,
        holiday_source_citation=None,
        source_url="https://bdlaws.minlaw.gov.bd/act-788.html",
    )
    source = SimpleNamespace(
        id=source_id,
        official_url=definition.source_url,
        artifact_sha256="a" * 64,
        artifact_uri="https://artifacts.example/source.pdf",
        effective_from=date(1994, 9, 12),
        effective_to=None,
        version_label="verified-version",
    )
    mapping = SimpleNamespace(
        id=mapping_id,
        rule_id=rule_id,
        source_id=source_id,
        mapping_kind="DEADLINE_BASIS",
        provision_citation="Companies Act 1994, section 81(1)",
        rationale="Exact statutory provision mapping for the first AGM deadline.",
    )
    legal_rule = SimpleNamespace(verification_status="VERIFIED")
    legal_source = SimpleNamespace(
        source_status="VERIFIED_PRIMARY_SOURCE",
        official_source_uri=source.official_url,
        source_text_sha256=source.artifact_sha256,
        source_verified_by="Independent source reviewer",
        source_verified_at=date(2026, 1, 1),
        source_verification_rationale="Exact primary source bytes and provision checked.",
        operative_interval_status="RESOLVED",
        operative_interval_from=date(1994, 9, 12),
        operative_interval_to_exclusive=None,
        legal_validation_status="SOURCE_AND_TEMPORAL_VALIDATION_COMPLETE",
        candidate_provisions=(mapping.provision_citation,),
    )
    legal_metadata = SimpleNamespace(legal_source=legal_source)
    metadata = {
        "reviewer_id": str(actor_id),
        "reviewer_name": "Authorized Reviewer",
        "reviewer_role": "SUPER_ADMIN",
        "accepted_rule_id": rule_id,
        "source_version": source.version_label,
        "source_artifact_sha256": source.artifact_sha256,
        "source_artifact_uri": source.artifact_uri,
        "effective_from": source.effective_from.isoformat(),
        "effective_to": None,
        "provision_citation": mapping.provision_citation,
        "mapping_rationale": mapping.rationale,
        "deadline_effective_from": definition.effective_from.isoformat(),
        "deadline_effective_to": None,
        "deadline_definition_version": "2020-01-01:open",
        "deadline_event_type": definition.event_type,
        "deadline_anchor_event": definition.anchor_event,
        "deadline_form": definition.form,
        "deadline_scope": definition.scope,
        "deadline_offset": definition.offset,
        "deadline_unit": definition.unit,
        "deadline_direction": definition.deadline_direction,
        "deadline_counting_convention": definition.counting_convention,
        "deadline_days": None,
        "deadline_exclude_trigger_day": True,
        "deadline_adjustment": "NONE",
        "deadline_weekend_days": [],
        "deadline_holidays": [],
        "deadline_holiday_calendar_complete": False,
        "deadline_holiday_calendar_start": None,
        "deadline_holiday_calendar_end": None,
        "deadline_holiday_calendar_version": None,
        "deadline_holiday_source_citation": None,
    }
    event = SimpleNamespace(
        event_type="PRODUCT_OWNER_APPROVED",
        release_scope="DEADLINE",
        decision="APPROVED",
        created_at=datetime.now(timezone.utc),
        actor_id=actor_id,
        rule_id=rule_id,
        source_id=source_id,
        mapping_id=mapping_id,
        deadline_definition_id=definition_id,
        event_metadata=metadata,
    )
    return definition, source, mapping, legal_rule, event, legal_metadata


def test_enabled_deadline_requires_matching_persisted_super_admin_approval():
    assert _deadline_activation_is_authorized(*_fixture())


def test_enabled_deadline_without_approval_fails_closed():
    definition, source, mapping, legal_rule, _, legal_metadata = _fixture()
    assert not _deadline_activation_is_authorized(
        definition, source, mapping, legal_rule, None, legal_metadata
    )


def test_enabled_deadline_rejects_revoked_or_mismatched_approval():
    definition, source, mapping, legal_rule, event, legal_metadata = _fixture()
    event.event_type = "PRODUCT_OWNER_REVOKED"
    event.decision = "REVOKED"
    assert not _deadline_activation_is_authorized(
        definition, source, mapping, legal_rule, event, legal_metadata
    )
    event.event_type = "PRODUCT_OWNER_APPROVED"
    event.decision = "APPROVED"
    event.event_metadata["source_artifact_sha256"] = "b" * 64
    assert not _deadline_activation_is_authorized(
        definition, source, mapping, legal_rule, event, legal_metadata
    )


def test_enabled_deadline_requires_independent_legal_verification():
    definition, source, mapping, legal_rule, event, legal_metadata = _fixture()
    legal_rule.verification_status = "PENDING"
    assert not _deadline_activation_is_authorized(
        definition, source, mapping, legal_rule, event, legal_metadata
    )


def test_enabled_deadline_requires_authenticated_source_and_resolved_interval():
    definition, source, mapping, legal_rule, event, legal_metadata = _fixture()
    legal_metadata.legal_source.source_status = "UNVERIFIED_CANDIDATE"
    assert not _deadline_activation_is_authorized(
        definition, source, mapping, legal_rule, event, legal_metadata
    )


def test_deadline_approval_is_bound_to_every_calculation_field():
    mutations = {
        "deadline_exclude_trigger_day": False,
        "deadline_adjustment": "FOLLOWING",
        "deadline_weekend_days": [4, 5],
        "deadline_holidays": ["2026-01-01"],
        "deadline_holiday_calendar_complete": True,
        "deadline_holiday_calendar_start": "2026-01-01",
        "deadline_holiday_calendar_end": "2026-12-31",
        "deadline_holiday_calendar_version": "BD-2026-v1",
        "deadline_holiday_source_citation": "Official calendar citation",
    }
    for key, value in mutations.items():
        definition, source, mapping, legal_rule, event, legal_metadata = _fixture()
        event.event_metadata[key] = value
        assert not _deadline_activation_is_authorized(
            definition, source, mapping, legal_rule, event, legal_metadata
        ), key


def test_repository_rejects_persisted_rows_for_no_deadline_rules_before_tracker_filtering():
    source = (
        (ROOT / "app/rule_engine/deadline_repository.py").read_text(encoding="utf-8")
    )
    guard = source.index("prohibited_result = await session.execute")
    tracker_filter = source.index("in_scope_deadline_ids = sorted(RJSC_DEADLINE_RULE_IDS)")
    assert guard < tracker_filter
    assert "LegalDeadlineDefinition.rule_id.in_(sorted(RJSC_NO_DEADLINE_RULE_IDS))" in source
    assert "deadline definitions are prohibited for no-deadline RJSC rules" in source


def test_staging_rehearsal_head_matches_latest_deadline_migration():
    script = (
        (ROOT / "scripts/rehearse_neon_staging_fresh_install.py").read_text(encoding="utf-8")
    )
    migration = (
        (ROOT / "alembic/versions/0151_first_annual_list_provenance.py").read_text(encoding="utf-8")
    )
    assert 'EXPECTED_HEAD = "0151_first_annual_list_provenance"' in script
    assert 'revision = "0151_first_annual_list_provenance"' in migration
    assert 'down_revision = "0150_merge_audit_deadlines"' in migration
