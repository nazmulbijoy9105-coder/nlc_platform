-- NLC four-role hardening and evidence-integrity gate.
-- Run as the authorised database owner on an isolated restored branch first.
-- This is a forward operational repair; it does not alter legal/scoring release flags.
--
-- Role contract:
--   nlc_migration_user  LOGIN, NOINHERIT, NOBYPASSRLS; SET-only membership to owner.
--   nlc_migration_owner NOLOGIN, BYPASSRLS; controlled object owner for migrations.
--   nlc_app_role        LOGIN, NOINHERIT, NOBYPASSRLS; no DDL or owner membership.
--   nlc_ci_audit_role   LOGIN, NOINHERIT, NOBYPASSRLS; read-only inventory view only.
--
-- Never put role passwords in this file. Provision credentials out-of-band.

DO $preflight$
BEGIN
    IF current_user NOT IN ('neondb_owner', 'postgres') THEN
        RAISE EXCEPTION 'Run as authorised database owner; observed %', current_user;
    END IF;
    IF current_setting('server_version_num')::int < 160000 THEN
        RAISE EXCEPTION 'NLC role membership gate requires PostgreSQL 16+';
    END IF;
    IF EXISTS (
        SELECT required.role_name
          FROM unnest(ARRAY[
              'nlc_migration_user',
              'nlc_migration_owner',
              'nlc_app_role',
              'nlc_ci_audit_role'
          ]) AS required(role_name)
         WHERE NOT EXISTS (
             SELECT 1 FROM pg_roles r WHERE r.rolname = required.role_name
         )
    ) THEN
        RAISE EXCEPTION 'One or more of the four required NLC roles are missing';
    END IF;
    IF to_regclass('audit.legal_rule_registry_inventory') IS NULL THEN
        RAISE EXCEPTION 'Required read-only audit view is missing';
    END IF;
    IF to_regclass('public.legal_rule_revision_candidates') IS NULL THEN
        RAISE EXCEPTION 'Canonical candidate ledger is missing; apply its migration first';
    END IF;
    IF to_regprocedure('public.canonical_jsonb_text(jsonb)') IS NULL THEN
        RAISE EXCEPTION 'Canonical JSON function is missing; refusing integrity verification';
    END IF;
END
$preflight$;

-- Keep the migration login distinct from its NOLOGIN object-owner role.
ALTER ROLE nlc_migration_owner
    WITH NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT BYPASSRLS NOREPLICATION;
ALTER ROLE nlc_migration_user
    WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS NOREPLICATION;
ALTER ROLE nlc_app_role
    WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS NOREPLICATION;
ALTER ROLE nlc_ci_audit_role
    WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS NOREPLICATION;

-- Remove accidental role memberships from the application and audit identities.
-- Preserve only the provider-managed neondb_owner membership granted by cloud_admin.
DO $memberships$
DECLARE m record;
BEGIN
    FOR m IN
        SELECT granted.rolname AS granted_name, member.rolname AS member_name
          FROM pg_auth_members am
          JOIN pg_roles granted ON granted.oid = am.roleid
          JOIN pg_roles member ON member.oid = am.member
          JOIN pg_roles grantor ON grantor.oid = am.grantor
         WHERE (member.rolname IN ('nlc_app_role','nlc_ci_audit_role')
             OR granted.rolname IN ('nlc_app_role','nlc_ci_audit_role'))
           AND NOT (
               member.rolname = 'neondb_owner'
               AND granted.rolname IN ('nlc_app_role','nlc_ci_audit_role')
               AND grantor.rolname = 'cloud_admin'
           )
    LOOP
        EXECUTE format('REVOKE %I FROM %I', m.granted_name, m.member_name);
    END LOOP;
END
$memberships$;

-- Migration login receives SET, never inherited, owner membership.
DO $migration_memberships$
DECLARE m record;
BEGIN
    FOR m IN
        SELECT granted.rolname AS granted_name
          FROM pg_auth_members am
          JOIN pg_roles granted ON granted.oid = am.roleid
          JOIN pg_roles member ON member.oid = am.member
         WHERE member.rolname = 'nlc_migration_user'
           AND granted.rolname <> 'nlc_migration_owner'
    LOOP
        EXECUTE format('REVOKE %I FROM nlc_migration_user', m.granted_name);
    END LOOP;
END
$migration_memberships$;
GRANT nlc_migration_owner TO nlc_migration_user
    WITH ADMIN FALSE, INHERIT FALSE, SET TRUE;

-- The migration login has no direct DDL/DML path; it must SET ROLE to owner.
REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA public, nlc_private, audit
    FROM nlc_migration_user;
REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public, nlc_private, audit
    FROM nlc_migration_user;
REVOKE CREATE ON SCHEMA public, audit, nlc_private FROM nlc_migration_user;
GRANT USAGE ON SCHEMA public, audit, nlc_private TO nlc_migration_user;
GRANT SELECT ON ALL TABLES IN SCHEMA public, nlc_private, audit TO nlc_migration_user;
GRANT SELECT ON ALL SEQUENCES IN SCHEMA public, nlc_private, audit TO nlc_migration_user;

-- The application role cannot create objects or assume privileged roles.
REVOKE CREATE ON SCHEMA public, audit, nlc_private FROM nlc_app_role;
DO $database_acl$
BEGIN
    EXECUTE format(
        'REVOKE CREATE ON DATABASE %I FROM nlc_app_role',
        current_database()
    );
    EXECUTE format(
        'REVOKE CREATE ON DATABASE %I FROM nlc_migration_user',
        current_database()
    );
END
$database_acl$;

