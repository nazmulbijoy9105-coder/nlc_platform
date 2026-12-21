"""Load effective deadline definitions from the canonical PostgreSQL ledger."""
from __future__ import annotations

import hashlib
import json
from datetime import date
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import LegalDeadlineDefinition, LegalRule, LegalRuleSourceMapping, LegalSource
from app.models.legal_provenance import LegalRuleReleaseEvent
from app.models.enums import RuleType
from canonical_architecture.rjsc_scope import (
    RJSC_DEADLINE_RULE_IDS,
    RJSC_IN_SCOPE_RULE_IDS,
    RJSC_NO_DEADLINE_RULE_IDS,
)

from .deadlines import (
    DeadlineDefinition,
    configure_deadline_registry,
    validate_deadline_registry,
)




def _deadline_activation_is_authorized(
    definition,
    source,
    mapping,
    legal_rule,
    latest_event,
    legal_metadata,
) -> bool:
    """Require the current persisted approval snapshot before using an enabled row."""
    if not definition.enabled or latest_event is None:
        return False
    metadata = (
        latest_event.event_metadata
        if isinstance(latest_event.event_metadata, dict) else {}
    )
    legal_source = getattr(legal_metadata, "legal_source", None)
    source_hash = source.artifact_sha256
    digest_is_valid = (
        isinstance(source_hash, str)
        and len(source_hash) == 64
        and all(character in "0123456789abcdef" for character in source_hash)
    )
    expected_definition_version = (
        f"{definition.effective_from.isoformat()}:"
        f"{definition.effective_to.isoformat() if definition.effective_to else 'open'}"
    )
    source_interval_contains_definition = (
        source.effective_from is not None
        and definition.effective_from >= source.effective_from
        and (
            source.effective_to is None
            or (
                definition.effective_to is not None
                and definition.effective_to <= source.effective_to
            )
        )
    )
    verified_source_record = bool(
        legal_source is not None
        and legal_source.source_status == "VERIFIED_PRIMARY_SOURCE"
        and legal_source.official_source_uri == source.official_url
        and legal_source.source_text_sha256 == source_hash
        and legal_source.source_verified_by
        and legal_source.source_verified_at is not None
        and legal_source.source_verification_rationale
        and legal_source.operative_interval_status == "RESOLVED"
        and legal_source.operative_interval_from is not None
        and legal_source.legal_validation_status == "SOURCE_AND_TEMPORAL_VALIDATION_COMPLETE"
        and mapping.provision_citation in legal_source.candidate_provisions
        and definition.effective_from >= legal_source.operative_interval_from
        and (
            legal_source.operative_interval_to_exclusive is None
            or (
                definition.effective_to is not None
                and definition.effective_to < legal_source.operative_interval_to_exclusive
            )
        )
    )
    return bool(
        verified_source_record
        and latest_event.event_type == "PRODUCT_OWNER_APPROVED"
        and latest_event.release_scope == "DEADLINE"
        and latest_event.decision == "APPROVED"
        and latest_event.created_at is not None
        and latest_event.actor_id is not None
        and latest_event.rule_id == definition.rule_id
        and latest_event.source_id == definition.source_id
        and latest_event.mapping_id == definition.mapping_id
        and latest_event.deadline_definition_id == definition.id
        and legal_rule.verification_status == "VERIFIED"
        and mapping.mapping_kind == "DEADLINE_BASIS"
        and bool(mapping.provision_citation and mapping.provision_citation.strip())
        and bool(mapping.rationale and mapping.rationale.strip())
        and digest_is_valid
        and isinstance(source.artifact_uri, str)
        and source.artifact_uri.startswith("https://")
        and source_interval_contains_definition
        and definition.source_url == source.official_url
        and metadata.get("reviewer_id") == str(latest_event.actor_id)
        and metadata.get("reviewer_role") == "SUPER_ADMIN"
        and metadata.get("accepted_rule_id") == definition.rule_id
        and metadata.get("source_version") == source.version_label
        and metadata.get("source_artifact_sha256") == source_hash
        and metadata.get("source_artifact_uri") == source.artifact_uri
        and metadata.get("effective_from") == source.effective_from.isoformat()
        and metadata.get("effective_to") == (
            source.effective_to.isoformat() if source.effective_to else None
        )
        and metadata.get("provision_citation") == mapping.provision_citation
        and metadata.get("mapping_rationale") == mapping.rationale
        and metadata.get("deadline_effective_from") == definition.effective_from.isoformat()
        and metadata.get("deadline_effective_to") == (
            definition.effective_to.isoformat() if definition.effective_to else None
        )
        and metadata.get("deadline_definition_version") == expected_definition_version
        and metadata.get("deadline_event_type") == definition.event_type
        and metadata.get("deadline_anchor_event") == definition.anchor_event
        and metadata.get("deadline_form") == definition.form
        and metadata.get("deadline_scope") == definition.scope
        and metadata.get("deadline_offset") == definition.offset
        and metadata.get("deadline_unit") == definition.unit
        and metadata.get("deadline_direction") == definition.deadline_direction
        and metadata.get("deadline_counting_convention") == definition.counting_convention
        and metadata.get("deadline_days") == definition.deadline_days
        and metadata.get("deadline_exclude_trigger_day") == definition.exclude_trigger_day
        and metadata.get("deadline_adjustment") == definition.adjustment
        and metadata.get("deadline_weekend_days") == definition.weekend_days
        and metadata.get("deadline_holidays") == definition.holidays
        and metadata.get("deadline_holiday_calendar_complete") == definition.holiday_calendar_complete
        and metadata.get("deadline_holiday_calendar_start") == (
            definition.holiday_calendar_start.isoformat()
            if definition.holiday_calendar_start else None
        )
        and metadata.get("deadline_holiday_calendar_end") == (
            definition.holiday_calendar_end.isoformat()
            if definition.holiday_calendar_end else None
        )
        and metadata.get("deadline_holiday_calendar_version") == definition.holiday_calendar_version
        and metadata.get("deadline_holiday_source_citation") == definition.holiday_source_citation
    )


