"""Load effective deadline definitions from the canonical PostgreSQL ledger."""
from __future__ import annotations

import hashlib
import json
<<<<<<< HEAD
from datetime import date
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import LegalDeadlineDefinition, LegalRule, LegalRuleSourceMapping, LegalSource
=======
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    LegalDeadlineDefinition,
    LegalRule,
    LegalRuleReleaseEvent,
    LegalRuleSourceMapping,
    LegalSource,
    LegalSourceAuthentication,
)
>>>>>>> origin/main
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


<<<<<<< HEAD
=======
_DHAKA = ZoneInfo("Asia/Dhaka")


def _dhaka_date(value: datetime | None) -> date | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(_DHAKA).date()


def _deadline_definition_has_current_approval(
    definition,
    source,
    mapping,
    latest_event,
    latest_authentication,
    *,
    as_of: date,
) -> bool:
    """Require a current, append-only owner approval and source authentication.

    The mutable enabled column is not an authority source. The latest
    release event and latest source-authentication event determine runtime
    activation for the requested Dhaka business date.
    """
    if (
        definition.scope not in {"RJSC_PRIVATE_LTD", "RJSC_ONLY"}
        or not definition.form
        or definition.form.strip().upper() == "UNRESOLVED"
        or not definition.anchor_event
        or definition.anchor_event.strip().upper() == "UNRESOLVED"
        or not definition.statutory_section
        or not definition.source_url
        or not definition.source_url.startswith("https://")
        or definition.adjustment != "NONE"
        or definition.exclude_trigger_day is not True
        or bool(definition.holidays)
        or definition.counting_convention not in {"CALENDAR_DAYS", "CLEAR_DAYS"}
        or (
            definition.counting_convention == "CLEAR_DAYS"
            and definition.deadline_direction != "BEFORE_EVENT"
        )
        or latest_event is None
        or latest_authentication is None
    ):
        return False

    event = latest_event
    authentication = latest_authentication
    event_date = _dhaka_date(event.created_at)
    authentication_date = _dhaka_date(authentication.authenticated_at)
    if event_date is None or authentication_date is None:
        return False
    metadata = event.event_metadata or {}
    return bool(
        event.event_type == "PRODUCT_OWNER_APPROVED"
        and event.decision == "APPROVED"
        and event.release_scope == "DEADLINE"
        and event.deadline_definition_id == definition.id
        and event.rule_id == definition.rule_id
        and event.source_id == definition.source_id
        and event.mapping_id == definition.mapping_id
        and event_date <= as_of
        and authentication_date <= as_of
        and authentication.authentication_status == "VERIFIED_PRIMARY_SOURCE"
        and authentication.source_id == source.id
        and authentication.artifact_sha256 == source.artifact_sha256
        and authentication.authenticated_by != event.actor_id
        and metadata.get("decision_basis") == "AUTHENTICATED_SUPER_ADMIN_PRODUCT_OWNER"
        and metadata.get("reviewer_id") == str(event.actor_id)
        and metadata.get("product_release_state") == "ACTIVE"
        and metadata.get("accepted_rule_id") == definition.rule_id
        and metadata.get("source_authentication_id") == str(authentication.id)
        and metadata.get("source_authentication_status") == authentication.authentication_status
        and metadata.get("source_authentication_artifact_sha256") == authentication.artifact_sha256
        and metadata.get("source_authenticated_by") == str(authentication.authenticated_by)
        and metadata.get("source_authenticated_at") == authentication.authenticated_at.isoformat()
        and metadata.get("source_artifact_sha256") == source.artifact_sha256
        and metadata.get("source_artifact_uri") == source.artifact_uri
        and metadata.get("source_version") == source.version_label
        and metadata.get("provision_citation") == mapping.provision_citation
        and metadata.get("effective_from") == (
            source.effective_from.isoformat() if source.effective_from else None
        )
        and metadata.get("effective_to") == (
            source.effective_to.isoformat() if source.effective_to else None
        )
    )


