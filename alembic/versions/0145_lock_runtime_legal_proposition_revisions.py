"""Serialize runtime legal evaluations against proposition revision inserts.

Revision ID: 0145_lock_runtime_legal_proposition_revisions
Revises: 0144_revoke_audit_role_rls_helpers
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0145_lock_runtime_legal_proposition_revisions"
down_revision = "0144_revoke_audit_role_rls_helpers"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Source authenticity is an independent persisted record. A proposition's
    # own JSON status or a matching byte hash cannot authenticate its issuer.
    op.create_table(
        "legal_source_authentications",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("source_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("legal_sources.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("artifact_sha256", sa.String(64), nullable=False),
        sa.Column("authentication_status", sa.String(32), nullable=False),
        sa.Column("authentication_method", sa.String(80), nullable=False),
        sa.Column("evidence_reference", sa.Text(), nullable=False),
        sa.Column("authenticated_by", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("authenticated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.CheckConstraint(
            "authentication_status IN ('VERIFIED_PRIMARY_SOURCE','AUTHENTICATED','REJECTED','REVOKED')",
            name="ck_legal_source_authentication_status",
        ),
        sa.CheckConstraint(
            "artifact_sha256 ~ '^[0-9a-fA-F]{64}    # Install the compatibility fence in THIS migration, atomically with the
    # shared-lock function, so there is no 0145/0146 rolling-deploy gap.
    op.execute("SET LOCAL lock_timeout = '30s'")
    op.execute("""
        LOCK TABLE public.compliance_evaluation_runs
        IN ACCESS EXCLUSIVE MODE
    """)
    op.execute("SET LOCAL lock_timeout = '0'")

    # Runtime evaluation takes shared transaction-scoped advisory locks for
    # every catalogue rule before reading the latest proposition revisions.
    # The append-only insert trigger takes the matching exclusive lock before
    # locking its predecessor row. Thus a new candidate revision cannot commit
    # between authorization loading and evaluation/rescue persistence.
    op.execute("""
        CREATE FUNCTION public.nlc_lock_runtime_legal_propositions()
        RETURNS void
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        SET row_security = off
        AS $function$
        DECLARE
            target record;
            previous_lock_timeout text;
        BEGIN
            -- Enforce a deadline inside the database function as well as in
            -- the Python caller. Direct callers and maintenance paths must
            -- not wait indefinitely for a revision writer.
            previous_lock_timeout := current_setting('lock_timeout');
            PERFORM set_config('lock_timeout', '5s', true);

            -- Global revision/evaluation barrier is acquired before per-rule
            -- locks by both readers and writers. This prevents a multi-rule
            -- INSERT from taking exclusive locks in a different order than
            -- the sorted shared-lock scan below.
            PERFORM pg_advisory_xact_lock_shared(918273645);
            FOR target IN
                SELECT rule_id
                  FROM public.legal_rules
                 ORDER BY rule_id
            LOOP
                PERFORM pg_advisory_xact_lock_shared(
                    hashtextextended(target.rule_id, 0)
                );
            END LOOP;
            -- This transaction-local marker is required by the database
            -- compatibility trigger on evaluation-run persistence. Old
            -- application binaries do not call this function and therefore
            -- cannot commit an evaluation built without the locked snapshot.
            PERFORM set_config(
                'app.nlc_legal_proposition_runtime', '0145', true
            );
            -- Restore the caller's setting after every required lock is held.
            PERFORM set_config('lock_timeout', previous_lock_timeout, true);
        END;
        $function$
    """)
    op.execute("""
        REVOKE ALL ON FUNCTION
            public.nlc_lock_runtime_legal_propositions() FROM PUBLIC
    """)
    op.execute("""
        GRANT EXECUTE ON FUNCTION
            public.nlc_lock_runtime_legal_propositions() TO nlc_app_role
    """)
    # An old application process never calls the new lock function. Reject its
    # immutable evaluation-run INSERT so the whole evaluation transaction
    # (including any preceding flag, score-history and company writes) rolls back.
    op.execute("""
        CREATE FUNCTION public.nlc_require_runtime_legal_proposition_snapshot()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        BEGIN
            IF current_setting(
                'app.nlc_legal_proposition_runtime', true
            ) IS DISTINCT FROM '0145' THEN
                RAISE EXCEPTION
                    'Evaluation persistence requires the locked legal-proposition runtime snapshot'
                    USING
                        ERRCODE = '55000',
                        HINT = 'Upgrade the application instance before running compliance evaluations.';
            END IF;
            RETURN NEW;
        END;
        $function$
    """)
    op.execute("""
        CREATE TRIGGER compliance_evaluation_runs_require_runtime_snapshot
        BEFORE INSERT ON public.compliance_evaluation_runs
        FOR EACH ROW
        EXECUTE FUNCTION public.nlc_require_runtime_legal_proposition_snapshot()
    """)
    # Reviewer qualifications can be revoked and new source records can alter
    # the loader's source join. Serialize those mutations against runtime
    # snapshots using the same global barrier, before row-level writes begin.
    op.execute("""
        CREATE FUNCTION public.nlc_serialize_legal_authority_mutation()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        BEGIN
            PERFORM pg_advisory_xact_lock(918273645);
            RETURN NULL;
        END;
        $function$
    """)
    op.execute("""
        CREATE TRIGGER legal_sources_runtime_authority_barrier
        BEFORE INSERT OR UPDATE OR DELETE ON public.legal_sources
        FOR EACH STATEMENT
        EXECUTE FUNCTION public.nlc_serialize_legal_authority_mutation()
    """)
    op.execute("""
        CREATE TRIGGER legal_reviewer_qualification_runtime_authority_barrier
        BEFORE INSERT OR UPDATE OR DELETE ON public.legal_reviewer_qualification_registry
        FOR EACH STATEMENT
        EXECUTE FUNCTION public.nlc_serialize_legal_authority_mutation()
    """)
    op.execute("""
        CREATE TRIGGER legal_source_authentications_runtime_authority_barrier
        BEFORE INSERT ON public.legal_source_authentications
        FOR EACH STATEMENT
        EXECUTE FUNCTION public.nlc_serialize_legal_authority_mutation()
    """)
    op.execute("""
        CREATE OR REPLACE FUNCTION public.nlc_validate_legal_proposition_lineage()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        DECLARE
            parent_rule_id text;
            parent_revision integer;
        BEGIN
            -- Take the same global barrier before any per-rule lock. Runtime
            -- evaluations hold its shared form while acquiring sorted locks;
            -- revision writers hold its exclusive form for the transaction.
            PERFORM pg_advisory_xact_lock(918273645);
            PERFORM pg_advisory_xact_lock(
                hashtextextended(NEW.rule_id, 0)
            );

            IF NEW.revision = 1 THEN
                IF NEW.supersedes_id IS NOT NULL THEN
                    RAISE EXCEPTION 'Initial proposition revision cannot supersede another row';
                END IF;
            ELSE
                IF NEW.supersedes_id IS NULL THEN
                    RAISE EXCEPTION 'Every later proposition revision must supersede its immediate predecessor';
                END IF;
                SELECT rule_id, revision
                  INTO parent_rule_id, parent_revision
                  FROM public.legal_proposition_versions
                 WHERE id = NEW.supersedes_id
                 FOR UPDATE;
                IF NOT FOUND
                   OR parent_rule_id IS DISTINCT FROM NEW.rule_id
                   OR parent_revision IS DISTINCT FROM NEW.revision - 1 THEN
                    RAISE EXCEPTION 'Proposition revision must supersede the immediately preceding revision of the same rule';
                END IF;
            END IF;
            RETURN NEW;
        END;
        $function$
    """)


def downgrade() -> None:
    op.execute("""
        DROP TRIGGER IF EXISTS legal_source_authentications_runtime_authority_barrier
        ON public.legal_source_authentications
    """)
    op.execute("""
        DROP TRIGGER IF EXISTS legal_source_authentications_append_only
        ON public.legal_source_authentications
    """)
    op.execute("""
        DROP FUNCTION IF EXISTS public.nlc_prevent_legal_source_authentication_mutation()
    """)
    op.drop_index(
        "ix_legal_source_authentication_source_hash_created",
        table_name="legal_source_authentications",
    )
    op.drop_table("legal_source_authentications")
    op.execute("""
        DROP TRIGGER IF EXISTS
            compliance_evaluation_runs_require_runtime_snapshot
        ON public.compliance_evaluation_runs
    """)
    op.execute("""
        DROP FUNCTION IF EXISTS
            public.nlc_require_runtime_legal_proposition_snapshot()
    """)
    # Restore the original lineage guard; no proposition rows are modified.
    op.execute("""
        DROP TRIGGER IF EXISTS legal_reviewer_qualification_runtime_authority_barrier
        ON public.legal_reviewer_qualification_registry
    """)
    op.execute("""
        DROP TRIGGER IF EXISTS legal_sources_runtime_authority_barrier
        ON public.legal_sources
    """)
    op.execute("""
        DROP FUNCTION IF EXISTS public.nlc_serialize_legal_authority_mutation()
    """)
    op.execute("""
        CREATE OR REPLACE FUNCTION public.nlc_validate_legal_proposition_lineage()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        DECLARE
            parent_rule_id text;
            parent_revision integer;
        BEGIN
            IF NEW.revision = 1 THEN
                IF NEW.supersedes_id IS NOT NULL THEN
                    RAISE EXCEPTION 'Initial proposition revision cannot supersede another row';
                END IF;
            ELSE
                IF NEW.supersedes_id IS NULL THEN
                    RAISE EXCEPTION 'Every later proposition revision must supersede its immediate predecessor';
                END IF;
                SELECT rule_id, revision
                  INTO parent_rule_id, parent_revision
                  FROM public.legal_proposition_versions
                 WHERE id = NEW.supersedes_id
                 FOR UPDATE;
                IF NOT FOUND
                   OR parent_rule_id IS DISTINCT FROM NEW.rule_id
                   OR parent_revision IS DISTINCT FROM NEW.revision - 1 THEN
                    RAISE EXCEPTION 'Proposition revision must supersede the immediately preceding revision of the same rule';
                END IF;
            END IF;
            RETURN NEW;
        END;
        $function$
    """)
    op.execute("""
        REVOKE ALL ON FUNCTION
            public.nlc_lock_runtime_legal_propositions() FROM nlc_app_role
    """)
    op.execute("""
        DROP FUNCTION IF EXISTS public.nlc_lock_runtime_legal_propositions()
    """)
",
            name="ck_legal_source_authentication_sha256",
        ),
    )
    op.create_index(
        "ix_legal_source_authentication_source_hash_created",
        "legal_source_authentications",
        ["source_id", "artifact_sha256", "created_at"],
    )
    op.execute("ALTER TABLE public.legal_source_authentications ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.legal_source_authentications FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY legal_source_authentication_staff_read
        ON public.legal_source_authentications FOR SELECT
        USING (public.nlc_current_user_is_staff())
    """)
    op.execute("""
        CREATE POLICY legal_source_authentication_staff_insert
        ON public.legal_source_authentications FOR INSERT
        WITH CHECK (
            public.nlc_current_user_is_staff()
            AND authenticated_by = public.nlc_current_user_id()
        )
    """)
    op.execute("REVOKE ALL PRIVILEGES ON TABLE public.legal_source_authentications FROM PUBLIC")
    op.execute("REVOKE ALL PRIVILEGES ON TABLE public.legal_source_authentications FROM nlc_app_role")
    op.execute("GRANT SELECT, INSERT ON TABLE public.legal_source_authentications TO nlc_app_role")
    op.execute("""
        CREATE FUNCTION public.nlc_prevent_legal_source_authentication_mutation()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        BEGIN
            RAISE EXCEPTION 'Legal source authentication records are append-only';
        END;
        $function$
    """)
    op.execute("""
        CREATE TRIGGER legal_source_authentications_append_only
        BEFORE UPDATE OR DELETE ON public.legal_source_authentications
        FOR EACH ROW
        EXECUTE FUNCTION public.nlc_prevent_legal_source_authentication_mutation()
    """)
    # Alembic runs each revision in its own transaction in this repository.
    # Install the compatibility fence in THIS migration, atomically with the
    # shared-lock function, so there is no 0145/0146 rolling-deploy gap.
    op.execute("SET LOCAL lock_timeout = '30s'")
    op.execute("""
        LOCK TABLE public.compliance_evaluation_runs
        IN ACCESS EXCLUSIVE MODE
    """)
    op.execute("SET LOCAL lock_timeout = '0'")

    # Runtime evaluation takes shared transaction-scoped advisory locks for
    # every catalogue rule before reading the latest proposition revisions.
    # The append-only insert trigger takes the matching exclusive lock before
    # locking its predecessor row. Thus a new candidate revision cannot commit
    # between authorization loading and evaluation/rescue persistence.
    op.execute("""
        CREATE FUNCTION public.nlc_lock_runtime_legal_propositions()
        RETURNS void
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        SET row_security = off
        AS $function$
        DECLARE
            target record;
            previous_lock_timeout text;
        BEGIN
            -- Enforce a deadline inside the database function as well as in
            -- the Python caller. Direct callers and maintenance paths must
            -- not wait indefinitely for a revision writer.
            previous_lock_timeout := current_setting('lock_timeout');
            PERFORM set_config('lock_timeout', '5s', true);

            -- Global revision/evaluation barrier is acquired before per-rule
            -- locks by both readers and writers. This prevents a multi-rule
            -- INSERT from taking exclusive locks in a different order than
            -- the sorted shared-lock scan below.
            PERFORM pg_advisory_xact_lock_shared(918273645);
            FOR target IN
                SELECT rule_id
                  FROM public.legal_rules
                 ORDER BY rule_id
            LOOP
                PERFORM pg_advisory_xact_lock_shared(
                    hashtextextended(target.rule_id, 0)
                );
            END LOOP;
            -- This transaction-local marker is required by the database
            -- compatibility trigger on evaluation-run persistence. Old
            -- application binaries do not call this function and therefore
            -- cannot commit an evaluation built without the locked snapshot.
            PERFORM set_config(
                'app.nlc_legal_proposition_runtime', '0145', true
            );
            -- Restore the caller's setting after every required lock is held.
            PERFORM set_config('lock_timeout', previous_lock_timeout, true);
        END;
        $function$
    """)
    op.execute("""
        REVOKE ALL ON FUNCTION
            public.nlc_lock_runtime_legal_propositions() FROM PUBLIC
    """)
    op.execute("""
        GRANT EXECUTE ON FUNCTION
            public.nlc_lock_runtime_legal_propositions() TO nlc_app_role
    """)
    # An old application process never calls the new lock function. Reject its
    # immutable evaluation-run INSERT so the whole evaluation transaction
    # (including any preceding flag, score-history and company writes) rolls back.
    op.execute("""
        CREATE FUNCTION public.nlc_require_runtime_legal_proposition_snapshot()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        BEGIN
            IF current_setting(
                'app.nlc_legal_proposition_runtime', true
            ) IS DISTINCT FROM '0145' THEN
                RAISE EXCEPTION
                    'Evaluation persistence requires the locked legal-proposition runtime snapshot'
                    USING
                        ERRCODE = '55000',
                        HINT = 'Upgrade the application instance before running compliance evaluations.';
            END IF;
            RETURN NEW;
        END;
        $function$
    """)
    op.execute("""
        CREATE TRIGGER compliance_evaluation_runs_require_runtime_snapshot
        BEFORE INSERT ON public.compliance_evaluation_runs
        FOR EACH ROW
        EXECUTE FUNCTION public.nlc_require_runtime_legal_proposition_snapshot()
    """)
    # Reviewer qualifications can be revoked and new source records can alter
    # the loader's source join. Serialize those mutations against runtime
    # snapshots using the same global barrier, before row-level writes begin.
    op.execute("""
        CREATE FUNCTION public.nlc_serialize_legal_authority_mutation()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        BEGIN
            PERFORM pg_advisory_xact_lock(918273645);
            RETURN NULL;
        END;
        $function$
    """)
    op.execute("""
        CREATE TRIGGER legal_sources_runtime_authority_barrier
        BEFORE INSERT OR UPDATE OR DELETE ON public.legal_sources
        FOR EACH STATEMENT
        EXECUTE FUNCTION public.nlc_serialize_legal_authority_mutation()
    """)
    op.execute("""
        CREATE TRIGGER legal_reviewer_qualification_runtime_authority_barrier
        BEFORE INSERT OR UPDATE OR DELETE ON public.legal_reviewer_qualification_registry
        FOR EACH STATEMENT
        EXECUTE FUNCTION public.nlc_serialize_legal_authority_mutation()
    """)
    op.execute("""
        CREATE OR REPLACE FUNCTION public.nlc_validate_legal_proposition_lineage()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        DECLARE
            parent_rule_id text;
            parent_revision integer;
        BEGIN
            -- Take the same global barrier before any per-rule lock. Runtime
            -- evaluations hold its shared form while acquiring sorted locks;
            -- revision writers hold its exclusive form for the transaction.
            PERFORM pg_advisory_xact_lock(918273645);
            PERFORM pg_advisory_xact_lock(
                hashtextextended(NEW.rule_id, 0)
            );

            IF NEW.revision = 1 THEN
                IF NEW.supersedes_id IS NOT NULL THEN
                    RAISE EXCEPTION 'Initial proposition revision cannot supersede another row';
                END IF;
            ELSE
                IF NEW.supersedes_id IS NULL THEN
                    RAISE EXCEPTION 'Every later proposition revision must supersede its immediate predecessor';
                END IF;
                SELECT rule_id, revision
                  INTO parent_rule_id, parent_revision
                  FROM public.legal_proposition_versions
                 WHERE id = NEW.supersedes_id
                 FOR UPDATE;
                IF NOT FOUND
                   OR parent_rule_id IS DISTINCT FROM NEW.rule_id
                   OR parent_revision IS DISTINCT FROM NEW.revision - 1 THEN
                    RAISE EXCEPTION 'Proposition revision must supersede the immediately preceding revision of the same rule';
                END IF;
            END IF;
            RETURN NEW;
        END;
        $function$
    """)


