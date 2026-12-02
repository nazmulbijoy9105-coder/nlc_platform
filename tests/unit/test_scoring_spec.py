"""Tests for the single versioned customer-facing scoring specification."""

from canonical_architecture.scoring_spec import (
    CATEGORY_CAPS,
    CATEGORY_ORDER,
    SCORING_BASE,
    SCORING_SPEC_VERSION,
    allocate_flag_deductions,
    category_deductions_from_flags,
    duplicate_event_indices,
    score_from_category_deductions,
)


def test_category_caps_are_one_ordered_spec_and_keep_legacy_nominal_capacity():
    assert tuple(CATEGORY_CAPS) == CATEGORY_ORDER
    assert sum(cap for cap, _ in CATEGORY_CAPS.values()) == 240
    assert SCORING_BASE == 100
    assert SCORING_SPEC_VERSION


def test_global_100_point_budget_reconciles_applied_components():
    findings = [
        ("TAX-001", 15),
        ("AGM-001", 30),
        ("AUD-001", 25),
        ("AR-002", 20),
        ("DIR-001", 25),
        ("SH-001", 20),
        ("CAP-001", 15),
        ("OFF-001", 10),
        ("REG-001", 10),
        ("BNK-001", 20),
        ("LBR-001", 10),
        ("BSEC-001", 15),
        ("FX-001", 10),
        ("ESC-001", 15),
    ]
    applied = allocate_flag_deductions(findings)
    categories = category_deductions_from_flags(findings)
    final_score = score_from_category_deductions(categories)

    assert sum(applied) == 100
    assert sum(categories.values()) == 100
    assert final_score == 0
    assert 100 - sum(categories.values()) == final_score


def test_category_caps_apply_before_global_budget_and_in_stable_order():
    findings = [
        ("AGM-001", 25),
        ("AGM-002", 25),
        ("AUD-001", 25),
        ("AUD-002", 25),
    ]
    applied = allocate_flag_deductions(findings)
    categories = category_deductions_from_flags(findings)

    assert applied == [25, 5, 25, 0]
    assert categories["AGM"] == 30
    assert categories["AUD"] == 25
    assert sum(applied) == 55


def test_unknown_category_never_receives_an_applied_deduction():
    findings = [("UNKNOWN-001", 100), ("AGM-001", 10)]
    assert allocate_flag_deductions(findings) == [0, 10]
    assert score_from_category_deductions(
        category_deductions_from_flags(findings)
    ) == 90


def test_explicit_shared_scoring_event_key_prevents_duplicate_penalty():
    findings = [
        ("DIR-001", 15, "director-change-2026-01"),
        ("AGM-001", 30, "director-change-2026-01"),
        ("AGM-002", 20, "separate-agm-default"),
    ]
    assert duplicate_event_indices(findings) == {0}
    # The shared event suppresses DIR-001. Both remaining findings are
    # AGM-category deductions, so the 30-point AGM cap applies to their
    # combined impact; the separate event does not bypass a category cap.
    assert allocate_flag_deductions(findings) == [0, 30, 0]
    deductions = category_deductions_from_flags(findings)
    assert deductions["DIR"] == 0
    assert deductions["AGM"] == 30
    assert score_from_category_deductions(deductions) == 70


# Property-based invariants for the versioned scoring specification.
# These tests validate the deterministic allocation contract, not statutory
# interpretation or the legal validity of any rule's statutory basis.
from hypothesis import given, settings, strategies as st

from canonical_architecture.scoring_spec import CATEGORY_CAPS, category_for_rule


_RULE_PREFIXES = tuple(
    prefix
    for _, prefixes in CATEGORY_CAPS.values()
    for prefix in prefixes
)


@settings(max_examples=250, deadline=None)
@given(
    st.lists(
        st.tuples(
            st.sampled_from(_RULE_PREFIXES),
            st.integers(min_value=-1000, max_value=1000),
        ),
        min_size=0,
        max_size=120,
    )
)
def test_property_allocations_are_nonnegative_bounded_and_category_capped(rows):
    findings = [(prefix + "001", impact) for prefix, impact in rows]
    applied = allocate_flag_deductions(findings)
    totals = category_deductions_from_flags(findings)

    assert len(applied) == len(findings)
    assert all(isinstance(value, int) and value >= 0 for value in applied)
    assert sum(applied) <= SCORING_BASE
    for category, (cap, _) in CATEGORY_CAPS.items():
        assert 0 <= totals[category] <= cap
    assert sum(totals.values()) == sum(applied)


@settings(max_examples=250, deadline=None)
@given(
    st.lists(
        st.tuples(
            st.sampled_from(_RULE_PREFIXES),
            st.integers(min_value=-1000, max_value=1000),
            st.one_of(st.none(), st.sampled_from(("event-a", "event-b", "event-c"))),
        ),
        min_size=0,
        max_size=120,
    )
)
def test_property_explicit_shared_event_keys_are_deduplicated(rows):
    findings = [(prefix + "001", impact, event_key) for prefix, impact, event_key in rows]
    suppressed = duplicate_event_indices(findings)
    surviving_keys = [
        findings[index][2]
        for index in range(len(findings))
        if index not in suppressed and findings[index][2] is not None
    ]

    assert len(surviving_keys) == len(set(surviving_keys))


@settings(max_examples=250, deadline=None)
@given(
    st.lists(
        st.tuples(
            st.sampled_from(_RULE_PREFIXES + ("UNMAPPED-",)),
            st.integers(min_value=-1000, max_value=1000),
            st.one_of(st.none(), st.sampled_from(("event-a", "event-b"))),
        ),
        min_size=0,
        max_size=120,
    )
)
def test_property_scoring_is_deterministic_and_reconciles_to_final_score(rows):
    findings = [(prefix + "001", impact, event_key) for prefix, impact, event_key in rows]
    first = allocate_flag_deductions(findings)
    second = allocate_flag_deductions(findings)
    categories = category_deductions_from_flags(findings)
    score = score_from_category_deductions(categories)

    assert first == second
    assert 0 <= score <= SCORING_BASE
    assert score == SCORING_BASE - sum(categories.values())
    assert all(
        amount == 0
        for (rule_id, _, _), amount in zip(findings, first)
        if category_for_rule(rule_id) is None
    )
