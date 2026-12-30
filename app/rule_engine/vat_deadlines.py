"""Effective-dated VAT Act 2012 section 64 deadline calculation.

This is a pure calculation helper, not an automatic finding engine. Callers must
supply the taxpayer's verified tax-period boundaries, class, non-working-day
calendar and any authenticated Board extension order. Unsupported periods raise
ValueError rather than falling back to a generic monthly deadline.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from enum import Enum
import calendar


class VatTaxpayerClass(str, Enum):
    STANDARD = "STANDARD"
    GOVERNMENT = "GOVERNMENT"
    SEMI_GOVERNMENT = "SEMI_GOVERNMENT"
    AUTONOMOUS = "AUTONOMOUS"
    BANK = "BANK"
    INSURER = "INSURER"
    NIL_RETURN = "NIL_RETURN"


TWENTY_DAY_CLASSES = frozenset({
    VatTaxpayerClass.GOVERNMENT,
    VatTaxpayerClass.SEMI_GOVERNMENT,
    VatTaxpayerClass.AUTONOMOUS,
    VatTaxpayerClass.BANK,
    VatTaxpayerClass.INSURER,
    VatTaxpayerClass.NIL_RETURN,
})


@dataclass(frozen=True)
class VatSection64Deadline:
    due_date: date
    day_limit: int
    legal_period: str
    legal_basis: str
    holiday_adjusted: bool
    extension_applied: bool
    review_required: bool
    review_reason: str | None = None


def _is_calendar_month(start: date, end: date) -> bool:
    return (
        start.day == 1
        and end.year == start.year
        and end.month == start.month
        and end.day == calendar.monthrange(end.year, end.month)[1]
    )


def calculate_section64_deadline(
    *,
    tax_period_start: date,
    tax_period_end: date,
    tax_period_count: int,
    taxpayer_class: VatTaxpayerClass | str,
    non_working_days: frozenset[date] | set[date] = frozenset(),
    extension_due_date: date | None = None,
    extension_order_reference: str | None = None,
) -> VatSection64Deadline:
    """Calculate the statutory due date only for source-mapped 2026 intervals.

    Finance Act 2026 (Act No. 96 of 2026), section 111, governs the temporary
    1 July–30 September 2026 three-tax-period cycle. Act No. 113 of 2026,
    sections 1(2) and 2, substitutes section 64 with effect from 1 October 2026.
    """
    if tax_period_end < tax_period_start:
        raise ValueError("tax_period_end cannot precede tax_period_start")
    if tax_period_count < 1:
        raise ValueError("tax_period_count must be a positive integer")

    try:
        taxpayer = VatTaxpayerClass(str(getattr(taxpayer_class, "value", taxpayer_class)).upper())
    except ValueError as exc:
        raise ValueError("taxpayer_class must be an explicitly classified section 64 category") from exc

    transition_start = date(2026, 7, 1)
    transition_end = date(2026, 9, 30)
    act_113_start = date(2026, 10, 1)

    if tax_period_start == transition_start and tax_period_end == transition_end:
        if tax_period_count != 3:
            raise ValueError("The 1 July–30 September 2026 transition requires three tax periods")
        day_limit = 20 if taxpayer in TWENTY_DAY_CLASSES else 15
        legal_period = "2026-07-01/2026-09-30"
        legal_basis = (
            "VAT Act 2012 section 64 as substituted by Finance Act 2026 "
            "(Act No. 96 of 2026), section 111"
        )
    elif tax_period_start >= act_113_start:
        if tax_period_count != 1 or not _is_calendar_month(tax_period_start, tax_period_end):
            raise ValueError(
                "From 1 October 2026, this helper requires one verified calendar-month tax period"
            )
        day_limit = 20 if taxpayer in TWENTY_DAY_CLASSES else 15
        legal_period = "2026-10-01 onward"
        legal_basis = (
            "VAT Act 2012 section 64 as substituted by VAT and Supplementary Duty "
            "(Amendment) Act 2026 (Act No. 113 of 2026), sections 1(2) and 2"
        )
    else:
        raise ValueError(
            "Tax period falls outside the source-mapped 2026 section 64 intervals; "
            "a rule-specific effective-date review is required"
        )

    due_date = tax_period_end + timedelta(days=day_limit)
    holiday_adjusted = False
    review_required = False
    review_reason = None
    non_working = set(non_working_days)

    if day_limit == 15 and due_date in non_working:
        while due_date in non_working:
            due_date += timedelta(days=1)
        holiday_adjusted = True
    elif day_limit == 20 and due_date in non_working:
        # The express section 64 proviso moves the 15th-day deadline when that
        # day is a public holiday. It does not expressly state the same rule
        # for the special 20-day classes. Do not invent a roll-forward rule.
        review_required = True
        review_reason = (
            "The 20-day deadline falls on a supplied non-working day; "
            "the section 64 text does not expressly extend the 20-day class "
            "in the same proviso. Verify any applicable general-law rule or NBR order."
        )

    extension_applied = False
    if extension_due_date is not None:
        if not extension_order_reference or not extension_order_reference.strip():
            raise ValueError("An extension date requires an authenticated Board-order reference")
        if extension_due_date < due_date:
            raise ValueError("An extension due date cannot shorten the statutory deadline")
        due_date = extension_due_date
        extension_applied = True
        review_required = False
        review_reason = None
    elif extension_order_reference:
        raise ValueError("An extension-order reference without an extension due date is incomplete")

    return VatSection64Deadline(
        due_date=due_date,
        day_limit=day_limit,
        legal_period=legal_period,
        legal_basis=legal_basis,
        holiday_adjusted=holiday_adjusted,
        extension_applied=extension_applied,
        review_required=review_required,
        review_reason=review_reason,
    )
