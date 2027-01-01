"""Deterministic, table-driven statutory deadline evaluation.

A missing filing date is never itself proof of a violation. A violation for a
missing filing date requires both an injected evaluation date beyond the due
date and independently verified evidence that the filing was not made.
"""
from __future__ import annotations

import calendar
import hashlib
import json
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from enum import StrEnum
from typing import Iterable, Iterator
from zoneinfo import ZoneInfo

DEFAULT_TIMEZONE = "Asia/Dhaka"
_ACTIVE_DEFINITIONS: ContextVar[tuple[DeadlineDefinition, ...]] = ContextVar(
    "nlc_active_deadline_registry",
    default=(),
)


# These are the only canonical rule/fact-key bindings currently approved for
# the existing RJSC deadline runtime. Related or unmapped candidates are absent.
CANONICAL_DEADLINE_TRIGGER_FACT_KEYS: dict[str, frozenset[str]] = {
    "AGM-001": frozenset({"incorporation_date"}),
    "AGM-002": frozenset({"last_agm_date", "first_agm_date"}),
    "AGM-003": frozenset({"agm_scheduled_date"}),
    "AGM-004": frozenset({"agm_scheduled_date"}),
    "AR-001": frozenset({"agm_date"}),
    "ACC-002": frozenset({"agm_date"}),
    "AUD-001": frozenset({"incorporation_date"}),
    "DIR-001": frozenset({"director_appointment_or_change_date"}),
    "DIR-002": frozenset({"director_appointment_or_change_date"}),
    "DIR-007": frozenset({"director_appointment_date"}),
    "SH-001": frozenset({"allotment_date"}),
    "SH-003": frozenset({"capital_increase_date"}),
    "OFF-001": frozenset({"office_establishment_or_change_date"}),
    "CAP-002": frozenset({"charge_creation_date"}),
    "CAP-004": frozenset({"special_resolution_date"}),
    "CHG-001": frozenset({"charge_satisfaction_date"}),
}


def canonical_deadline_trigger_fact_key_matches(
    rule_id: str,
    trigger_fact_key: str | None,
) -> bool:
    expected = CANONICAL_DEADLINE_TRIGGER_FACT_KEYS.get(rule_id)
    return bool(expected and trigger_fact_key and trigger_fact_key in expected)


def configure_deadline_registry(definitions: Iterable[DeadlineDefinition]) -> None:
    """Install an immutable deadline snapshot in the current async context."""
    _ACTIVE_DEFINITIONS.set(tuple(definitions))

_DEADLINE_REGISTRY_OVERRIDE: ContextVar[tuple[DeadlineDefinition, ...] | None] = (
    ContextVar("nlc_deadline_registry_override", default=None)
)


@contextmanager
def use_deadline_registry(
    definitions: Iterable[DeadlineDefinition],
) -> Iterator[None]:
    """Temporarily override the deadline registry in the current context."""
    token = _DEADLINE_REGISTRY_OVERRIDE.set(tuple(definitions))
    try:
        yield
    finally:
        _DEADLINE_REGISTRY_OVERRIDE.reset(token)


def _current_deadline_definitions() -> tuple[DeadlineDefinition, ...]:
    override = _DEADLINE_REGISTRY_OVERRIDE.get()
    return _ACTIVE_DEFINITIONS.get() if override is None else override



class DeadlineStatus(StrEnum):
    COMPLIANT = "COMPLIANT"
    VIOLATION = "VIOLATION"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"


