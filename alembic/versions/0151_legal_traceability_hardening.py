"""Harden the legal traceability evidence contract to production readiness.

Closes the code-review findings from PR 464 against migration 0129:

- effective intervals now require a start date whenever an end date is
  supplied, for provisions and amendments alike;
- the exact-locator constraint requires non-whitespace text, not just a
  non-null value;
- provisions may only ever be created ``UNRESOLVED``; any later status
  transition belongs to a separately governed workflow, not this table;
- the JSONB evidence columns must be arrays, matching the ORM/API shape
  consumed by traceability clients;
- amendment ``amended_text`` and ``amended_text_sha256`` are enforced as a
  pair;
- text digests are computed by the database (BEFORE INSERT triggers), so no
  write path can persist a digest unrelated to the recorded text;
- ``nlc_app_role`` retains exactly SELECT+INSERT (existing/default
  privileges, including TRUNCATE, are revoked first) and a statement-level
  BEFORE TRUNCATE guard blocks evidence erasure on both tables;
- each table gains a stable ``sequence_no`` identity chronology key and a
  content-derived unique ``idempotency_key_sha256`` so retried API requests
  replay instead of duplicating evidence.

Revision ID: 0151_legal_traceability_hardening
Revises: 0150_rescue_evaluation_lineage
"""
from alembic import op

revision = "0151_legal_traceability_hardening"
down_revision = "0150_rescue_evaluation_lineage"
branch_labels = None
depends_on = None

_TRACEABILITY_TABLES = ("legal_rule_provisions", "legal_provision_amendments")


