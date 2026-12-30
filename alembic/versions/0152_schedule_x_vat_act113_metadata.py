"""Reconcile AGM-003/004 notice, AR-004 Schedule X and VAT-002 section 64 catalogue metadata.

Revision ID: 0152_schedule_x_vat_act113_metadata
Revises: 0151_deadline_provenance_catalog_read
Create Date: 2026-12-24

This migration updates only the four active legal_rules catalogue descriptions and
technical versions. It snapshots each prior definition in legal_rule_versions.
It does not authenticate sources, change legal approval, activate rules, or
authorize scoring. The migration is forward-only to preserve version history.
"""
from __future__ import annotations

import json

import sqlalchemy as sa
from alembic import op


revision = "0152_schedule_x_vat_act113_metadata"
down_revision = "0151_deadline_provenance_catalog_read"
branch_labels = None
depends_on = None

_CHANGE_REASON = (
    "Legal-engineering reconciliation: AGM-003/004 record the amended section 85(1)(a) notice period and remain non-scoring pending counsel review; AR-004 now separates Schedule X section "
    "36(2) content, section 36(3) signatory/factual-accuracy certification and "
    "section 36(4) private-company certificates; VAT-002 records the operative "
    "Act No. 113 of 2026 section 64 substitution and effective-date history. "
    "This metadata change is not legal approval or scoring authorization."
)