>>>>>>> origin/main
async def load_deadline_registry(
    session: AsyncSession,
    *,
    as_of: date,
) -> tuple[DeadlineDefinition, ...]:
<<<<<<< HEAD
    """Load the active-period deadline rows and fail if an in-scope deadline is absent.

    The legal deadline table remains authoritative. A missing normalized period,
    disabled scope, unresolved counting convention or unverified holiday policy
    causes evaluation to return INSUFFICIENT_DATA; missing rows fail startup.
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

=======
    """Load effective deadline rows without making registry completeness a startup gate.

    Missing, disabled, unresolved, or unsupported definitions remain unavailable
    to evaluation and therefore produce INSUFFICIENT_DATA for affected rules.
    Ambiguous duplicate definitions remain a configuration error.
    """
    # Missing/inactive catalogue entries remain unavailable to evaluation;
    # they must not prevent API or worker startup.
>>>>>>> origin/main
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
        select(LegalDeadlineDefinition, LegalSource, LegalRuleSourceMapping)
        .join(LegalSource, LegalSource.id == LegalDeadlineDefinition.source_id)
        .join(
            LegalRuleSourceMapping,
            LegalRuleSourceMapping.id == LegalDeadlineDefinition.mapping_id,
        )
        .where(
            LegalRuleSourceMapping.rule_id == LegalDeadlineDefinition.rule_id,
            LegalRuleSourceMapping.source_id == LegalDeadlineDefinition.source_id,
            LegalDeadlineDefinition.rule_id.in_(in_scope_deadline_ids),
            LegalDeadlineDefinition.effective_from <= as_of,
            or_(
                LegalDeadlineDefinition.effective_to.is_(None),
                LegalDeadlineDefinition.effective_to > as_of,
            ),
        )
        .order_by(
            LegalDeadlineDefinition.rule_id,
            LegalDeadlineDefinition.event_type,
            LegalDeadlineDefinition.effective_from.desc(),
        )
    )

<<<<<<< HEAD
    definitions: list[DeadlineDefinition] = []
    for definition, source, mapping in result.all():
        unit = (definition.unit or "DAY").upper()
        days = definition.deadline_days
        if days is None and unit in {"DAY", "DAYS"}:
            days = definition.offset
        definitions.append(
            DeadlineDefinition(
                rule_id=definition.rule_id,
=======
    rows = result.all()
    definition_ids = [definition.id for definition, _source, _mapping in rows]
    source_ids = {source.id for _definition, source, _mapping in rows}

    latest_events: dict[object, LegalRuleReleaseEvent] = {}
    latest_authentications: dict[tuple[object, str | None], LegalSourceAuthentication] = {}
    if definition_ids:
        event_rows = (
            await session.execute(
                select(LegalRuleReleaseEvent)
                .where(
                    LegalRuleReleaseEvent.deadline_definition_id.in_(definition_ids),
                    LegalRuleReleaseEvent.release_scope == "DEADLINE",
                    LegalRuleReleaseEvent.decision.in_(["APPROVED", "REVOKED"]),
                )
                .order_by(LegalRuleReleaseEvent.sequence_no.desc())
            )
        ).scalars().all()
        for event in event_rows:
            event_date = _dhaka_date(event.created_at)
            if event_date is not None and event_date <= as_of:
                latest_events.setdefault(event.deadline_definition_id, event)

    if source_ids:
        authentication_rows = (
            await session.execute(
                select(LegalSourceAuthentication)
                .where(LegalSourceAuthentication.source_id.in_(source_ids))
                .order_by(LegalSourceAuthentication.sequence_no.desc())
            )
        ).scalars().all()
        for authentication in authentication_rows:
            authentication_date = _dhaka_date(authentication.authenticated_at)
            if authentication_date is not None and authentication_date <= as_of:
                latest_authentications.setdefault(
                    (authentication.source_id, authentication.artifact_sha256),
                    authentication,
                )

    definitions: list[DeadlineDefinition] = []
    for definition, source, mapping in rows:
        latest_event = latest_events.get(definition.id)
        latest_authentication = latest_authentications.get(
            (source.id, source.artifact_sha256)
        )
        approved = _deadline_definition_has_current_approval(
            definition,
            source,
            mapping,
            latest_event,
            latest_authentication,
            as_of=as_of,
        )
        stored_unit = (definition.unit or "DAY").upper()
        unit = "DAY" if stored_unit == "CLEAR_DAYS" else stored_unit
        days = definition.deadline_days
        if days is None and stored_unit in {"DAY", "DAYS", "CLEAR_DAYS"}:
            days = definition.offset
        direction = "BEFORE_EVENT" if stored_unit == "CLEAR_DAYS" else definition.deadline_direction
        convention = "CLEAR_DAYS" if stored_unit == "CLEAR_DAYS" else definition.counting_convention
        definitions.append(
            DeadlineDefinition(
                rule_id=definition.rule_id,
                event_type=definition.event_type,
>>>>>>> origin/main
                form=definition.form or "UNRESOLVED",
                anchor_event=definition.anchor_event or "UNRESOLVED",
                deadline_days=days,
                deadline_unit=unit,
                deadline_value=(
<<<<<<< HEAD
                    definition.offset if unit in {"MONTH", "MONTHS"} else None
                ),
                deadline_direction=definition.deadline_direction,
                counting_convention=definition.counting_convention,
=======
                    definition.offset if unit in {"MONTH", "MONTHS", "YEAR", "YEARS"} else None
                ),
                deadline_direction=direction,
                counting_convention=convention,
>>>>>>> origin/main
                adjustment=definition.adjustment,
                exclude_trigger_day=definition.exclude_trigger_day,
                holiday_calendar_version=definition.holiday_calendar_version,
                holiday_source_citation=definition.holiday_source_citation,
                holiday_dates_present=bool(definition.holidays),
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
<<<<<<< HEAD
                enabled=definition.enabled,
                source_sha256=source.artifact_sha256,
=======
                enabled=approved,
                source_sha256=source.artifact_sha256,
                effective_from=definition.effective_from,
                effective_to=definition.effective_to,
>>>>>>> origin/main
            )
        )

    validate_deadline_registry(
        definitions,
        in_scope_deadline_rule_ids=in_scope_deadline_ids,
    )
    configure_deadline_registry(definitions)
    return tuple(definitions)
