#!/usr/bin/env python3
"""CI guard for engine/seed rule inventory and verification metadata.

This enforces static inventory parity. It does NOT claim to perform a historical
approval-regression comparison: that requires a trusted prior-state baseline.
"""
import ast
import csv
import json
import re
import sys
from pathlib import Path


def _engine_rule_ids(source: str) -> set[str]:
    tree = ast.parse(source)
    ids: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.keyword) and node.arg == "rule_id" and isinstance(node.value, ast.Constant):
            value = node.value.value
            if isinstance(value, str) and re.fullmatch(r"[A-Z]{2,12}-\d{3}", value):
                ids.add(value)
        # BSEC candidate rules are tuple-declared rather than ComplianceFlag keywords.
        if isinstance(node, ast.Tuple) and node.elts and isinstance(node.elts[0], ast.Constant):
            value = node.elts[0].value
            if isinstance(value, str) and re.fullmatch(r"[A-Z]{2,12}-\d{3}", value):
                ids.add(value)
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "rule_id" and isinstance(node.value, ast.Constant):
                    value = node.value.value
                    if isinstance(value, str) and re.fullmatch(r"[A-Z]{2,12}-\d{3}", value):
                        ids.add(value)
    return ids


def _seed_rule_ids(source: str) -> set[str]:
    tree = ast.parse(source)
    ids: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            for key, value in zip(node.keys, node.values):
                if (isinstance(key, ast.Constant) and key.value == "rule_id"
                        and isinstance(value, ast.Constant) and isinstance(value.value, str)):
                    ids.add(value.value)
    return ids



def _verified_rule_ids_empty(source: str) -> bool:
    """Require one empty declaration and reject every later form of rebinding."""
    tree = ast.parse(source)
    stores = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Name)
        and node.id == "VERIFIED_RULE_IDS"
        and isinstance(node.ctx, ast.Store)
    ]
    if len(stores) != 1:
        return False

    declaration = stores[0]
    assignments = [
        node for node in ast.walk(tree)
        if (
            isinstance(node, ast.AnnAssign)
            and node.target is declaration
        ) or (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and node.targets[0] is declaration
        )
    ]
    if len(assignments) != 1:
        return False
    value = assignments[0].value
    return (
        isinstance(value, ast.Call)
        and isinstance(value.func, ast.Name)
        and value.func.id == "frozenset"
        and not value.args
        and not value.keywords
    )


def _seed_rule_rows(source: str) -> list[dict]:
    """Return literal seed rule dictionaries for release-policy validation."""
    tree = ast.parse(source)
    rows: list[dict] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Dict):
            continue
        try:
            value = ast.literal_eval(node)
        except (ValueError, TypeError, SyntaxError):
            continue
        if isinstance(value, dict) and isinstance(value.get("rule_id"), str):
            rows.append(value)
    return rows


