"""persist adjudicated temporal candidate chain and event-date mapping

Revision ID: 0136_proposition_temporal_mapping
Revises: 0135_temporal_provision_selection_audit
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0136_proposition_temporal_mapping"
down_revision = "0135_temporal_provision_selection_audit"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "legal_proposition_versions",
        sa.Column("temporal_versions", postgresql.JSONB(), nullable=False,
                  server_default=sa.text("'[]'::jsonb")),
    )
    op.add_column(
        "legal_proposition_versions",
        sa.Column("event_date_mapping", postgresql.JSONB(), nullable=False,
                  server_default=sa.text("'{}'::jsonb")),
    )
    op.drop_constraint(
        "ck_legal_proposition_validated_complete",
        "legal_proposition_versions",
        type_="check",
    )
    op.create_check_constraint(
        "ck_legal_proposition_temporal_mapping_shapes",
        "legal_proposition_versions",
        "jsonb_typeof(temporal_versions) = 'array' "
        "AND jsonb_typeof(event_date_mapping) = 'object'",
    )
    op.create_check_constraint(
        "ck_legal_proposition_validated_complete",
        "legal_proposition_versions",
        "validation_state <> 'VALIDATED' OR "
        "(length(btrim(coalesce(proposition_text,''))) > 0 "
        "AND authority ? 'official_uri' "
        "AND authority->>'official_uri' ~ '^https?://[^[:space:]]+$' "
        "AND authority ? 'source_sha256' "
        "AND authority->>'source_sha256' ~ '^[0-9a-fA-F]{64}$' "
        "AND authority->>'authentication_status' = 'VERIFIED_PRIMARY_SOURCE' "
        "AND applicability->>'mapping_status' = 'RESOLVED' "
        "AND NOT jsonb_path_exists(conditions, '$[*] ? (@.status != \"ADJUDICATED\")') "
        "AND NOT jsonb_path_exists(exceptions, '$[*] ? (@.status != \"ADJUDICATED\")') "
        "AND dependency_mapping_status = 'RESOLVED' "
        "AND uncertainty_assessment_status = 'RESOLVED' "
        "AND contradiction_assessment_status = 'ASSESSED' "
        "AND temporal->>'interval_status' = 'RESOLVED' "
        "AND length(coalesce(temporal->>'effective_from','')) > 0 "
        "AND (temporal->>'effective_to_exclusive' IS NULL "
        "OR temporal->>'effective_to_exclusive' > temporal->>'effective_from') "
        "AND jsonb_array_length(temporal_versions) > 0 "
        "AND event_date_mapping->>'status' = 'RESOLVED' "
        "AND length(coalesce(event_date_mapping->>'selected_fact_key','')) > 0 "
        "AND adjudication->>'status' = 'APPROVED' "
        "AND length(coalesce(adjudication->>'reviewer_id','')) > 0 "
        "AND length(coalesce(adjudication->>'rationale','')) > 0 "
        "AND adjudication->>'reviewer_qualification_verified' = 'true' "
        "AND length(coalesce(adjudication->>'reviewer_qualification_evidence_ref','')) > 0 "
        "AND length(coalesce(adjudication->>'reviewer_qualification_verified_by','')) > 0 "
        "AND adjudication->>'reviewer_qualification_verified_by' <> adjudication->>'reviewer_id' "
        "AND length(coalesce(adjudication->>'reviewer_qualification_verified_at','')) > 0 "
        "AND adjudication->>'reviewer_qualification_source_sha256' ~ '^[0-9a-fA-F]{64}        "AND adjudication->>'reviewer_id' <> created_by::text "
        "AND adjudication->>'reviewer_qualification_verified_by' <> created_by::text)",

    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_legal_proposition_validated_complete",
        "legal_proposition_versions",
        type_="check",
    )
    op.drop_constraint(
        "ck_legal_proposition_temporal_mapping_shapes",
        "legal_proposition_versions",
        type_="check",
    )
    op.create_check_constraint(
        "ck_legal_proposition_validated_complete",
        "legal_proposition_versions",
        "validation_state <> 'VALIDATED' OR "
        "(length(btrim(coalesce(proposition_text,''))) > 0 "
        "AND authority ? 'official_uri' AND authority->>'official_uri' IS NOT NULL "
        "AND authority ? 'source_sha256' AND length(coalesce(authority->>'source_sha256','')) = 64 "
        "AND dependency_mapping_status = 'RESOLVED' "
        "AND uncertainty_assessment_status = 'RESOLVED' "
        "AND contradiction_assessment_status = 'ASSESSED' "
        "AND adjudication->>'status' = 'APPROVED' "
        "AND length(coalesce(adjudication->>'reviewer_id','')) > 0 "
        "AND length(coalesce(adjudication->>'rationale','')) > 0 "
        "AND created_by IS NOT NULL "
        "AND adjudication->>'reviewer_id' <> created_by::text)",
    )
    op.drop_column("legal_proposition_versions", "event_date_mapping")
    op.drop_column("legal_proposition_versions", "temporal_versions")
 "
        "AND created_by IS NOT NULL "
        "AND adjudication->>'reviewer_id' <> created_by::text "
        "AND adjudication->>'reviewer_qualification_verified_by' <> created_by::text)",

    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_legal_proposition_validated_complete",
        "legal_proposition_versions",
        type_="check",
    )
    op.drop_constraint(
        "ck_legal_proposition_temporal_mapping_shapes",
        "legal_proposition_versions",
        type_="check",
    )
    op.create_check_constraint(
        "ck_legal_proposition_validated_complete",
        "legal_proposition_versions",
        "validation_state <> 'VALIDATED' OR "
        "(length(btrim(coalesce(proposition_text,''))) > 0 "
        "AND authority ? 'official_uri' AND authority->>'official_uri' IS NOT NULL "
        "AND authority ? 'source_sha256' AND length(coalesce(authority->>'source_sha256','')) = 64 "
        "AND dependency_mapping_status = 'RESOLVED' "
        "AND uncertainty_assessment_status = 'RESOLVED' "
        "AND contradiction_assessment_status = 'ASSESSED' "
        "AND adjudication->>'status' = 'APPROVED' "
        "AND length(coalesce(adjudication->>'reviewer_id','')) > 0 "
        "AND length(coalesce(adjudication->>'rationale','')) > 0 "
        "AND created_by IS NOT NULL "
        "AND adjudication->>'reviewer_id' <> created_by::text)",
    )
    op.drop_column("legal_proposition_versions", "event_date_mapping")
    op.drop_column("legal_proposition_versions", "temporal_versions")
 "
        "AND adjudication->>'reviewer_qualification_source_sha256' ~ '^[0-9a-fA-F]{64}        "AND created_by IS NOT NULL "
        "AND adjudication->>'reviewer_id' <> created_by::text "
        "AND adjudication->>'reviewer_qualification_verified_by' <> created_by::text)",

    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_legal_proposition_validated_complete",
        "legal_proposition_versions",
        type_="check",
    )
    op.drop_constraint(
        "ck_legal_proposition_temporal_mapping_shapes",
        "legal_proposition_versions",
        type_="check",
    )
    op.create_check_constraint(
        "ck_legal_proposition_validated_complete",
        "legal_proposition_versions",
        "validation_state <> 'VALIDATED' OR "
        "(length(btrim(coalesce(proposition_text,''))) > 0 "
        "AND authority ? 'official_uri' AND authority->>'official_uri' IS NOT NULL "
        "AND authority ? 'source_sha256' AND length(coalesce(authority->>'source_sha256','')) = 64 "
        "AND dependency_mapping_status = 'RESOLVED' "
        "AND uncertainty_assessment_status = 'RESOLVED' "
        "AND contradiction_assessment_status = 'ASSESSED' "
        "AND adjudication->>'status' = 'APPROVED' "
        "AND length(coalesce(adjudication->>'reviewer_id','')) > 0 "
        "AND length(coalesce(adjudication->>'rationale','')) > 0 "
        "AND created_by IS NOT NULL "
        "AND adjudication->>'reviewer_id' <> created_by::text)",
    )
    op.drop_column("legal_proposition_versions", "event_date_mapping")
    op.drop_column("legal_proposition_versions", "temporal_versions")
 "
        "AND created_by IS NOT NULL "
        "AND adjudication->>'reviewer_id' <> created_by::text "
        "AND adjudication->>'reviewer_qualification_verified_by' <> created_by::text)",

    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_legal_proposition_validated_complete",
        "legal_proposition_versions",
        type_="check",
    )
    op.drop_constraint(
        "ck_legal_proposition_temporal_mapping_shapes",
        "legal_proposition_versions",
        type_="check",
    )
    op.create_check_constraint(
        "ck_legal_proposition_validated_complete",
        "legal_proposition_versions",
        "validation_state <> 'VALIDATED' OR "
        "(length(btrim(coalesce(proposition_text,''))) > 0 "
        "AND authority ? 'official_uri' AND authority->>'official_uri' IS NOT NULL "
        "AND authority ? 'source_sha256' AND length(coalesce(authority->>'source_sha256','')) = 64 "
        "AND dependency_mapping_status = 'RESOLVED' "
        "AND uncertainty_assessment_status = 'RESOLVED' "
        "AND contradiction_assessment_status = 'ASSESSED' "
        "AND adjudication->>'status' = 'APPROVED' "
        "AND length(coalesce(adjudication->>'reviewer_id','')) > 0 "
        "AND length(coalesce(adjudication->>'rationale','')) > 0 "
        "AND created_by IS NOT NULL "
        "AND adjudication->>'reviewer_id' <> created_by::text)",
    )
    op.drop_column("legal_proposition_versions", "event_date_mapping")
    op.drop_column("legal_proposition_versions", "temporal_versions")
 "
        "AND created_by IS NOT NULL "
        "AND adjudication->>'reviewer_id' <> created_by::text "
        "AND adjudication->>'reviewer_qualification_verified_by' <> created_by::text)",

    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_legal_proposition_validated_complete",
        "legal_proposition_versions",
        type_="check",
    )
    op.drop_constraint(
        "ck_legal_proposition_temporal_mapping_shapes",
        "legal_proposition_versions",
        type_="check",
    )
    op.create_check_constraint(
        "ck_legal_proposition_validated_complete",
        "legal_proposition_versions",
        "validation_state <> 'VALIDATED' OR "
        "(length(btrim(coalesce(proposition_text,''))) > 0 "
        "AND authority ? 'official_uri' AND authority->>'official_uri' IS NOT NULL "
        "AND authority ? 'source_sha256' AND length(coalesce(authority->>'source_sha256','')) = 64 "
        "AND dependency_mapping_status = 'RESOLVED' "
        "AND uncertainty_assessment_status = 'RESOLVED' "
        "AND contradiction_assessment_status = 'ASSESSED' "
        "AND adjudication->>'status' = 'APPROVED' "
        "AND length(coalesce(adjudication->>'reviewer_id','')) > 0 "
        "AND length(coalesce(adjudication->>'rationale','')) > 0 "
        "AND created_by IS NOT NULL "
        "AND adjudication->>'reviewer_id' <> created_by::text)",
    )
    op.drop_column("legal_proposition_versions", "event_date_mapping")
    op.drop_column("legal_proposition_versions", "temporal_versions")
 "
        "AND created_by IS NOT NULL "
        "AND adjudication->>'reviewer_id' <> created_by::text "
        "AND adjudication->>'reviewer_qualification_verified_by' <> created_by::text)",

    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_legal_proposition_validated_complete",
        "legal_proposition_versions",
        type_="check",
    )
    op.drop_constraint(
        "ck_legal_proposition_temporal_mapping_shapes",
        "legal_proposition_versions",
        type_="check",
    )
    op.create_check_constraint(
        "ck_legal_proposition_validated_complete",
        "legal_proposition_versions",
        "validation_state <> 'VALIDATED' OR "
        "(length(btrim(coalesce(proposition_text,''))) > 0 "
        "AND authority ? 'official_uri' AND authority->>'official_uri' IS NOT NULL "
        "AND authority ? 'source_sha256' AND length(coalesce(authority->>'source_sha256','')) = 64 "
        "AND dependency_mapping_status = 'RESOLVED' "
        "AND uncertainty_assessment_status = 'RESOLVED' "
        "AND contradiction_assessment_status = 'ASSESSED' "
        "AND adjudication->>'status' = 'APPROVED' "
        "AND length(coalesce(adjudication->>'reviewer_id','')) > 0 "
        "AND length(coalesce(adjudication->>'rationale','')) > 0 "
        "AND created_by IS NOT NULL "
        "AND adjudication->>'reviewer_id' <> created_by::text)",
    )
    op.drop_column("legal_proposition_versions", "event_date_mapping")
    op.drop_column("legal_proposition_versions", "temporal_versions")
 "
        "AND adjudication->>'reviewer_qualification_source_sha256' ~ '^[0-9a-fA-F]{64}        "AND created_by IS NOT NULL "
        "AND adjudication->>'reviewer_id' <> created_by::text "
        "AND adjudication->>'reviewer_qualification_verified_by' <> created_by::text)",

    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_legal_proposition_validated_complete",
        "legal_proposition_versions",
        type_="check",
    )
    op.drop_constraint(
        "ck_legal_proposition_temporal_mapping_shapes",
        "legal_proposition_versions",
        type_="check",
    )
    op.create_check_constraint(
        "ck_legal_proposition_validated_complete",
        "legal_proposition_versions",
        "validation_state <> 'VALIDATED' OR "
        "(length(btrim(coalesce(proposition_text,''))) > 0 "
        "AND authority ? 'official_uri' AND authority->>'official_uri' IS NOT NULL "
        "AND authority ? 'source_sha256' AND length(coalesce(authority->>'source_sha256','')) = 64 "
        "AND dependency_mapping_status = 'RESOLVED' "
        "AND uncertainty_assessment_status = 'RESOLVED' "
        "AND contradiction_assessment_status = 'ASSESSED' "
        "AND adjudication->>'status' = 'APPROVED' "
        "AND length(coalesce(adjudication->>'reviewer_id','')) > 0 "
        "AND length(coalesce(adjudication->>'rationale','')) > 0 "
        "AND created_by IS NOT NULL "
        "AND adjudication->>'reviewer_id' <> created_by::text)",
    )
    op.drop_column("legal_proposition_versions", "event_date_mapping")
    op.drop_column("legal_proposition_versions", "temporal_versions")
 "
        "AND created_by IS NOT NULL "
        "AND adjudication->>'reviewer_id' <> created_by::text "
        "AND adjudication->>'reviewer_qualification_verified_by' <> created_by::text)",

    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_legal_proposition_validated_complete",
        "legal_proposition_versions",
        type_="check",
    )
    op.drop_constraint(
        "ck_legal_proposition_temporal_mapping_shapes",
        "legal_proposition_versions",
        type_="check",
    )
    op.create_check_constraint(
        "ck_legal_proposition_validated_complete",
        "legal_proposition_versions",
        "validation_state <> 'VALIDATED' OR "
        "(length(btrim(coalesce(proposition_text,''))) > 0 "
        "AND authority ? 'official_uri' AND authority->>'official_uri' IS NOT NULL "
        "AND authority ? 'source_sha256' AND length(coalesce(authority->>'source_sha256','')) = 64 "
        "AND dependency_mapping_status = 'RESOLVED' "
        "AND uncertainty_assessment_status = 'RESOLVED' "
        "AND contradiction_assessment_status = 'ASSESSED' "
        "AND adjudication->>'status' = 'APPROVED' "
        "AND length(coalesce(adjudication->>'reviewer_id','')) > 0 "
        "AND length(coalesce(adjudication->>'rationale','')) > 0 "
        "AND created_by IS NOT NULL "
        "AND adjudication->>'reviewer_id' <> created_by::text)",
    )
    op.drop_column("legal_proposition_versions", "event_date_mapping")
    op.drop_column("legal_proposition_versions", "temporal_versions")
