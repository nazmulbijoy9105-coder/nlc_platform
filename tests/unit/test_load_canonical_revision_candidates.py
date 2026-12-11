import asyncio
import hashlib
import json
from pathlib import Path

import pytest

from app.rule_engine.canonical_identity import canonical_definition_hash, canonical_definition_json
import scripts.build_canonical_revision_candidates as exporter
import scripts.load_canonical_revision_candidates as loader
from scripts.build_canonical_revision_candidates import build_candidate_manifest
from scripts.load_canonical_revision_candidates import (
    _assert_candidate_ledger_security,
    _assert_isolated_target,
    _assert_stored_candidate_matches,
    _load_manifest,
)


def _pin_git(monkeypatch, commit, blob):
    def fake_git(*args):
        if args == ("rev-parse", "HEAD"):
            return commit
        if len(args) == 2 and args[0] == "rev-parse" and args[1].startswith(f"{commit}:"):
            return blob
        if len(args) == 2 and args[0] == "hash-object" and args[1] in exporter.SOURCE_DEPENDENCY_PATHS:
            return blob
        if len(args) == 4 and args[:2] == ("status", "--porcelain") and args[2] == "--" and args[3] in exporter.SOURCE_DEPENDENCY_PATHS:
            return ""
        raise AssertionError(f"Unexpected git invocation: {args!r}")

    monkeypatch.setattr(exporter, "_git", fake_git)


def _pin_loader_git(monkeypatch, commit, blob):
    def fake_git(*args):
        if args == ("rev-parse", "HEAD"):
            return commit
        if len(args) == 2 and args[0] == "rev-parse" and args[1].startswith(f"{commit}:"):
            return blob
        if len(args) == 2 and args[0] == "hash-object" and args[1] in loader.SOURCE_DEPENDENCY_PATHS:
            return blob
        if len(args) == 4 and args[:2] == ("status", "--porcelain") and args[2] == "--" and args[3] in loader.SOURCE_DEPENDENCY_PATHS:
            return ""
        raise AssertionError(f"Unexpected loader git invocation: {args!r}")

    monkeypatch.setattr(loader, "_git", fake_git)


def test_loader_accepts_exact_pinned_85_rule_manifest(monkeypatch, tmp_path):
    _pin_git(monkeypatch, "a" * 40, "b" * 40)
    _pin_loader_git(monkeypatch, "a" * 40, "b" * 40)
    manifest = build_candidate_manifest()
    path = tmp_path / "candidates.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")

    loaded = _load_manifest(path)

    assert loaded["candidate_count"] == 85
    assert len(loaded["candidates"]) == 85


def test_loader_rejects_manifest_with_missing_candidate(monkeypatch, tmp_path):
    _pin_git(monkeypatch, "a" * 40, "b" * 40)
    _pin_loader_git(monkeypatch, "a" * 40, "b" * 40)
    manifest = build_candidate_manifest()
    manifest["candidates"].pop()
    path = tmp_path / "candidates.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(RuntimeError, match="exactly 85"):
        _load_manifest(path)


def test_loader_rejects_candidate_with_invented_legal_date(monkeypatch, tmp_path):
    _pin_git(monkeypatch, "a" * 40, "b" * 40)
    _pin_loader_git(monkeypatch, "a" * 40, "b" * 40)
    manifest = build_candidate_manifest()
    manifest["candidates"][0]["proposed_effective_from"] = "1994-09-12"
    path = tmp_path / "candidates.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(RuntimeError, match="unauthorised legal/evaluator field"):
        _load_manifest(path)


def test_loader_rejects_candidate_with_tampered_definition_digest(monkeypatch, tmp_path):
    _pin_git(monkeypatch, "a" * 40, "b" * 40)
    _pin_loader_git(monkeypatch, "a" * 40, "b" * 40)
    manifest = build_candidate_manifest()
    manifest["candidates"][0]["definition_sha256"] = "0" * 64
    path = tmp_path / "candidates.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(RuntimeError, match="definition SHA-256 mismatch"):
        _load_manifest(path)

def test_loader_rejects_rehashed_definition_that_differs_from_pinned_registry(monkeypatch, tmp_path):
    _pin_git(monkeypatch, "a" * 40, "b" * 40)
    _pin_loader_git(monkeypatch, "a" * 40, "b" * 40)
    manifest = build_candidate_manifest()
    row = manifest["candidates"][0]
    row["definition_json"]["tampered_extension"] = "not in registry"
    row["definition_canonical_text"] = canonical_definition_json(row["definition_json"])
    row["definition_sha256"] = canonical_definition_hash(row["definition_json"])
    path = tmp_path / "candidates.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(RuntimeError, match="does not match the pinned canonical registry"):
        _load_manifest(path)