@dataclass(frozen=True, slots=True)
class DeadlineDefinition:
    rule_id: str
    form: str
    anchor_event: str
    deadline_days: int | None
    statutory_section: str
    source_url: str
    scope: str
    definition_version: str
    enabled: bool = False
    source_sha256: str | None = None
    deadline_unit: str = "DAY"
    deadline_value: int | None = None
    deadline_direction: str = "AFTER_EVENT"
    counting_convention: str = "CALENDAR_DAYS"
    adjustment: str = "NONE"
    exclude_trigger_day: bool = True
    holiday_calendar_version: str | None = None
    holiday_source_citation: str | None = None
    holiday_dates_present: bool = False
    holiday_data_hash: str | None = None
    effective_from: date | None = None
    effective_to: date | None = None
    event_type: str = ""
    # The canonical CompanyProfile/company-event fact key whose provenance
    # must be checked before this definition can be approved or evaluated.
    trigger_fact_key: str | None = None

    def __post_init__(self) -> None:
        if not self.rule_id.strip():
            raise ValueError("rule_id is required")
        if self.deadline_days is not None and self.deadline_days < 0:
            raise ValueError("deadline_days cannot be negative")
        if self.scope not in {"RJSC_PRIVATE_LTD", "RJSC_ONLY", "PARTIAL", "OUT_OF_SCOPE", "DISABLED"}:
            raise ValueError(f"unsupported deadline scope: {self.scope}")
        if self.deadline_unit.upper() not in {"DAY", "DAYS", "CLEAR_DAYS", "MONTH", "MONTHS", "YEAR", "YEARS"}:
            raise ValueError(f"unsupported deadline unit: {self.deadline_unit}")
        if self.deadline_direction not in {"AFTER_EVENT", "BEFORE_EVENT"}:
            raise ValueError(f"unsupported deadline direction: {self.deadline_direction}")
        if self.counting_convention not in {"CALENDAR_DAYS", "CLEAR_DAYS"}:
            raise ValueError(f"unsupported counting convention: {self.counting_convention}")
        if self.counting_convention == "CLEAR_DAYS" and self.deadline_direction != "BEFORE_EVENT":
            raise ValueError("clear-day counting is valid only for pre-event deadlines")
        if self.rule_id in {"AGM-003", "AGM-004"} and (
            self.deadline_direction != "BEFORE_EVENT"
            or self.counting_convention != "CLEAR_DAYS"
        ):
            raise ValueError("AGM notice rules require pre-event clear-day counting")
        if self.deadline_value is not None and self.deadline_value < 0:
            raise ValueError("deadline_value cannot be negative")
        if not self.adjustment.strip():
            raise ValueError("deadline adjustment policy must be explicit")
        if not self.form.strip() or not self.anchor_event.strip():
            raise ValueError("form and anchor_event are required")
        if not self.statutory_section.strip() or not self.source_url.strip():
            raise ValueError("statutory_section and source_url are required")
        if self.source_sha256 is not None and (
            len(self.source_sha256) != 64
            or any(ch not in "0123456789abcdef" for ch in self.source_sha256)
        ):
            raise ValueError("source_sha256 must be a lowercase SHA-256 hex digest")
        if self.holiday_data_hash is not None and (
            len(self.holiday_data_hash) != 64
            or any(ch not in "0123456789abcdef" for ch in self.holiday_data_hash)
        ):
            raise ValueError("holiday_data_hash must be a lowercase SHA-256 hex digest")
        if self.enabled and self.scope not in {"RJSC_PRIVATE_LTD", "RJSC_ONLY"}:
            raise ValueError("only RJSC private-company deadline definitions may be enabled")
        if self.enabled and (
            self.form.strip().upper() == "UNRESOLVED"
            or self.anchor_event.strip().upper() == "UNRESOLVED"
        ):
            raise ValueError("enabled deadline definitions require an explicit form and anchor")
        if self.enabled and self.deadline_value is None and self.deadline_days is None:
            raise ValueError("enabled deadline definitions require a resolved period")
        if self.enabled and not self.source_url.startswith("https://"):
            raise ValueError("enabled deadline definitions require an HTTPS source URL")
        if self.enabled and self.source_sha256 is None:
            raise ValueError("enabled deadline definitions require a source SHA-256")
        if self.enabled and (
            self.adjustment != "NONE"
            or self.exclude_trigger_day is not True
            or self.holiday_dates_present
        ):
            raise ValueError("enabled deadlines require counsel-resolved calendar counting and holiday policy")


