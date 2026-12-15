import ast
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "alembic" / "versions" / (
    "0129_canonical_rule_revision_candidate_ledger.py"
)


def test_revision_candidate_ledger_is_append_only_and_not_a_legal_approval():
    source = MIGRATION.read_text(encoding="utf-8")
    assert 'revision = "0129_canonical_rule_revision_candidate_ledger"' in source
    assert 'down_revision = "0128_agm001_calendar_month_definition"' in source
    assert '"proposed_effective_from", sa.Date(), nullable=True' in source
    assert '"canonical_rule_id"' in source
    assert "legal_source_sha256" in source
    assert "definition_sha256" in source
    assert "definition_canonical_text" in source
    assert "sha256(convert_to(NEW.definition_canonical_text, 'UTF8'))" in source
    assert "evaluator_artifact_sha256" in source
    assert "ck_legal_rule_revision_candidate_source_pair" in source
    assert "ck_legal_rule_revision_candidate_evaluator_pair" in source
    assert "ck_legal_rule_revision_candidate_ready_evidence" in source
    assert "BEFORE UPDATE OR DELETE" in source
    assert "BEFORE TRUNCATE" in source
    assert '"ix_legal_rule_revision_candidate_source_revision"' in source
    assert '"source_namespace", "source_revision_key"' in source
    assert "candidate_sequence" in source
    assert "supersedes_candidate_id" in source
    assert "Candidate jurisdiction must match its canonical identity" in source
    assert "previous_candidate.jurisdiction <> NEW.jurisdiction" in source
    assert "btrim(source_namespace)" in source
    assert "definition_canonical_text" in source
    assert "ENABLE ROW LEVEL SECURITY" in source
    assert "FORCE ROW LEVEL SECURITY" in source
    assert "USING (current_user = 'nlc_migration_owner') WITH CHECK (current_user = 'nlc_migration_owner')" in source
    assert '"ALTER TABLE public.legal_rule_revision_candidates ENABLE ROW LEVEL SECURITY"' in source
    assert '"ALTER TABLE public.legal_rule_revision_candidates FORCE ROW LEVEL SECURITY"' in source
    assert "RAISE EXCEPTION" in source
    assert "REVOKE ALL ON FUNCTION public.validate_legal_rule_revision_candidate_insert()" in source
    assert "REVOKE ALL PRIVILEGES" in source
    assert "READY_FOR_REVIEW" in source
    assert "scoring eligibility" in source


def test_candidate_interval_does_not_invent_effective_dates():
    source = MIGRATION.read_text(encoding="utf-8")
    assert '"proposed_effective_from", sa.Date(), nullable=True' in source
    assert '"proposed_effective_to", sa.Date(), nullable=True' in source
    assert "candidate_revision_number IS NULL OR candidate_revision_number > 0" in source
    assert "proposed_effective_to > proposed_effective_from" in source


def test_candidate_rows_are_unique_by_source_revision_not_bare_rule_id():
    source = MIGRATION.read_text(encoding="utf-8")
    assert '"source_namespace", "historical_rule_id", "source_revision_key"' in source
    assert '"uq_legal_rule_revision_candidate_source_sequence"' in source



def test_source_revision_unique_constraint_is_structurally_declared():
    tree = ast.parse(MIGRATION.read_text(encoding="utf-8"))
    table_call = next(
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "create_table"
        and node.args
        and isinstance(node.args[0], ast.Constant)
        and node.args[0].value == "legal_rule_revision_candidates"
    )
    unique_constraints = [
        node for node in table_call.args[1:]
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "UniqueConstraint"
    ]
    columns = [
        tuple(
            arg.value for arg in constraint.args
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str)
        )
        for constraint in unique_constraints
    ]
    assert (
        "source_namespace",
        "historical_rule_id",
        "source_revision_key",
        "candidate_sequence",
    ) in columns


def test_candidate_migration_declares_real_database_guards_and_constraints():
    tree = ast.parse(MIGRATION.read_text(encoding="utf-8"))
    create_table = next(
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "create_table"
        and node.args
        and isinstance(node.args[0], ast.Constant)
        and node.args[0].value == "legal_rule_revision_candidates"
    )
    check_constraints = [
        node for node in create_table.args[1:]
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "CheckConstraint"
    ]
    constraint_names = {
        keyword.value.value
        for node in check_constraints
        for keyword in node.keywords
        if keyword.arg == "name"
        and isinstance(keyword.value, ast.Constant)
    }
    assert {
        "ck_legal_rule_revision_candidate_source_keys",
        "ck_legal_rule_revision_candidate_interval",
        "ck_legal_rule_revision_candidate_definition_sha256",
        "ck_legal_rule_revision_candidate_source_pair",
        "ck_legal_rule_revision_candidate_evaluator_pair",
        "ck_legal_rule_revision_candidate_ready_evidence",
        "ck_legal_rule_revision_candidate_supersession",
    } <= constraint_names

    sql_literals = [
        node.value for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    ]
    sql = "\\n".join(sql_literals)
    assert "CREATE FUNCTION public.validate_legal_rule_revision_candidate_insert()" in sql
    assert "encode(sha256(convert_to(NEW.definition_canonical_text, 'UTF8')), 'hex')" in sql
    assert "Candidate definition text, JSON and SHA-256 do not match" in sql
    assert "Candidate jurisdiction must match its canonical identity" in sql
    assert "CREATE TRIGGER trg_legal_rule_revision_candidates_validate" in sql
    assert "CREATE TRIGGER trg_legal_rule_revision_candidates_immutable" in sql
    assert "CREATE TRIGGER trg_legal_rule_revision_candidates_no_truncate" in sql
    assert "RAISE EXCEPTION" in sql
    assert "ALTER TABLE public.legal_rule_revision_candidates ENABLE ROW LEVEL SECURITY" in sql
    assert "ALTER TABLE public.legal_rule_revision_candidates FORCE ROW LEVEL SECURITY" in sql
    assert "REVOKE ALL ON FUNCTION public.validate_legal_rule_revision_candidate_insert()" in sql
    assert "REVOKE ALL ON FUNCTION public.reject_legal_rule_revision_candidate_mutation()" in sql
