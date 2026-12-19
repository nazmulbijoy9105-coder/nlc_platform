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

from app.compliance.fact_provenance import business_date_today as business_date_today


DEFAULT_TIMEZONE = "Asia/Dhaka"
_ACTIVE_DEFINITIONS: tuple["DeadlineDefinition", ...] = ()
_EVALUATION_DEFINITIONS: ContextVar[tuple["DeadlineDefinition", ...] | None] = ContextVar(
    "evaluation_deadline_definitions", default=None
)


def configure_deadline_registry(definitions: Iterable["DeadlineDefinition"]) -> None:
    """Install an immutable process-wide snapshot loaded from PostgreSQL at startup."""
    global _ACTIVE_DEFINITIONS
    _ACTIVE_DEFINITIONS = tuple(definitions)


@contextmanager
def use_deadline_registry(definitions: Iterable["DeadlineDefinition"]) -> Iterator[None]:
    """Pin deadline reads in this context without changing the process default."""
    token = _EVALUATION_DEFINITIONS.set(tuple(definitions))
    try:
        yield
    finally:
        _EVALUATION_DEFINITIONS.reset(token)


def _current_deadline_definitions() -> tuple["DeadlineDefinition", ...]:
    snapshot = _EVALUATION_DEFINITIONS.get()
    return _ACTIVE_DEFINITIONS if snapshot is None else snapshot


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
    exclude_trigger_day: bool | None = None
    holiday_calendar_version: str | None = None
    holiday_source_citation: str | None = None
    holiday_calendar_complete: bool = False
    holiday_calendar_start: date | None = None
    holiday_calendar_end: date | None = None
    holiday_dates_present: bool = False
    holiday_data_hash: str | None = None
    event_type: str = ""
    effective_from: date | None = None
    effective_to: date | None = None
    source_effective_from: date | None = None
    source_effective_to: date | None = None
    holiday_dates: frozenset[date] = frozenset()
    weekend_days: frozenset[int] = frozenset()

    def __post_init__(self) -> None:
        if not self.rule_id.strip():
            raise ValueError("rule_id is required")
        if self.deadline_days is not None and self.deadline_days < 0:
            raise ValueError("deadline_days cannot be negative")
        if self.scope not in {"RJSC_PRIVATE_LTD", "RJSC_ONLY", "PARTIAL", "OUT_OF_SCOPE", "DISABLED"}:
            raise ValueError(f"unsupported deadline scope: {self.scope}")
        if self.deadline_unit.upper() not in {"DAY", "DAYS", "MONTH", "MONTHS", "YEAR", "YEARS"}:
            raise ValueError(f"unsupported deadline unit: {self.deadline_unit}")
        if self.enabled and self.deadline_unit.upper() in {"YEAR", "YEARS"}:
            raise ValueError("year-based deadlines are not enabled until the evaluator supports them")
        if self.deadline_direction not in {"AFTER_EVENT", "BEFORE_EVENT"}:
            raise ValueError(f"unsupported deadline direction: {self.deadline_direction}")
        if self.counting_convention not in {"CALENDAR_DAYS", "CLEAR_DAYS"}:
            raise ValueError(f"unsupported counting convention: {self.counting_convention}")
        if self.enabled and self.exclude_trigger_day is None:
            raise ValueError("enabled deadlines require an explicit trigger-day convention")
        if self.enabled and self.counting_convention == "CLEAR_DAYS" and (
            self.deadline_direction != "BEFORE_EVENT" or self.exclude_trigger_day is not True
        ):
            raise ValueError("clear-day counting requires a pre-event deadline that excludes the trigger day")
        if self.enabled and self.rule_id in {"AGM-003", "AGM-004"} and (
            self.deadline_direction != "BEFORE_EVENT"
            or self.counting_convention != "CLEAR_DAYS"
        ):
            raise ValueError("AGM notice rules require pre-event clear-day counting")
        if self.deadline_value is not None and self.deadline_value < 0:
            raise ValueError("deadline_value cannot be negative")
        if self.adjustment not in {"NONE", "FOLLOWING", "PRECEDING"}:
            raise ValueError(f"unsupported deadline adjustment: {self.adjustment}")
        if any(day < 0 or day > 6 for day in self.weekend_days):
            raise ValueError("weekend_days must contain weekday numbers from 0 to 6")
        if self.holiday_dates_present != bool(self.holiday_dates):
            raise ValueError("holiday_dates_present must match the supplied holiday dates")
        if self.enabled and self.adjustment != "NONE" and (
            not self.holiday_calendar_complete
            or not self.holiday_dates
            or not self.holiday_calendar_version
            or not self.holiday_source_citation
            or not self.weekend_days
            or self.holiday_calendar_start is None
            or self.holiday_calendar_end is None
            or self.holiday_calendar_start > self.holiday_calendar_end
        ):
            raise ValueError(
                "business-day adjustment requires a complete, date-bounded, cited holiday calendar"
            )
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