def test_loader_rejects_dirty_working_source_even_when_manifest_commit_matches(monkeypatch, tmp_path):
    _pin_git(monkeypatch, "a" * 40, "b" * 40)
    _pin_loader_git(monkeypatch, "a" * 40, "b" * 40)
    original_git = loader._git

    def dirty_git(*args):
        if args == ("hash-object", "app/rule_engine/canonical_identity.py"):
            return "c" * 40
        return original_git(*args)

    monkeypatch.setattr(loader, "_git", dirty_git)
    manifest = build_candidate_manifest()
    path = tmp_path / "candidates.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(RuntimeError, match="clean checked-out source"):
        _load_manifest(path)


def test_disposable_neon_branch_requires_exact_ephemeral_run_metadata(monkeypatch):
    monkeypatch.setenv("NEON_API_KEY", "test-api-key")
    monkeypatch.setenv("GITHUB_RUN_ID", "123456")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")
    monkeypatch.setenv("NEON_PARENT_BRANCH_ID", loader.REHEARSAL_PARENT_BRANCH_ID)

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback):
            return False

        def read(self):
            return json.dumps({"branch": {
                "id": "br-target",
                "project_id": loader.PROJECT_ID,
                "parent_id": loader.REHEARSAL_PARENT_BRANCH_ID,
                "name": "nlc-0133-candidate-rehearsal-123456-2",
                "default": False,
                "protected": False,
            }}).encode()

    monkeypatch.setattr(loader.urllib.request, "urlopen", lambda request, timeout: FakeResponse())
    loader._assert_disposable_neon_branch("br-target")


@pytest.mark.parametrize("change", [
    {"default": None},
    {"default": True},
    {"protected": True},
    {"parent_id": "br-shared"},
    {"name": "shared-branch"},
])
def test_disposable_neon_branch_rejects_non_ephemeral_or_unverified_metadata(monkeypatch, change):
    monkeypatch.setenv("NEON_API_KEY", "test-api-key")
    monkeypatch.setenv("GITHUB_RUN_ID", "123456")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")
    monkeypatch.setenv("NEON_PARENT_BRANCH_ID", loader.REHEARSAL_PARENT_BRANCH_ID)
    metadata = {
        "id": "br-target",
        "project_id": loader.PROJECT_ID,
        "parent_id": loader.REHEARSAL_PARENT_BRANCH_ID,
        "name": "nlc-0133-candidate-rehearsal-123456-2",
        "default": False,
        "protected": False,
    }
    metadata.update(change)

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback):
            return False

        def read(self):
            return json.dumps({"branch": metadata}).encode()

    monkeypatch.setattr(loader.urllib.request, "urlopen", lambda request, timeout: FakeResponse())
    with pytest.raises(RuntimeError, match="not the exact non-default"):
        loader._assert_disposable_neon_branch("br-target")


def test_loader_rejects_production_branch_even_when_environment_claims_isolated():
    identity = {
        "session_user": "nlc_migration_user",
        "current_user": "nlc_migration_user",
        "database": "neondb",
        "project_id": loader.PROJECT_ID,
        "branch_id": loader.PRODUCTION_BRANCH_ID,
        "login_superuser": False,
        "login_createdb": False,
        "login_createrole": False,
        "login_inherit": False,
        "login_replication": False,
        "login_bypassrls": False,
        "can_set_migration_owner": True,
    }
    with pytest.raises(RuntimeError, match="pinned production Neon branch"):
        _assert_isolated_target(identity, loader.PRODUCTION_BRANCH_ID)


def test_loader_requires_exact_non_production_branch_identity():
    identity = {
        "session_user": "nlc_migration_user",
        "current_user": "nlc_migration_user",
        "database": "neondb",
        "project_id": loader.PROJECT_ID,
        "branch_id": "br-actual-target",
        "login_superuser": False,
        "login_createdb": False,
        "login_createrole": False,
        "login_inherit": False,
        "login_replication": False,
        "login_bypassrls": False,
        "can_set_migration_owner": True,
    }
    _assert_isolated_target(identity, "br-actual-target")
    with pytest.raises(RuntimeError, match="does not match"):
        _assert_isolated_target(identity, "br-other-target")