-- Audit is a dedicated login with no inherited privileges and no base-table access.
REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA public, nlc_private, audit
    FROM nlc_ci_audit_role;
REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public, nlc_private, audit
    FROM nlc_ci_audit_role;
REVOKE CREATE ON SCHEMA public, nlc_private, audit FROM nlc_ci_audit_role;
GRANT USAGE ON SCHEMA audit TO nlc_ci_audit_role;
GRANT SELECT ON TABLE audit.legal_rule_registry_inventory TO nlc_ci_audit_role;
ALTER ROLE nlc_ci_audit_role SET default_transaction_read_only = on;

-- Do not let PUBLIC inherit the audit projection.
REVOKE ALL PRIVILEGES ON TABLE audit.legal_rule_registry_inventory FROM PUBLIC;

-- Verify role separation, privilege boundaries and the canonical ledger digest.
DO $verify$
DECLARE
    bad_memberships integer;
    bad_candidate_rows bigint;
    candidate_rows bigint;
BEGIN
    IF EXISTS (
        SELECT 1 FROM pg_roles
         WHERE rolname='nlc_app_role'
           AND (rolsuper OR rolcreatedb OR rolcreaterole OR rolinherit
                OR rolbypassrls OR rolreplication OR NOT rolcanlogin)
    ) THEN
        RAISE EXCEPTION 'Application role attributes violate least-privilege contract';
    END IF;

    IF EXISTS (
        SELECT 1 FROM pg_roles
         WHERE rolname='nlc_migration_user'
           AND (rolsuper OR rolcreatedb OR rolcreaterole OR rolinherit
                OR rolbypassrls OR rolreplication OR NOT rolcanlogin)
    ) THEN
        RAISE EXCEPTION 'Migration login attributes violate least-privilege contract';
    END IF;

    IF EXISTS (
        SELECT 1 FROM pg_roles
         WHERE rolname='nlc_migration_owner'
           AND (rolsuper OR rolcanlogin OR NOT rolbypassrls
                OR rolcreatedb OR rolcreaterole OR rolinherit)
    ) THEN
        RAISE EXCEPTION 'Migration owner role attributes violate owner contract';
    END IF;

    IF EXISTS (
        SELECT 1 FROM pg_roles
         WHERE rolname='nlc_ci_audit_role'
           AND (rolsuper OR rolcreatedb OR rolcreaterole OR rolinherit
                OR rolbypassrls OR rolreplication OR NOT rolcanlogin)
    ) THEN
        RAISE EXCEPTION 'Audit role attributes violate least-privilege contract';
    END IF;

    SELECT count(*) INTO bad_memberships
      FROM pg_auth_members am
      JOIN pg_roles granted ON granted.oid=am.roleid
      JOIN pg_roles member ON member.oid=am.member
     WHERE granted.rolname='nlc_migration_owner'
       AND member.rolname='nlc_migration_user'
       AND (am.admin_option OR am.inherit_option OR NOT am.set_option);
    IF bad_memberships <> 0 OR (
        SELECT count(*) FROM pg_auth_members am
        JOIN pg_roles granted ON granted.oid=am.roleid
        JOIN pg_roles member ON member.oid=am.member
        WHERE granted.rolname='nlc_migration_owner'
          AND member.rolname='nlc_migration_user'
    ) <> 1 THEN
        RAISE EXCEPTION 'Migration login must have exactly one SET-only owner membership';
    END IF;

    IF has_schema_privilege('nlc_app_role','public','CREATE')
       OR has_schema_privilege('nlc_app_role','audit','CREATE')
       OR has_schema_privilege('nlc_app_role','nlc_private','CREATE')
       OR has_database_privilege('nlc_app_role',current_database(),'CREATE') THEN
        RAISE EXCEPTION 'Application role has forbidden DDL privileges';
    END IF;

    IF has_table_privilege('nlc_ci_audit_role','public.legal_rule_revision_candidates','SELECT')
       OR has_table_privilege('nlc_ci_audit_role','public.legal_rules','SELECT')
       OR NOT has_table_privilege('nlc_ci_audit_role','audit.legal_rule_registry_inventory','SELECT') THEN
        RAISE EXCEPTION 'Audit role must have view-only access and no direct base-table SELECT';
    END IF;

    IF has_table_privilege('nlc_ci_audit_role','audit.legal_rule_registry_inventory','INSERT')
       OR has_table_privilege('nlc_ci_audit_role','audit.legal_rule_registry_inventory','UPDATE')
       OR has_table_privilege('nlc_ci_audit_role','audit.legal_rule_registry_inventory','DELETE')
       OR has_table_privilege('nlc_ci_audit_role','audit.legal_rule_registry_inventory','TRUNCATE') THEN
        RAISE EXCEPTION 'Audit role has a write privilege on the inventory view';
    END IF;

    SELECT count(*),
           count(*) FILTER (
               WHERE definition_canonical_text <>
                         public.canonical_jsonb_text(definition_json)
                  OR definition_sha256 <>
                         encode(sha256(convert_to(definition_canonical_text,'UTF8')),'hex')
           )
      INTO candidate_rows, bad_candidate_rows
      FROM public.legal_rule_revision_candidates;

    IF bad_candidate_rows <> 0 THEN
        RAISE EXCEPTION 'Canonical JSON/SHA-256 integrity mismatch in % candidate rows',
            bad_candidate_rows;
    END IF;

    RAISE NOTICE 'NLC four-role gate passed; candidate ledger rows checked: %',
        candidate_rows;
END
$verify$;

-- Release flags deliberately remain controlled by the legal evidence gate.
-- This script does not authorise legal release or score release.
