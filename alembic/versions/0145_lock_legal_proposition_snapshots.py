"""Serialize legal-proposition evaluation against approval/source changes.

Revision ID: 0145_lock_legal_proposition_snapshots
Revises: 0144_revoke_audit_role_rls_helpers
"""
from alembic import op

revision = "0145_lock_legal_proposition_snapshots"
down_revision = "0144_revoke_audit_role_rls_helpers"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE FUNCTION public.nlc_lock_runtime_legal_propositions()
        RETURNS void
        LANGUAGE plpgsql
        VOLATILE
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        SET row_security = off
        AS $function$
        BEGIN
            -- These SHARE locks are held until the caller's transaction ends.
            -- They allow concurrent evaluations but block inserts, updates and
            -- deletes that could change the approval/source snapshot mid-run.
            LOCK TABLE public.legal_proposition_versions IN SHARE MODE;
            LOCK TABLE public.legal_reviewer_qualification_registry IN SHARE MODE;
            LOCK TABLE public.legal_sources IN SHARE MODE;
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


def downgrade() -> None:
    op.execute("""
        REVOKE ALL ON FUNCTION
            public.nlc_lock_runtime_legal_propositions() FROM nlc_app_role
    """)
    op.execute("""
        DROP FUNCTION IF EXISTS public.nlc_lock_runtime_legal_propositions()
    """)
