"""Load effective deadline definitions from the canonical PostgreSQL ledger."""
from __future__ import annotations

import hashlib
import json
from datetime import date
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import LegalDeadlineDefinition, LegalRule, LegalRuleSourceMapping, LegalSource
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


async def load_deadline_registry(
    session: AsyncSession,
    *,
    as_of: date,
    install: bool = True,
) -> tuple[DeadlineDefinition, ...]:
    """Load the active-period deadline rows and fail if an in-scope deadline is absent.

    The legal deadline table remains authoritative. A missing normalized period,
    disabled scope, unresolved counting convention or unverified holiday policy
    causes evaluation to return INSUFFICIENT_DATA; missing rows fail startup.
    Pass install=False to load a snapshot without changing the process default.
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
        )
        .order_by(
            LegalDeadlineDefinition.rule_id,
            LegalDeadlineDefinition.event_type,
            LegalDeadlineDefinition.effective_from.desc(),
        )
    )

    definitions: list[DeadlineDefinition] = []
    for definition, source, mapping in result.all():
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
                enabled=definition.enabled,
                source_sha256=source.artifact_sha256,
            )
        )

    validate_deadline_registry(
        definitions,
        in_scope_deadline_rule_ids=in_scope_deadline_ids,
        require_complete=False,
    )
    snapshot = tuple(definitions)
    if install:
        configure_deadline_registry(snapshot)
    return snapshot
