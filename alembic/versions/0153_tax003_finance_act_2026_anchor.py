"""Reconcile TAX-003 catalogue metadata with Finance Act 2026.

Revision ID: 0153_tax003_finance_act_2026_anchor
Revises: 0152_schedule_x_vat_act113_metadata
Create Date: 2026-12-24

This migration changes only the active TAX-003 legal_rules metadata and
technical version. It snapshots the prior definition in legal_rule_versions.
It does not approve the rule, change its legal approval status, activate
scoring, or authorize publication.
"""
from __future__ import annotations

import json

import sqlalchemy as sa
from alembic import op


revision = "0153_tax003_finance_act_2026_anchor"
down_revision = "0152_schedule_x_vat_act113_metadata"
branch_labels = None
depends_on = None

_RULE_ID = "TAX-003"
_CHANGE_REASON = (
    "Correct the legacy TAX-003 section 75 anchor to the current non-individual "
    "filing deadline in Income Tax Act 2023 sections 170(2) and 171, as "
    "substituted by sections 97 and 99 of Finance Act 2026 (Act No.  96 of "
    "2026), effective 1 July 2026. Preserve the old row in legal_rule_versions. "
    "This is metadata reconciliation only; legal review remains required and "
    "scoring stays off."
)
_DEFINITION = {
    "rule_name": "Annual Tax Return Overdue",
    "rule_type": "DEADLINE",
    "statutory_basis": (
        "Income Tax Act 2023, sections 170(2) and 171, as substituted by sections "
        "97 and 99 of Finance Act 2026 (Act No. 96 of 2026), effective "
        "1 July 2026; taxpayer-specific and holiday verification required"
    ),
    "description": (
        "For non-individual taxpayers, verify the s.170(2) deadline: 15th day "
        "of the ninth month after income-year end, or the following 15 September "
        "if that date would otherwise be earlier; check holiday roll-forward, "
        "extensions and taxpayer classification."
    ),
    "rule_condition": {
        "check_fn": "check_tax_003",
        "trigger": "tax_return_filed_for_current_fy == False AND past_deadline",
        "data_points": [
            "tax_return_filed_for_current_fy",
            "last_tax_return_filed",
        ],
    },
}


def _canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    )


def _next_rule_version(value):
    parts = str(value).split(".")
    if len(parts) != 2 or not all(part.isdigit() for part in parts):
        raise RuntimeError(
            f"Unsupported legal_rules.rule_version {value!r}; refusing implicit rewrite."
        )
    return f"{int(parts[0])}.{int(parts[1]) + 1}"


def upgrade() -> None:
    bind = op.get_bind()
    row = bind.execute(
        sa.text(
            """
            SELECT *
              FROM public.legal_rules
             WHERE rule_id = :rule_id
               AND is_active IS TRUE
             FOR UPDATE
            """
        ),
        {"rule_id": _RULE_ID},
    ).mappings().one_or_none()
    if row is None:
        raise RuntimeError("Expected active TAX-003 legal_rules row; refusing update.")

    previous = dict(row)
    fields = (
        "rule_name",
        "rule_type",
        "statutory_basis",
        "description",
        "rule_condition",
    )
    if all(_canonical(previous.get(field)) == _canonical(_DEFINITION[field]) for field in fields):
        return

    if (
        str(previous["default_severity"]) != "NOT_EVALUATED"
        or int(previous["score_impact"]) != 0
        or bool(previous["is_black_override"])
    ):
        raise RuntimeError(
            "Refusing TAX-003 metadata update because the existing row is not fail-closed."
        )

    previous_version = str(previous["rule_version"])
    next_version = _next_rule_version(previous_version)
    bind.execute(
        sa.text(
            """
            INSERT INTO public.legal_rule_versions (
                rule_id, version, change_reason, changed_by, actor_type,
                migration_revision, changed_at, previous_definition
            )
            VALUES (
                :rule_id, :version, :change_reason, NULL, 'MIGRATION',
                :migration_revision, now(), CAST(:previous_definition AS jsonb)
            )
            """
        ),
        {
            "rule_id": _RULE_ID,
            "version": previous_version,
            "change_reason": _CHANGE_REASON,
            "migration_revision": revision,
            "previous_definition": _canonical(previous),
        },
    )
    result = bind.execute(
        sa.text(
            """
            UPDATE public.legal_rules
               SET rule_name = :rule_name,
                   rule_type = :rule_type,
                   statutory_basis = :statutory_basis,
                   description = :description,
                   rule_condition = CAST(:rule_condition AS jsonb),
                   rule_version = :next_version,
                   last_modified_at = now(),
                   updated_at = now()
             WHERE rule_id = :rule_id
               AND is_active IS TRUE
               AND rule_version = :previous_version
               AND default_severity::text = 'NOT_EVALUATED'
               AND score_impact = 0
               AND is_black_override IS FALSE
            """
        ),
        {
            **{key: value for key, value in _DEFINITION.items() if key != "rule_condition"},
            "rule_condition": _canonical(_DEFINITION["rule_condition"]),
            "rule_id": _RULE_ID,
            "previous_version": previous_version,
            "next_version": next_version,
        },
    )
    if result.rowcount != 1:
        raise RuntimeError("TAX-003 changed during migration; refusing non-atomic metadata update.")

    updated = bind.execute(
        sa.text(
            """
            SELECT rule_name, rule_type, statutory_basis, description,
                   rule_condition, default_severity::text AS default_severity,
                   score_impact, is_black_override
              FROM public.legal_rules
             WHERE rule_id = :rule_id AND is_active IS TRUE
            """
        ),
        {"rule_id": _RULE_ID},
    ).mappings().one()
    for field in fields:
        if _canonical(updated[field]) != _canonical(_DEFINITION[field]):
            raise RuntimeError(f"TAX-003 post-migration catalogue mismatch: {field}")
    if (
        updated["default_severity"] != "NOT_EVALUATED"
        or updated["score_impact"] != 0
        or updated["is_black_override"] is not False
    ):
        raise RuntimeError("TAX-003 lost its fail-closed state during metadata reconciliation.")

    snapshots = bind.execute(
        sa.text(
            """
            SELECT count(*) FROM public.legal_rule_versions
             WHERE migration_revision = :revision AND rule_id = :rule_id
            """
        ),
        {"revision": revision, "rule_id": _RULE_ID},
    ).scalar_one()
    if snapshots != 1:
        raise RuntimeError("TAX-003 prior-definition snapshot is missing.")


def downgrade() -> None:
    raise RuntimeError(
        "0153 is forward-only; restore TAX-003 only through a new reviewed "
        "migration using legal_rule_versions provenance."
    )