async def load_deadline_registry(
    session: AsyncSession,
    *,
    as_of: date,
    install: bool = True,
    require_complete: bool = False,
) -> tuple[DeadlineDefinition, ...]:
    """Load all versioned deadline candidates; only currently approved rows activate.

    Historical rows are retained so an event is evaluated under the legal version
    effective on its event date. Missing or unapproved definitions remain
    INSUFFICIENT_DATA; they do not prevent a fresh database or API process from
    starting. Pass install=False to avoid replacing the process default snapshot.
    """
    active_result = await session.execute(
        select(LegalRule.rule_id).where(LegalRule.is_active.is_(True))
    )
    active_rule_ids = set(active_result.scalars().all())
    missing_catalogue_rules = set(RJSC_DEADLINE_RULE_IDS) - active_rule_ids
    if missing_catalogue_rules:
        raise RuntimeError(
            "deadline tracker rules are missing or inactive in the legal catalogue: "
            f"{sorted(missing_catalogue_rules)}"
        )

    persisted_definition_rule_result = await session.execute(
        select(LegalDeadlineDefinition.rule_id).distinct()
    )
    persisted_definition_rule_ids = set(persisted_definition_rule_result.scalars().all())
    invalid_persisted_rule_ids = persisted_definition_rule_ids - set(RJSC_DEADLINE_RULE_IDS)
    if invalid_persisted_rule_ids:
        raise RuntimeError(
            "deadline definitions exist for rules outside the RJSC deadline tracker: "
            f"{sorted(invalid_persisted_rule_ids)}"
        )

    # Detect prohibited legacy/manual rows before filtering to the tracker set.
    prohibited_result = await session.execute(
        select(LegalDeadlineDefinition.rule_id).where(
            LegalDeadlineDefinition.rule_id.in_(sorted(RJSC_NO_DEADLINE_RULE_IDS))
        )
    )
    prohibited_rule_ids = set(prohibited_result.scalars().all())
    if prohibited_rule_ids:
        raise RuntimeError(
            "deadline definitions are prohibited for no-deadline RJSC rules: "
            f"{sorted(prohibited_rule_ids)}"
        )

    rule_result = await session.execute(
        select(LegalRule.rule_id).where(
            LegalRule.rule_type == RuleType.DEADLINE,
            LegalRule.is_active.is_(True),
        )
    )
    active_deadline_type_ids = set(rule_result.scalars().all()) & set(RJSC_IN_SCOPE_RULE_IDS)
    unexpected_deadline_types = active_deadline_type_ids - set(RJSC_DEADLINE_RULE_IDS)
    invalid_deadline_ids = active_deadline_type_ids & set(RJSC_NO_DEADLINE_RULE_IDS)
    if unexpected_deadline_types or invalid_deadline_ids:
        raise RuntimeError(
            "legal catalogue deadline type and tracker deadline set diverge: "
            f"unexpected={sorted(unexpected_deadline_types)}, "
            f"no_deadline={sorted(invalid_deadline_ids)}"
        )
    in_scope_deadline_ids = sorted(RJSC_DEADLINE_RULE_IDS)

    result = await session.execute(
        select(LegalDeadlineDefinition, LegalSource, LegalRuleSourceMapping, LegalRule)
        .join(LegalSource, LegalSource.id == LegalDeadlineDefinition.source_id)
        .join(
            LegalRuleSourceMapping,
            LegalRuleSourceMapping.id == LegalDeadlineDefinition.mapping_id,
        )
        .join(LegalRule, LegalRule.rule_id == LegalDeadlineDefinition.rule_id)
        .where(
            LegalRuleSourceMapping.rule_id == LegalDeadlineDefinition.rule_id,
            LegalRuleSourceMapping.source_id == LegalDeadlineDefinition.source_id,
            LegalDeadlineDefinition.rule_id.in_(in_scope_deadline_ids),
        )
        .order_by(
            LegalDeadlineDefinition.rule_id,
            LegalDeadlineDefinition.event_type,
            LegalDeadlineDefinition.effective_from.desc(),
        )
    )
    definition_rows = result.all()
    definition_ids = [row[0].id for row in definition_rows]
    from canonical_architecture.legal_rule_metadata import LEGAL_RULE_METADATA_REGISTRY

    approval_events: dict[object, LegalRuleReleaseEvent] = {}
    if definition_ids:
        event_result = await session.execute(
            select(LegalRuleReleaseEvent)
            .where(
                LegalRuleReleaseEvent.release_scope == "DEADLINE",
                LegalRuleReleaseEvent.deadline_definition_id.in_(definition_ids),
            )
            .order_by(LegalRuleReleaseEvent.sequence_no.asc())
        )
        for event in event_result.scalars().all():
            approval_events[event.deadline_definition_id] = event


    definitions: list[DeadlineDefinition] = []
    for definition, source, mapping, legal_rule in definition_rows:
        if mapping.rule_id != definition.rule_id or mapping.source_id != definition.source_id:
            raise RuntimeError(
                f"deadline provenance mismatch for definition {definition.id}: "
                "mapping rule/source does not match deadline rule/source"
            )
        stored_unit = (definition.unit or "DAY").upper()
        unit = "DAY" if stored_unit in {"DAYS", "CLEAR_DAYS"} else (
            "MONTH" if stored_unit == "MONTHS" else stored_unit
        )
        days = definition.deadline_days
        if days is None and stored_unit in {"DAY", "DAYS", "CLEAR_DAYS"}:
            days = definition.offset
        holiday_dates = frozenset(
            date.fromisoformat(str(item)) for item in (definition.holidays or [])
        )
        definitions.append(
            DeadlineDefinition(
                rule_id=definition.rule_id,
                event_type=definition.event_type or "",
                effective_from=definition.effective_from,
                effective_to=definition.effective_to,
                source_effective_from=source.effective_from,
                source_effective_to=source.effective_to,
                form=definition.form or "UNRESOLVED",
                anchor_event=definition.anchor_event or "UNRESOLVED",
                deadline_days=days,
                deadline_unit=unit,
                deadline_value=(
                    definition.offset if stored_unit in {"MONTH", "MONTHS"} else None
                ),
                deadline_direction=definition.deadline_direction,
                counting_convention=(
                    "CLEAR_DAYS" if stored_unit == "CLEAR_DAYS"
                    else definition.counting_convention
                ),
                adjustment=definition.adjustment,
                exclude_trigger_day=definition.exclude_trigger_day,
                holiday_calendar_version=definition.holiday_calendar_version,
                holiday_source_citation=definition.holiday_source_citation,
                holiday_calendar_complete=definition.holiday_calendar_complete,
                holiday_calendar_start=definition.holiday_calendar_start,
                holiday_calendar_end=definition.holiday_calendar_end,
                holiday_dates_present=bool(holiday_dates),
                holiday_dates=holiday_dates,
                weekend_days=frozenset(int(item) for item in (definition.weekend_days or [])),
                holiday_data_hash=hashlib.sha256(
                    json.dumps(
                        definition.holidays,
                        sort_keys=True,
                        separators=(",", ":"),
                        ensure_ascii=False,
                        default=str,
                    ).encode("utf-8")
                ).hexdigest(),
                statutory_section=(
                    definition.statutory_section or mapping.provision_citation
                ),
                source_url=definition.source_url or source.official_url,
                scope=definition.scope,
                definition_version=(
                    f"{definition.effective_from.isoformat()}:"
                    f"{definition.effective_to.isoformat() if definition.effective_to else 'open'}"
                ),
                enabled=_deadline_activation_is_authorized(
                    definition, source, mapping, legal_rule,
                    approval_events.get(definition.id),
                    LEGAL_RULE_METADATA_REGISTRY.get(definition.rule_id),
                ),
                source_sha256=source.artifact_sha256,
            )
        )

    validate_deadline_registry(
        definitions,
        in_scope_deadline_rule_ids=in_scope_deadline_ids,
        require_complete=require_complete,
    )
    snapshot = tuple(definitions)
    if install:
        configure_deadline_registry(snapshot)
    return snapshot