def test_stored_candidate_verification_rejects_tampered_definition_and_evidence():
    candidate = build_candidate_manifest()["candidates"][0]
    source_key = "git:" + "a" * 40 + ":" + "b" * 40
    stored = {
        "jurisdiction": candidate["jurisdiction"],
        "source_namespace": candidate["source_namespace"],
        "historical_rule_id": candidate["historical_rule_id"],
        "source_revision_key": source_key,
        "canonical_rule_id": None,
        "candidate_revision_number": None,
        "proposed_effective_from": None,
        "proposed_effective_to": None,
        "legal_source_ref": None,
        "legal_source_sha256": None,
        "definition_json": json.dumps(candidate["definition_json"]),
        "definition_canonical_text": candidate["definition_canonical_text"],
        "definition_sha256": candidate["definition_sha256"],
        "evaluator_name": None,
        "evaluator_version": None,
        "evaluator_artifact_sha256": None,
        "candidate_status": "SOURCE_CANDIDATE",
        "review_notes": candidate["review_notes"],
        "evidence_json": json.dumps(candidate["evidence_json"]),
        "candidate_sequence": 1,
        "created_by": "canonical-candidate-loader",
    }
    _assert_stored_candidate_matches(stored, candidate, source_key)

    stored["definition_json"] = json.dumps({"tampered": True})
    with pytest.raises(RuntimeError, match="Stored candidate definition mismatch"):
        _assert_stored_candidate_matches(stored, candidate, source_key)

    stored["definition_json"] = json.dumps(candidate["definition_json"])
    altered_evidence = dict(candidate["evidence_json"])
    altered_evidence["score_eligibility"] = True
    stored["evidence_json"] = json.dumps(altered_evidence)
    with pytest.raises(RuntimeError, match="Stored candidate evidence mismatch"):
        _assert_stored_candidate_matches(stored, candidate, source_key)


class _FakePostgresError(Exception):
    pass


class _FakeTransaction:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False


class _FakeAppendOnlyConnection:
    def __init__(self):
        self.calls = []

    def transaction(self):
        return _FakeTransaction()

    async def execute(self, sql, *args):
        self.calls.append((sql, args))
        raise _FakePostgresError("legal_rule_revision_candidates is append-only")


def test_append_only_guard_probes_use_selected_candidate_id(monkeypatch):
    connection = _FakeAppendOnlyConnection()
    monkeypatch.setattr(loader.asyncpg, "PostgresError", _FakePostgresError)

    result = asyncio.run(loader._verify_append_only_guards(connection, "candidate-uuid"))

    assert result == {
        "update_rejected": True,
        "delete_rejected": True,
        "truncate_rejected": True,
    }
    assert len(connection.calls) == 3
    assert connection.calls[0][0].lstrip().startswith("UPDATE public.legal_rule_revision_candidates")
    assert connection.calls[0][1] == ("candidate-uuid",)
    assert connection.calls[1][0].lstrip().startswith("DELETE FROM public.legal_rule_revision_candidates")
    assert connection.calls[1][1] == ("candidate-uuid",)
    assert connection.calls[2][0].lstrip().startswith("TRUNCATE TABLE public.legal_rule_revision_candidates")
    assert connection.calls[2][1] == ()



def test_loader_rejects_manifest_with_different_checked_out_commit(monkeypatch, tmp_path):
    _pin_git(monkeypatch, "a" * 40, "b" * 40)
    _pin_loader_git(monkeypatch, "c" * 40, "b" * 40)
    manifest = build_candidate_manifest()
    path = tmp_path / "candidates.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(RuntimeError, match="current checked-out HEAD"):
        _load_manifest(path)


def test_loader_rejects_manifest_with_different_committed_source_blob(monkeypatch, tmp_path):
    _pin_git(monkeypatch, "a" * 40, "b" * 40)
    _pin_loader_git(monkeypatch, "a" * 40, "c" * 40)
    manifest = build_candidate_manifest()
    path = tmp_path / "candidates.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(RuntimeError, match="source blob does not match"):
        _load_manifest(path)




def test_loader_rejects_privileged_migration_login_even_with_expected_role_names():
    identity = {
        "session_user": "nlc_migration_user",
        "current_user": "nlc_migration_user",
        "database": "neondb",
        "project_id": loader.PROJECT_ID,
        "branch_id": "br-actual-target",
        "login_superuser": True,
        "login_createdb": False,
        "login_createrole": False,
        "login_inherit": False,
        "login_replication": False,
        "login_bypassrls": False,
        "can_set_migration_owner": True,
    }
    with pytest.raises(RuntimeError, match="migration login must be NOSUPERUSER"):
        _assert_isolated_target(identity, "br-actual-target")


def test_loader_requires_explicit_set_membership_in_migration_owner():
    identity = {
        "session_user": "nlc_migration_user",
        "current_user": "nlc_migration_user",
        "database": "neondb",
        "project_id": loader.PROJECT_ID,
        "branch_id": "br-actual-target",
        "login_superuser": False,
        "login_createdb": False,
        "login_createrole": False,
        "login_inherit": False,
        "login_replication": False,
        "login_bypassrls": False,
        "can_set_migration_owner": False,
    }
    with pytest.raises(RuntimeError, match="explicit SET-only membership"):
        _assert_isolated_target(identity, "br-actual-target")


