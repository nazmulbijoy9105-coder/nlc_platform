"""Reject evaluation persistence from application versions without the runtime snapshot barrier.

Revision ID: 0146_guard_legacy_evaluation_writes
Revises: 0145_lock_runtime_legal_proposition_revisions
"""
from alembic import op

revision = "0146_guard_legacy_evaluation_writes"
down_revision = "0145_lock_runtime_legal_proposition_revisions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # A rolling deployment may leave an older process running after the
    # proposition revision tables have been upgraded. That process does not
    # acquire the shared advisory barrier and cannot prove which persisted
    # revision it evaluated. Reject its evaluation transaction at the final
    # immutable-run write. PostgreSQL rolls back earlier flag/company writes
    # in that same transaction as well. Drain transactions already touching the
    # immutable run table before installing the fence; new inserts then see it.
    op.execute("""
        LOCK TABLE public.compliance_evaluation_runs
        IN ACCESS EXCLUSIVE MODE
    """)
    op.execute("""
        CREATE FUNCTION public.nlc_require_runtime_legal_proposition_snapshot()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        BEGIN
            IF current_setting(
                'app.nlc_legal_proposition_runtime', true
            ) IS DISTINCT FROM '0146' THEN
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
