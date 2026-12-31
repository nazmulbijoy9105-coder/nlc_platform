<<<<<<< ours
"""Serialize runtime legal evaluations against proposition revision inserts.

Revision ID: 0145_lock_runtime_legal_proposition_revisions
Revises: 0144_revoke_audit_role_rls_helpers
"""
import json
from pathlib import Path

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0145_lock_runtime_legal_proposition_revisions"
down_revision = "0144_revoke_audit_role_rls_helpers"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Persist the exact RJSC-only rule boundary in PostgreSQL so database
    # approval and release gates do not rely solely on Python constants.
    scope_path = Path(__file__).resolve().parents[2] / "canonical_architecture" / "rjsc_scope_registry_v1.json"
    scope_payload = json.loads(scope_path.read_text(encoding="utf-8"))
    if (
        scope_payload.get("schema") != "nlc.rule-assessment-scope"
        or scope_payload.get("assessment_scope") != "RJSC_ONLY"
        or len(scope_payload.get("rules", [])) != scope_payload.get("expected_rule_count")
    ):
        raise RuntimeError("Cannot persist an invalid RJSC-only rule scope registry")
    op.create_table(
        "legal_rule_assessment_scope",
        sa.Column("rule_id", sa.String(50), sa.ForeignKey("legal_rules.rule_id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("scope_version", sa.String(100), nullable=False),
        sa.Column("scope_class", sa.String(32), nullable=False),
        sa.Column("score_eligible", sa.Boolean(), nullable=False),
        sa.Column("risk_eligible", sa.Boolean(), nullable=False),
        sa.Column("rescue_eligible", sa.Boolean(), nullable=False),
        sa.Column("release_eligible", sa.Boolean(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("boundary", sa.String(160), nullable=False),
        sa.CheckConstraint("scope_class IN ('IN_SCOPE_RJSC','OUT_OF_SCOPE')", name="ck_legal_rule_assessment_scope_class"),
        sa.CheckConstraint("score_eligible = (scope_class = 'IN_SCOPE_RJSC')", name="ck_legal_rule_assessment_scope_score"),
        sa.CheckConstraint("risk_eligible = (scope_class = 'IN_SCOPE_RJSC')", name="ck_legal_rule_assessment_scope_risk"),
        sa.CheckConstraint("rescue_eligible = (scope_class = 'IN_SCOPE_RJSC')", name="ck_legal_rule_assessment_scope_rescue"),
        sa.CheckConstraint("release_eligible = (scope_class = 'IN_SCOPE_RJSC')", name="ck_legal_rule_assessment_scope_release"),
    )
    scope_table = sa.table(
        "legal_rule_assessment_scope",
        sa.column("rule_id", sa.String()),
        sa.column("scope_version", sa.String()),
        sa.column("scope_class", sa.String()),
        sa.column("score_eligible", sa.Boolean()),
        sa.column("risk_eligible", sa.Boolean()),
        sa.column("rescue_eligible", sa.Boolean()),
        sa.column("release_eligible", sa.Boolean()),
        sa.column("rationale", sa.Text()),
        sa.column("boundary", sa.String()),
    )
    scope_version = scope_payload["scope_version"]
    scope_rows = []
    seen_rule_ids = set()
    for row in scope_payload["rules"]:
        rule_id = row.get("rule_id")
        if not isinstance(rule_id, str) or not rule_id.strip() or rule_id in seen_rule_ids:
            raise RuntimeError("RJSC scope registry contains a missing or duplicate rule ID")
        seen_rule_ids.add(rule_id)
        scope_rows.append({
            "rule_id": rule_id,
            "scope_version": scope_version,
            "scope_class": row["scope_class"],
            "score_eligible": row["score_eligible"],
            "risk_eligible": row["risk_eligible"],
            "rescue_eligible": row["rescue_eligible"],
            "release_eligible": row["release_eligible"],
            "rationale": row["rationale"],
            "boundary": row["boundary"],
        })
    if len(scope_rows) != 85:
        raise RuntimeError("RJSC scope registry must contain exactly 85 unique rules")
    op.bulk_insert(scope_table, scope_rows)
    op.execute("ALTER TABLE public.legal_rule_assessment_scope ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.legal_rule_assessment_scope FORCE ROW LEVEL SECURITY")
    op.execute("CREATE POLICY legal_rule_assessment_scope_staff_read ON public.legal_rule_assessment_scope FOR SELECT USING (public.nlc_current_user_is_staff())")
    op.execute("REVOKE ALL ON public.legal_rule_assessment_scope FROM PUBLIC")
    op.execute("REVOKE ALL ON public.legal_rule_assessment_scope FROM nlc_app_role")
    op.execute("GRANT SELECT ON public.legal_rule_assessment_scope TO nlc_app_role")

    # Independent source authenticity is persisted separately from legal approval.
    op.create_table(
        "legal_source_authentications",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("legal_sources.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("artifact_sha256", sa.String(64), nullable=False),
        sa.Column("authentication_status", sa.String(32), nullable=False),
        sa.Column("authentication_method", sa.String(80), nullable=False),
        sa.Column("evidence_reference", sa.Text(), nullable=False),
        sa.Column("authenticated_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("authenticated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("authentication_status IN ('VERIFIED_PRIMARY_SOURCE','AUTHENTICATED','REJECTED','REVOKED')", name="ck_legal_source_authentication_status"),
        sa.CheckConstraint("artifact_sha256 ~ '^[0-9a-fA-F]{64}$'", name="ck_legal_source_authentication_sha256"),
    )
    op.create_index("ix_legal_source_authentication_source_hash_created", "legal_source_authentications", ["source_id", "artifact_sha256", "created_at"])
    op.execute("ALTER TABLE public.legal_source_authentications ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.legal_source_authentications FORCE ROW LEVEL SECURITY")
    op.execute("CREATE POLICY legal_source_authentication_staff_read ON public.legal_source_authentications FOR SELECT USING (public.nlc_current_user_is_staff())")
    op.execute("CREATE POLICY legal_source_authentication_staff_insert ON public.legal_source_authentications FOR INSERT WITH CHECK (public.nlc_current_user_is_staff() AND authenticated_by = public.nlc_current_user_id())")
    op.execute("REVOKE ALL PRIVILEGES ON TABLE public.legal_source_authentications FROM PUBLIC")
    op.execute("REVOKE ALL PRIVILEGES ON TABLE public.legal_source_authentications FROM nlc_app_role")
    op.execute("GRANT SELECT, INSERT ON TABLE public.legal_source_authentications TO nlc_app_role")
    op.execute("CREATE FUNCTION public.nlc_prevent_legal_source_authentication_mutation() RETURNS trigger LANGUAGE plpgsql SET search_path = pg_catalog, public AS $function$ BEGIN RAISE EXCEPTION 'Legal source authentication records are append-only'; RETURN NULL; END; $function$")
    op.execute("REVOKE ALL ON FUNCTION public.nlc_prevent_legal_source_authentication_mutation() FROM PUBLIC")
    op.execute("""
        CREATE FUNCTION public.nlc_validate_legal_source_authentication()
        RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
        SET search_path = pg_catalog, public SET row_security = off
        AS $function$
        DECLARE source_creator uuid; source_hash text; source_artifact_uri text;
        BEGIN
            SELECT created_by, artifact_sha256, artifact_uri
              INTO source_creator, source_hash, source_artifact_uri
              FROM public.legal_sources WHERE id = NEW.source_id FOR SHARE;
            IF NOT FOUND THEN RAISE EXCEPTION 'Cannot authenticate an unknown legal source'; END IF;
            IF source_creator = NEW.authenticated_by THEN RAISE EXCEPTION 'Source registrar cannot authenticate their own source artifact'; END IF;
            IF lower(coalesce(source_hash, '')) <> lower(NEW.artifact_sha256) OR nullif(btrim(source_artifact_uri), '') IS NULL THEN
                RAISE EXCEPTION 'Source authentication must bind the exact registered artifact hash';
            END IF;
            IF NEW.evidence_reference !~ '^https://[^[:space:]]+$' THEN RAISE EXCEPTION 'Source authentication evidence must be an absolute HTTPS reference'; END IF;
            RETURN NEW;
        END;
        $function$
    """)
    op.execute("REVOKE ALL ON FUNCTION public.nlc_validate_legal_source_authentication() FROM PUBLIC")
    op.execute("CREATE TRIGGER legal_source_authentications_append_only BEFORE UPDATE OR DELETE ON public.legal_source_authentications FOR EACH ROW EXECUTE FUNCTION public.nlc_prevent_legal_source_authentication_mutation()")
    op.execute("CREATE TRIGGER legal_source_authentications_validate BEFORE INSERT ON public.legal_source_authentications FOR EACH ROW EXECUTE FUNCTION public.nlc_validate_legal_source_authentication()")
    op.execute("""
        CREATE FUNCTION public.nlc_is_legal_source_artifact_authenticated(
            source_ref text, source_digest text, source_creator_id text,
            legal_reviewer_id text, qualification_verifier_id text
        ) RETURNS boolean
        LANGUAGE sql STABLE SECURITY DEFINER
        SET search_path = pg_catalog, public SET row_security = off
        AS $function$
            SELECT count(DISTINCT ls.id) = 1
              FROM public.legal_sources AS ls
              JOIN LATERAL (
                    SELECT sa.authentication_status, sa.authenticated_by
                      FROM public.legal_source_authentications AS sa
                     WHERE sa.source_id = ls.id
                       AND lower(sa.artifact_sha256) = lower(source_digest)
                     ORDER BY sa.created_at DESC, sa.id DESC LIMIT 1
              ) AS latest_auth ON TRUE
             WHERE (ls.id::text = source_ref OR ls.source_key = source_ref)
               AND lower(coalesce(ls.artifact_sha256, '')) = lower(source_digest)
               AND latest_auth.authentication_status = 'VERIFIED_PRIMARY_SOURCE'
               AND latest_auth.authenticated_by::text <> coalesce(source_creator_id, '')
               AND latest_auth.authenticated_by::text <> coalesce(legal_reviewer_id, '')
               AND latest_auth.authenticated_by::text <> coalesce(qualification_verifier_id, '')
        $function$
    """)
    op.execute("REVOKE ALL ON FUNCTION public.nlc_is_legal_source_artifact_authenticated(text,text,text,text,text) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION public.nlc_is_legal_source_artifact_authenticated(text,text,text,text,text) TO nlc_app_role")
    op.execute("""
        ALTER TABLE public.legal_proposition_versions
        ADD CONSTRAINT ck_legal_proposition_approval_binding
        CHECK (
            validation_state <> 'VALIDATED'
            OR (
                adjudication->>'approved_rule_id' = rule_id
                AND adjudication->>'approved_by' = adjudication->>'reviewer_id'
                AND adjudication->>'approved_mapping_id' = authority->>'mapping_id'
                AND adjudication->>'approved_provision_citation' = authority->>'provision_citation'
                AND nullif(btrim(adjudication->>'approval_reference'), '') IS NOT NULL
                AND adjudication->>'approved_source_sha256' ~ '^[0-9a-fA-F]{64}$'
                AND lower(adjudication->>'approved_source_sha256') = lower(coalesce(authority->>'source_sha256', ''))
                AND adjudication->>'approved_effective_from' = temporal->>'effective_from'
                AND adjudication ? 'approved_effective_to_exclusive'
                AND temporal ? 'effective_to_exclusive'
                AND adjudication->'approved_effective_to_exclusive' IS NOT DISTINCT FROM temporal->'effective_to_exclusive'
                AND CASE WHEN jsonb_typeof(adjudication->'approved_temporal_versions') = 'array'
                         THEN jsonb_array_length(adjudication->'approved_temporal_versions') > 0 ELSE false END
                AND nullif(btrim(adjudication->>'approved_at'), '') IS NOT NULL
                AND nullif(btrim(adjudication->>'expires_at'), '') IS NOT NULL
            )
        ) NOT VALID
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
        RETURNS boolean
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        SET row_security = off
        AS $function$
        DECLARE
            target record;
            previous_lock_timeout text;
        BEGIN
            previous_lock_timeout := current_setting('lock_timeout');
            PERFORM set_config('lock_timeout', '5s', true);

            -- The nested PL/pgSQL block rolls back every lock acquired in the
            -- failed attempt before returning a controlled fail-closed result.
            BEGIN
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
                LOCK TABLE
                    public.legal_proposition_versions,
                    public.legal_reviewer_qualification_registry,
                    public.legal_sources,
                    public.legal_source_authentications
                IN SHARE MODE;
            EXCEPTION WHEN lock_not_available THEN
                -- A timeout must never authorize findings or scores. The
                -- evaluation trigger permits only a scoreless NOT_RELEASED
                -- record under this marker so the caller can record UNKNOWN.
                PERFORM set_config(
                    'app.nlc_legal_proposition_runtime',
                    '0145_LOCK_TIMEOUT', true
                );
                PERFORM set_config(
                    'lock_timeout', previous_lock_timeout, true
                );
                RETURN FALSE;
            END;

            PERFORM set_config(
                'app.nlc_legal_proposition_runtime', '0145', true
            );
            PERFORM set_config('lock_timeout', previous_lock_timeout, true);
            RETURN TRUE;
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
            ) = '0145_LOCK_TIMEOUT' THEN
                IF NEW.score IS NULL
                   AND NEW.risk_band::text = 'NOT_EVALUATED'
                   AND NEW.evaluation_status = 'NOT_RELEASED' THEN
                    RETURN NEW;
                END IF;
                RAISE EXCEPTION
                    'A legal snapshot lock timeout permits only a scoreless NOT_RELEASED evaluation';
            END IF;
            IF current_setting(
                'app.nlc_legal_proposition_runtime', true
            ) IS DISTINCT FROM '0145'
               OR (
                    SELECT count(DISTINCT relation)
                      FROM pg_catalog.pg_locks
                     WHERE pid = pg_backend_pid()
                       AND locktype = 'relation'
                       AND mode = 'ShareLock'
                       AND granted
                       AND relation IN (
                           'public.legal_proposition_versions'::regclass,
                           'public.legal_reviewer_qualification_registry'::regclass,
                           'public.legal_sources'::regclass,
                           'public.legal_source_authentications'::regclass
                       )
               ) <> 4 THEN
                RAISE EXCEPTION
                    'Evaluation persistence requires the database-verified locked legal-proposition snapshot'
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
    op.execute("CREATE TRIGGER legal_source_authentications_runtime_authority_barrier BEFORE INSERT ON public.legal_source_authentications FOR EACH STATEMENT EXECUTE FUNCTION public.nlc_serialize_legal_authority_mutation()")

    # Any change to the legal authority snapshot invalidates every cached
    # company score. Company APIs already require updated_at <= last_evaluated_at
    # for a score to be current, so this is a fail-closed global invalidation.
    op.execute("""
        CREATE FUNCTION public.nlc_invalidate_scores_after_legal_authority_change()
        RETURNS trigger
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        SET row_security = off
        AS $function$
        BEGIN
            UPDATE public.companies
               SET updated_at = clock_timestamp();
            RETURN NULL;
        END;
        $function$
    """)
    op.execute("""
        REVOKE ALL ON FUNCTION
            public.nlc_invalidate_scores_after_legal_authority_change()
        FROM PUBLIC
    """)
    for table in (
        "legal_proposition_versions",
        "legal_sources",
        "legal_reviewer_qualification_registry",
        "legal_source_authentications",
    ):
        op.execute(f"""
            CREATE TRIGGER {table}_invalidate_company_scores
            AFTER INSERT OR UPDATE OR DELETE ON public.{table}
            FOR EACH STATEMENT
            EXECUTE FUNCTION public.nlc_invalidate_scores_after_legal_authority_change()
        """)

    # Drain transactions that may have executed the pre-0145 lineage
    # trigger before replacing it with the serialized writer barrier. Preserve
    # the migration connection's configured timeout after the bounded wait.
    bind = op.get_bind()
    previous_lock_timeout = bind.execute(
        sa.text("SELECT current_setting('lock_timeout')")
    ).scalar_one()
    op.execute("SET LOCAL lock_timeout = '30s'")
    op.execute(
        "LOCK TABLE public.legal_proposition_versions IN ACCESS EXCLUSIVE MODE"
    )
    bind.execute(
        sa.text("SELECT set_config('lock_timeout', :previous_timeout, true)"),
        {"previous_timeout": previous_lock_timeout},
    )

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

            IF NEW.validation_state = 'VALIDATED' AND NOT EXISTS (
                SELECT 1 FROM public.legal_rule_assessment_scope AS scope
                 WHERE scope.rule_id = NEW.rule_id
                   AND scope.scope_class = 'IN_SCOPE_RJSC'
                   AND scope.score_eligible IS TRUE
                   AND scope.risk_eligible IS TRUE
                   AND scope.rescue_eligible IS TRUE
                   AND scope.release_eligible IS TRUE
            ) THEN
                RAISE EXCEPTION 'Only explicitly in-scope RJSC rules may receive product legal approval';
            END IF;
            IF NEW.validation_state = 'VALIDATED' THEN
                IF NEW.adjudication->>'approved_rule_id' IS DISTINCT FROM NEW.rule_id
                   OR NEW.adjudication->>'approved_by' IS DISTINCT FROM NEW.adjudication->>'reviewer_id'
                   OR lower(NEW.adjudication->>'approved_source_sha256') IS DISTINCT FROM lower(NEW.authority->>'source_sha256')
                   OR NEW.adjudication->>'approved_effective_from' IS DISTINCT FROM NEW.temporal->>'effective_from'
                   OR NEW.adjudication->'approved_effective_to_exclusive' IS DISTINCT FROM NEW.temporal->'effective_to_exclusive'
                   OR nullif(btrim(NEW.adjudication->>'approval_reference'), '') IS NULL
                   OR nullif(btrim(NEW.adjudication->>'reviewer_id'), '') IS NULL
                   OR nullif(btrim(NEW.adjudication->>'reviewer_qualification_evidence_ref'), '') IS NULL
                   OR NEW.adjudication->>'reviewer_qualification_verified' IS DISTINCT FROM 'true'
                   OR NEW.adjudication->>'reviewer_qualification_verified_by' IS NULL
                   OR NEW.adjudication->>'reviewer_qualification_verified_by' = NEW.adjudication->>'reviewer_id'
                   OR NEW.adjudication->>'approved_at' !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}T'
                   OR NEW.adjudication->>'expires_at' !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}T' THEN
                    RAISE EXCEPTION 'Validated legal proposition requires an exact, complete approval binding';
                END IF;
                IF (NEW.adjudication->>'approved_at')::timestamptz > now()
                   OR (NEW.adjudication->>'expires_at')::timestamptz <= now()
                   OR (NEW.adjudication->>'expires_at')::timestamptz <= (NEW.adjudication->>'approved_at')::timestamptz THEN
                    RAISE EXCEPTION 'Legal proposition approval must be current and unexpired';
                END IF;
                IF NOT EXISTS (
                    SELECT 1 FROM public.legal_reviewer_qualification_registry AS q
                     WHERE q.reviewer_id::text = NEW.adjudication->>'reviewer_id'
                       AND q.qualification_reference = NEW.adjudication->>'reviewer_qualification_evidence_ref'
                       AND lower(q.qualification_source_sha256) = lower(NEW.adjudication->>'reviewer_qualification_source_sha256')
                       AND q.verified_by::text = NEW.adjudication->>'reviewer_qualification_verified_by'
                       AND q.verification_status = 'VERIFIED'
                       AND q.reviewer_id <> q.verified_by
                       AND q.reviewer_id <> NEW.created_by
                       AND q.verified_by <> NEW.created_by
                ) THEN
                    RAISE EXCEPTION 'Legal proposition approval requires a current independently verified reviewer qualification';
                END IF;
                IF jsonb_typeof(NEW.authority->'source_record_ids') IS DISTINCT FROM 'array'
                   OR jsonb_array_length(NEW.authority->'source_record_ids') = 0
                   OR jsonb_typeof(NEW.temporal_versions) IS DISTINCT FROM 'array'
                   OR jsonb_array_length(NEW.temporal_versions) = 0 THEN
                    RAISE EXCEPTION 'Legal proposition approval requires primary and historical source artifacts';
                END IF;
                IF NOT EXISTS (
                    SELECT 1
                      FROM public.legal_rule_source_mappings AS m
                      JOIN public.legal_sources AS ls ON ls.id = m.source_id
                     WHERE m.id::text = NEW.adjudication->>'approved_mapping_id'
                       AND m.rule_id = NEW.rule_id
                       AND m.provision_citation = NEW.adjudication->>'approved_provision_citation'
                       AND lower(coalesce(ls.artifact_sha256, '')) = lower(NEW.authority->>'source_sha256')
                       AND ls.id::text IN (
                           SELECT jsonb_array_elements_text(NEW.authority->'source_record_ids')
                       )
                ) THEN
                    RAISE EXCEPTION 'Legal approval must bind one exact statutory-provision mapping to its source artifact';
                END IF;
                IF NEW.adjudication->'approved_temporal_versions' IS DISTINCT FROM (
                    SELECT jsonb_agg(
                        jsonb_build_object(
                            'version_id', version.value->'version_id',
                            'source_record_id', version.value->'source_record_id',
                            'source_sha256', lower(coalesce(version.value->>'source_sha256', '')),
                            'effective_from', version.value->'effective_from',
                            'effective_to_exclusive', version.value->'effective_to_exclusive'
                        ) ORDER BY version.ordinality
                    )
                    FROM jsonb_array_elements(NEW.temporal_versions)
                         WITH ORDINALITY AS version(value, ordinality)
                ) THEN
                    RAISE EXCEPTION 'Legal approval must bind every exact historical source and operative interval';
                END IF;
                IF EXISTS (
                    SELECT 1
                      FROM jsonb_array_elements_text(NEW.authority->'source_record_ids') AS source_ref(value)
                     WHERE NOT public.nlc_is_legal_source_artifact_authenticated(
                         source_ref.value, NEW.authority->>'source_sha256', NEW.created_by::text,
                         NEW.adjudication->>'reviewer_id',
                         NEW.adjudication->>'reviewer_qualification_verified_by'
                     )
                ) OR EXISTS (
                    SELECT 1
                      FROM jsonb_array_elements(NEW.temporal_versions) AS version(value)
                     WHERE coalesce(version.value->>'source_record_id', '') = ''
                        OR coalesce(version.value->>'effective_from', '') !~ '^\d{4}-\d{2}-\d{2}$'
                        OR (nullif(version.value->>'effective_to_exclusive', '') IS NOT NULL
                            AND version.value->>'effective_to_exclusive' !~ '^\d{4}-\d{2}-\d{2}$')
                        OR version.value->>'transitional_status' IS DISTINCT FROM 'RESOLVED'
                        OR version.value->>'legal_effect_status' IS NULL
                        OR version.value->>'legal_effect_status' NOT IN ('CONFIRMED_APPLIES','CONFIRMED_NO_EFFECT','CONFIRMED_REPEALED')
                        OR version.value->>'source_authentication_status' IS NULL
                        OR version.value->>'source_authentication_status' NOT IN ('VERIFIED_PRIMARY_SOURCE','AUTHENTICATED')
                        OR CASE
                            WHEN coalesce(version.value->>'effective_from', '') ~ '^\d{4}-\d{2}-\d{2}$'
                             AND coalesce(version.value->>'effective_to_exclusive', '') ~ '^\d{4}-\d{2}-\d{2}$'
                            THEN (version.value->>'effective_to_exclusive')::date <= (version.value->>'effective_from')::date
                            ELSE false
                           END
                        OR NOT public.nlc_is_legal_source_artifact_authenticated(
                            version.value->>'source_record_id', version.value->>'source_sha256',
                            NEW.created_by::text, NEW.adjudication->>'reviewer_id',
                            NEW.adjudication->>'reviewer_qualification_verified_by'
                        )
                ) THEN
                    RAISE EXCEPTION 'Legal proposition approval requires independently authenticated current source artifacts and resolved operative intervals';
                END IF;
            END IF;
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
    for table in (
        "legal_proposition_versions",
        "legal_sources",
        "legal_reviewer_qualification_registry",
        "legal_source_authentications",
    ):
        op.execute(
            f"DROP TRIGGER IF EXISTS {table}_invalidate_company_scores "
            f"ON public.{table}"
        )
    op.execute(
        "DROP FUNCTION IF EXISTS "
        "public.nlc_invalidate_scores_after_legal_authority_change()"
    )
    op.execute("ALTER TABLE public.legal_proposition_versions DROP CONSTRAINT IF EXISTS ck_legal_proposition_approval_binding")
    op.execute("DROP TRIGGER IF EXISTS legal_source_authentications_runtime_authority_barrier ON public.legal_source_authentications")
    op.execute("DROP TRIGGER IF EXISTS legal_source_authentications_validate ON public.legal_source_authentications")
    op.execute("DROP TRIGGER IF EXISTS legal_source_authentications_append_only ON public.legal_source_authentications")
    op.execute("REVOKE ALL ON FUNCTION public.nlc_is_legal_source_artifact_authenticated(text,text,text,text,text) FROM nlc_app_role")
    op.execute("DROP FUNCTION IF EXISTS public.nlc_is_legal_source_artifact_authenticated(text,text,text,text,text)")
    op.execute("DROP FUNCTION IF EXISTS public.nlc_validate_legal_source_authentication()")
    op.execute("DROP FUNCTION IF EXISTS public.nlc_prevent_legal_source_authentication_mutation()")
    op.drop_index("ix_legal_source_authentication_source_hash_created", table_name="legal_source_authentications")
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
||||||| base
=======
"""Serialize runtime legal evaluations against proposition revision inserts.

Revision ID: 0145_lock_runtime_legal_proposition_revisions
Revises: 0144_revoke_audit_role_rls_helpers
"""
import json
from pathlib import Path

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0145_lock_runtime_legal_proposition_revisions"
down_revision = "0144_revoke_audit_role_rls_helpers"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Persist the exact RJSC-only rule boundary in PostgreSQL so database
    # approval and release gates do not rely solely on Python constants.
    scope_path = Path(__file__).resolve().parents[2] / "canonical_architecture" / "rjsc_scope_registry_v1.json"
    scope_payload = json.loads(scope_path.read_text(encoding="utf-8"))
    if (
        scope_payload.get("schema") != "nlc.rule-assessment-scope"
        or scope_payload.get("assessment_scope") != "RJSC_ONLY"
        or len(scope_payload.get("rules", [])) != scope_payload.get("expected_rule_count")
    ):
        raise RuntimeError("Cannot persist an invalid RJSC-only rule scope registry")
    op.create_table(
        "legal_rule_assessment_scope",
        sa.Column("rule_id", sa.String(50), sa.ForeignKey("legal_rules.rule_id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("scope_version", sa.String(100), nullable=False),
        sa.Column("scope_class", sa.String(32), nullable=False),
        sa.Column("score_eligible", sa.Boolean(), nullable=False),
        sa.Column("risk_eligible", sa.Boolean(), nullable=False),
        sa.Column("rescue_eligible", sa.Boolean(), nullable=False),
        sa.Column("release_eligible", sa.Boolean(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("boundary", sa.String(160), nullable=False),
        sa.CheckConstraint("scope_class IN ('IN_SCOPE_RJSC','PARTIAL','OUT_OF_SCOPE')", name="ck_legal_rule_assessment_scope_class"),
        sa.CheckConstraint("score_eligible = (scope_class = 'IN_SCOPE_RJSC')", name="ck_legal_rule_assessment_scope_score"),
        sa.CheckConstraint("risk_eligible = (scope_class = 'IN_SCOPE_RJSC')", name="ck_legal_rule_assessment_scope_risk"),
        sa.CheckConstraint("rescue_eligible = (scope_class = 'IN_SCOPE_RJSC')", name="ck_legal_rule_assessment_scope_rescue"),
        sa.CheckConstraint("release_eligible = (scope_class = 'IN_SCOPE_RJSC')", name="ck_legal_rule_assessment_scope_release"),
    )
    scope_table = sa.table(
        "legal_rule_assessment_scope",
        sa.column("rule_id", sa.String()),
        sa.column("scope_version", sa.String()),
        sa.column("scope_class", sa.String()),
        sa.column("score_eligible", sa.Boolean()),
        sa.column("risk_eligible", sa.Boolean()),
        sa.column("rescue_eligible", sa.Boolean()),
        sa.column("release_eligible", sa.Boolean()),
        sa.column("rationale", sa.Text()),
        sa.column("boundary", sa.String()),
    )
    scope_version = scope_payload["scope_version"]
    scope_rows = []
    seen_rule_ids = set()
    for row in scope_payload["rules"]:
        rule_id = row.get("rule_id")
        if not isinstance(rule_id, str) or not rule_id.strip() or rule_id in seen_rule_ids:
            raise RuntimeError("RJSC scope registry contains a missing or duplicate rule ID")
        seen_rule_ids.add(rule_id)
        scope_rows.append({
            "rule_id": rule_id,
            "scope_version": scope_version,
            "scope_class": row["scope_class"],
            "score_eligible": row["score_eligible"],
            "risk_eligible": row["risk_eligible"],
            "rescue_eligible": row["rescue_eligible"],
            "release_eligible": row["release_eligible"],
            "rationale": row["rationale"],
            "boundary": row["boundary"],
        })
    if len(scope_rows) != 85:
        raise RuntimeError("RJSC scope registry must contain exactly 85 unique rules")
    op.bulk_insert(scope_table, scope_rows)
    op.execute("ALTER TABLE public.legal_rule_assessment_scope ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.legal_rule_assessment_scope FORCE ROW LEVEL SECURITY")
    op.execute("CREATE POLICY legal_rule_assessment_scope_staff_read ON public.legal_rule_assessment_scope FOR SELECT USING (public.nlc_current_user_is_staff())")
    op.execute("REVOKE ALL ON public.legal_rule_assessment_scope FROM PUBLIC")
    op.execute("REVOKE ALL ON public.legal_rule_assessment_scope FROM nlc_app_role")
    op.execute("GRANT SELECT ON public.legal_rule_assessment_scope TO nlc_app_role")

    # Independent source authenticity is persisted separately from legal approval.
    op.create_table(
        "legal_source_authentications",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("sequence_no", sa.BigInteger(), sa.Identity(always=True), nullable=False, unique=True),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("legal_sources.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("artifact_sha256", sa.String(64), nullable=False),
        sa.Column("authentication_status", sa.String(32), nullable=False),
        sa.Column("authentication_method", sa.String(80), nullable=False),
        sa.Column("evidence_reference", sa.Text(), nullable=False),
        sa.Column("authenticated_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("authenticated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("authentication_status IN ('VERIFIED_PRIMARY_SOURCE','AUTHENTICATED','REJECTED','REVOKED')", name="ck_legal_source_authentication_status"),
        sa.CheckConstraint("artifact_sha256 ~ '^[0-9a-fA-F]{64}$'", name="ck_legal_source_authentication_sha256"),
    )
    op.create_index("ix_legal_source_authentication_source_hash_created", "legal_source_authentications", ["source_id", "artifact_sha256", "sequence_no"])
    op.execute("ALTER TABLE public.legal_source_authentications ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.legal_source_authentications FORCE ROW LEVEL SECURITY")
    op.execute("CREATE POLICY legal_source_authentication_staff_read ON public.legal_source_authentications FOR SELECT USING (public.nlc_current_user_is_staff())")
    op.execute("CREATE POLICY legal_source_authentication_staff_insert ON public.legal_source_authentications FOR INSERT WITH CHECK (public.nlc_current_user_is_staff() AND authenticated_by = public.nlc_current_user_id())")
    op.execute("REVOKE ALL PRIVILEGES ON TABLE public.legal_source_authentications FROM PUBLIC")
    op.execute("REVOKE ALL PRIVILEGES ON TABLE public.legal_source_authentications FROM nlc_app_role")
    op.execute("GRANT SELECT, INSERT ON TABLE public.legal_source_authentications TO nlc_app_role")
    op.execute("CREATE FUNCTION public.nlc_prevent_legal_source_authentication_mutation() RETURNS trigger LANGUAGE plpgsql SET search_path = pg_catalog, public AS $function$ BEGIN RAISE EXCEPTION 'Legal source authentication records are append-only'; RETURN NULL; END; $function$")
    op.execute("REVOKE ALL ON FUNCTION public.nlc_prevent_legal_source_authentication_mutation() FROM PUBLIC")
    op.execute("""
        CREATE FUNCTION public.nlc_validate_legal_source_authentication()
        RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
        SET search_path = pg_catalog, public SET row_security = off
        AS $function$
        DECLARE source_creator uuid; source_hash text; source_artifact_uri text;
        BEGIN
            -- The statement-level authority barrier has already acquired the
            -- exclusive global lock. Allocate the sequence only after that
            -- serialization point, so it reflects append order rather than
            -- transaction-start or pre-lock identity evaluation order.
            NEW.sequence_no := nextval('public.legal_source_authentications_sequence_no_seq');
            SELECT created_by, artifact_sha256, artifact_uri
              INTO source_creator, source_hash, source_artifact_uri
              FROM public.legal_sources WHERE id = NEW.source_id FOR SHARE;
            IF NOT FOUND THEN RAISE EXCEPTION 'Cannot authenticate an unknown legal source'; END IF;
            IF source_creator = NEW.authenticated_by THEN RAISE EXCEPTION 'Source registrar cannot authenticate their own source artifact'; END IF;
            IF lower(coalesce(source_hash, '')) <> lower(NEW.artifact_sha256) OR nullif(btrim(source_artifact_uri), '') IS NULL THEN
                RAISE EXCEPTION 'Source authentication must bind the exact registered artifact hash';
            END IF;
            IF NEW.evidence_reference !~ '^https://[^[:space:]]+$' THEN RAISE EXCEPTION 'Source authentication evidence must be an absolute HTTPS reference'; END IF;
            RETURN NEW;
        END;
        $function$
    """)
    op.execute("REVOKE ALL ON FUNCTION public.nlc_validate_legal_source_authentication() FROM PUBLIC")
    op.execute("CREATE TRIGGER legal_source_authentications_append_only BEFORE UPDATE OR DELETE ON public.legal_source_authentications FOR EACH ROW EXECUTE FUNCTION public.nlc_prevent_legal_source_authentication_mutation()")
    op.execute("CREATE TRIGGER legal_source_authentications_validate BEFORE INSERT ON public.legal_source_authentications FOR EACH ROW EXECUTE FUNCTION public.nlc_validate_legal_source_authentication()")
    op.execute("""
        CREATE FUNCTION public.nlc_is_legal_source_artifact_authenticated(
            source_ref text, source_digest text, source_creator_id text,
            legal_reviewer_id text, qualification_verifier_id text
        ) RETURNS boolean
        LANGUAGE sql STABLE SECURITY DEFINER
        SET search_path = pg_catalog, public SET row_security = off
        AS $function$
            SELECT count(DISTINCT ls.id) = 1
              FROM public.legal_sources AS ls
              JOIN LATERAL (
                    SELECT sa.authentication_status, sa.authenticated_by
                      FROM public.legal_source_authentications AS sa
                     WHERE sa.source_id = ls.id
                       AND lower(sa.artifact_sha256) = lower(source_digest)
                     ORDER BY sa.sequence_no DESC, sa.id DESC LIMIT 1
              ) AS latest_auth ON TRUE
             WHERE (ls.id::text = source_ref OR ls.source_key = source_ref)
               AND lower(coalesce(ls.artifact_sha256, '')) = lower(source_digest)
               AND latest_auth.authentication_status = 'VERIFIED_PRIMARY_SOURCE'
               AND latest_auth.authenticated_by::text <> coalesce(source_creator_id, '')
               AND latest_auth.authenticated_by::text <> coalesce(legal_reviewer_id, '')
               AND latest_auth.authenticated_by::text <> coalesce(qualification_verifier_id, '')
        $function$
    """)
    op.execute("REVOKE ALL ON FUNCTION public.nlc_is_legal_source_artifact_authenticated(text,text,text,text,text) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION public.nlc_is_legal_source_artifact_authenticated(text,text,text,text,text) TO nlc_app_role")
    op.execute("""
        ALTER TABLE public.legal_proposition_versions
        ADD CONSTRAINT ck_legal_proposition_approval_binding
        CHECK (
            validation_state <> 'VALIDATED'
            OR (
                adjudication->>'approved_rule_id' = rule_id
                AND adjudication->>'approved_by' = adjudication->>'reviewer_id'
                AND adjudication->>'approved_mapping_id' = authority->>'mapping_id'
                AND adjudication->>'approved_provision_citation' = authority->>'provision_citation'
                AND nullif(btrim(adjudication->>'approval_reference'), '') IS NOT NULL
                AND adjudication->>'approved_source_sha256' ~ '^[0-9a-fA-F]{64}$'
                AND lower(adjudication->>'approved_source_sha256') = lower(coalesce(authority->>'source_sha256', ''))
                AND adjudication->>'approved_effective_from' = temporal->>'effective_from'
                AND adjudication ? 'approved_effective_to_exclusive'
                AND temporal ? 'effective_to_exclusive'
                AND adjudication->'approved_effective_to_exclusive' IS NOT DISTINCT FROM temporal->'effective_to_exclusive'
                AND CASE WHEN jsonb_typeof(adjudication->'approved_temporal_versions') = 'array'
                         THEN jsonb_array_length(adjudication->'approved_temporal_versions') > 0 ELSE false END
                AND nullif(btrim(adjudication->>'approved_at'), '') IS NOT NULL
                AND nullif(btrim(adjudication->>'expires_at'), '') IS NOT NULL
            )
        ) NOT VALID
    """)
    # Bound the compatibility-fence drain without changing the migration
    # connection's configured timeout for subsequent DDL.
    bind = op.get_bind()
    previous_lock_timeout = bind.execute(
        sa.text("SELECT current_setting('lock_timeout')")
    ).scalar_one()
    op.execute("SET LOCAL lock_timeout = '30s'")
    op.execute("""
        LOCK TABLE public.compliance_evaluation_runs
        IN ACCESS EXCLUSIVE MODE
    """)
    bind.execute(
        sa.text("SELECT set_config('lock_timeout', :previous_timeout, true)"),
        {"previous_timeout": previous_lock_timeout},
    )

    # The transaction guard is written only by SECURITY DEFINER fence functions.
    # App roles may set arbitrary GUCs and acquire advisory/relation locks, so
    # neither a marker nor visible lock state alone proves the runtime helper ran.
    op.execute("CREATE SCHEMA nlc_internal")
    op.execute("REVOKE ALL ON SCHEMA nlc_internal FROM PUBLIC")
    op.execute("GRANT USAGE ON SCHEMA nlc_internal TO nlc_app_role")
    op.execute("""
        CREATE TABLE nlc_internal.nlc_runtime_snapshot_guards (
            transaction_id bigint NOT NULL,
            backend_pid integer NOT NULL,
            guard_kind text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            CONSTRAINT ck_nlc_runtime_snapshot_guard_kind
                CHECK (guard_kind IN ('LEGAL_SNAPSHOT', 'LEGAL_SNAPSHOT_TIMEOUT', 'RESCUE_WRITE')),
            PRIMARY KEY (transaction_id, backend_pid, guard_kind)
        )
    """)
    op.execute("""
        CREATE INDEX ix_nlc_runtime_snapshot_guards_created_at
            ON nlc_internal.nlc_runtime_snapshot_guards (created_at)
    """)
    op.execute("""
        REVOKE ALL ON TABLE nlc_internal.nlc_runtime_snapshot_guards
            FROM PUBLIC, nlc_app_role
    """)
    op.execute("GRANT SELECT ON nlc_internal.nlc_runtime_snapshot_guards TO nlc_app_role")

    # Runtime evaluation takes shared transaction-scoped advisory locks for
    # every catalogue rule before reading the latest proposition revisions.
    # The append-only insert trigger takes the matching exclusive lock before
    # locking its predecessor row. Thus a new candidate revision cannot commit
    # between authorization loading and evaluation/rescue persistence.
    op.execute("""
        CREATE FUNCTION public.nlc_lock_runtime_legal_propositions()
        RETURNS boolean
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        SET row_security = off
        AS $function$
        DECLARE
            target record;
            previous_lock_timeout text;
        BEGIN
            previous_lock_timeout := current_setting('lock_timeout');
            PERFORM set_config('lock_timeout', '5s', true);

            -- The nested PL/pgSQL block rolls back every lock acquired in the
            -- failed attempt before returning a controlled fail-closed result.
            BEGIN
                DELETE FROM nlc_internal.nlc_runtime_snapshot_guards
                 WHERE created_at < clock_timestamp() - interval '1 day';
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
                LOCK TABLE
                    public.legal_proposition_versions,
                    public.legal_reviewer_qualification_registry,
                    public.legal_sources,
                    public.legal_source_authentications
                IN SHARE MODE;
            EXCEPTION WHEN lock_not_available THEN
                -- A timeout must never authorize findings or scores. The
                -- evaluation trigger permits only a scoreless NOT_RELEASED
                -- record under this marker so the caller can record UNKNOWN.
                PERFORM set_config(
                    'app.nlc_legal_proposition_runtime',
                    '0145_LOCK_TIMEOUT', true
                );
                INSERT INTO nlc_internal.nlc_runtime_snapshot_guards (
                    transaction_id, backend_pid, guard_kind
                ) VALUES (txid_current(), pg_backend_pid(), 'LEGAL_SNAPSHOT_TIMEOUT')
                ON CONFLICT (transaction_id, backend_pid, guard_kind)
                DO UPDATE SET created_at = EXCLUDED.created_at;
                PERFORM set_config(
                    'lock_timeout', previous_lock_timeout, true
                );
                RETURN FALSE;
            END;

            INSERT INTO nlc_internal.nlc_runtime_snapshot_guards (
                transaction_id, backend_pid, guard_kind
            ) VALUES (txid_current(), pg_backend_pid(), 'LEGAL_SNAPSHOT')
            ON CONFLICT (transaction_id, backend_pid, guard_kind)
            DO UPDATE SET created_at = EXCLUDED.created_at;
            PERFORM set_config(
                'app.nlc_legal_proposition_runtime', '0145', true
            );
            PERFORM set_config('lock_timeout', previous_lock_timeout, true);
            RETURN TRUE;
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
            ) = '0145_LOCK_TIMEOUT' THEN
                IF NEW.score IS NULL
                   AND NEW.risk_band::text = 'NOT_EVALUATED'
                   AND NEW.evaluation_status = 'NOT_RELEASED'
                   AND EXISTS (
                       SELECT 1 FROM nlc_internal.nlc_runtime_snapshot_guards
                        WHERE transaction_id = txid_current()
                          AND backend_pid = pg_backend_pid()
                          AND guard_kind = 'LEGAL_SNAPSHOT_TIMEOUT'
                   ) THEN
                    RETURN NEW;
                END IF;
                RAISE EXCEPTION
                    'A legal snapshot lock timeout permits only a scoreless NOT_RELEASED evaluation';
            END IF;
            IF current_setting(
                'app.nlc_legal_proposition_runtime', true
            ) IS DISTINCT FROM '0145'
               OR NOT EXISTS (
                    SELECT 1 FROM nlc_internal.nlc_runtime_snapshot_guards
                     WHERE transaction_id = txid_current()
                       AND backend_pid = pg_backend_pid()
                       AND guard_kind = 'LEGAL_SNAPSHOT'
               )
               OR NOT EXISTS (
                    SELECT 1
                      FROM pg_catalog.pg_locks
                     WHERE pid = pg_backend_pid()
                       AND locktype = 'advisory'
                       AND classid = 0
                       AND objid = 918273645
                       AND objsubid = 1
                       AND mode = 'ShareLock'
                       AND granted
               )
               OR (
                    SELECT count(DISTINCT relation)
                      FROM pg_catalog.pg_locks
                     WHERE pid = pg_backend_pid()
                       AND locktype = 'relation'
                       AND mode = 'ShareLock'
                       AND granted
                       AND relation IN (
                           'public.legal_proposition_versions'::regclass,
                           'public.legal_reviewer_qualification_registry'::regclass,
                           'public.legal_sources'::regclass,
                           'public.legal_source_authentications'::regclass
                       )
               ) <> 4 THEN
                RAISE EXCEPTION
                    'Evaluation persistence requires the database-verified locked legal-proposition snapshot'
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
    op.execute("CREATE TRIGGER legal_source_authentications_runtime_authority_barrier BEFORE INSERT ON public.legal_source_authentications FOR EACH STATEMENT EXECUTE FUNCTION public.nlc_serialize_legal_authority_mutation()")

    # During rolling deployment, legacy application instances do not know
    # about the rescue write fence. Reject their writes at the database layer.
    # The new service takes this transaction-scoped advisory lock and sets the
    # marker; neither a spoofed GUC nor table locks can bypass the lock check.
    op.execute("""
        CREATE FUNCTION public.nlc_acquire_rescue_write_fence()
        RETURNS boolean
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        SET row_security = off
        AS $function$
        DECLARE
            previous_lock_timeout text;
        BEGIN
            previous_lock_timeout := current_setting('lock_timeout');
            PERFORM set_config('lock_timeout', '5s', true);
            DELETE FROM nlc_internal.nlc_runtime_snapshot_guards
             WHERE created_at < clock_timestamp() - interval '1 day';
            PERFORM pg_advisory_xact_lock(918273646);
            PERFORM set_config('lock_timeout', previous_lock_timeout, true);
            INSERT INTO nlc_internal.nlc_runtime_snapshot_guards (
                transaction_id, backend_pid, guard_kind
            ) VALUES (txid_current(), pg_backend_pid(), 'RESCUE_WRITE')
            ON CONFLICT (transaction_id, backend_pid, guard_kind)
            DO UPDATE SET created_at = EXCLUDED.created_at;
            PERFORM set_config('app.nlc_rescue_runtime', '0145', true);
            RETURN TRUE;
        END;
        $function$
    """)
    op.execute("""
        REVOKE ALL ON FUNCTION public.nlc_acquire_rescue_write_fence() FROM PUBLIC
    """)
    op.execute("""
        GRANT EXECUTE ON FUNCTION public.nlc_acquire_rescue_write_fence() TO nlc_app_role
    """)
    op.execute("""
        CREATE FUNCTION public.nlc_require_rescue_write_fence()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $function$
        DECLARE
            plan_company_id uuid;
            row_plan_id uuid;
            row_company_id uuid;
        BEGIN
            IF current_setting('app.nlc_rescue_runtime', true) IS DISTINCT FROM '0145'
               OR NOT EXISTS (
                    SELECT 1 FROM nlc_internal.nlc_runtime_snapshot_guards
                     WHERE transaction_id = txid_current()
                       AND backend_pid = pg_backend_pid()
                       AND guard_kind = 'RESCUE_WRITE'
               )
               OR NOT EXISTS (
                    SELECT 1
                      FROM pg_catalog.pg_locks
                     WHERE pid = pg_backend_pid()
                       AND locktype = 'advisory'
                       AND classid = 0
                       AND objid = 918273646
                       AND objsubid = 1
                       AND mode = 'ExclusiveLock'
                       AND granted
               ) THEN
                RAISE EXCEPTION
                    'Rescue plan and step writes require the database-verified runtime fence'
                    USING ERRCODE = '55000',
                          HINT = 'Upgrade the application instance before changing rescue work.';
            END IF;

            IF TG_TABLE_NAME = 'rescue_steps' AND TG_OP <> 'DELETE' THEN
                row_plan_id := NEW.rescue_plan_id;
                row_company_id := NEW.company_id;
                SELECT company_id INTO plan_company_id
                  FROM public.rescue_plans
                 WHERE id = row_plan_id;
                IF plan_company_id IS NULL OR plan_company_id <> row_company_id THEN
                    RAISE EXCEPTION 'Rescue step company must match its parent plan'
                        USING ERRCODE = '23514';
                END IF;
            END IF;

            IF TG_OP = 'DELETE' THEN
                RETURN OLD;
            END IF;
            RETURN NEW;
        END;
        $function$
    """)
    op.execute("""
        CREATE TRIGGER rescue_plans_require_runtime_fence
        BEFORE INSERT OR UPDATE OR DELETE ON public.rescue_plans
        FOR EACH ROW EXECUTE FUNCTION public.nlc_require_rescue_write_fence()
    """)
    op.execute("""
        CREATE TRIGGER rescue_steps_require_runtime_fence
        BEFORE INSERT OR UPDATE OR DELETE ON public.rescue_steps
        FOR EACH ROW EXECUTE FUNCTION public.nlc_require_rescue_write_fence()
    """)

    # Any change to the legal authority snapshot invalidates every cached
    # company score. Company APIs already require updated_at <= last_evaluated_at
    # for a score to be current, so this is a fail-closed global invalidation.
    op.execute("""
        CREATE FUNCTION public.nlc_invalidate_scores_after_legal_authority_change()
        RETURNS trigger
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        SET row_security = off
        AS $function$
        BEGIN
            UPDATE public.companies
               SET updated_at = clock_timestamp();
            RETURN NULL;
        END;
        $function$
    """)
    op.execute("""
        REVOKE ALL ON FUNCTION
            public.nlc_invalidate_scores_after_legal_authority_change()
        FROM PUBLIC
    """)
    for table in (
        "legal_proposition_versions",
        "legal_sources",
        "legal_reviewer_qualification_registry",
        "legal_source_authentications",
    ):
        op.execute(f"""
            CREATE TRIGGER {table}_invalidate_company_scores
            AFTER INSERT OR UPDATE OR DELETE ON public.{table}
            FOR EACH STATEMENT
            EXECUTE FUNCTION public.nlc_invalidate_scores_after_legal_authority_change()
        """)

    # Drain transactions that may have executed the pre-0145 lineage
    # trigger before replacing it with the serialized writer barrier. Preserve
    # the migration connection's configured timeout after the bounded wait.
    bind = op.get_bind()
    previous_lock_timeout = bind.execute(
        sa.text("SELECT current_setting('lock_timeout')")
    ).scalar_one()
    op.execute("SET LOCAL lock_timeout = '30s'")
    op.execute(
        "LOCK TABLE public.legal_proposition_versions IN ACCESS EXCLUSIVE MODE"
    )
    bind.execute(
        sa.text("SELECT set_config('lock_timeout', :previous_timeout, true)"),
        {"previous_timeout": previous_lock_timeout},
    )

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

            IF NEW.validation_state = 'VALIDATED' AND NOT EXISTS (
                SELECT 1 FROM public.legal_rule_assessment_scope AS scope
                 WHERE scope.rule_id = NEW.rule_id
                   AND scope.scope_class = 'IN_SCOPE_RJSC'
                   AND scope.score_eligible IS TRUE
                   AND scope.risk_eligible IS TRUE
                   AND scope.rescue_eligible IS TRUE
                   AND scope.release_eligible IS TRUE
            ) THEN
                RAISE EXCEPTION 'Only explicitly in-scope RJSC rules may receive product legal approval';
            END IF;
            IF NEW.validation_state = 'VALIDATED' THEN
                IF NEW.adjudication->>'approved_rule_id' IS DISTINCT FROM NEW.rule_id
                   OR NEW.adjudication->>'approved_by' IS DISTINCT FROM NEW.adjudication->>'reviewer_id'
                   OR lower(NEW.adjudication->>'approved_source_sha256') IS DISTINCT FROM lower(NEW.authority->>'source_sha256')
                   OR NEW.adjudication->>'approved_effective_from' IS DISTINCT FROM NEW.temporal->>'effective_from'
                   OR NEW.adjudication->'approved_effective_to_exclusive' IS DISTINCT FROM NEW.temporal->'effective_to_exclusive'
                   OR nullif(btrim(NEW.adjudication->>'approval_reference'), '') IS NULL
                   OR nullif(btrim(NEW.adjudication->>'reviewer_id'), '') IS NULL
                   OR nullif(btrim(NEW.adjudication->>'reviewer_qualification_evidence_ref'), '') IS NULL
                   OR NEW.adjudication->>'reviewer_qualification_verified' IS DISTINCT FROM 'true'
                   OR NEW.adjudication->>'reviewer_qualification_verified_by' IS NULL
                   OR NEW.adjudication->>'reviewer_qualification_verified_by' = NEW.adjudication->>'reviewer_id'
                   OR NEW.adjudication->>'approved_at' !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}T'
                   OR NEW.adjudication->>'expires_at' !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}T' THEN
                    RAISE EXCEPTION 'Validated legal proposition requires an exact, complete approval binding';
                END IF;
                IF (NEW.adjudication->>'approved_at')::timestamptz > now()
                   OR (NEW.adjudication->>'expires_at')::timestamptz <= now()
                   OR (NEW.adjudication->>'expires_at')::timestamptz <= (NEW.adjudication->>'approved_at')::timestamptz THEN
                    RAISE EXCEPTION 'Legal proposition approval must be current and unexpired';
                END IF;
                IF NOT EXISTS (
                    SELECT 1 FROM public.legal_reviewer_qualification_registry AS q
                     WHERE q.reviewer_id::text = NEW.adjudication->>'reviewer_id'
                       AND q.qualification_reference = NEW.adjudication->>'reviewer_qualification_evidence_ref'
                       AND lower(q.qualification_source_sha256) = lower(NEW.adjudication->>'reviewer_qualification_source_sha256')
                       AND q.verified_by::text = NEW.adjudication->>'reviewer_qualification_verified_by'
                       AND q.verification_status = 'VERIFIED'
                       AND q.reviewer_id <> q.verified_by
                       AND q.reviewer_id <> NEW.created_by
                       AND q.verified_by <> NEW.created_by
                ) THEN
                    RAISE EXCEPTION 'Legal proposition approval requires a current independently verified reviewer qualification';
                END IF;
                IF jsonb_typeof(NEW.authority->'source_record_ids') IS DISTINCT FROM 'array'
                   OR jsonb_array_length(NEW.authority->'source_record_ids') = 0
                   OR jsonb_typeof(NEW.temporal_versions) IS DISTINCT FROM 'array'
                   OR jsonb_array_length(NEW.temporal_versions) = 0 THEN
                    RAISE EXCEPTION 'Legal proposition approval requires primary and historical source artifacts';
                END IF;
                IF NOT EXISTS (
                    SELECT 1
                      FROM public.legal_rule_source_mappings AS m
                      JOIN public.legal_sources AS ls ON ls.id = m.source_id
                     WHERE m.id::text = NEW.adjudication->>'approved_mapping_id'
                       AND m.rule_id = NEW.rule_id
                       AND m.provision_citation = NEW.adjudication->>'approved_provision_citation'
                       AND lower(coalesce(ls.artifact_sha256, '')) = lower(NEW.authority->>'source_sha256')
                       AND ls.id::text IN (
                           SELECT jsonb_array_elements_text(NEW.authority->'source_record_ids')
                       )
                ) THEN
                    RAISE EXCEPTION 'Legal approval must bind one exact statutory-provision mapping to its source artifact';
                END IF;
                IF NEW.adjudication->'approved_temporal_versions' IS DISTINCT FROM (
                    SELECT jsonb_agg(
                        jsonb_build_object(
                            'version_id', version.value->'version_id',
                            'source_record_id', version.value->'source_record_id',
                            'source_sha256', lower(coalesce(version.value->>'source_sha256', '')),
                            'effective_from', version.value->'effective_from',
                            'effective_to_exclusive', version.value->'effective_to_exclusive'
                        ) ORDER BY version.ordinality
                    )
                    FROM jsonb_array_elements(NEW.temporal_versions)
                         WITH ORDINALITY AS version(value, ordinality)
                ) THEN
                    RAISE EXCEPTION 'Legal approval must bind every exact historical source and operative interval';
                END IF;
                IF EXISTS (
                    SELECT 1
                      FROM jsonb_array_elements_text(NEW.authority->'source_record_ids') AS source_ref(value)
                     WHERE NOT public.nlc_is_legal_source_artifact_authenticated(
                         source_ref.value, NEW.authority->>'source_sha256', NEW.created_by::text,
                         NEW.adjudication->>'reviewer_id',
                         NEW.adjudication->>'reviewer_qualification_verified_by'
                     )
                ) OR EXISTS (
                    SELECT 1
                      FROM jsonb_array_elements(NEW.temporal_versions) AS version(value)
                     WHERE coalesce(version.value->>'source_record_id', '') = ''
                        OR coalesce(version.value->>'effective_from', '') !~ '^\d{4}-\d{2}-\d{2}$'
                        OR (nullif(version.value->>'effective_to_exclusive', '') IS NOT NULL
                            AND version.value->>'effective_to_exclusive' !~ '^\d{4}-\d{2}-\d{2}$')
                        OR version.value->>'transitional_status' IS DISTINCT FROM 'RESOLVED'
                        OR version.value->>'legal_effect_status' IS NULL
                        OR version.value->>'legal_effect_status' NOT IN ('CONFIRMED_APPLIES','CONFIRMED_NO_EFFECT','CONFIRMED_REPEALED')
                        OR version.value->>'source_authentication_status' IS NULL
                        OR version.value->>'source_authentication_status' NOT IN ('VERIFIED_PRIMARY_SOURCE','AUTHENTICATED')
                        OR CASE
                            WHEN coalesce(version.value->>'effective_from', '') ~ '^\d{4}-\d{2}-\d{2}$'
                             AND coalesce(version.value->>'effective_to_exclusive', '') ~ '^\d{4}-\d{2}-\d{2}$'
                            THEN (version.value->>'effective_to_exclusive')::date <= (version.value->>'effective_from')::date
                            ELSE false
                           END
                        OR NOT public.nlc_is_legal_source_artifact_authenticated(
                            version.value->>'source_record_id', version.value->>'source_sha256',
                            NEW.created_by::text, NEW.adjudication->>'reviewer_id',
                            NEW.adjudication->>'reviewer_qualification_verified_by'
                        )
                ) THEN
                    RAISE EXCEPTION 'Legal proposition approval requires independently authenticated current source artifacts and resolved operative intervals';
                END IF;
            END IF;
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
    op.execute("DROP FUNCTION IF EXISTS public.nlc_lock_runtime_legal_propositions()")
    op.execute("DROP POLICY IF EXISTS legal_rule_assessment_scope_staff_read ON public.legal_rule_assessment_scope")
    op.drop_table("legal_rule_assessment_scope")
    op.execute("DROP TRIGGER IF EXISTS rescue_steps_require_runtime_fence ON public.rescue_steps")
    op.execute("DROP TRIGGER IF EXISTS rescue_plans_require_runtime_fence ON public.rescue_plans")
    op.execute("DROP FUNCTION IF EXISTS public.nlc_require_rescue_write_fence()")
    op.execute("DROP FUNCTION IF EXISTS public.nlc_acquire_rescue_write_fence()")
    for table in (
        "legal_proposition_versions",
        "legal_sources",
        "legal_reviewer_qualification_registry",
        "legal_source_authentications",
    ):
        op.execute(
            f"DROP TRIGGER IF EXISTS {table}_invalidate_company_scores "
            f"ON public.{table}"
        )
    op.execute(
        "DROP FUNCTION IF EXISTS "
        "public.nlc_invalidate_scores_after_legal_authority_change()"
    )
    op.execute("ALTER TABLE public.legal_proposition_versions DROP CONSTRAINT IF EXISTS ck_legal_proposition_approval_binding")
    op.execute("DROP TRIGGER IF EXISTS legal_source_authentications_runtime_authority_barrier ON public.legal_source_authentications")
    op.execute("DROP TRIGGER IF EXISTS legal_source_authentications_validate ON public.legal_source_authentications")
    op.execute("DROP TRIGGER IF EXISTS legal_source_authentications_append_only ON public.legal_source_authentications")
    op.execute("REVOKE ALL ON FUNCTION public.nlc_is_legal_source_artifact_authenticated(text,text,text,text,text) FROM nlc_app_role")
    op.execute("DROP FUNCTION IF EXISTS public.nlc_is_legal_source_artifact_authenticated(text,text,text,text,text)")
    op.execute("DROP FUNCTION IF EXISTS public.nlc_validate_legal_source_authentication()")
    op.execute("DROP FUNCTION IF EXISTS public.nlc_prevent_legal_source_authentication_mutation()")
    op.drop_index("ix_legal_source_authentication_source_hash_created", table_name="legal_source_authentications")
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
    op.execute("DROP INDEX IF EXISTS nlc_internal.ix_nlc_runtime_snapshot_guards_created_at")
    op.execute("DROP TABLE IF EXISTS nlc_internal.nlc_runtime_snapshot_guards")
    op.execute("DROP SCHEMA IF EXISTS nlc_internal")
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
>>>>>>> theirs