def _local_date(value: date | datetime, timezone: str) -> date:
    if isinstance(value, datetime):
        zone = ZoneInfo(timezone)
        if value.tzinfo is None:
            value = value.replace(tzinfo=zone)
        return value.astimezone(zone).date()
    return value


def _add_calendar_months(value: date, months: int) -> date:
    month_index = value.year * 12 + value.month - 1 + months
    year, month_zero = divmod(month_index, 12)
    month = month_zero + 1
    day = min(value.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


add_calendar_months = _add_calendar_months


def deadline_due_date(
    definition: DeadlineDefinition,
    event_date: date | datetime,
    *,
    timezone: str = DEFAULT_TIMEZONE,
) -> date:
    if (
        definition.adjustment != "NONE"
        or definition.exclude_trigger_day is not True
        or definition.holiday_dates_present
    ):
        raise ValueError("deadline calendar/holiday adjustment is unresolved")
    value = definition.deadline_value
    if value is None:
        value = definition.deadline_days
    if value is None:
        raise ValueError("deadline period is unresolved for this definition")
    local_event = _local_date(event_date, timezone)
    if definition.deadline_direction == "AFTER_EVENT":
        signed_value = value
    else:
        # Clear days exclude both the notice/filing day and the event day.
        signed_value = -(value + (1 if definition.counting_convention == "CLEAR_DAYS" else 0))
    unit = definition.deadline_unit.upper()
    if unit in {"DAY", "DAYS"}:
        return local_event + timedelta(days=signed_value)
    if unit in {"MONTH", "MONTHS"}:
        return _add_calendar_months(local_event, signed_value)
    if unit in {"YEAR", "YEARS"}:
        try:
            return local_event.replace(year=local_event.year + signed_value)
        except ValueError:
            return local_event.replace(year=local_event.year + signed_value, day=28)
    raise ValueError(f"unsupported deadline unit: {definition.deadline_unit}")


def evaluate(
    rule_id: str,
    event_date: date | datetime | None,
    filed_date: date | datetime | None,
    timezone: str = DEFAULT_TIMEZONE,
    *,
    definitions: Iterable[DeadlineDefinition] | None = None,
    evaluation_timestamp: date | datetime | None = None,
    filing_absence_verified: bool = False,
    event_type: str | None = None,
    trigger_fact_key: str | None = None,
) -> DeadlineStatus:
    """Evaluate one rule using its persisted definition and an injected clock.

    A filed date on or before the due date is COMPLIANT; a later filing is a
    VIOLATION of the deadline. If no filing date exists, the result remains
    INSUFFICIENT_DATA unless the caller supplies an evaluation timestamp after
    the due date and independently verified non-filing evidence.
    """
    from canonical_architecture.rjsc_scope import RJSC_NO_DEADLINE_RULE_IDS
    if rule_id in RJSC_NO_DEADLINE_RULE_IDS:
        raise ValueError(
            f"{rule_id} is classified as a no-deadline rule; deadline evaluation is prohibited"
        )
    active_definitions = _current_deadline_definitions() if definitions is None else tuple(definitions)
    rows = [
        row for row in active_definitions
        if row.rule_id == rule_id
        and _definition_applies(row, event_date, event_type, timezone)
    ]
    if len(rows) != 1:
        return DeadlineStatus.INSUFFICIENT_DATA
    definition = rows[0]
    if (
        not definition.enabled
        or definition.scope not in {"RJSC_PRIVATE_LTD", "RJSC_ONLY"}
        or (definition.deadline_value is None and definition.deadline_days is None)
        or definition.adjustment != "NONE"
        or definition.exclude_trigger_day is not True
        or definition.holiday_dates_present
    ):
        return DeadlineStatus.INSUFFICIENT_DATA
    if definition.trigger_fact_key is not None or trigger_fact_key is not None:
        if (
            definition.trigger_fact_key != trigger_fact_key
            or not canonical_deadline_trigger_fact_key_matches(rule_id, trigger_fact_key)
        ):
            return DeadlineStatus.INSUFFICIENT_DATA
    if event_date is None:
        return DeadlineStatus.INSUFFICIENT_DATA

    due = deadline_due_date(definition, event_date, timezone=timezone)
    event_local = _local_date(event_date, timezone)
    if filed_date is not None:
        filed = _local_date(filed_date, timezone)
        # An after-event filing cannot precede the event it purports to satisfy.
        # Treat this as a fact-quality conflict, not as compliance.
        if definition.deadline_direction == "AFTER_EVENT" and filed < event_local:
            return DeadlineStatus.INSUFFICIENT_DATA
    if evaluation_timestamp is not None:
        evaluated_on = _local_date(evaluation_timestamp, timezone)
        if (
            definition.deadline_direction == "AFTER_EVENT"
            and event_local > evaluated_on
        ):
            return DeadlineStatus.INSUFFICIENT_DATA
        if filed_date is not None and _local_date(filed_date, timezone) > evaluated_on:
            return DeadlineStatus.INSUFFICIENT_DATA
    if filed_date is not None:
        filed = _local_date(filed_date, timezone)
        return (
            DeadlineStatus.COMPLIANT
            if filed <= due
            else DeadlineStatus.VIOLATION
        )

    if evaluation_timestamp is None or not filing_absence_verified:
        return DeadlineStatus.INSUFFICIENT_DATA
    evaluated_on = _local_date(evaluation_timestamp, timezone)
    if evaluated_on > due:
        return DeadlineStatus.VIOLATION
    return DeadlineStatus.INSUFFICIENT_DATA


def validate_deadline_registry(
    definitions: Iterable[DeadlineDefinition],
    *,
    in_scope_deadline_rule_ids: Iterable[str],
) -> None:
    rows = list(definitions)
    from canonical_architecture.rjsc_scope import RJSC_NO_DEADLINE_RULE_IDS
    invalid_no_deadline = sorted({row.rule_id for row in rows} & set(RJSC_NO_DEADLINE_RULE_IDS))
    if invalid_no_deadline:
        raise RuntimeError(
            "deadline definitions exist for rules classified with no deadline: "
            f"{invalid_no_deadline}"
        )
    by_id: dict[tuple[str, str], list[DeadlineDefinition]] = {}
    for row in rows:
        by_id.setdefault((row.rule_id, row.event_type), []).append(row)
    duplicates = sorted(
        f"{rule_id}:{event_type}"
        for (rule_id, event_type), matches in by_id.items()
        if len(matches) != 1
    )
    if duplicates:
        raise RuntimeError(
            "deadline registry contains ambiguous duplicate rule/event definitions: "
            f"{duplicates}"
        )
    # Missing definitions intentionally remain absent. evaluate() returns
    # INSUFFICIENT_DATA for those rules, while startup remains available.


def _matches_event_type(definition: DeadlineDefinition, event_type: str | None) -> bool:
    return event_type is None or not definition.event_type or definition.event_type == event_type


def _definition_applies(
    definition: DeadlineDefinition,
    event_date: date | datetime | None,
    event_type: str | None,
    timezone: str,
) -> bool:
    if not _matches_event_type(definition, event_type):
        return False
    if event_date is None:
        return True
    local_event = _local_date(event_date, timezone)
    return bool(
        (definition.effective_from is None or definition.effective_from <= local_event)
        and (definition.effective_to is None or local_event <= definition.effective_to)
    )


def get_deadline_definition(
    rule_id: str,
    event_date: date | datetime | None = None,
    *,
    event_type: str | None = None,
    trigger_fact_key: str | None = None,
    timezone: str = DEFAULT_TIMEZONE,
) -> DeadlineDefinition | None:
    """Return the unique loaded definition matching rule, event and operative date."""
    rows = [
        row for row in _current_deadline_definitions()
        if row.rule_id == rule_id
        and _definition_applies(row, event_date, event_type, timezone)
        and (
            trigger_fact_key is None
            or (
                row.trigger_fact_key == trigger_fact_key
                and canonical_deadline_trigger_fact_key_matches(rule_id, trigger_fact_key)
            )
        )
    ]
    if len(rows) == 1:
        return rows[0]
    if event_date is None and rows:
        # Anchor discovery only: historical definitions may be inspected when
        # they agree on the anchor. Actual evaluation still requires an
        # event date and exactly one operative definition in evaluate().
        anchors = {row.anchor_event for row in rows}
        if len(anchors) == 1:
            return min(
                rows,
                key=lambda row: (
                    row.effective_from or date.min,
                    row.effective_to or date.max,
                    row.definition_version,
                ),
            )
    return None


def deadline_due_date_for_rule(
    rule_id: str,
    event_date: date | datetime | None,
    *,
    event_type: str | None = None,
    trigger_fact_key: str | None = None,
    timezone: str = DEFAULT_TIMEZONE,
) -> date | None:
    """Return the due date from the active table snapshot; unresolved rows fail closed."""
    if event_date is None:
        return None
    definition = get_deadline_definition(
        rule_id,
        event_date,
        event_type=event_type,
        trigger_fact_key=trigger_fact_key,
        timezone=timezone,
    )
    if definition is None:
        return None
    # Bind the caller's verified event fact to the exact fact key approved
    # with this deadline definition. A missing or mismatched key is UNKNOWN.
    if definition.trigger_fact_key is not None and (
        trigger_fact_key != definition.trigger_fact_key
        or not canonical_deadline_trigger_fact_key_matches(rule_id, trigger_fact_key)
    ):
        return None
    if (
        not definition.enabled
        or definition.scope not in {"RJSC_PRIVATE_LTD", "RJSC_ONLY"}
        or (definition.deadline_value is None and definition.deadline_days is None)
        or definition.adjustment != "NONE"
        or definition.exclude_trigger_day is not True
        or definition.holiday_dates_present
    ):
        return None
    return deadline_due_date(definition, event_date, timezone=timezone)


def active_deadline_table_hash() -> str:
    """Hash the exact immutable deadline snapshot currently used by evaluation."""
    return deadline_table_hash(_current_deadline_definitions())


def deadline_table_hash(definitions: Iterable[DeadlineDefinition]) -> str:
    payload = [
        {
            "rule_id": row.rule_id,
            "event_type": row.event_type,
            "effective_from": row.effective_from.isoformat() if row.effective_from else None,
            "effective_to": row.effective_to.isoformat() if row.effective_to else None,
            "form": row.form,
            "anchor_event": row.anchor_event,
            "trigger_fact_key": row.trigger_fact_key,
            "deadline_days": row.deadline_days,
            "statutory_section": row.statutory_section,
            "source_url": row.source_url,
            "scope": row.scope,
            "definition_version": row.definition_version,
            "enabled": row.enabled,
            "source_sha256": row.source_sha256,
            "deadline_unit": row.deadline_unit,
            "deadline_value": row.deadline_value,
            "deadline_direction": row.deadline_direction,
            "counting_convention": row.counting_convention,
            "adjustment": row.adjustment,
            "exclude_trigger_day": row.exclude_trigger_day,
            "holiday_calendar_version": row.holiday_calendar_version,
            "holiday_source_citation": row.holiday_source_citation,
            "holiday_dates_present": row.holiday_dates_present,
            "holiday_data_hash": row.holiday_data_hash,
        }
        for row in sorted(definitions, key=lambda item: (item.rule_id, item.event_type))
    ]
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