def downgrade() -> None:
    op.execute("""
        DROP TRIGGER IF EXISTS
            compliance_evaluation_runs_require_runtime_snapshot
        ON public.compliance_evaluation_runs
    """)
    op.execute("""
        DROP FUNCTION IF EXISTS
            public.nlc_require_runtime_legal_proposition_snapshot()
    """)
    # Restore the original lineage guard; no proposition rows are modified.
    op.execute("""
        DROP TRIGGER IF EXISTS legal_reviewer_qualification_runtime_authority_barrier
        ON public.legal_reviewer_qualification_registry
    """)
    op.execute("""
        DROP TRIGGER IF EXISTS legal_sources_runtime_authority_barrier
        ON public.legal_sources
    """)
    op.execute("""
        DROP FUNCTION IF EXISTS public.nlc_serialize_legal_authority_mutation()
    """)
    op.execute("""
        CREATE OR REPLACE FUNCTION public.nlc_validate_legal_proposition_lineage()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        DECLARE
            parent_rule_id text;
            parent_revision integer;
        BEGIN
            IF NEW.revision = 1 THEN
                IF NEW.supersedes_id IS NOT NULL THEN
                    RAISE EXCEPTION 'Initial proposition revision cannot supersede another row';
                END IF;
            ELSE
                IF NEW.supersedes_id IS NULL THEN
                    RAISE EXCEPTION 'Every later proposition revision must supersede its immediate predecessor';
                END IF;
                SELECT rule_id, revision
                  INTO parent_rule_id, parent_revision
                  FROM public.legal_proposition_versions
                 WHERE id = NEW.supersedes_id
                 FOR UPDATE;
                IF NOT FOUND
                   OR parent_rule_id IS DISTINCT FROM NEW.rule_id
                   OR parent_revision IS DISTINCT FROM NEW.revision - 1 THEN
                    RAISE EXCEPTION 'Proposition revision must supersede the immediately preceding revision of the same rule';
                END IF;
            END IF;
            RETURN NEW;
        END;
        $function$
    """)
    op.execute("""
        REVOKE ALL ON FUNCTION
            public.nlc_lock_runtime_legal_propositions() FROM nlc_app_role
    """)
    op.execute("""
        DROP FUNCTION IF EXISTS public.nlc_lock_runtime_legal_propositions()
    """)
