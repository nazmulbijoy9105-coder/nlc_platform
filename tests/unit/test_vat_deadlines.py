from datetime import date

import pytest

from app.rule_engine.vat_deadlines import (
    VatTaxpayerClass,
    calculate_section64_deadline,
)


def test_finance_act_2026_transition_uses_three_tax_periods():
    result = calculate_section64_deadline(
        tax_period_start=date(2026, 7, 1),
        tax_period_end=date(2026, 9, 30),
        tax_period_count=3,
        taxpayer_class=VatTaxpayerClass.STANDARD,
    )
    assert result.due_date == date(2026, 10, 15)
    assert result.day_limit == 15
    assert "Act No. 96 of 2026" in result.legal_basis


def test_act_113_2026_uses_each_calendar_month():
    result = calculate_section64_deadline(
        tax_period_start=date(2026, 10, 1),
        tax_period_end=date(2026, 10, 31),
        tax_period_count=1,
        taxpayer_class=VatTaxpayerClass.STANDARD,
    )
    assert result.due_date == date(2026, 11, 15)
    assert result.day_limit == 15
    assert "Act No. 113 of 2026" in result.legal_basis


@pytest.mark.parametrize(
    "taxpayer_class",
    [
        VatTaxpayerClass.GOVERNMENT,
        VatTaxpayerClass.SEMI_GOVERNMENT,
        VatTaxpayerClass.AUTONOMOUS,
        VatTaxpayerClass.BANK,
        VatTaxpayerClass.INSURER,
        VatTaxpayerClass.NIL_RETURN,
    ],
)
def test_special_taxpayer_classes_receive_twenty_day_period(taxpayer_class):
    result = calculate_section64_deadline(
        tax_period_start=date(2026, 10, 1),
        tax_period_end=date(2026, 10, 31),
        tax_period_count=1,
        taxpayer_class=taxpayer_class,
    )
    assert result.due_date == date(2026, 11, 20)
    assert result.day_limit == 20


def test_fifteenth_day_public_holiday_rolls_forward_to_next_working_day():
    result = calculate_section64_deadline(
        tax_period_start=date(2026, 10, 1),
        tax_period_end=date(2026, 10, 31),
        tax_period_count=1,
        taxpayer_class=VatTaxpayerClass.STANDARD,
        non_working_days={date(2026, 11, 15), date(2026, 11, 16)},
    )
    assert result.due_date == date(2026, 11, 17)
    assert result.holiday_adjusted is True
    assert result.review_required is False


def test_twenty_day_class_holiday_is_not_silently_rolled_forward():
    result = calculate_section64_deadline(
        tax_period_start=date(2026, 10, 1),
        tax_period_end=date(2026, 10, 31),
        tax_period_count=1,
        taxpayer_class=VatTaxpayerClass.BANK,
        non_working_days={date(2026, 11, 20)},
    )
    assert result.due_date == date(2026, 11, 20)
    assert result.review_required is True
    assert "does not expressly extend" in result.review_reason


def test_board_extension_requires_order_reference_and_cannot_shorten_deadline():
    kwargs = dict(
        tax_period_start=date(2026, 10, 1),
        tax_period_end=date(2026, 10, 31),
        tax_period_count=1,
        taxpayer_class=VatTaxpayerClass.STANDARD,
    )
    with pytest.raises(ValueError, match="authenticated Board-order reference"):
        calculate_section64_deadline(**kwargs, extension_due_date=date(2026, 11, 25))
    with pytest.raises(ValueError, match="cannot shorten"):
        calculate_section64_deadline(
            **kwargs,
            extension_due_date=date(2026, 11, 14),
            extension_order_reference="NBR-ORDER-TEST",
        )
    result = calculate_section64_deadline(
        **kwargs,
        extension_due_date=date(2026, 11, 25),
        extension_order_reference="NBR-ORDER-TEST",
    )
    assert result.due_date == date(2026, 11, 25)
    assert result.extension_applied is True


def test_rejects_quarterly_cycle_after_act_113_effective_date():
    with pytest.raises(ValueError, match="one verified calendar-month"):
        calculate_section64_deadline(
            tax_period_start=date(2026, 10, 1),
            tax_period_end=date(2026, 12, 31),
            tax_period_count=3,
            taxpayer_class=VatTaxpayerClass.STANDARD,
        )


def test_rejects_unmapped_periods_instead_of_guessing():
    with pytest.raises(ValueError, match="outside the source-mapped"):
        calculate_section64_deadline(
            tax_period_start=date(2026, 6, 1),
            tax_period_end=date(2026, 6, 30),
            tax_period_count=1,
            taxpayer_class=VatTaxpayerClass.STANDARD,
        )
