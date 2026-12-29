"""Deterministic primitives for source-approved statutory deadline rules.

This module intentionally contains no Bangladesh statutory rules, dates,
holiday calendar, or default legal conventions. Each rule must supply its
own reviewed source/version, effective interval, trigger and computation
convention. Customer-facing integration remains behind the calendar release
gate until a complete approved event manifest exists.
"""
from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal


Adjustment = Literal["NONE", "FOLLOWING", "PRECEDING"]
Unit = Literal["DAYS", "CLEAR_DAYS", "MONTHS", "YEARS"]
Direction = Literal["AFTER_EVENT", "BEFORE_EVENT"]


@dataclass(frozen=True, slots=True)
class DeadlineRule:
    rule_id: str
    source_citation: str
    source_version: str
    effective_from: date
    effective_to: date | None
    offset: int
    unit: Unit
    adjustment: Adjustment = "NONE"
    exclude_trigger_day: bool = False
    approved: bool = False
    direction: Direction = "AFTER_EVENT"

    def __post_init__(self) -> None:
        if not self.rule_id.strip():
            raise ValueError("rule_id is required")
        if not self.source_citation.strip() or not self.source_version.strip():
            raise ValueError("exact legal source and source version are required")
        if self.unit not in ("DAYS", "CLEAR_DAYS", "MONTHS", "YEARS"):
            raise ValueError(f"unsupported deadline unit: {self.unit}")
        if self.direction not in ("AFTER_EVENT", "BEFORE_EVENT"):
            raise ValueError(f"unsupported deadline direction: {self.direction}")
        if self.adjustment not in ("NONE", "FOLLOWING", "PRECEDING"):
            raise ValueError(f"unsupported business-day adjustment: {self.adjustment}")
        if self.offset < 0:
            raise ValueError("offset cannot be negative")
        if self.effective_to is not None and self.effective_to < self.effective_from:
            raise ValueError("effective_to cannot precede effective_from")