",
            name="ck_legal_source_authentication_sha256",
        ),
    )
    op.create_index(
        "ix_legal_source_authentication_source_hash_created",
        "legal_source_authentications",
        ["source_id", "artifact_sha256", "created_at"],
    )
    op.execute("ALTER TABLE public.legal_source_authentications ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.legal_source_authentications FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY legal_source_authentication_staff_read
        ON public.legal_source_authentications FOR SELECT
        USING (public.nlc_current_user_is_staff())
    """)
    op.execute("""
        CREATE POLICY legal_source_authentication_staff_insert
        ON public.legal_source_authentications FOR INSERT
        WITH CHECK (
            public.nlc_current_user_is_staff()
            AND authenticated_by = public.nlc_current_user_id()
        )
    """)
    op.execute("REVOKE ALL PRIVILEGES ON TABLE public.legal_source_authentications FROM PUBLIC")
    op.execute("REVOKE ALL PRIVILEGES ON TABLE public.legal_source_authentications FROM nlc_app_role")
    op.execute("GRANT SELECT, INSERT ON TABLE public.legal_source_authentications TO nlc_app_role")
    op.execute("""
        CREATE FUNCTION public.nlc_prevent_legal_source_authentication_mutation()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        BEGIN
            RAISE EXCEPTION 'Legal source authentication records are append-only';
        END;
        $function$
    """)
    op.execute("""
        CREATE TRIGGER legal_source_authentications_append_only
        BEFORE UPDATE OR DELETE ON public.legal_source_authentications
        FOR EACH ROW
        EXECUTE FUNCTION public.nlc_prevent_legal_source_authentication_mutation()
    """)

    # Alembic runs each revision in its own transaction in this repository.
    # Install the compatibility fence in THIS migration, atomically with the
    # shared-lock function, so there is no 0145/0146 rolling-deploy gap.
    op.execute("SET LOCAL lock_timeout = '30s'")
    op.execute("""
        LOCK TABLE public.compliance_evaluation_runs
        IN ACCESS EXCLUSIVE MODE
    """)
    op.execute("SET LOCAL lock_timeout = '0'")

    # Runtime evaluation takes shared transaction-scoped advisory locks for
    # every catalogue rule before reading the latest proposition revisions.
    # The append-only insert trigger takes the matching exclusive lock before
    # locking its predecessor row. Thus a new candidate revision cannot commit
    # between authorization loading and evaluation/rescue persistence.
    op.execute("""
        CREATE FUNCTION public.nlc_lock_runtime_legal_propositions()
        RETURNS void
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        SET row_security = off
        AS $function$
        DECLARE
            target record;
            previous_lock_timeout text;
        BEGIN
            -- Enforce a deadline inside the database function as well as in
            -- the Python caller. Direct callers and maintenance paths must
            -- not wait indefinitely for a revision writer.
            previous_lock_timeout := current_setting('lock_timeout');
            PERFORM set_config('lock_timeout', '5s', true);

            -- Global revision/evaluation barrier is acquired before per-rule
            -- locks by both readers and writers. This prevents a multi-rule
            -- INSERT from taking exclusive locks in a different order than
            -- the sorted shared-lock scan below.
            PERFORM pg_advisory_xact_lock_shared(918273645);
            FOR target IN
                SELECT rule_id
                  FROM public.legal_rules
                 ORDER BY rule_id
            LOOP
                PERFORM pg_advisory_xact_lock_shared(
                    hashtextextended(target.rule_id, 0)
                );
            END LOOP;
            -- This transaction-local marker is required by the database
            -- compatibility trigger on evaluation-run persistence. Old
            -- application binaries do not call this function and therefore
            -- cannot commit an evaluation built without the locked snapshot.
            PERFORM set_config(
                'app.nlc_legal_proposition_runtime', '0145', true
            );
            -- Restore the caller's setting after every required lock is held.
            PERFORM set_config('lock_timeout', previous_lock_timeout, true);
        END;
        $function$
    """)
    op.execute("""
        REVOKE ALL ON FUNCTION
            public.nlc_lock_runtime_legal_propositions() FROM PUBLIC
    """)
    op.execute("""
        GRANT EXECUTE ON FUNCTION
            public.nlc_lock_runtime_legal_propositions() TO nlc_app_role
    """)
    # An old application process never calls the new lock function. Reject its
    # immutable evaluation-run INSERT so the whole evaluation transaction
    # (including any preceding flag, score-history and company writes) rolls back.
    op.execute("""
        CREATE FUNCTION public.nlc_require_runtime_legal_proposition_snapshot()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        BEGIN
            IF current_setting(
                'app.nlc_legal_proposition_runtime', true
            ) IS DISTINCT FROM '0145' THEN
                RAISE EXCEPTION
                    'Evaluation persistence requires the locked legal-proposition runtime snapshot'
                    USING
                        ERRCODE = '55000',
                        HINT = 'Upgrade the application instance before running compliance evaluations.';
            END IF;
            RETURN NEW;
        END;
        $function$
    """)
    op.execute("""
        CREATE TRIGGER compliance_evaluation_runs_require_runtime_snapshot
        BEFORE INSERT ON public.compliance_evaluation_runs
        FOR EACH ROW
        EXECUTE FUNCTION public.nlc_require_runtime_legal_proposition_snapshot()
    """)
    # Reviewer qualifications can be revoked and new source records can alter
    # the loader's source join. Serialize those mutations against runtime
    # snapshots using the same global barrier, before row-level writes begin.
    op.execute("""
        CREATE FUNCTION public.nlc_serialize_legal_authority_mutation()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        BEGIN
            PERFORM pg_advisory_xact_lock(918273645);
            RETURN NULL;
        END;
        $function$
    """)
    op.execute("""
        CREATE TRIGGER legal_sources_runtime_authority_barrier
        BEFORE INSERT OR UPDATE OR DELETE ON public.legal_sources
        FOR EACH STATEMENT
        EXECUTE FUNCTION public.nlc_serialize_legal_authority_mutation()
    """)
    op.execute("""
        CREATE TRIGGER legal_reviewer_qualification_runtime_authority_barrier
        BEFORE INSERT OR UPDATE OR DELETE ON public.legal_reviewer_qualification_registry
        FOR EACH STATEMENT
        EXECUTE FUNCTION public.nlc_serialize_legal_authority_mutation()
    """)
    op.execute("""
        CREATE TRIGGER legal_source_authentications_runtime_authority_barrier
        BEFORE INSERT ON public.legal_source_authentications
        FOR EACH STATEMENT
        EXECUTE FUNCTION public.nlc_serialize_legal_authority_mutation()
    """)
    op.execute("""
        CREATE OR REPLACE FUNCTION public.nlc_validate_legal_proposition_lineage()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        DECLARE
            parent_rule_id text;
            parent_revision integer;
        BEGIN
            -- Take the same global barrier before any per-rule lock. Runtime
            -- evaluations hold its shared form while acquiring sorted locks;
            -- revision writers hold its exclusive form for the transaction.
            PERFORM pg_advisory_xact_lock(918273645);
            PERFORM pg_advisory_xact_lock(
                hashtextextended(NEW.rule_id, 0)
            );

            IF NEW.revision = 1 THEN
                IF NEW.supersedes_id IS NOT NULL THEN
                    RAISE EXCEPTION 'Initial proposition revision cannot supersede another row';
                END IF;
            ELSE
                IF NEW.supersedes_id IS NULL THEN
                    RAISE EXCEPTION 'Every later proposition revision must supersede its immediate predecessor';
                END IF;
                SELECT rule_id, revision
                  INTO parent_rule_id, parent_revision
                  FROM public.legal_proposition_versions
                 WHERE id = NEW.supersedes_id
                 FOR UPDATE;
                IF NOT FOUND
                   OR parent_rule_id IS DISTINCT FROM NEW.rule_id
                   OR parent_revision IS DISTINCT FROM NEW.revision - 1 THEN
                    RAISE EXCEPTION 'Proposition revision must supersede the immediately preceding revision of the same rule';
                END IF;
            END IF;
            RETURN NEW;
        END;
        $function$
    """)


def downgrade() -> None:
    op.execute("""
        DROP TRIGGER IF EXISTS legal_source_authentications_runtime_authority_barrier
        ON public.legal_source_authentications
    """)
    op.execute("""
        DROP TRIGGER IF EXISTS legal_source_authentications_append_only
        ON public.legal_source_authentications
    """)
    op.execute("""
        DROP FUNCTION IF EXISTS public.nlc_prevent_legal_source_authentication_mutation()
    """)
    op.drop_index(
        "ix_legal_source_authentication_source_hash_created",
        table_name="legal_source_authentications",
    )
    op.drop_table("legal_source_authentications")
    op.execute("""
        DROP TRIGGER IF EXISTS
            compliance_evaluation_runs_require_runtime_snapshot
        ON public.compliance_evaluation_runs
    """)
    op.execute("""
        DROP FUNCTION IF EXISTS
            public.nlc_require_runtime_legal_proposition_snapshot()
    """)
    # Restore the original lineage guard; no proposition rows are modified.
    op.execute("""
        DROP TRIGGER IF EXISTS legal_reviewer_qualification_runtime_authority_barrier
        ON public.legal_reviewer_qualification_registry
    """)
    op.execute("""
        DROP TRIGGER IF EXISTS legal_sources_runtime_authority_barrier
        ON public.legal_sources
    """)
    op.execute("""
        DROP FUNCTION IF EXISTS public.nlc_serialize_legal_authority_mutation()
    """)
    op.execute("""
        CREATE OR REPLACE FUNCTION public.nlc_validate_legal_proposition_lineage()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        DECLARE
            parent_rule_id text;
            parent_revision integer;
        BEGIN
            IF NEW.revision = 1 THEN
                IF NEW.supersedes_id IS NOT NULL THEN
                    RAISE EXCEPTION 'Initial proposition revision cannot supersede another row';
                END IF;
            ELSE
                IF NEW.supersedes_id IS NULL THEN
                    RAISE EXCEPTION 'Every later proposition revision must supersede its immediate predecessor';
                END IF;
                SELECT rule_id, revision
                  INTO parent_rule_id, parent_revision
                  FROM public.legal_proposition_versions
                 WHERE id = NEW.supersedes_id
                 FOR UPDATE;
                IF NOT FOUND
                   OR parent_rule_id IS DISTINCT FROM NEW.rule_id
                   OR parent_revision IS DISTINCT FROM NEW.revision - 1 THEN
                    RAISE EXCEPTION 'Proposition revision must supersede the immediately preceding revision of the same rule';
                END IF;
            END IF;
            RETURN NEW;
        END;
        $function$
    """)
    op.execute("""
        REVOKE ALL ON FUNCTION
            public.nlc_lock_runtime_legal_propositions() FROM nlc_app_role
    """)
    op.execute("""
        DROP FUNCTION IF EXISTS public.nlc_lock_runtime_legal_propositions()
    """)
",
            name="ck_legal_source_authentication_sha256",
        ),
    )
    op.create_index(
        "ix_legal_source_authentication_source_hash_created",
        "legal_source_authentications",
        ["source_id", "artifact_sha256", "created_at"],
    )
    op.execute("ALTER TABLE public.legal_source_authentications ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.legal_source_authentications FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY legal_source_authentication_staff_read
        ON public.legal_source_authentications FOR SELECT
        USING (public.nlc_current_user_is_staff())
    """)
    op.execute("""
        CREATE POLICY legal_source_authentication_staff_insert
        ON public.legal_source_authentications FOR INSERT
        WITH CHECK (
            public.nlc_current_user_is_staff()
            AND authenticated_by = public.nlc_current_user_id()
        )
    """)
    op.execute("REVOKE ALL PRIVILEGES ON TABLE public.legal_source_authentications FROM PUBLIC")
    op.execute("REVOKE ALL PRIVILEGES ON TABLE public.legal_source_authentications FROM nlc_app_role")
    op.execute("GRANT SELECT, INSERT ON TABLE public.legal_source_authentications TO nlc_app_role")
    op.execute("""
        CREATE FUNCTION public.nlc_prevent_legal_source_authentication_mutation()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        BEGIN
            RAISE EXCEPTION 'Legal source authentication records are append-only';
        END;
        $function$
    """)
    op.execute("""
        CREATE TRIGGER legal_source_authentications_append_only
        BEFORE UPDATE OR DELETE ON public.legal_source_authentications
        FOR EACH ROW
        EXECUTE FUNCTION public.nlc_prevent_legal_source_authentication_mutation()
    """)
    # Alembic runs each revision in its own transaction in this repository.
    # Install the compatibility fence in THIS migration, atomically with the
    # shared-lock function, so there is no 0145/0146 rolling-deploy gap.
    op.execute("SET LOCAL lock_timeout = '30s'")
    op.execute("""
        LOCK TABLE public.compliance_evaluation_runs
        IN ACCESS EXCLUSIVE MODE
    """)
    op.execute("SET LOCAL lock_timeout = '0'")

    # Runtime evaluation takes shared transaction-scoped advisory locks for
    # every catalogue rule before reading the latest proposition revisions.
    # The append-only insert trigger takes the matching exclusive lock before
    # locking its predecessor row. Thus a new candidate revision cannot commit
    # between authorization loading and evaluation/rescue persistence.
    op.execute("""
        CREATE FUNCTION public.nlc_lock_runtime_legal_propositions()
        RETURNS void
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        SET row_security = off
        AS $function$
        DECLARE
            target record;
            previous_lock_timeout text;
        BEGIN
            -- Enforce a deadline inside the database function as well as in
            -- the Python caller. Direct callers and maintenance paths must
            -- not wait indefinitely for a revision writer.
            previous_lock_timeout := current_setting('lock_timeout');
            PERFORM set_config('lock_timeout', '5s', true);

            -- Global revision/evaluation barrier is acquired before per-rule
            -- locks by both readers and writers. This prevents a multi-rule
            -- INSERT from taking exclusive locks in a different order than
            -- the sorted shared-lock scan below.
            PERFORM pg_advisory_xact_lock_shared(918273645);
            FOR target IN
                SELECT rule_id
                  FROM public.legal_rules
                 ORDER BY rule_id
            LOOP
                PERFORM pg_advisory_xact_lock_shared(
                    hashtextextended(target.rule_id, 0)
                );
            END LOOP;
            -- This transaction-local marker is required by the database
            -- compatibility trigger on evaluation-run persistence. Old
            -- application binaries do not call this function and therefore
            -- cannot commit an evaluation built without the locked snapshot.
            PERFORM set_config(
                'app.nlc_legal_proposition_runtime', '0145', true
            );
            -- Restore the caller's setting after every required lock is held.
            PERFORM set_config('lock_timeout', previous_lock_timeout, true);
        END;
        $function$
    """)
    op.execute("""
        REVOKE ALL ON FUNCTION
            public.nlc_lock_runtime_legal_propositions() FROM PUBLIC
    """)
    op.execute("""
        GRANT EXECUTE ON FUNCTION
            public.nlc_lock_runtime_legal_propositions() TO nlc_app_role
    """)
    # An old application process never calls the new lock function. Reject its
    # immutable evaluation-run INSERT so the whole evaluation transaction
    # (including any preceding flag, score-history and company writes) rolls back.
    op.execute("""
        CREATE FUNCTION public.nlc_require_runtime_legal_proposition_snapshot()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        BEGIN
            IF current_setting(
                'app.nlc_legal_proposition_runtime', true
            ) IS DISTINCT FROM '0145' THEN
                RAISE EXCEPTION
                    'Evaluation persistence requires the locked legal-proposition runtime snapshot'
                    USING
                        ERRCODE = '55000',
                        HINT = 'Upgrade the application instance before running compliance evaluations.';
            END IF;
            RETURN NEW;
        END;
        $function$
    """)
    op.execute("""
        CREATE TRIGGER compliance_evaluation_runs_require_runtime_snapshot
        BEFORE INSERT ON public.compliance_evaluation_runs
        FOR EACH ROW
        EXECUTE FUNCTION public.nlc_require_runtime_legal_proposition_snapshot()
    """)
    # Reviewer qualifications can be revoked and new source records can alter
    # the loader's source join. Serialize those mutations against runtime
    # snapshots using the same global barrier, before row-level writes begin.
    op.execute("""
        CREATE FUNCTION public.nlc_serialize_legal_authority_mutation()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        BEGIN
            PERFORM pg_advisory_xact_lock(918273645);
            RETURN NULL;
        END;
        $function$
    """)
    op.execute("""
        CREATE TRIGGER legal_sources_runtime_authority_barrier
        BEFORE INSERT OR UPDATE OR DELETE ON public.legal_sources
        FOR EACH STATEMENT
        EXECUTE FUNCTION public.nlc_serialize_legal_authority_mutation()
    """)
    op.execute("""
        CREATE TRIGGER legal_reviewer_qualification_runtime_authority_barrier
        BEFORE INSERT OR UPDATE OR DELETE ON public.legal_reviewer_qualification_registry
        FOR EACH STATEMENT
        EXECUTE FUNCTION public.nlc_serialize_legal_authority_mutation()
    """)
    op.execute("""
        CREATE OR REPLACE FUNCTION public.nlc_validate_legal_proposition_lineage()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        DECLARE
            parent_rule_id text;
            parent_revision integer;
        BEGIN
            -- Take the same global barrier before any per-rule lock. Runtime
            -- evaluations hold its shared form while acquiring sorted locks;
            -- revision writers hold its exclusive form for the transaction.
            PERFORM pg_advisory_xact_lock(918273645);
            PERFORM pg_advisory_xact_lock(
                hashtextextended(NEW.rule_id, 0)
            );

            IF NEW.revision = 1 THEN
                IF NEW.supersedes_id IS NOT NULL THEN
                    RAISE EXCEPTION 'Initial proposition revision cannot supersede another row';
                END IF;
            ELSE
                IF NEW.supersedes_id IS NULL THEN
                    RAISE EXCEPTION 'Every later proposition revision must supersede its immediate predecessor';
                END IF;
                SELECT rule_id, revision
                  INTO parent_rule_id, parent_revision
                  FROM public.legal_proposition_versions
                 WHERE id = NEW.supersedes_id
                 FOR UPDATE;
                IF NOT FOUND
                   OR parent_rule_id IS DISTINCT FROM NEW.rule_id
                   OR parent_revision IS DISTINCT FROM NEW.revision - 1 THEN
                    RAISE EXCEPTION 'Proposition revision must supersede the immediately preceding revision of the same rule';
                END IF;
            END IF;
            RETURN NEW;
        END;
        $function$
    """)