def main() -> int:
    engine_path = Path("app/rule_engine/engine.py")
    seed_path = Path("scripts/seed_rules.py")
    if not engine_path.exists() or not seed_path.exists():
        print("FAIL: engine or seed file missing")
        return 1

    engine = _engine_rule_ids(engine_path.read_text(encoding="utf-8"))
    seed = _seed_rule_ids(seed_path.read_text(encoding="utf-8"))
    print("Rule Verification Status Check")
    print("=" * 50)
    print(f"ENGINE (AST): {len(engine)} rules")
    print(f"SEED   (AST): {len(seed)} rules")
    if engine != seed:
        print(f"ENGINE missing from SEED: {sorted(engine - seed)}")
        print(f"SEED missing from ENGINE: {sorted(seed - engine)}")
        return 1

    print(f"PASS: exact engine/seed inventory parity ({len(engine)}/{len(seed)})")

    # Product scoring approval and statutory-source verification are separate controls.
    product_path = Path("docs/product/product_rule_approval_register.yaml")
    legal_path = Path("docs/legal/legal_approval_register.yaml")
    if not product_path.exists() or not legal_path.exists():
        print("FAIL: product-owner approval or statutory-source verification register missing")
        return 1
    product_approval = product_path.read_text(encoding="utf-8")
    product_header = product_approval.split("rules:", 1)[0]
    product_row_ids = set(re.findall(
        r"^\s*- rule_id:\s*([A-Z]{2,12}-\d{3})\s*$", product_approval, re.MULTILINE
    ))
    approved_ids = set(re.findall(
        r"^\s+- ([A-Z]{2,12}-\d{3})\s*$", product_header, re.MULTILINE
    ))
    product_approved_count = len(re.findall(
        r"^\s+product_status:\s*PRODUCT_APPROVED\s*$", product_approval, re.MULTILINE
    ))
    active_count = len(re.findall(
        r"^\s+product_active:\s*true\s*$", product_approval, re.MULTILINE
    ))
    eligible_count = len(re.findall(
        r"^\s+score_eligible:\s*true\s*$", product_approval, re.MULTILINE
    ))
    ineligible_count = len(re.findall(
        r"^\s+score_eligible:\s*false\s*$", product_approval, re.MULTILINE
    ))
    if "approval_policy: owner_attested" not in product_header or "legal_effect: NONE" not in product_header:
        print("FAIL: product register must explicitly be owner-attested and have no legal effect")
        return 1
    if product_row_ids != seed or approved_ids != seed:
        print(f"FAIL: product approval inventory mismatch; rows_missing={sorted(seed-product_row_ids)} rows_extra={sorted(product_row_ids-seed)} approved_missing={sorted(seed-approved_ids)}")
        return 1
    if product_approved_count != len(seed) or active_count != len(seed) or eligible_count != len(seed) or ineligible_count != 0:
        print(f"FAIL: expected 85 product-approved/active/score-eligible rules and no inactive catalogue rules; got {product_approved_count}, {active_count}, {eligible_count}, {ineligible_count}")
        return 1

    legal_approval = legal_path.read_text(encoding="utf-8")
    legal_header = legal_approval.split("rules:", 1)[0]
    legal_row_ids = set(re.findall(
        r"^\s*- rule_id:\s*([A-Z]{2,12}-\d{3})\s*$", legal_approval, re.MULTILINE
    ))
    # The header may use block or inline YAML lists; inspect every rule token
    # before the rules: body so an inline approval cannot bypass this guard.
    approved_legal_ids = set(re.findall(r"\b[A-Z]{2,12}-\d{3}\b", legal_header))
    review_required_count = len(re.findall(
        r"^\s+status:\s*REVIEW_REQUIRED\s*$", legal_approval, re.MULTILINE
    ))
    if (
        "approval_policy: qualified_bd_legal_practitioner_plus_product_owner_disposition"
        not in legal_header
        or "qualified_legal_reviewer_required: true" not in legal_header
        or "external_counsel_required: false" not in legal_header
        or approved_legal_ids
        or legal_row_ids != seed
        or review_required_count != len(seed)
    ):
        print("FAIL: the checked-in fail-closed legal register must require qualified Bangladesh practitioner review plus separate product-owner disposition, retain all 85 REVIEW_REQUIRED rows and contain no approved IDs; independent external counsel is optional")
        return 1

    # Fail closed at the data source too: an empty engine allowlist is not
    # sufficient if the seeder can write scored or BLACK-override rule rows.
    seed_rows = _seed_rule_rows(seed_path.read_text(encoding="utf-8"))
    if len(seed_rows) != len(seed):
        print(f"FAIL: expected {len(seed)} literal seed rows, found {len(seed_rows)}")
        return 1
    unsafe_seed_rows = [
        row.get("rule_id") for row in seed_rows
        if row.get("is_black_override") is not False
    ]
    if unsafe_seed_rows:
        print(f"FAIL: seed rows contain unapproved BLACK overrides: {unsafe_seed_rows}")
        return 1

    # Keep every maintained catalogue representation aligned with the
    # unapproved release state. The legacy db_rules.txt is intentionally
    # excluded because it is a historical production export, not a source.
    csv_path = Path("docs/legal/NLC_BD_COMPANIES_LAW_RULES_v1.0.csv")
    json_path = Path("docs/legal/NLC_BD_COMPANIES_LAW_RULES_v1.0.json")
    canonical_path = Path("canonical_architecture/statutory_rules.py")
    matrix_path = Path("docs/LEGAL_BASIS_MATRIX.md")
    for path in (csv_path, json_path, canonical_path, matrix_path):
        if not path.exists():
            print(f"FAIL: legal catalogue representation missing: {path}")
            return 1

    with csv_path.open(encoding="utf-8", newline="") as handle:
        csv_rows = list(csv.DictReader(handle))
    csv_ids = {row["rule_id"] for row in csv_rows}
    if len(csv_rows) != len(seed) or csv_ids != seed:
        print(f"FAIL: legal CSV inventory mismatch; rows={len(csv_rows)} missing={sorted(seed - csv_ids)} extra={sorted(csv_ids - seed)}")
        return 1
    unsafe_csv = [
        row["rule_id"] for row in csv_rows
        if row["engine_black_override"].lower() == "true"
    ]
    if unsafe_csv:
        print(f"FAIL: legal CSV contains BLACK overrides: {unsafe_csv}")
        return 1

    catalogue_json = json.loads(json_path.read_text(encoding="utf-8"))
    json_rows = catalogue_json.get("rules", [])
    json_ids = {row.get("rule_id") for row in json_rows}
    if catalogue_json.get("rule_count") != len(seed) or len(json_rows) != len(seed) or json_ids != seed:
        print(f"FAIL: legal JSON inventory mismatch; rows={len(json_rows)}")
        return 1
    unsafe_json = [
        row.get("rule_id") for row in json_rows
        if row.get("engine_black_override") is True
    ]
    if unsafe_json:
        print(f"FAIL: legal JSON contains BLACK overrides: {unsafe_json}")
        return 1

    canonical_source = canonical_path.read_text(encoding="utf-8")
    # UNKNOWN company facts remain non-findings even though product scoring is released.
    if re.search(r'"is_black_override":\s*True', canonical_source):
        print("FAIL: canonical statutory rule registry contains a BLACK override")
        return 1

    matrix_rows = [
        line for line in matrix_path.read_text(encoding="utf-8").splitlines()
        if re.match(r"^\| [A-Z]{2,5}-\d{3} \|", line)
    ]
    if len(matrix_rows) != len(seed):
        print(f"FAIL: LEGAL_BASIS_MATRIX inventory mismatch: {len(matrix_rows)}/{len(seed)}")
        return 1

    engine_source = engine_path.read_text(encoding="utf-8")
    seed_source = seed_path.read_text(encoding="utf-8")
    # Operator activation decisions are authoritative. The seeder is an
    # insert-only bootstrap: it must never re-arm a disabled catalogue row.
    # (Deactivation is an audited Super Admin decision via RulesService, and
    # the engine already downgrades findings for inactive rows to
    # RULE_INACTIVE / NOT_EVALUATED with zero score impact.)
    if re.search(r"UPDATE\s+legal_rules\b[^;]*?is_active", seed_source, re.DOTALL):
        print(
            "FAIL: seed_rules.py must not write is_active on existing rows; "
            "operator activation decisions are preserved"
        )
        return 1
    if "UPDATE legal_rules" in seed_source:
        print("FAIL: seed_rules.py must not update existing legal_rules rows at all")
        return 1
    if "TRUE, :now, :now" not in seed_source:
        print("FAIL: seed_rules.py must insert new canonical rows as active")
        return 1

    expected_release_assignment = 'LEGAL_SCORE_RELEASED: bool = os.getenv("LEGAL_SCORE_RELEASED", "false").strip().lower() in {"true", "1", "yes", "on"}'
    if expected_release_assignment not in engine_source:
        print("FAIL: product release must use LEGAL_SCORE_RELEASED env var and default to false")
        return 1
    env_example = Path(".env.example").read_text(encoding="utf-8")
    if not re.search(r"^LEGAL_SCORE_RELEASED=false$", env_example, re.MULTILINE):
        print("FAIL: .env.example must keep product scoring disabled by default")
        return 1
    release_tree = ast.parse(engine_source)
    release_function = next(
        (node for node in ast.walk(release_tree)
         if isinstance(node, ast.FunctionDef) and node.name == "legal_score_is_released"),
        None,
    )
    if release_function is None:
        print("FAIL: canonical legal_score_is_released() function missing")
        return 1
    release_nodes = list(ast.walk(release_function))
    # The guard must inspect the expression actually returned, not merely
    # find gate-shaped fragments in dead branches or unused assignments.
    returned_predicates = [
        node.value for node in ast.walk(release_function)
        if isinstance(node, ast.Return)
        and isinstance(node.value, ast.BoolOp)
        and isinstance(node.value.op, ast.And)
    ]
    if len(returned_predicates) != 1:
        print("FAIL: release predicate must have one explicit returned AND expression")
        return 1
    returned_nodes = list(ast.walk(returned_predicates[0]))
    has_explicit_switch = any(
        isinstance(node, ast.Compare)
        and isinstance(node.left, ast.Name)
        and node.left.id == "LEGAL_SCORE_RELEASED"
        and any(isinstance(op, ast.Is) for op in node.ops)
        and any(isinstance(value, ast.Constant) and value.value is True for value in node.comparators)
        for node in returned_nodes
    )
    has_nonempty_scoped_set = any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "bool"
        and len(node.args) == 1
        and isinstance(node.args[0], ast.Name)
        and node.args[0].id == "required_rule_ids"
        for node in returned_nodes
    )
    has_complete_verified_subset = any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "issubset"
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "required_rule_ids"
        and len(node.args) == 1
        and isinstance(node.args[0], ast.Call)
        and isinstance(node.args[0].func, ast.Name)
        and node.args[0].func.id == "release_rule_ids"
        for node in returned_nodes
    )
    scoped_assignment = next(
        (
            node for node in release_function.body
            if isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == "required_rule_ids" for target in node.targets)
        ),
        None,
    )
    has_rjsc_scope_intersection = bool(
        scoped_assignment
        and any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "intersection"
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "PRODUCT_SCORING_RULE_IDS"
            and len(node.args) == 1
            and isinstance(node.args[0], ast.Name)
            and node.args[0].id == "RJSC_IN_SCOPE_RULE_IDS"
            for node in ast.walk(scoped_assignment.value)
        )
    )
    parity_try = next(
        (
            node for node in release_function.body
            if isinstance(node, ast.Try)
            and any(
                isinstance(call, ast.Call)
                and isinstance(call.func, ast.Name)
                and call.func.id == "assert_rjsc_scope_parity"
                for call in ast.walk(node)
            )
        ),
        None,
    )
    parity_call_in_try_body = bool(
        parity_try
        and any(
            isinstance(call, ast.Call)
            and isinstance(call.func, ast.Name)
            and call.func.id == "assert_rjsc_scope_parity"
            for statement in parity_try.body
            for call in ast.walk(statement)
        )
    )
    parity_exception_handler_returns_false = bool(
        parity_try
        and any(
            isinstance(handler.type, ast.Name)
            and handler.type.id == "Exception"
            and any(
                isinstance(stmt, ast.Return)
                and isinstance(stmt.value, ast.Constant)
                and stmt.value.value is False
                for stmt in handler.body
            )
            for handler in parity_try.handlers
        )
    )
    parity_fails_closed = (
        parity_call_in_try_body and parity_exception_handler_returns_false
    )
    if not all((
        has_explicit_switch,
        has_nonempty_scoped_set,
        has_complete_verified_subset,
        has_rjsc_scope_intersection,
        parity_fails_closed,
    )):
        print("FAIL: returned release predicate must depend on explicit switch, non-empty RJSC-scoped product IDs and complete VERIFIED_RULE_IDS; registry parity errors must fail closed")
        return 1

    # The engine AST must contain exactly one literal empty allowlist declaration.
    # This rejects populated, dynamic, list-backed, wrapped, missing or duplicate assignments.
    verified_engine_ids: set[str] = set()
    if not _verified_rule_ids_empty(engine_source):
        print("FAIL: VERIFIED_RULE_IDS must have exactly one literal empty frozenset default until rule-specific verification and owner disposition exist")
        return 1

    engine_tree = ast.parse(engine_source)
    product_ids: set[str] = set()
    deduction_ids: set[str] = set()
    for node in ast.walk(engine_tree):
        if (isinstance(node, ast.AnnAssign)
                and isinstance(node.target, ast.Name)
                and node.target.id == "PRODUCT_SCORING_RULE_IDS"):
            product_ids = set(ast.literal_eval(node.value.args[0]))
        if (isinstance(node, ast.AnnAssign)
                and isinstance(node.target, ast.Name)
                and node.target.id == "SCORE_DEDUCTION_RULE_IDS"):
            deduction_ids = set(ast.literal_eval(node.value.args[0]))
    non_deduction_ids: set[str] = set()
    if product_ids != seed:
        print(f"FAIL: product-active rule allowlist mismatch; count={len(product_ids)} missing={sorted(seed-product_ids)} extra={sorted(product_ids-seed)}")
        return 1
    if deduction_ids != seed:
        print(f"FAIL: score-deduction allowlist mismatch; count={len(deduction_ids)}")
        return 1

    if not re.search(r"^BLACK_OVERRIDE_RULES:\s*set\[str\]\s*=\s*set\(\)\s*$", engine_source, re.MULTILINE):
        print("FAIL: unapproved legal rule catalogue must not define BLACK overrides")
        return 1

    print(f"PASS: {len(seed)} catalogue rules match engine, seed and legal register")
    print(f"PASS: {len(product_ids)} rules are product-active and score-eligible; source-verified IDs remain separate: {len(verified_engine_ids)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
