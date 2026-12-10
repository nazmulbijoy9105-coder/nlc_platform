"""Least-privilege regression tests for the production rule-parity principal."""
from __future__ import annotations
import os
import asyncpg
import pytest

pytestmark = [pytest.mark.integration]


@pytest.mark.asyncio
async def test_rule_parity_role_is_login_and_can_read_only_the_audit_view():
    admin = await asyncpg.connect(os.environ["DATABASE_URL_TEST"].replace("+asyncpg", "", 1))
    audit = await asyncpg.connect(os.environ["AUDIT_DATABASE_URL"].replace("+asyncpg", "", 1))
    try:
        role = await admin.fetchrow("""
            SELECT rolcanlogin, rolsuper, rolcreatedb, rolcreaterole,
                   rolinherit, rolreplication, rolbypassrls
            FROM pg_roles WHERE rolname='nlc_ci_audit_role'
        """)
        assert role is not None
        assert role["rolcanlogin"] is True
        assert role["rolsuper"] is False
        assert role["rolcreatedb"] is False
        assert role["rolcreaterole"] is False
        assert role["rolinherit"] is False
        assert role["rolreplication"] is False
        assert role["rolbypassrls"] is False

        definition = await admin.fetchval(
            "SELECT pg_get_viewdef('audit.active_legal_rule_ids'::regclass, true)"
        )
        normalized = " ".join(definition.lower().split())
        assert "verification_status" in normalized and "verified" in normalized
        invalid = await admin.fetchval("""
            SELECT count(*) FROM audit.active_legal_rule_ids visible
            JOIN public.legal_rules rule USING (rule_id)
            WHERE rule.verification_status <> 'VERIFIED' OR rule.is_active IS NOT TRUE
        """)
        assert invalid == 0

        assert await audit.fetchval("SELECT current_user") == "nlc_ci_audit_role"
        assert await audit.fetchval("SELECT count(*) FROM audit.active_legal_rule_ids") is not None
        assert await audit.fetchval("SELECT has_schema_privilege(current_user,'audit','CREATE')") is False
        for privilege in ("INSERT","UPDATE","DELETE","TRUNCATE","REFERENCES","TRIGGER"):
            assert await audit.fetchval(
                "SELECT has_table_privilege(current_user,'audit.active_legal_rule_ids',$1)", privilege
            ) is False

        definers = await audit.fetch("""
            SELECT p.oid::regprocedure::text FROM pg_proc p
            JOIN pg_namespace n ON n.oid=p.pronamespace
            WHERE n.nspname='public' AND p.prosecdef IS TRUE
              AND has_function_privilege(current_user,p.oid,'EXECUTE')
            ORDER BY 1
        """)
        assert definers == []
        for privilege in ("SELECT","INSERT","UPDATE","DELETE","TRUNCATE","REFERENCES","TRIGGER"):
            assert await audit.fetchval(
                "SELECT has_table_privilege(current_user,'public.companies',$1)", privilege
            ) is False
        relation_privileges = await audit.fetch("""
            SELECT c.relname,p.privilege FROM pg_class c
            JOIN pg_namespace n ON n.oid=c.relnamespace
            CROSS JOIN (VALUES ('SELECT'),('INSERT'),('UPDATE'),('DELETE'),
                        ('TRUNCATE'),('REFERENCES'),('TRIGGER')) p(privilege)
            WHERE n.nspname='public' AND c.relkind IN ('r','p','v','m','f')
              AND has_table_privilege(current_user,c.oid,p.privilege)
            ORDER BY 1,2
        """)
        assert relation_privileges == []
        sequence_privileges = await audit.fetch("""
            SELECT c.relname,p.privilege FROM pg_class c
            JOIN pg_namespace n ON n.oid=c.relnamespace
            CROSS JOIN (VALUES ('USAGE'),('SELECT'),('UPDATE')) p(privilege)
            WHERE n.nspname='public' AND c.relkind='S'
              AND has_sequence_privilege(current_user,c.oid,p.privilege)
            ORDER BY 1,2
        """)
        assert sequence_privileges == []
        assert await audit.fetchval("SELECT has_schema_privilege(current_user,'public','CREATE')") is False
        memberships = await audit.fetch("""
            SELECT parent.rolname,member.rolname FROM pg_auth_members m
            JOIN pg_roles parent ON parent.oid=m.roleid
            JOIN pg_roles member ON member.oid=m.member
            WHERE member.rolname=current_user OR parent.rolname=current_user
        """)
        assert memberships == []
    finally:
        await audit.close()
        await admin.close()
