from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "production-0112-to-0122-rehearsal.yml"


def _assignment_literal(tree: ast.AST, name: str):
    for node in ast.walk(tree):
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(
                isinstance(target, ast.Name) and target.id == name
                for target in targets
            ):
                return ast.literal_eval(node.value)
    raise AssertionError(f"Missing literal assignment: {name}")


def test_restored_rehearsal_stays_pinned_to_historical_production_head():
    revisions: set[str] = set()
    referenced: set[str] = set()
    for path in (ROOT / "alembic/versions").glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        revision = _assignment_literal(tree, "revision")
        down_revision = _assignment_literal(tree, "down_revision")
        revisions.add(revision)
        if isinstance(down_revision, str):
            referenced.add(down_revision)
        elif isinstance(down_revision, (tuple, list)):
            referenced.update(
                item for item in down_revision if isinstance(item, str)
            )

    heads = revisions - referenced
    assert heads == {EXPECTED_HEAD_REVISION}
    assert EXPECTED_HEAD_REVISION == "0133_agm_multi_extraordinary"
    repository_heads = revisions - referenced
    assert len(repository_heads) == 1
    assert EXPECTED_HEAD_REVISION == "0132_merge_legal_traceability_and_candidate_ledger"
    assert EXPECTED_HEAD_REVISION in revisions
    assert EXPECTED_HEAD_REVISION in referenced
    assert EXPECTED_START_REVISION == "0042_dedup_key"


def test_rehearsal_pre_0042_schema_matches_alembic_env_guard():
    env_tree = ast.parse(
        (ROOT / "alembic/env.py").read_text(encoding="utf-8"),
        filename="alembic/env.py",
    )
    guard = next(
        node for node in ast.walk(env_tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == "preflight_historical_evidence_schema"
    )
    expected_columns = next(
        ast.literal_eval(node.value)
        for node in ast.walk(guard)
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "expected_columns"
            for target in node.targets
        )
    )
    assert PRE_0042_REQUIRED_COLUMNS == expected_columns


def test_webhook_deliveries_preflight_uses_original_0037_shape():
    assert "updated_at" not in PRE_0042_REQUIRED_COLUMNS["webhook_deliveries"]
    assert "updated_at" in PRE_0042_REQUIRED_COLUMNS["webhook_endpoints"]
    assert "updated_at" in PRE_0042_REQUIRED_COLUMNS["rescue_audit_log"]
    assert "updated_at" in POST_MIGRATION_REQUIRED_COLUMNS["webhook_deliveries"]


def test_0115_identity_preflight_runs_after_upgrade_to_0114_and_before_head():
    source = (ROOT / "scripts/rehearse_restored_neon_branch.py").read_text(
        encoding="utf-8"
    )
    upgrade_0114 = source.index('["alembic", "upgrade", EXPECTED_PRE_IDENTITY_REVISION]')
    identity_preflight = source.index(
        "_preflight_legacy_rule_identities(conn)", upgrade_0114
    )
    upgrade_head = source.index('["alembic", "upgrade", "head"]', identity_preflight)

    assert EXPECTED_PRE_IDENTITY_REVISION == "0114_annual_return_filing_status_provenance"
    assert upgrade_0114 < identity_preflight < upgrade_head


def test_rehearsal_requires_finding_binding_schema_and_forced_rls_audit():
    assert POST_MIGRATION_REQUIRED_COLUMNS["compliance_finding_bindings"] >= {
        "company_id", "compliance_flag_id", "evaluation_run_id",
        "canonical_rule_id", "revision_id", "finding_snapshot_hash",
        "finding_snapshot_canonical", "evidence_manifest_canonical",
    }
    assert POST_MIGRATION_REQUIRED_COLUMNS["compliance_finding_evidence"] >= {
        "company_id", "company_fact_id", "fact_value_snapshot",
        "document_sha256", "evidence_hash",
        "fact_value_canonical", "evidence_canonical",
    }


def test_rehearsal_rejects_any_membership_involving_app_or_audit_roles():
    assert EXPECTED_PROVIDER_MEMBERSHIPS == set()

