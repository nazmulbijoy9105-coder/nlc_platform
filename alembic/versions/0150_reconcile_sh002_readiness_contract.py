"""Reconcile SH-002 database metadata to the evidence-review seed contract.

Revision ID: 0150_reconcile_sh002_readiness_contract
Revises: 0149_sync_canonical_rule_definitions

This forward-only metadata migration corrects the SH-002 title, statutory-basis
label, explanation and event contract. It preserves the prior database row in
legal_rule_versions and does not alter activation, legal verification,
authentication, approval, score eligibility or scoring fields.
"""
from __future__ import annotations

import json

import sqlalchemy as sa
from alembic import op

revision = "0150_reconcile_sh002_readiness_contract"
down_revision = "0149_sync_canonical_rule_definitions"
branch_labels = None
depends_on = None

_RULE_ID = "SH-002"
_CHANGE_REASON = (
    "Reconcile SH-002 database metadata to the current non-scoring "
    "certificate-readiness evidence-review contract. This is a technical "
    "catalogue correction only; it does not authenticate sources, approve "
    "the legal proposition, activate a rule, or authorize scoring."
)
_OLD = {
    "rule_name": "Share Certificates Not Issued Within 90 Days",
    "statutory_basis": "Section 158, Companies Act 1994 (Bangladesh)",
    "description": (
        "Section 158 requires share certificates within 90 days after "
        "allotment or registration of transfer. This rule currently "
        "models allotment date only; transfer-registration events must "
        "be added before complete coverage can be claimed."
    ),
    "rule_condition": {
        "check_fn": "check_sh_002",
        "trigger": (
            "share_certificates_issued == False AND "
            "last_allotment_date IS NOT NULL AND days_since_allotment > 90"
        ),
        "data_points": ["share_certificates_issued", "last_allotment_date"],
    },
}
_NEW = {
    "rule_name": "Share Certificate Readiness — Evidence Review Required",
    "statutory_basis": "Section 158(1), Companies Act 1994 (Bangladesh)",
    "description": (
        "Section 158(1) requires certificates to be prepared and kept ready "
        "for delivery within 90 days after allotment or, for previously "
        "allotted shares, within 90 days after registration of transfer, "
        "unless the share issue terms provide otherwise. This rule remains "
        "a non-scoring evidence-review prompt."
    ),
    "rule_condition": {
        "check_fn": "check_sh_002",
        "trigger": (
            "verified_share_compliance_event.event_type IN "
            "{ALLOTMENT, TRANSFER_REGISTERED} AND certificate_status_verified "
            "AND certificate_issued == False"
        ),
        "data_points": [
            "event_date",
            "event_evidence_ref",
            "certificate_status_verified",
            "certificate_issued",
            "certificate_evidence_ref",
        ],
    },
}


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)


def _next_version(value):
    parts = str(value).split(".")
    if len(parts) != 2 or not all(part.isdigit() for part in parts):
        raise RuntimeError(
            f"Unsupported SH-002 rule_version {value!r}; refusing implicit rewrite."
        )
    return f"{int(parts[0])}.{int(parts[1]) + 1}"


def upgrade():
    bind = op.get_bind()
    rows = bind.execute(
        sa.text(
            "SELECT * FROM public.legal_rules "
            "WHERE rule_id = :rule_id FOR UPDATE"
        ),
        {"rule_id": _RULE_ID},
    ).mappings().all()
    if len(rows) != 1:
        raise RuntimeError(
            f"Expected exactly one SH-002 legal_rules row; found {len(rows)}."
        )

    previous = dict(rows[0])
    if previous.get("is_active") is not True:
        raise RuntimeError("SH-002 is not active; migration will not change activation.")
    if (
        str(previous.get("default_severity")) != "NOT_EVALUATED"
        or previous.get("score_impact") != 0
        or previous.get("is_black_override") is not False
        or previous.get("verification_status") != "PENDING"
    ):
        raise RuntimeError(
            "SH-002 is not in the expected fail-closed state; refusing metadata update."
        )

    current = {key: previous.get(key) for key in _OLD}
    if all(_canonical(current[key]) == _canonical(_NEW[key]) for key in _NEW):
        print("SH-002 metadata already matches the target contract; no row changed.")
        return
    if any(_canonical(current[key]) != _canonical(_OLD[key]) for key in _OLD):
        raise RuntimeError(
            "SH-002 metadata differs from both the expected 0149 state and "
            "the 0150 target; refusing to overwrite unreviewed catalogue drift."
        )

    previous_version = str(previous["rule_version"])
    next_version = _next_version(previous_version)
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
                   statutory_basis = :statutory_basis,
                   description = :description,
                   rule_condition = CAST(:rule_condition AS jsonb),
                   rule_version = :next_version,
                   last_modified_at = now(),
                   updated_at = now()
             WHERE rule_id = :rule_id
               AND is_active IS TRUE
               AND rule_version = :previous_version
            """
        ),
        {
            "rule_id": _RULE_ID,
            **{key: value for key, value in _NEW.items() if key != "rule_condition"},
            "rule_condition": _canonical(_NEW["rule_condition"]),
            "next_version": next_version,
            "previous_version": previous_version,
        },
    )
    if result.rowcount != 1:
        raise RuntimeError("Concurrent or missing SH-002 update; migration must roll back.")

    after = bind.execute(
        sa.text(
            """
            SELECT rule_name, statutory_basis, description, rule_condition,
                   default_severity::text AS default_severity, score_impact,
                   is_black_override, verification_status, is_active, rule_version
              FROM public.legal_rules
             WHERE rule_id = :rule_id
            """
        ),
        {"rule_id": _RULE_ID},
    ).mappings().one()
    for key, value in _NEW.items():
        if _canonical(after[key]) != _canonical(value):
            raise RuntimeError(f"SH-002 post-update verification failed for {key}.")
    if (
        after["default_severity"] != "NOT_EVALUATED"
        or after["score_impact"] != 0
        or after["is_black_override"] is not False
        or after["verification_status"] != "PENDING"
        or after["is_active"] is not True
    ):
        raise RuntimeError("SH-002 fail-closed or activation state changed unexpectedly.")

    snapshots = bind.execute(
        sa.text(
            """
            SELECT count(*) FROM public.legal_rule_versions
             WHERE rule_id = :rule_id AND migration_revision = :migration_revision
            """
        ),
        {"rule_id": _RULE_ID, "migration_revision": revision},
    ).scalar_one()
    if snapshots != 1:
        raise RuntimeError("SH-002 prior-definition snapshot was not retained exactly once.")

    print("SH-002 canonical metadata reconciled; legal approval and score gates preserved.")


def downgrade():
    raise RuntimeError(
        "0150 is forward-only; restore SH-002 metadata only through a separately "
        "reviewed migration retaining complete legal_rule_versions provenance."
    )