def _local_date(value: date | datetime, timezone: str) -> date:
    if isinstance(value, datetime):
        zone = ZoneInfo(timezone)
        if value.tzinfo is None:
            value = value.replace(tzinfo=zone)
        return value.astimezone(zone).date()
    return value


def add_calendar_months(value: date, months: int) -> date:
    month_index = value.year * 12 + value.month - 1 + months
    year, month_zero = divmod(month_index, 12)
    month = month_zero + 1
    day = min(value.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


# Backward-compatible internal alias for existing callers/tests.
_add_calendar_months = add_calendar_months


def deadline_due_date(
    definition: DeadlineDefinition,
    event_date: date | datetime,
    *,
    timezone: str = DEFAULT_TIMEZONE,
) -> date:
    if definition.exclude_trigger_day is None:
        raise ValueError("trigger-day convention is unresolved")
    if definition.holiday_dates_present and not definition.holiday_dates:
        raise ValueError("holiday calendar is marked present but no dates were loaded")
    value = definition.deadline_value
    if value is None:
        value = definition.deadline_days
    if value is None:
        raise ValueError("deadline period is unresolved for this definition")
    local_event = _local_date(event_date, timezone)
    if definition.deadline_direction == "AFTER_EVENT":
        signed_value = value if definition.exclude_trigger_day else max(0, value - 1)
    else:
        # CLEAR_DAYS excludes both the notice/filing day and the event day.
        days_before = value + (1 if definition.counting_convention == "CLEAR_DAYS" else 0)
        if not definition.exclude_trigger_day:
            days_before = max(0, days_before - 1)
        signed_value = -days_before
    unit = definition.deadline_unit.upper()
    if unit in {"DAY", "DAYS"}:
        due = local_event + timedelta(days=signed_value)
    elif unit in {"MONTH", "MONTHS"}:
        due = add_calendar_months(local_event, signed_value)
    else:
        raise ValueError(f"unsupported deadline unit: {definition.deadline_unit}")

    if definition.adjustment == "NONE":
        return due
    if (
        not definition.holiday_calendar_complete
        or not definition.holiday_dates
        or not definition.weekend_days
        or not definition.holiday_calendar_version
        or not definition.holiday_source_citation
        or definition.holiday_calendar_start is None
        or definition.holiday_calendar_end is None
        or definition.holiday_calendar_start > definition.holiday_calendar_end
    ):
        raise ValueError("business-day adjustment lacks a complete date-bounded cited calendar")
    if not (
        definition.holiday_calendar_start <= due <= definition.holiday_calendar_end
    ):
        raise ValueError("deadline date falls outside the cited holiday-calendar coverage")
    step = 1 if definition.adjustment == "FOLLOWING" else -1
    for _ in range(370):
        if due.weekday() not in definition.weekend_days and due not in definition.holiday_dates:
            if not (
                definition.holiday_calendar_start <= due <= definition.holiday_calendar_end
            ):
                raise ValueError("adjusted deadline falls outside the cited holiday-calendar coverage")
            return due
        due += timedelta(days=step)
    raise ValueError("business-day adjustment exceeded the supported search horizon")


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
    definition = _select_definition(
        rule_id, event_date, active_definitions, event_type=event_type,
        timezone=timezone, enabled_only=True,
    )
    if definition is None:
        return DeadlineStatus.INSUFFICIENT_DATA
    if (
        not definition.enabled
        or definition.scope not in {"RJSC_PRIVATE_LTD", "RJSC_ONLY"}
        or (definition.deadline_value is None and definition.deadline_days is None)
        or (definition.holiday_dates_present and not definition.holiday_dates)
        or definition.exclude_trigger_day is None
        or (definition.adjustment != "NONE" and (
            not definition.holiday_calendar_complete
            or not definition.holiday_dates
            or not definition.weekend_days
            or not definition.holiday_calendar_version
            or not definition.holiday_source_citation
            or definition.holiday_calendar_start is None
            or definition.holiday_calendar_end is None
        ))
    ):
        return DeadlineStatus.INSUFFICIENT_DATA
    if event_date is None:
        return DeadlineStatus.INSUFFICIENT_DATA

    try:
        due = deadline_due_date(definition, event_date, timezone=timezone)
    except ValueError:
        return DeadlineStatus.INSUFFICIENT_DATA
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


def _matches_event_type(definition: DeadlineDefinition, event_type: str | None) -> bool:
    return event_type is None or not definition.event_type or definition.event_type == event_type


def _definition_applies(
    definition: DeadlineDefinition,
    event_date: date | datetime | None,
    event_type: str | None,
    timezone: str,
) -> bool:
    if event_date is None:
        return False
    local_event = _local_date(event_date, timezone)
    for start, end in (
        (definition.effective_from, definition.effective_to),
        (definition.source_effective_from, definition.source_effective_to),
    ):
        if start is not None and local_event < start:
            return False
        # Effective-to is inclusive: the recorded final effective date remains covered.
        if end is not None and local_event > end:
            return False
    return _matches_event_type(definition, event_type)


def _select_definition(
    rule_id: str,
    event_date: date | datetime | None,
    definitions: Iterable[DeadlineDefinition],
    *,
    event_type: str | None,
    timezone: str,
    enabled_only: bool = False,
) -> DeadlineDefinition | None:
    matches = [
        row for row in definitions
        if row.rule_id == rule_id
        and (not enabled_only or (row.enabled and row.scope in {"RJSC_PRIVATE_LTD", "RJSC_ONLY"}))
        and _definition_applies(row, event_date, event_type, timezone)
    ]
    # Ambiguous overlapping legal versions or event identities must not be guessed.
    return matches[0] if len(matches) == 1 else None


def validate_deadline_registry(
    definitions: Iterable[DeadlineDefinition],
    *,
    in_scope_deadline_rule_ids: Iterable[str],
    require_complete: bool = True,
) -> None:
    rows = list(definitions)
    from canonical_architecture.rjsc_scope import RJSC_NO_DEADLINE_RULE_IDS
    invalid_no_deadline = sorted({row.rule_id for row in rows} & set(RJSC_NO_DEADLINE_RULE_IDS))
    if invalid_no_deadline:
        raise RuntimeError(
            "deadline definitions exist for rules classified with no deadline: "
            f"{invalid_no_deadline}"
        )
    identities: set[tuple[object, ...]] = set()
    duplicates: list[tuple[object, ...]] = []
    for row in rows:
        identity = (
            row.rule_id, row.event_type, row.anchor_event,
            row.effective_from, row.effective_to, row.definition_version,
        )
        if identity in identities:
            duplicates.append(identity)
        identities.add(identity)
    present_rule_ids = {row.rule_id for row in rows}
    missing = sorted(set(in_scope_deadline_rule_ids) - present_rule_ids)
    if duplicates or (require_complete and missing):
        raise RuntimeError(
            "deadline registry invalid: "
            f"duplicate_definition_identities={duplicates}, missing={missing}"
        )


def get_deadline_definition(
    rule_id: str,
    event_date: date | datetime | None = None,
    *,
    event_type: str | None = None,
    timezone: str = DEFAULT_TIMEZONE,
) -> DeadlineDefinition | None:
    """Return the sole definition applicable to this event date and event type."""
    definitions = _current_deadline_definitions()
    if event_date is None:
        # A caller discovering the anchor cannot yet filter by date, but may
        # already know the registered event type. Do not guess between anchors.
        rows = [
            row for row in definitions
            if row.rule_id == rule_id and _matches_event_type(row, event_type)
        ]
        if not rows:
            return None
        # Historical versions may have different effective intervals while
        # sharing one stable anchor. Return that anchor-bearing definition;
        # the event date will select the effective version during evaluation.
        anchors = {row.anchor_event for row in rows}
        return rows[0] if len(anchors) == 1 else None
    return _select_definition(
        rule_id, event_date, definitions,
        event_type=event_type, timezone=timezone, enabled_only=False,
    )


def deadline_due_date_for_rule(
    rule_id: str,
    event_date: date | datetime | None,
    *,
    event_type: str | None = None,
    timezone: str = DEFAULT_TIMEZONE,
) -> date | None:
    """Return the due date from the active table snapshot; unresolved rows fail closed."""
    if event_date is None:
        return None
    definition = _select_definition(
        rule_id, event_date, _current_deadline_definitions(),
        event_type=event_type, timezone=timezone, enabled_only=True,
    )
    if definition is None:
        return None
    if (
        not definition.enabled
        or definition.scope not in {"RJSC_PRIVATE_LTD", "RJSC_ONLY"}
        or (definition.deadline_value is None and definition.deadline_days is None)
        or (definition.holiday_dates_present and not definition.holiday_dates)
        or (definition.adjustment != "NONE" and (
            not definition.weekend_days
            or not definition.holiday_calendar_version
            or not definition.holiday_source_citation
        ))
    ):
        return None
    try:
        return deadline_due_date(definition, event_date, timezone=timezone)
    except ValueError:
        return None


def active_deadline_table_hash() -> str:
    """Hash the exact immutable deadline snapshot currently used by evaluation."""
    return deadline_table_hash(_current_deadline_definitions())


def deadline_table_hash(definitions: Iterable[DeadlineDefinition]) -> str:
    payload = [
        {
            "rule_id": row.rule_id,
            "form": row.form,
            "anchor_event": row.anchor_event,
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
            "holiday_calendar_complete": row.holiday_calendar_complete,
            "holiday_calendar_start": (
                row.holiday_calendar_start.isoformat() if row.holiday_calendar_start else None
            ),
            "holiday_calendar_end": (
                row.holiday_calendar_end.isoformat() if row.holiday_calendar_end else None
            ),
            "holiday_dates_present": row.holiday_dates_present,
            "holiday_data_hash": row.holiday_data_hash,
            "holiday_dates": sorted(item.isoformat() for item in row.holiday_dates),
            "weekend_days": sorted(row.weekend_days),
            "event_type": row.event_type,
            "effective_from": row.effective_from.isoformat() if row.effective_from else None,
            "effective_to": row.effective_to.isoformat() if row.effective_to else None,
            "source_effective_from": row.source_effective_from.isoformat() if row.source_effective_from else None,
            "source_effective_to": row.source_effective_to.isoformat() if row.source_effective_to else None,
        }
        for row in sorted(definitions, key=lambda item: (item.rule_id, item.event_type, item.anchor_event, item.effective_from or date.min, item.definition_version))
    ]
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
