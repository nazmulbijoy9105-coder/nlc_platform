"""Synchronize REG-001, REG-002 and DIR-007 metadata with the canonical registry.

Revision ID: 0151_sync_register_and_director_rule_metadata
Revises: 0150_rjsc_filing_verification_provenance

This is a technical metadata synchronization only. It does not authenticate
sources, approve legal propositions, activate rules, or authorize scoring.
"""
from __future__ import annotations

import json

from alembic import op
import sqlalchemy as sa


revision = "0151_sync_register_and_director_rule_metadata"
down_revision = "0150_rjsc_filing_verification_provenance"
branch_labels = None
depends_on = None

_CHANGE_REASON = (
    "Synchronize the canonical registry and seed definitions after separating "
    "the internal directors register under section 115(1) from Form XII under "
    "section 115(2), and preserve DIR-007 as an unresolved legal proposition. "
    "This technical change does not authenticate law or authorize scoring."
)

_DEFINITIONS = {
    "REG-001": {
        "rule_name": "Statutory Registers Incomplete",
        "rule_type": "THRESHOLD",
        "statutory_basis": "Companies Act 1994 (Bangladesh) and applicable Articles; individual register duties require their own statutory mapping",
        "description": "Non-core statutory register inventory is incomplete. The internal register of directors and managers under Section 115(1) is assessed separately as a core record by REG-002; the Form XII return/notification under Section 115(2) is evaluated separately by DIR-001. This aggregate inventory does not establish an individual statutory default.",
        "rule_condition": {
            "check_fn": "check_reg_001",
            "trigger": "len(maintained_registers) < 6",
            "data_points": ["maintained_registers"],
        },
        "default_severity": "NOT_EVALUATED",
        "score_impact": 0,
        "revenue_tier": "COMPLIANCE_PACKAGE",
        "is_black_override": False,
    },
    "REG-002": {
        "rule_name": "Core Statutory Registers Missing",
        "rule_type": "THRESHOLD",
        "statutory_basis": "Sections 34, 89, 115(1), 174, Companies Act 1994 (Bangladesh)",
        "description": "Core internal records include the register of members (Section 34), register of directors and managers (Section 115(1)), general and Board meeting minutes (Section 89), and register of charges (Section 174). The separate particulars return/Form XII under Section 115(2) is evaluated by DIR-001; filing Form XII does not establish that the internal Section 115(1) register is maintained.",
        "rule_condition": {
            "check_fn": "check_reg_002",
            "trigger": "verified register_of_members_maintained == False OR verified register_of_directors_maintained == False OR verified register_of_charges_maintained == False OR verified minutes_book_agm_maintained == False OR verified minutes_book_board_maintained == False",
            "data_points": [
                "register_of_members_maintained",
                "register_of_directors_maintained",
                "register_of_charges_maintained",
                "minutes_book_agm_maintained",
                "minutes_book_board_maintained",
            ],
        },
        "default_severity": "NOT_EVALUATED",
        "score_impact": 0,
        "revenue_tier": "STRUCTURED_REGULARIZATION",
        "is_black_override": False,
    },
    "DIR-007": {
        "rule_name": "Director Consent Filing Legal Basis Unresolved",
        "rule_type": "CONDITIONAL",
        "statutory_basis": "Companies Act 1994 (Bangladesh) — unresolved Section 92 / Section 93(2) proposition",
        "description": "Director-consent filing duty, operative statutory provision, triggering event and filing period are unresolved. RJSC Form IX materials cross-reference section 92, while an earlier candidate mapping asserted section 93(2). Neither candidate is promoted to an operative legal proposition until authenticated operative text and persisted legal approval resolve the conflict. Do not calculate a deadline or determine breach while status is RECONCILE.",
        "rule_condition": {
            "check_fn": "check_dir_007",
            "trigger": "director_event_type == APPOINTMENT AND legal_proposition_status == RECONCILE",
            "data_points": [
                "director_changes",
                "event_date",
                "event_date_verified",
                "event_date_evidence_ref",
                "consent_filed",
                "consent_filed_date",
                "consent_verified",
                "consent_evidence_ref",
                "consent_verified_at",
                "consent_verified_by",
                "RJSC_form_version",
            ],
        },
        "default_severity": "NOT_EVALUATED",
        "score_impact": 0,
        "revenue_tier": "COMPLIANCE_PACKAGE",
        "is_black_override": False,
    },
}