def downgrade() -> None:
    op.execute("""
        DROP TRIGGER IF EXISTS
            compliance_evaluation_runs_require_runtime_snapshot
        ON public.compliance_evaluation_runs
    """)
    op.execute("""
        DROP FUNCTION IF EXISTS
            public.nlc_require_runtime_legal_proposition_snapshot()
    """)
    # Restore the original lineage guard; no proposition rows are modified.
    op.execute("""
        DROP TRIGGER IF EXISTS legal_reviewer_qualification_runtime_authority_barrier
        ON public.legal_reviewer_qualification_registry
    """)
    op.execute("""
        DROP TRIGGER IF EXISTS legal_sources_runtime_authority_barrier
        ON public.legal_sources
    """)
    op.execute("""
        DROP FUNCTION IF EXISTS public.nlc_serialize_legal_authority_mutation()
    """)
    op.execute("""
        CREATE OR REPLACE FUNCTION public.nlc_validate_legal_proposition_lineage()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        DECLARE
            parent_rule_id text;
            parent_revision integer;
        BEGIN
            IF NEW.revision = 1 THEN
                IF NEW.supersedes_id IS NOT NULL THEN
                    RAISE EXCEPTION 'Initial proposition revision cannot supersede another row';
                END IF;
            ELSE
                IF NEW.supersedes_id IS NULL THEN
                    RAISE EXCEPTION 'Every later proposition revision must supersede its immediate predecessor';
                END IF;
                SELECT rule_id, revision
                  INTO parent_rule_id, parent_revision
                  FROM public.legal_proposition_versions
                 WHERE id = NEW.supersedes_id
                 FOR UPDATE;
                IF NOT FOUND
                   OR parent_rule_id IS DISTINCT FROM NEW.rule_id
                   OR parent_revision IS DISTINCT FROM NEW.revision - 1 THEN
                    RAISE EXCEPTION 'Proposition revision must supersede the immediately preceding revision of the same rule';
                END IF;
            END IF;
            RETURN NEW;
        END;
        $function$
    """)
    op.execute("""
        REVOKE ALL ON FUNCTION
            public.nlc_lock_runtime_legal_propositions() FROM nlc_app_role
    """)
    op.execute("""
        DROP FUNCTION IF EXISTS public.nlc_lock_runtime_legal_propositions()
    """)