def upgrade() -> None:
    # --- Interval contract: an end date requires a start date. -------------
    op.execute(
        "ALTER TABLE public.legal_rule_provisions "
        "DROP CONSTRAINT ck_legal_rule_provision_effective_interval"
    )
    op.execute(
        "ALTER TABLE public.legal_rule_provisions "
        "ADD CONSTRAINT ck_legal_rule_provision_effective_interval CHECK ("
        "effective_to IS NULL OR (effective_from IS NOT NULL "
        "AND effective_to > effective_from))"
    )
    op.execute(
        "ALTER TABLE public.legal_provision_amendments "
        "DROP CONSTRAINT ck_legal_provision_amendment_interval"
    )
    op.execute(
        "ALTER TABLE public.legal_provision_amendments "
        "ADD CONSTRAINT ck_legal_provision_amendment_interval CHECK ("
        "effective_to IS NULL OR (effective_from IS NOT NULL "
        "AND effective_to > effective_from))"
    )

    # --- Exact locators must contain non-whitespace text. ------------------
    op.execute(
        "ALTER TABLE public.legal_rule_provisions "
        "DROP CONSTRAINT ck_legal_rule_provision_exact_locator"
    )
    op.execute(
        "ALTER TABLE public.legal_rule_provisions "
        "ADD CONSTRAINT ck_legal_rule_provision_exact_locator CHECK ("
        "(section_number IS NOT NULL AND length(btrim(section_number)) > 0) "
        "OR (rule_number IS NOT NULL AND length(btrim(rule_number)) > 0) "
        "OR (schedule_name IS NOT NULL AND length(btrim(schedule_name)) > 0) "
        "OR (paragraph_number IS NOT NULL AND length(btrim(paragraph_number)) > 0))"
    )

    # --- Provisions are created UNRESOLVED only. A later status change is
    #     a separately governed workflow, never a row in this append-only
    #     evidence table.
    op.execute(
        "ALTER TABLE public.legal_rule_provisions "
        "DROP CONSTRAINT ck_legal_rule_provision_legal_status"
    )
    op.execute(
        "ALTER TABLE public.legal_rule_provisions "
        "ADD CONSTRAINT ck_legal_rule_provision_legal_status CHECK ("
        "legal_status = 'UNRESOLVED')"
    )

    # --- JSONB evidence columns must be arrays. ----------------------------
    op.execute(
        "ALTER TABLE public.legal_rule_provisions "
        "ADD CONSTRAINT ck_legal_rule_provision_applicability_jsonb_array "
        "CHECK (jsonb_typeof(applicability_conditions) = 'array')"
    )
    op.execute(
        "ALTER TABLE public.legal_rule_provisions "
        "ADD CONSTRAINT ck_legal_rule_provision_exceptions_jsonb_array "
        "CHECK (jsonb_typeof(exceptions) = 'array')"
    )
    op.execute(
        "ALTER TABLE public.legal_provision_amendments "
        "ADD CONSTRAINT ck_legal_provision_amendment_transitional_jsonb_array "
        "CHECK (jsonb_typeof(transitional_provisions) = 'array')"
    )
    op.execute(
        "ALTER TABLE public.legal_provision_amendments "
        "ADD CONSTRAINT ck_legal_provision_amendment_savings_jsonb_array "
        "CHECK (jsonb_typeof(savings_provisions) = 'array')"
    )

    # --- Amendment text and digest are supplied as a pair. -----------------
    op.execute(
        "ALTER TABLE public.legal_provision_amendments "
        "ADD CONSTRAINT ck_legal_provision_amendment_text_hash_pair "
        "CHECK ((amended_text IS NULL) = (amended_text_sha256 IS NULL))"
    )

    # --- Digests are computed by the database so legal evidence cannot be
    #     falsified by any write path, including direct SQL inserts.
    op.execute("""
        CREATE FUNCTION public.nlc_compute_legal_provision_text_hash()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            NEW.exact_text_sha256 :=
                encode(sha256(convert_to(NEW.exact_text, 'UTF8')), 'hex');
            RETURN NEW;
        END;
        $$
    """)
    op.execute(
        "REVOKE ALL ON FUNCTION public.nlc_compute_legal_provision_text_hash() "
        "FROM PUBLIC, nlc_app_role, nlc_ci_audit_role"
    )
    op.execute("""
        CREATE TRIGGER legal_rule_provisions_text_hash_guard
        BEFORE INSERT ON public.legal_rule_provisions
        FOR EACH ROW
        EXECUTE FUNCTION public.nlc_compute_legal_provision_text_hash()
    """)
    op.execute("""
        CREATE FUNCTION public.nlc_compute_legal_amendment_text_hash()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            NEW.amended_text_sha256 := CASE
                WHEN NEW.amended_text IS NULL THEN NULL
                ELSE encode(sha256(convert_to(NEW.amended_text, 'UTF8')), 'hex')
            END;
            RETURN NEW;
        END;
        $$
    """)
    op.execute(
        "REVOKE ALL ON FUNCTION public.nlc_compute_legal_amendment_text_hash() "
        "FROM PUBLIC, nlc_app_role, nlc_ci_audit_role"
    )
    op.execute("""
        CREATE TRIGGER legal_provision_amendments_text_hash_guard
        BEFORE INSERT ON public.legal_provision_amendments
        FOR EACH ROW
        EXECUTE FUNCTION public.nlc_compute_legal_amendment_text_hash()
    """)

    # --- Stable chronology keys and content-derived idempotency keys. ------
    op.execute(
        "ALTER TABLE public.legal_rule_provisions "
        "ADD COLUMN sequence_no bigint GENERATED ALWAYS AS IDENTITY"
    )
    op.execute(
        "ALTER TABLE public.legal_provision_amendments "
        "ADD COLUMN sequence_no bigint GENERATED ALWAYS AS IDENTITY"
    )
    op.execute(
        "ALTER TABLE public.legal_rule_provisions "
        "ADD COLUMN idempotency_key_sha256 varchar(64)"
    )
    op.execute(
        "ALTER TABLE public.legal_provision_amendments "
        "ADD COLUMN idempotency_key_sha256 varchar(64)"
    )
    op.create_index(
        "ix_legal_rule_provisions_sequence",
        "legal_rule_provisions", ["sequence_no"], unique=True,
    )
    op.create_index(
        "ix_legal_provision_amendments_sequence",
        "legal_provision_amendments", ["sequence_no"], unique=True,
    )
    op.create_index(
        "ix_legal_rule_provisions_idempotency",
        "legal_rule_provisions", ["idempotency_key_sha256"], unique=True,
    )
    op.create_index(
        "ix_legal_provision_amendments_idempotency",
        "legal_provision_amendments", ["idempotency_key_sha256"], unique=True,
    )

    # --- nlc_app_role keeps exactly SELECT+INSERT. Revoke first so no
    #     database-default TRUNCATE or other privilege survives, then grant
    #     the least-privilege set again.
    op.execute(
        "REVOKE ALL PRIVILEGES ON TABLE public.legal_rule_provisions, "
        "public.legal_provision_amendments "
        "FROM PUBLIC, nlc_app_role, nlc_ci_audit_role"
    )
    op.execute(
        "GRANT SELECT, INSERT ON TABLE public.legal_rule_provisions, "
        "public.legal_provision_amendments TO nlc_app_role"
    )

    # --- TRUNCATE cannot erase the append-only evidence ledger. ------------
    op.execute("""
        CREATE TRIGGER legal_rule_provisions_truncate_guard
        BEFORE TRUNCATE ON public.legal_rule_provisions
        FOR EACH STATEMENT
        EXECUTE FUNCTION public.nlc_reject_legal_traceability_mutation()
    """)
    op.execute("""
        CREATE TRIGGER legal_provision_amendments_truncate_guard
        BEFORE TRUNCATE ON public.legal_provision_amendments
        FOR EACH STATEMENT
        EXECUTE FUNCTION public.nlc_reject_legal_traceability_mutation()
    """)


def downgrade() -> None:
    raise RuntimeError(
        "0151 is forward-only: legal traceability evidence is append-only and "
        "its hardened production contract must not be rolled back."
    )