_PARITY_FIELDS = (
    "rule_name",
    "rule_type",
    "statutory_basis",
    "description",
    "rule_condition",
    "default_severity",
    "score_impact",
    "revenue_tier",
    "is_black_override",
)


def _canonical(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def _next_rule_version(value: str) -> str:
    parts = str(value).split(".")
    if len(parts) != 2 or not all(part.isdigit() for part in parts):
        raise RuntimeError(f"Unsupported legal_rules.rule_version {value!r}; refusing version rewrite.")
    return f"{int(parts[0])}.{int(parts[1]) + 1}"


def upgrade() -> None:
    bind = op.get_bind()
    rows = bind.execute(
        sa.text(
            "SELECT * FROM public.legal_rules "
            "WHERE rule_id IN ('REG-001', 'REG-002', 'DIR-007') "
            "ORDER BY rule_id FOR UPDATE"
        )
    ).mappings().all()
    found = {str(row["rule_id"]) for row in rows}
    if found != set(_DEFINITIONS):
        raise RuntimeError(
            "Required active legal rule rows are missing before metadata sync: "
            f"expected={sorted(_DEFINITIONS)!r}, found={sorted(found)!r}."
        )

    updated = 0
    for row in rows:
        previous = dict(row)
        rule_id = str(previous["rule_id"])
        definition = _DEFINITIONS[rule_id]
        if all(
            _canonical(previous.get(field)) == _canonical(definition.get(field))
            for field in _PARITY_FIELDS
        ):
            continue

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
                "rule_id": rule_id,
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
                       default_severity = CAST(:default_severity AS public.severity_level),
                       score_impact = :score_impact,
                       revenue_tier = CAST(:revenue_tier AS public.revenue_tier),
                       is_black_override = :is_black_override,
                       rule_version = :next_version,
                       last_modified_at = now(),
                       updated_at = now()
                 WHERE rule_id = :rule_id
                   AND is_active IS TRUE
                   AND rule_version = :previous_version
                """
            ),
            {
                **definition,
                "rule_condition": _canonical(definition["rule_condition"]),
                "next_version": next_version,
                "previous_version": previous_version,
                "rule_id": rule_id,
            },
        )
        if result.rowcount != 1:
            raise RuntimeError(
                f"Concurrent or inactive legal rule update for {rule_id}; migration rolled back."
            )
        updated += 1

    mismatches = []
    for row in bind.execute(
        sa.text(
            "SELECT rule_id, rule_name, rule_type, statutory_basis, description, "
            "rule_condition, default_severity::text AS default_severity, "
            "score_impact, revenue_tier::text AS revenue_tier, is_black_override "
            "FROM public.legal_rules WHERE rule_id IN ('REG-001', 'REG-002', 'DIR-007')"
        )
    ).mappings().all():
        rule_id = str(row["rule_id"])
        for field in _PARITY_FIELDS:
            if _canonical(row[field]) != _canonical(_DEFINITIONS[rule_id][field]):
                mismatches.append((rule_id, field))
    if mismatches:
        raise RuntimeError(f"Rule metadata synchronization mismatch: {mismatches!r}")

    unsafe = bind.execute(
        sa.text(
            "SELECT rule_id FROM public.legal_rules "
            "WHERE rule_id IN ('REG-001', 'REG-002', 'DIR-007') "
            "AND (default_severity::text <> 'NOT_EVALUATED' "
            "OR score_impact <> 0 OR is_black_override IS DISTINCT FROM false)"
        )
    ).scalars().all()
    if unsafe:
        raise RuntimeError(f"Metadata sync attempted to alter fail-closed state: {list(unsafe)!r}")

    snapshot_count = bind.execute(
        sa.text(
            "SELECT count(*) FROM public.legal_rule_versions "
            "WHERE migration_revision = :migration_revision"
        ),
        {"migration_revision": revision},
    ).scalar_one()
    if snapshot_count != updated:
        raise RuntimeError(
            f"Expected {updated} prior-definition snapshots, found {snapshot_count}."
        )
    print(f"REGISTER_AND_DIR007_METADATA_SYNCED: {updated}")
    print(f"PRIOR_DEFINITION_SNAPSHOTS: {snapshot_count}")
    print("LEGAL_VERIFICATION_AND_RELEASE_STATE: PRESERVED")


def downgrade() -> None:
    raise RuntimeError(
        "0151 is forward-only; restore prior rule definitions only through a separately "
        "reviewed migration with complete legal_rule_versions provenance."
    )