_DEFINITIONS = {
    "AGM-003": {
        "rule_name": "AGM Short Notice — Consent Verification",
        "rule_type": "THRESHOLD",
        "statutory_basis": (
            "Section 85(1)(a), Companies Act 1994 (Bangladesh), as amended by "
            "section 5 of Companies (Second Amendment) Act 2020 (Act No. 24 of 2020)"
        ),
        "description": (
            "AGM notice was shorter than the post-2020 statutory 21-day notice period. "
            "Shorter AGM notice may be valid only with written consent of all members "
            "entitled to attend and vote. The clear-day counting convention and legal "
            "consequence remain subject to counsel review; do not classify as defective "
            "unless absence of the required consent is verified."
        ),
        "rule_condition": {
            "check_fn": "check_agm_003",
            "trigger": "notice_interval_below_21_days AND short_notice_consent_verified == True AND short_notice_consent_obtained == False",
            "data_points": [
                "notice_sent_date",
                "agm_date",
                "short_notice_consent_obtained",
                "short_notice_consent_verified",
                "short_notice_consent_evidence_ref",
            ],
        },
    },
    "AGM-004": {
        "rule_name": "AGM Notice or Short-Notice Consent Missing",
        "rule_type": "DEADLINE",
        "statutory_basis": (
            "Section 85(1)(a), Companies Act 1994 (Bangladesh), as amended by "
            "section 5 of Companies (Second Amendment) Act 2020 (Act No. 24 of 2020)"
        ),
        "description": (
            "No notice date is recorded before the AGM. A defect is confirmed "
            "only where written short-notice consent from all members entitled "
            "to attend and vote is verified absent; otherwise legal status "
            "remains unknown. The post-2020 statutory notice period is 21 days; the clear-day counting convention remains "
            "subject to counsel review."
        ),
        "rule_condition": {
            "check_fn": "check_agm_004",
            "trigger": "agm_scheduled_date_reached AND notice_sent_date IS NULL AND short_notice_consent_verified == True AND short_notice_consent_obtained == False",
            "data_points": [
                "agm_scheduled_date",
                "notice_sent_date",
                "short_notice_consent_obtained",
                "short_notice_consent_verified",
                "short_notice_consent_evidence_ref",
            ],
        },
    },
    "AR-004": {
        "rule_name": "Schedule X Content and Private-Company Certificates",
        "rule_type": "THRESHOLD",
        "statutory_basis": (
            "Section 36(2)-(4), Companies Act 1994 (Bangladesh); "
            "Section 190 is a separate audited-accounts filing"
        ),
        "description": (
            "Review the filed Schedule X annual list and share-capital summary, "
            "the Section 36(3) signatory/factual-accuracy certification, and the "
            "Section 36(4) private-company no-public-invitation certificate. "
            "Where the return discloses more than fifty members, also verify the "
            "certificate that the excess consists of persons excluded under "
            "section 2(1)(g)(ii). The balance sheet and profit-and-loss account "
            "are separate Section 190 filings, not Schedule X attachments. "
            "A missing item is a finding only when the relevant filed-return "
            "evidence is independently verified."
        ),
        "rule_condition": {
            "check_fn": "check_ar_004",
            "trigger": "annual_return_filed == True AND any_verified_required_schedule_x_item_missing",
            "data_points": [
                "annual_return_filed",
                "annual_return_content_complete",
                "annual_return_signatory_certification_present",
                "private_company_public_invitation_certificate_attached",
                "annual_return_disclosed_member_count",
                "private_company_excess_members_exclusion_certificate_attached",
            ],
        },
    },
    "VAT-002": {
        "rule_name": "VAT Return Status Requires Verification",
        "rule_type": "DEADLINE",
        "statutory_basis": (
            "Value Added Tax and Supplementary Duty Act 2012, section 64 as "
            "substituted by the VAT and Supplementary Duty (Amendment) Act 2026 "
            "(Act No. 113 of 2026), effective 1 October 2026; Finance Act 2026 "
            "(Act No. 96 of 2026) governs the 1 July–30 September 2026 transition"
        ),
        "description": (
            "Review prompt only. Section 64 is effective-dated: the Finance Act "
            "2026 transition required filing after each three tax periods from "
            "1 July 2026; Act No. 113 of 2026 substitutes section 64 from "
            "1 October 2026 for filing after each tax period within 15 days, "
            "with specified 20-day filer classes, a next-working-day rule where "
            "day 15 is a public holiday, and Board extension power. Determine "
            "the taxpayer's actual tax period, class, applicable interval, "
            "non-working days, any operative extension order and verified "
            "filing evidence. Do not infer a monthly cadence from VAT "
            "registration alone."
        ),
        "rule_condition": {
            "check_fn": "check_vat_002",
            "trigger": "vat_registered == True",
            "data_points": ["vat_registered", "last_vat_return_filed"],
        },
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
    updated = 0

    for rule_id, definition in _DEFINITIONS.items():
        result = bind.execute(
            sa.text(
                """
                SELECT *
                  FROM public.legal_rules
                 WHERE rule_id = :rule_id
                   AND is_active IS TRUE
                 FOR UPDATE
                """
            ),
            {"rule_id": rule_id},
        )
        row = result.mappings().one_or_none()
        if row is None:
            raise RuntimeError(
                f"Expected active legal_rules row {rule_id}; refusing partial reconciliation."
            )

        previous = dict(row)
        expected = {
            "rule_name": definition["rule_name"],
            "rule_type": definition["rule_type"],
            "statutory_basis": definition["statutory_basis"],
            "description": definition["description"],
            "rule_condition": definition["rule_condition"],
        }
        if all(
            _canonical(previous.get(field)) == _canonical(value)
            for field, value in expected.items()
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

        update_result = bind.execute(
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
                **expected,
                "rule_condition": _canonical(definition["rule_condition"]),
                "rule_id": rule_id,
                "next_version": next_version,
                "previous_version": previous_version,
            },
        )
        if update_result.rowcount != 1:
            raise RuntimeError(
                f"Refusing metadata update for {rule_id}: version or fail-closed state changed."
            )
        updated += 1

    for rule_id, definition in _DEFINITIONS.items():
        row = bind.execute(
            sa.text(
                """
                SELECT rule_name, rule_type, statutory_basis, description,
                       rule_condition, default_severity::text AS default_severity,
                       score_impact, is_black_override
                  FROM public.legal_rules
                 WHERE rule_id = :rule_id AND is_active IS TRUE
                """
            ),
            {"rule_id": rule_id},
        ).mappings().one()
        for field in ("rule_name", "rule_type", "statutory_basis", "description", "rule_condition"):
            if _canonical(row[field]) != _canonical(definition[field]):
                raise RuntimeError(f"Post-migration catalogue mismatch for {rule_id}.{field}")
        if (
            row["default_severity"] != "NOT_EVALUATED"
            or row["score_impact"] != 0
            or row["is_black_override"] is not False
        ):
            raise RuntimeError(f"{rule_id} is not fail-closed after metadata reconciliation")

    snapshots = bind.execute(
        sa.text(
            "SELECT count(*) FROM public.legal_rule_versions "
            "WHERE migration_revision = :revision"
        ),
        {"revision": revision},
    ).scalar_one()
    if snapshots != updated:
        raise RuntimeError(
            f"Expected {updated} prior-definition snapshots, found {snapshots}."
        )


def downgrade() -> None:
    raise RuntimeError(
        "0152 is forward-only; restore prior legal metadata only through a new "
        "reviewed migration using legal_rule_versions provenance."
    )