def _add_months(value: date, months: int) -> date:
    """Add calendar months, clamping to the last day of the target month."""
    month_index = value.month - 1 + months
    year = value.year + month_index // 12
    month = month_index % 12 + 1
    day = min(value.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def _add_years(value: date, years: int) -> date:
    """Add calendar years, clamping leap-day triggers to 28 February."""
    try:
        return value.replace(year=value.year + years)
    except ValueError:
        return value.replace(year=value.year + years, day=28)


def _adjust_business_day(
    value: date,
    adjustment: Adjustment,
    holidays: frozenset[date],
) -> date:
    if adjustment == "NONE":
        return value
    step = 1 if adjustment == "FOLLOWING" else -1
    while value.weekday() >= 5 or value in holidays:
        value += timedelta(days=step)
    return value


def calculate_deadline(
    rule: DeadlineRule,
    *,
    trigger_date: date,
    applicable: bool,
    trigger_evidence_verified: bool,
    holidays: frozenset[date] = frozenset(),
) -> date | None:
    """Calculate only a fully specified, approved and evidenced rule.

    None means no deadline may be emitted; it does not mean no obligation
    exists. Callers must preserve UNKNOWN/DISPUTED/NOT_APPLICABLE separately.
    """
    if not rule.approved or not applicable or not trigger_evidence_verified:
        return None
    if trigger_date < rule.effective_from:
        return None
    if rule.effective_to is not None and trigger_date > rule.effective_to:
        return None

    if rule.unit == "CLEAR_DAYS":
        # Clear-day counting excludes the event day by definition. For a
        # BEFORE_EVENT rule the final clear day is the deadline; for an
        # AFTER_EVENT rule the deadline follows the final clear day.
        due = (
            trigger_date - timedelta(days=rule.offset)
            if rule.direction == "BEFORE_EVENT"
            else trigger_date + timedelta(days=rule.offset + 1)
        )
    elif rule.direction == "BEFORE_EVENT":
        # With the event day excluded, offset N means N days/months/years
        # before the event. If it is included, the offset counts the event day.
        effective_offset = (
            rule.offset if rule.exclude_trigger_day else max(0, rule.offset - 1)
        )
        if rule.unit == "DAYS":
            due = trigger_date - timedelta(days=effective_offset)
        elif rule.unit == "MONTHS":
            due = _add_months(trigger_date, -effective_offset)
        elif rule.unit == "YEARS":
            due = _add_years(trigger_date, -effective_offset)
        else:  # pragma: no cover - Literal protects typed callers; runtime guard remains.
            raise ValueError(f"Unsupported deadline unit: {rule.unit}")
    else:
        base = trigger_date + timedelta(days=1) if rule.exclude_trigger_day else trigger_date
        if rule.unit == "DAYS":
            due = base + timedelta(days=rule.offset)
        elif rule.unit == "MONTHS":
            due = _add_months(base, rule.offset)
        elif rule.unit == "YEARS":
            due = _add_years(base, rule.offset)
        else:  # pragma: no cover - Literal protects typed callers; runtime guard remains.
            raise ValueError(f"Unsupported deadline unit: {rule.unit}")

    return _adjust_business_day(due, rule.adjustment, holidays)



@dataclass(frozen=True, slots=True)
class PenaltyRule:
    """Source-versioned penalty formula; no jurisdiction-specific defaults."""

    rule_id: str
    source_citation: str
    source_version: str
    effective_from: date
    effective_to: date | None
    liable_person: str
    fixed_amount: Decimal = Decimal("0")
    per_day_amount: Decimal = Decimal("0")
    grace_days: int = 0
    cap_amount: Decimal | None = None
    approved: bool = False

    def __post_init__(self) -> None:
        if not self.rule_id.strip() or not self.source_citation.strip() or not self.source_version.strip():
            raise ValueError("penalty rule ID, exact source and source version are required")
        if not self.liable_person.strip():
            raise ValueError("liable_person must be explicit")
        if self.fixed_amount < 0 or self.per_day_amount < 0:
            raise ValueError("penalty amounts cannot be negative")
        if self.grace_days < 0:
            raise ValueError("grace_days cannot be negative")
        if self.cap_amount is not None and self.cap_amount < 0:
            raise ValueError("cap_amount cannot be negative")
        if self.effective_to is not None and self.effective_to < self.effective_from:
            raise ValueError("effective_to cannot precede effective_from")


def calculate_approved_penalty(
    rule: PenaltyRule,
    *,
    days_overdue: int,
    due_date: date,
    trigger_date: date,
    as_of: date,
    applicable: bool,
    trigger_evidence_verified: bool,
) -> Decimal | None:
    """Calculate only an approved, in-force, evidenced penalty provision."""
    if (
        not rule.approved
        or not applicable
        or not trigger_evidence_verified
        or days_overdue < 0
        or as_of < due_date
        or (as_of - due_date).days != days_overdue
        or trigger_date < rule.effective_from
        or (rule.effective_to is not None and trigger_date > rule.effective_to)
        or as_of < trigger_date
    ):
        return None
    chargeable_days = max(0, days_overdue - rule.grace_days)
    amount = rule.fixed_amount + rule.per_day_amount * chargeable_days
    if rule.cap_amount is not None:
        amount = min(amount, rule.cap_amount)
    return amount.quantize(Decimal("0.01"))



def calculate_deadline_candidate(
    rule: DeadlineRule,
    *,
    trigger_date: date,
    applicable: bool,
    holidays: frozenset[date] = frozenset(),
) -> date | None:
    """Calculate a clearly provisional date without asserting rule/fact approval.

    This function is for preview only. It intentionally ignores rule.approved
    and performs no trigger-evidence verification. Callers must label the
    result PREVIEW_ONLY unless a separate product-owner release event and a
    verified, tenant-bound company fact authorize persistence.
    """
    if not applicable:
        return None
    if trigger_date < rule.effective_from:
        return None
    if rule.effective_to is not None and trigger_date > rule.effective_to:
        return None

    if rule.unit == "CLEAR_DAYS":
        due = (
            trigger_date - timedelta(days=rule.offset)
            if rule.direction == "BEFORE_EVENT"
            else trigger_date + timedelta(days=rule.offset + 1)
        )
    elif rule.direction == "BEFORE_EVENT":
        effective_offset = (
            rule.offset if rule.exclude_trigger_day else max(0, rule.offset - 1)
        )
        if rule.unit == "DAYS":
            due = trigger_date - timedelta(days=effective_offset)
        elif rule.unit == "MONTHS":
            due = _add_months(trigger_date, -effective_offset)
        elif rule.unit == "YEARS":
            due = _add_years(trigger_date, -effective_offset)
        else:  # pragma: no cover
            raise ValueError(f"Unsupported deadline unit: {rule.unit}")
    else:
        base = trigger_date + timedelta(days=1) if rule.exclude_trigger_day else trigger_date
        if rule.unit == "DAYS":
            due = base + timedelta(days=rule.offset)
        elif rule.unit == "MONTHS":
            due = _add_months(base, rule.offset)
        elif rule.unit == "YEARS":
            due = _add_years(base, rule.offset)
        else:  # pragma: no cover
            raise ValueError(f"Unsupported deadline unit: {rule.unit}")

    return _adjust_business_day(due, rule.adjustment, holidays)