def test_loader_rejects_noncanonical_json_even_when_hash_matches_supplied_text(monkeypatch, tmp_path):
    _pin_git(monkeypatch, "a" * 40, "b" * 40)
    _pin_loader_git(monkeypatch, "a" * 40, "b" * 40)
    manifest = build_candidate_manifest()
    row = manifest["candidates"][0]
    noncanonical = json.dumps(row["definition_json"], ensure_ascii=False, indent=2)
    row["definition_canonical_text"] = noncanonical
    row["definition_sha256"] = hashlib.sha256(noncanonical.encode("utf-8")).hexdigest()
    path = tmp_path / "candidates.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(RuntimeError, match="canonical text mismatch"):
        _load_manifest(path)


def test_loader_rejects_dirty_git_status_even_when_working_blob_matches(monkeypatch, tmp_path):
    _pin_git(monkeypatch, "a" * 40, "b" * 40)
    _pin_loader_git(monkeypatch, "a" * 40, "b" * 40)
    manifest = build_candidate_manifest()
    path = tmp_path / "candidates.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    original_git = loader._git

    def dirty_status(*args):
        if args == (
            "status", "--porcelain", "--", "app/rule_engine/canonical_identity.py"
        ):
            return " M app/rule_engine/canonical_identity.py"
        return original_git(*args)

    monkeypatch.setattr(loader, "_git", dirty_status)
    with pytest.raises(RuntimeError, match="canonical_identity.py"):
        _load_manifest(path)


def test_candidate_ledger_preflight_requires_exact_forced_rls_owner_policy():
    valid = {
        "relrowsecurity": True,
        "relforcerowsecurity": True,
        "owner": "nlc_migration_owner",
        "owner_policy": True,
    }
    _assert_candidate_ledger_security(valid)

    for field, invalid in (
        ("relrowsecurity", False),
        ("relforcerowsecurity", False),
        ("owner", "postgres"),
        ("owner_policy", False),
    ):
        candidate = dict(valid)
        candidate[field] = invalid
        with pytest.raises(RuntimeError, match="ownership/RLS policy preflight"):
            _assert_candidate_ledger_security(candidate)

    with pytest.raises(RuntimeError, match="ownership/RLS policy preflight"):
        _assert_candidate_ledger_security(None)


def test_candidate_loader_preflight_matches_policy_role_command_and_predicates():
    source = Path(loader.__file__).read_text(encoding="utf-8")
    assert "p.cmd = 'ALL'" in source
    assert "p.roles = ARRAY['nlc_migration_owner'::name]" in source
    assert "p.qual" in source
    assert "p.with_check" in source
    assert "_assert_candidate_ledger_security(security)" in source


def test_disposable_neon_branch_accepts_only_opted_in_live_production_child(monkeypatch):
    monkeypatch.setenv("NEON_API_KEY", "test-api-key")
    monkeypatch.setenv("GITHUB_RUN_ID", "654321")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "1")
    monkeypatch.setenv("NEON_PARENT_BRANCH_ID", loader.PRODUCTION_BRANCH_ID)
    monkeypatch.setenv("NLC_ALLOW_PRODUCTION_CHILD_REHEARSAL", "1")

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback):
            return False

        def read(self):
            return json.dumps({"branch": {
                "id": "br-live-child",
                "project_id": loader.PROJECT_ID,
                "parent_id": loader.PRODUCTION_BRANCH_ID,
                "name": "nlc-0133-live-production-rehearsal-654321-1",
                "default": False,
                "protected": False,
            }}).encode()

    monkeypatch.setattr(
        loader.urllib.request,
        "urlopen",
        lambda request, timeout: FakeResponse(),
    )
    loader._assert_disposable_neon_branch("br-live-child")


def test_disposable_neon_branch_rejects_live_production_child_without_opt_in(monkeypatch):
    monkeypatch.setenv("NEON_API_KEY", "test-api-key")
    monkeypatch.setenv("GITHUB_RUN_ID", "654321")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "1")
    monkeypatch.setenv("NEON_PARENT_BRANCH_ID", loader.PRODUCTION_BRANCH_ID)
    monkeypatch.delenv("NLC_ALLOW_PRODUCTION_CHILD_REHEARSAL", raising=False)

    with pytest.raises(RuntimeError, match="explicit rehearsal-only opt-in"):
        loader._assert_disposable_neon_branch("br-live-child")