def test_role_security_preflight_runs_before_any_alembic_migration():
    source = (ROOT / "scripts/rehearse_restored_neon_branch.py").read_text(
        encoding="utf-8"
    )
    role_preflight = source.index("_preflight_restricted_role_security(conn)")
    upgrade_0114 = source.index(
        '["alembic", "upgrade", EXPECTED_PRE_IDENTITY_REVISION]'
    )
    upgrade_head = source.index('["alembic", "upgrade", "head"]')

    assert role_preflight < upgrade_0114 < upgrade_head
    assert 'report["migration_applied"] = False' in source[role_preflight:upgrade_0114]
    assert '"BLOCKED_ROLE_SECURITY"' in source

class _FakeRoleConnection:
    def __init__(self, roles, memberships):
        self.roles = roles
        self.memberships = memberships

    async def fetch(self, query):
        if "FROM pg_auth_members membership" in query:
            return self.memberships
        return self.roles


def _role_row(name, *, inherit=False):
    return {
        "rolname": name,
        "rolcanlogin": True,
        "rolsuper": False,
        "rolcreatedb": False,
        "rolcreaterole": False,
        "rolinherit": inherit,
        "rolreplication": False,
        "rolbypassrls": False,
    }



def test_retired_neon_snapshot_workflow_is_inert_and_contains_no_legacy_target():
    workflow = (
        ROOT / ".github" / "workflows" / "neon-restored-snapshot-rehearsal.yml"
    ).read_text(encoding="utf-8")
    assert '"0125 requires exactly 85 active catalogue rows "' in source
    assert '"0124 requires exactly 85 active catalogue rows "' not in source


def test_production_parity_audit_is_pinned_to_the_repository_head():
    assert PRODUCTION_AUDIT_EXPECTED_REVISION == EXPECTED_HEAD_REVISION
    assert PRODUCTION_AUDIT_EXPECTED_REVISION == "0133_agm_multi_extraordinary"


def test_production_rehearsal_requires_exact_0112_baseline_and_rejects_resume():
    source = (ROOT / "scripts/rehearse_production_0112_to_0128.py").read_text(
        encoding="utf-8"
    )
    assert 'START_REVISION = "0112_runtime_acl_and_alembic_rls"' in source
    assert 'HEAD_REVISION = "0133_agm_multi_extraordinary"' in source
    assert "Fresh disposable rehearsal must start at exactly" in source
    assert "if revisions != [START_REVISION]:" in source
    assert "verified_existing_rehearsal" not in source
    assert "resumable =" not in source

    assert "if: false" in workflow
    assert "rapid-bonus-26545234" not in workflow
    assert "br-little-cake-aovrrz0y" not in workflow
    assert "NLC_RESTORED_REHEARSAL_DATABASE_URL" not in workflow


def test_backup_restore_drill_uses_current_winter_river_upgrade_rehearsal():
    workflow = (
        ROOT / ".github" / "workflows" / "backup-restore-drill.yml"
    ).read_text(encoding="utf-8")
    assert 'http_status" == "423"' in workflow
    assert "Retry-After" in workflow
    assert "deadline=$((SECONDS + 300))" in workflow
    assert "NLC_EXPECTED_SOURCE_SHA" in workflow
    assert "upload-artifact@v4" in workflow
    assert 'BRANCH_NAME="nlc-0133-candidate-rehearsal-' in workflow
    assert "artifacts/neon-production-0112-to-0133.json" in workflow

    assert "scripts/rehearse_neon_staging_upgrade.py" in workflow
    assert "scripts/rehearse_restored_neon_branch.py" not in workflow
    assert "NLC_RESTORED_REHEARSAL_DATABASE_URL" not in workflow


def test_current_upgrade_rehearsal_targets_single_0152_head():
    script = (
        ROOT / "scripts" / "rehearse_neon_staging_upgrade.py"
    ).read_text(encoding="utf-8")

    assert 'PROJECT_ID = "winter-river-11333171"' in script
    assert 'PARENT_BRANCH_ID = "br-sweet-grass-bi0r2b5e"' in script
    assert 'EXPECTED_HEAD = "0152_immutable_rjsc_filing_verification"' in script
