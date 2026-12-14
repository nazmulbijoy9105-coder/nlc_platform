"""Serialize runtime legal evaluations against proposition revision inserts.

Revision ID: 0145_lock_runtime_legal_proposition_revisions
Revises: 0144_revoke_audit_role_rls_helpers
"""
from alembic import op

revision = "0145_lock_runtime_legal_proposition_revisions"
down_revision = "0144_revoke_audit_role_rls_helpers"
branch_labels = None
depends_on = None


def upgrade() -> None:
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
        BEGIN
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
                'app.nlc_legal_proposition_runtime', '0146', true
            );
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
