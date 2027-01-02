#!/usr/bin/env python3
"""Build a read-only, AST-derived reconciliation inventory for historical rule IDs.

This reports source definitions and evaluator artifacts at a pinned repository
revision. It deliberately does not infer legal equivalence or canonical identity.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
    "seed_catalogue": "scripts/seed_rules.py",
    "statutory_registry": "canonical_architecture/statutory_rules.py",
    "runtime_engine": "app/rule_engine/engine.py",
    "evidence_contract": "canonical_architecture/evidence_model.py",
    "applicability_contract": "canonical_architecture/applicability_model.py",
    "legal_reconciliation": "canonical_architecture/legal_reconciliation.py",
    "rescue_registry": "canonical_architecture/statutory_rescue.py",
    "audit_tool": "tools/audit_rule_source_reconciliation.py",
    "contract_builder": "tools/build_rule_fact_evidence_contracts.py",
    "identity_resolver": "app/rule_engine/canonical_identity.py",
    "identity_seed_v1": "alembic/versions/0116_canonical_rule_identity_registry.py",
    "identity_seed_v2": "alembic/versions/0123_seed_quarantined_rule_identity_candidates.py",
}

DATA_SOURCES = {
    "legal_approval_register": "docs/legal/legal_approval_register.yaml",
    "product_approval_register": "docs/product/product_rule_approval_register.yaml",
}


def all_sources() -> dict[str, str]:
    return {**SOURCES, **DATA_SOURCES}


def git_output(*args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return result.stdout.strip()


def pinned_source_metadata() -> tuple[str, dict[str, str]]:
    """Pin every parsed source to one immutable commit and reject dirty inputs."""
    commit = git_output("rev-parse", "HEAD")
    blob_shas: dict[str, str] = {}
    for name, path in all_sources().items():
        committed_sha = git_output("rev-parse", f"{commit}:{path}")
        diff = subprocess.run(
            ["git", "diff", "--quiet", commit, "--", path],
            cwd=ROOT,
            check=False,
        )
        if diff.returncode != 0:
            raise RuntimeError(
                f"source file {path} differs from {commit}; commit or discard the change "
                "before generating a pinned reconciliation report"
            )
        blob_shas[name] = committed_sha
    return commit, blob_shas


def digest(node: ast.AST) -> str:
    payload = ast.dump(node, annotate_fields=True, include_attributes=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def assignment(tree: ast.Module, name: str) -> ast.AST:
    for node in tree.body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(isinstance(t, ast.Name) and t.id == name for t in targets):
                return node.value
    raise ValueError(f"assignment {name!r} not found")


def literal_string(node: ast.AST) -> str | None:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def keyed_dict(node: ast.AST, *, key_name: str | None = None) -> dict[str, ast.AST]:
    result: dict[str, ast.AST] = {}
    if isinstance(node, ast.Dict):
        for key, value in zip(node.keys, node.values):
            key_value = literal_string(key) if key is not None else None
            if key_value and key_value.replace("-", "").isalnum():
                result[key_value] = value
    elif isinstance(node, (ast.List, ast.Tuple)):
        for value in node.elts:
            if not isinstance(value, ast.Dict):
                continue
            for key, item in zip(value.keys, value.values):
                if literal_string(key) == key_name:
                    rule_id = literal_string(item)
                    if rule_id:
                        result[rule_id] = value
                    break
    return result


def migration_sql(tree: ast.Module) -> str:
    chunks = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "execute"
            and node.args
        ):
            value = literal_string(node.args[0])
            if value:
                chunks.append(value)
    return "\n".join(chunks)


def sql_values_cte_rule_ids(sql: str, cte_name: str) -> set[str]:
    """Parse every VALUES row; reject malformed values and duplicate IDs."""
    pattern = (
        rf"WITH\s+{re.escape(cte_name)}\s*\(\s*rule_id\s*\)\s+AS\s*\("
        rf"\s*VALUES(?P<values>.*?)\)\s*INSERT\s+INTO\s+public\.legal_rule_identities"
    )
    match = re.search(pattern, sql, flags=re.IGNORECASE | re.DOTALL)
    if match is None:
        raise ValueError(f"identity migration CTE {cte_name!r} was not found")
    values_text = match.group("values")
    row_pattern = re.compile(r"\s*\(\s*'([A-Z]+-\d{3})'\s*\)\s*", re.IGNORECASE)
    rows = values_text.strip().split(",")
    parsed_ids = [row_pattern.fullmatch(row) for row in rows]
    if not rows or any(row is None for row in parsed_ids):
        raise ValueError(f"identity migration CTE {cte_name!r} contains malformed SQL values")
    ids = [row.group(1).upper() for row in parsed_ids if row is not None]
    if len(ids) != len(set(ids)):
        duplicates = sorted({rule_id for rule_id in ids if ids.count(rule_id) > 1})
        raise ValueError(f"identity migration CTE {cte_name!r} contains duplicate IDs: {duplicates}")
    return set(ids)


def alias_insert_sql(sql: str, namespace: str) -> str:
    """Return the exact alias INSERT statement for one source namespace."""
    statements = re.findall(
        r"INSERT\s+INTO\s+public\.legal_rule_aliases\b.*?ON\s+CONFLICT\s*\(.*?\)\s*DO\s+NOTHING",
        sql, flags=re.IGNORECASE | re.DOTALL,
    )
    matches = [statement for statement in statements if f"'{namespace}'" in statement]
    if len(matches) != 1:
        raise ValueError(
            f"expected exactly one legal_rule_aliases INSERT for {namespace}; found {len(matches)}"
        )
    return matches[0]


def alias_seed_rule_ids(
    sql: str, namespace: str, candidate_ids: set[str], *, expected_exclusions: set[str]
) -> tuple[set[str], set[str]]:
    """Validate alias INSERT provenance and derive its static ID set independently."""
    statement = alias_insert_sql(sql, namespace)
    if "'UNRESOLVED'" not in statement:
        raise ValueError(f"{namespace} aliases must be seeded UNRESOLVED")
    if namespace == "NLC_ENGINE_REGISTRY_V2":
        required = (
            "FROM public.legal_rule_identities",
            "WHERE obligation_key LIKE 'BD:NLC_ENGINE_REGISTRY_V2:%'",
            "split_part(obligation_key, ':', 3)",
        )
        if not all(fragment in statement for fragment in required):
            raise ValueError("0116 engine alias INSERT does not derive aliases from the namespaced identity key")
        if re.search(r"legacy\.rule_id\s*<>", statement, flags=re.IGNORECASE):
            raise ValueError("0116 engine alias INSERT contains an unexpected legacy exclusion")
        return set(candidate_ids), set()
    if namespace == "nlc_platform.legal_rules":
        required = (
            "FROM public.legal_rule_identities identity",
            "JOIN public.legal_rules legacy",
            "legacy.is_active IS TRUE",
            "identity.creation_basis LIKE 'NLC_ENGINE_RULE_ID_CANDIDATE:%'",
        )
        if not all(fragment in statement for fragment in required):
            raise ValueError("0123 legacy alias INSERT is missing its identity/active-legacy join")
        compact_statement = re.sub(r"\s+", "", statement).lower()
        if "substring(identity.creation_basis" not in compact_statement:
            raise ValueError("0123 alias historical ID is not derived from the candidate identity key")
        if "legacy.rule_id=substring(identity.creation_basis" not in compact_statement:
            raise ValueError("0123 alias join is not bound to the candidate identity key")
        exclusions = set(re.findall(
            r"legacy\.rule_id\s*<>\s*'([A-Z]+-\d{3})'",
            statement, flags=re.IGNORECASE,
        ))
        if exclusions != expected_exclusions:
            raise ValueError(
                f"0123 alias exclusion mismatch: expected {sorted(expected_exclusions)}, found {sorted(exclusions)}"
            )
        return candidate_ids - exclusions, exclusions
    raise ValueError(f"unsupported alias source namespace: {namespace}")

def frozenset_rule_ids(node: ast.AST) -> set[str]:
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "frozenset":
        if not node.args:
            return set()
        if len(node.args) != 1:
            raise ValueError("frozenset rule-ID registry must have at most one literal argument")
        return tuple_rule_ids(node.args[0])
    return tuple_rule_ids(node)


def tuple_rule_ids(node: ast.AST) -> set[str]:
    if not isinstance(node, (ast.Tuple, ast.List, ast.Set)):
        raise ValueError("identity candidate ID declaration must be a literal tuple/list/set")
    values = {literal_string(item) for item in node.elts}
    if None in values:
        raise ValueError("identity candidate ID declaration contains a non-string value")
    return {value for value in values if value is not None}


def yaml_approved_rule_ids(source: str) -> set[str]:
    match = re.search(r"(?m)^approved_rule_ids:[ \t]*(.*)$", source)
    if match is None:
        raise ValueError("approval register is missing approved_rule_ids")
    if match.group(1).strip() == "[]":
        return set()
    body = []
    for line in source[match.end():].splitlines():
        if line and not line[0].isspace() and re.match(r"^[A-Za-z_][A-Za-z0-9_]*:", line):
            break
        body.append(line)
    return set(re.findall(r"(?m)^\s+- ([A-Z]+-\d{3})\s*$", "\n".join(body)))


def yaml_rule_entries(source: str) -> dict[str, dict[str, str]]:
    starts = list(re.finditer(r"(?m)^  - rule_id:\s*([A-Z]+-\d{3})\s*$", source))
    entries: dict[str, dict[str, str]] = {}
    for index, match in enumerate(starts):
        end = starts[index + 1].start() if index + 1 < len(starts) else len(source)
        block = source[match.end():end]
        fields = {
            key: value.strip()
            for key, value in re.findall(
                r"(?m)^    ([a-z_]+):\s*(.*?)\s*$",
                block,
            )
        }
        entries[match.group(1)] = fields
    return entries


def typed_statutory_rules(node: ast.AST) -> dict[str, ast.AST]:
    """Index explicit StatutoryRule(...) definitions by their first positional ID."""
    result: dict[str, ast.AST] = {}
    if isinstance(node, (ast.List, ast.Tuple)):
        for value in node.elts:
            if not isinstance(value, ast.Call) or not value.args:
                continue
            rule_id = literal_string(value.args[0])
            if rule_id:
                result[rule_id] = value
    return result


def statutory_fields(node: ast.AST) -> dict[str, ast.AST]:
    """Normalize typed constructor arguments and legacy dictionaries for comparison."""
    if isinstance(node, ast.Dict):
        return {
            literal_string(key): value
            for key, value in zip(node.keys, node.values)
            if literal_string(key)
        }
    if isinstance(node, ast.Call) and node.args:
        positional = {
            "rule_id": node.args[0],
            "legal_domain": node.args[1] if len(node.args) > 1 else ast.Constant(None),
            "law": node.args[2] if len(node.args) > 2 else ast.Constant(None),
            "requirement": node.args[3] if len(node.args) > 3 else ast.Constant(None),
            "provision": node.args[4] if len(node.args) > 4 else ast.Constant(None),
            "provision_status": node.args[5] if len(node.args) > 5 else ast.Constant(None),
            "authority": node.args[6] if len(node.args) > 6 else ast.Constant(None),
            "evidence_required": node.args[7] if len(node.args) > 7 else ast.Constant(None),
            "severity": node.args[8] if len(node.args) > 8 else ast.Constant(None),
            "score_impact": node.args[9] if len(node.args) > 9 else ast.Constant(None),
        }
        positional.update({item.arg: item.value for item in node.keywords if item.arg})
        return positional
    return {}


def read_committed_text(path: str, commit: str) -> str:
    result = subprocess.run(
        ["git", "show", f"{commit}:{path}"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return result.stdout


def read_tree(name: str, commit: str) -> ast.Module:
    """Parse source bytes from the exact commit used for all report identifiers."""
    path = SOURCES[name]
    return ast.parse(read_committed_text(path, commit), filename=path)


def function_index(tree: ast.Module) -> dict[str, ast.AST]:
    return {
        node.name: node
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }


def tuple_items(node: ast.AST | None) -> list[str]:
    if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
        return [ast.unparse(item) for item in node.elts]
    return []


def _valid_rule_id(value: str) -> bool:
    parts = value.split("-")
    return (
        len(parts) == 2
        and parts[0].isalpha()
        and parts[0].isupper()
        and len(parts[1]) == 3
        and parts[1].isdigit()
    )


def _shared_constructor_ids(function_name: str, function_node: ast.AST) -> set[str]:
    """Resolve the two documented shared ComplianceFlag constructor patterns."""
    found: set[str] = set()
    for child in ast.walk(function_node):
        if function_name == "_run_bsec_rules" and isinstance(child, ast.Tuple) and child.elts:
            first = child.elts[0]
            if isinstance(first, ast.Constant) and isinstance(first.value, str) and _valid_rule_id(first.value):
                found.add(first.value)
        elif function_name == "_run_director_rules" and isinstance(child, ast.Assign):
            if not any(isinstance(target, ast.Name) and target.id == "rule_id" for target in child.targets):
                continue
            if isinstance(child.value, ast.Constant) and isinstance(child.value.value, str) and _valid_rule_id(child.value.value):
                found.add(child.value.value)
    return found


class RuntimeEvaluatorVisitor(ast.NodeVisitor):
    """Map each ComplianceFlag construction to its owning function and branch."""

    def __init__(self) -> None:
        self.function_stack: list[str] = []
        self.branch_stack: list[str] = []
        self.sites: dict[str, list[dict[str, Any]]] = {}
        self.function_digests: dict[str, str] = {}
        self.unresolved: list[dict[str, Any]] = []
        self.shared_ids: dict[str, set[str]] = {}

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._visit_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._visit_function(node)

    def _visit_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        self.function_stack.append(node.name)
        function_path = ".".join(self.function_stack)
        self.function_digests[function_path] = digest(node)
        if node.name in {"_run_bsec_rules", "_run_director_rules"}:
            self.shared_ids[node.name] = _shared_constructor_ids(node.name, node)
        self.generic_visit(node)
        self.function_stack.pop()

    def visit_If(self, node: ast.If) -> None:
        condition = ast.unparse(node.test)
        self.visit(node.test)
        self.branch_stack.append(f"if {condition}")
        for child in node.body:
            self.visit(child)
        self.branch_stack.pop()
        if node.orelse:
            self.branch_stack.append(f"else (not {condition})")
            for child in node.orelse:
                self.visit(child)
            self.branch_stack.pop()

    def visit_Call(self, node: ast.Call) -> None:
        function_name = (
            node.func.id if isinstance(node.func, ast.Name)
            else node.func.attr if isinstance(node.func, ast.Attribute)
            else None
        )
        if function_name == "ComplianceFlag":
            keyword = next((item.value for item in node.keywords if item.arg == "rule_id"), None)
            resolved_ids: set[str] = set()
            resolution = "LITERAL"
            if isinstance(keyword, ast.Constant) and isinstance(keyword.value, str) and _valid_rule_id(keyword.value):
                resolved_ids.add(keyword.value)
            elif isinstance(keyword, ast.Name) and keyword.id == "rule_id":
                owner = next(
                    (name for name in reversed(self.function_stack) if name in self.shared_ids),
                    None,
                )
                if owner is not None:
                    resolved_ids.update(self.shared_ids[owner])
                    resolution = f"SHARED_{owner.upper()}"
            if not resolved_ids:
                self.unresolved.append({
                    "line": node.lineno,
                    "function_path": ".".join(self.function_stack) or "<module>",
                    "branch_conditions": list(self.branch_stack),
                    "rule_id_expression": ast.unparse(keyword) if keyword is not None else "MISSING",
                })
            else:
                for rule_id in resolved_ids:
                    self.sites.setdefault(rule_id, []).append({
                        "function_path": ".".join(self.function_stack) or "<module>",
                        "line": node.lineno,
                        "branch_conditions": list(self.branch_stack),
                        "resolution": resolution,
                    })
        self.generic_visit(node)


def call_arguments(node: ast.AST | None) -> list[ast.AST]:
    return list(node.args) if isinstance(node, ast.Call) else []


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    repository_commit, source_blob_shas = pinned_source_metadata()
    trees = {name: read_tree(name, repository_commit) for name in SOURCES}
    seed = keyed_dict(assignment(trees["seed_catalogue"], "ILRMF_RULES"), key_name="rule_id")
    legacy_statutory = keyed_dict(assignment(trees["statutory_registry"], "_LEGACY_RULE_DICTS"))
    typed_statutory = typed_statutory_rules(assignment(trees["statutory_registry"], "_RULES"))
    statutory = {**legacy_statutory, **typed_statutory}
    identity_v1_sql = migration_sql(trees["identity_seed_v1"])
    identity_v2_sql = migration_sql(trees["identity_seed_v2"])
    technical_identity_ids = sql_values_cte_rule_ids(identity_v1_sql, "engine_rule_ids")
    quarantined_candidate_ids = tuple_rule_ids(
        assignment(trees["identity_seed_v2"], "_RULE_IDS")
    )
    legacy_alias_exclusions = set(
        re.findall(
            r"AND\s+legacy\.rule_id\s*<>\s*'([A-Z]+-\d{3})'",
            identity_v2_sql,
            flags=re.IGNORECASE,
        )
    )
    legacy_alias_candidate_ids = quarantined_candidate_ids - legacy_alias_exclusions
    engine_alias_ids, engine_alias_exclusions = alias_seed_rule_ids(
        identity_v1_sql, "NLC_ENGINE_REGISTRY_V2", technical_identity_ids,
        expected_exclusions=set(),
    )
    legacy_alias_ids, parsed_legacy_alias_exclusions = alias_seed_rule_ids(
        identity_v2_sql, "nlc_platform.legal_rules", quarantined_candidate_ids,
        expected_exclusions=legacy_alias_exclusions,
    )
    if engine_alias_ids != technical_identity_ids:
        raise SystemExit("0116 engine alias INSERT does not cover the exact technical identity set")
    if parsed_legacy_alias_exclusions != legacy_alias_exclusions or legacy_alias_ids != legacy_alias_candidate_ids:
        raise SystemExit("0123 alias INSERT does not match the independently parsed candidate/exclusion set")
    if technical_identity_ids != set(seed):
        raise SystemExit("0116 technical identity seed does not match the 85-rule seed catalogue")
    if quarantined_candidate_ids != set(seed):
        raise SystemExit("0123 quarantined identity candidate seed does not match the 85-rule seed catalogue")
    if len(legacy_alias_candidate_ids) != 84 or "INC-001" not in legacy_alias_exclusions:
        raise SystemExit("0123 legacy alias candidate set does not preserve the INC-001 collision hold")
    if "NLC_ENGINE_REGISTRY_V2" not in identity_v1_sql or "'UNRESOLVED'" not in identity_v1_sql:
        raise SystemExit("0116 engine alias seed is not explicitly unresolved")
    if "'QUARANTINED'" not in identity_v2_sql or "'UNRESOLVED'" not in identity_v2_sql:
        raise SystemExit("0123 candidate identity/alias seed is not fail-closed")
    if "INSERT INTO public.legal_rule_revisions" in identity_v1_sql or "INSERT INTO public.legal_rule_revisions" in identity_v2_sql:
        raise SystemExit("identity seed migrations must not create effective-dated revisions")
    evidence = keyed_dict(assignment(trees["evidence_contract"], "EVIDENCE_REGISTRY"))
    applicability = keyed_dict(assignment(trees["applicability_contract"], "APPLICABILITY_REGISTRY"))
    reconciliation = keyed_dict(assignment(trees["legal_reconciliation"], "LEGAL_RECONCILIATION"))
    rescue: dict[str, ast.AST] = {}
    rescue_nodes = assignment(trees["rescue_registry"], "_RESCUES")
    if isinstance(rescue_nodes, (ast.Tuple, ast.List)):
        for item in rescue_nodes.elts:
            if isinstance(item, ast.Call) and len(item.args) >= 2:
                triggered_by = literal_string(item.args[1])
                if triggered_by:
                    rescue[triggered_by] = item
    runtime_visitor = RuntimeEvaluatorVisitor()
    runtime_visitor.visit(trees["runtime_engine"])
    if runtime_visitor.unresolved:
        unresolved_lines = [
            f"line {site['line']} {site['function_path']}: {site['rule_id_expression']}"
            for site in runtime_visitor.unresolved
        ]
        raise SystemExit(
            "unresolved ComplianceFlag constructor IDs; reconciliation cannot pass: "
            + "; ".join(unresolved_lines)
        )
    runtime_sites = runtime_visitor.sites
    product_scoring_ids = frozenset_rule_ids(
        assignment(trees["runtime_engine"], "PRODUCT_SCORING_RULE_IDS")
    )
    verified_ids = frozenset_rule_ids(
        assignment(trees["runtime_engine"], "VERIFIED_RULE_IDS")
    )
    score_deduction_ids = frozenset_rule_ids(
        assignment(trees["runtime_engine"], "SCORE_DEDUCTION_RULE_IDS")
    )
    black_override_ids = frozenset_rule_ids(
        assignment(trees["runtime_engine"], "AUTHORIZED_BLACK_OVERRIDE_RULE_IDS")
    )
    legal_approval_source = read_committed_text(
        DATA_SOURCES["legal_approval_register"], repository_commit
    )
    product_approval_source = read_committed_text(
        DATA_SOURCES["product_approval_register"], repository_commit
    )
    legal_disposition_ids = yaml_approved_rule_ids(legal_approval_source)
    product_approved_ids = yaml_approved_rule_ids(product_approval_source)
    legal_entries = yaml_rule_entries(legal_approval_source)
    product_entries = yaml_rule_entries(product_approval_source)

    if product_scoring_ids != set(seed):
        raise SystemExit("PRODUCT_SCORING_RULE_IDS must match the canonical 85-rule seed set")
    if verified_ids != legal_disposition_ids:
        raise SystemExit("VERIFIED_RULE_IDS must exactly match authorised product-owner legal disposition approved_rule_ids")
    if score_deduction_ids != product_scoring_ids:
        raise SystemExit("SCORE_DEDUCTION_RULE_IDS must match PRODUCT_SCORING_RULE_IDS")
    if not black_override_ids.issubset(product_scoring_ids):
        raise SystemExit("authorised BLACK override IDs must be members of the product scoring set")
    if set(legal_entries) != set(seed) or set(product_entries) != set(seed):
        raise SystemExit("legal and product approval registers must each cover the canonical 85 IDs")
    product_entry_approved_ids = {
        rule_id for rule_id, entry in product_entries.items()
        if entry.get("product_status") == "PRODUCT_APPROVED"
    }
    product_active_ids = {
        rule_id for rule_id, entry in product_entries.items()
        if entry.get("product_active") == "true"
    }
    product_score_eligible_ids = {
        rule_id for rule_id, entry in product_entries.items()
        if entry.get("score_eligible") == "true"
    }
    if product_approved_ids != product_scoring_ids:
        raise SystemExit("product approved_rule_ids must exactly match PRODUCT_SCORING_RULE_IDS")
    if product_entry_approved_ids != product_scoring_ids:
        raise SystemExit("product_status must be PRODUCT_APPROVED for every scoring rule")
    if product_active_ids != product_scoring_ids:
        raise SystemExit("product_active must be true for every scoring rule")
    if product_score_eligible_ids != product_scoring_ids:
        raise SystemExit("product score_eligible must be true for every scoring rule")
    for rule_id in seed:
        legal_status = legal_entries[rule_id].get("status")
        if (legal_status == "APPROVED") != (rule_id in legal_disposition_ids):
            raise SystemExit(f"legal review register status/list mismatch for {rule_id}")
        if product_entries[rule_id].get("legal_review_status") != legal_status:
            raise SystemExit(f"product/legal review status mismatch for {rule_id}")
        product_entry = product_entries[rule_id]
        if (product_entry.get("legal_review_verified") == "true") != (rule_id in legal_disposition_ids):
            raise SystemExit(f"legal review verification flag mismatch for {rule_id}")
        if product_entry.get("legal_review_status") != legal_status:
            raise SystemExit(f"product/legal review status mismatch for {rule_id}")
        if product_entry.get("product_status") != "PRODUCT_APPROVED" or product_entry.get("product_active") != "true" or product_entry.get("score_eligible") != "true":
            raise SystemExit(f"product approval/active/score eligibility mismatch for {rule_id}")

    expected_ids = sorted(seed)
    if len(expected_ids) != 85 or len(set(expected_ids)) != 85:
        raise SystemExit(f"expected exactly 85 unique seed IDs; found {len(expected_ids)}")

    missing_runtime_ids = sorted(set(expected_ids) - set(runtime_sites))
    unregistered_runtime_ids = sorted(set(runtime_sites) - set(expected_ids))
    missing_statutory_ids = sorted(set(expected_ids) - set(statutory))
    if missing_runtime_ids or unregistered_runtime_ids or missing_statutory_ids:
        raise SystemExit(
            "85-rule structural reconciliation failed: "
            f"missing_runtime={missing_runtime_ids}; "
            f"unregistered_runtime={unregistered_runtime_ids}; "
            f"missing_statutory={missing_statutory_ids}"
        )

    records: list[dict[str, Any]] = []
    for rule_id in expected_ids:
        seed_node = seed[rule_id]
        seed_fields = {
            literal_string(k): v
            for k, v in zip(seed_node.keys, seed_node.values)
            if literal_string(k)
        }
        condition = seed_fields.get("rule_condition")
        check_fn = None
        if isinstance(condition, ast.Dict):
            for key, value in zip(condition.keys, condition.values):
                if literal_string(key) == "check_fn":
                    check_fn = literal_string(value)
                    break
        observed = {
            "seed_catalogue": seed_node,
            "statutory_registry": statutory.get(rule_id),
            "evidence_contract": evidence.get(rule_id),
            "applicability_contract": applicability.get(rule_id),
            "legal_reconciliation": reconciliation.get(rule_id),
            "rescue_registry": rescue.get(rule_id),
        }
        if rule_id in typed_statutory:
            observed["statutory_legacy_fallback"] = legacy_statutory.get(rule_id)
        candidates = []
        for key, node in observed.items():
            if node is None:
                continue
            source_key = "statutory_registry" if key == "statutory_legacy_fallback" else key
            path = SOURCES[source_key]
            blob_sha = source_blob_shas[source_key]
            if key == "seed_catalogue":
                symbol = "ILRMF_RULES"
            elif key == "statutory_registry":
                symbol = "_RULES[" + rule_id + "]" if rule_id in typed_statutory else "_LEGACY_RULE_DICTS[" + rule_id + "]"
            elif key == "statutory_legacy_fallback":
                symbol = "_LEGACY_RULE_DICTS[" + rule_id + "]"
            else:
                symbol = {
                    "evidence_contract": "EVIDENCE_REGISTRY",
                    "applicability_contract": "APPLICABILITY_REGISTRY",
                    "legal_reconciliation": "LEGAL_RECONCILIATION",
                    "rescue_registry": "RESCUE_REGISTRY",
                }[key]
            candidates.append({
                "artifact": key,
                "path": path,
                "blob_sha": blob_sha,
                "symbol": symbol,
                "definition_sha256": digest(node),
            })
        for function_path in sorted({site["function_path"] for site in runtime_sites.get(rule_id, [])}):
            candidates.append({
                "artifact": "runtime_engine",
                "path": SOURCES["runtime_engine"],
                "blob_sha": source_blob_shas["runtime_engine"],
                "symbol": function_path,
                "definition_sha256": runtime_visitor.function_digests.get(function_path, digest(trees["runtime_engine"])),
            })
        seed_basis = literal_string(seed_fields.get("statutory_basis", ast.Constant(None)))
        seed_data_points: list[str] = []
        if isinstance(condition, ast.Dict):
            for key, value in zip(condition.keys, condition.values):
                if literal_string(key) == "data_points":
                    seed_data_points = tuple_items(value)
                    break
        evidence_args = call_arguments(evidence.get(rule_id))
        applicability_args = call_arguments(applicability.get(rule_id))
        evidence_contract = {
            "status": "MAPPED" if len(evidence_args) >= 5 else "MISSING",
            "primary_evidence": tuple_items(evidence_args[1]) if len(evidence_args) >= 2 else [],
            "non_compliance_evidence": tuple_items(evidence_args[2]) if len(evidence_args) >= 3 else [],
            "evidentiary_standard": literal_string(evidence_args[3]) if len(evidence_args) >= 4 else None,
            "source_section_label": literal_string(evidence_args[4]) if len(evidence_args) >= 5 else None,
        }
        applicability_contract = {
            "status": "MAPPED" if len(applicability_args) >= 5 else "MISSING",
            "company_types": tuple_items(applicability_args[1]) if len(applicability_args) >= 2 else [],
            "required_conditions": tuple_items(applicability_args[2]) if len(applicability_args) >= 3 else [],
            "exception_inputs": tuple_items(applicability_args[3]) if len(applicability_args) >= 4 else [],
        }
        statutory_node = statutory.get(rule_id)
        statutory_fields_map = statutory_fields(statutory_node) if statutory_node is not None else {}
        statutory_law = literal_string(statutory_fields_map.get("law", ast.Constant(None)))
        statutory_requirement = literal_string(
            statutory_fields_map.get("requirement", ast.Constant(None))
        )
        basis_comparison = (
            "NOT_COMPARABLE_MISSING_STATUTORY_DEFINITION"
            if statutory_node is None else
            "EXACT_TEXT_MATCH" if seed_basis == statutory_law else
            "TEXT_DIVERGENCE_REVIEW_REQUIRED"
        )
        records.append({
            "historical_rule_id": rule_id,
            "seed_rule_name": literal_string(seed_fields.get("rule_name", ast.Constant(None))),
            "identity_resolution": (
                "AMBIGUOUS_KNOWN_PRODUCTION_SEED_COLLISION"
                if rule_id == "INC-001"
                else "UNRESOLVED_ALIASES_AND_NO_EFFECTIVE_REVISION"
            ),
            "evaluator_registry": {
                "product_scoring_member": rule_id in product_scoring_ids,
                "legal_review_approved": rule_id in verified_ids,
                "score_deduction_member": rule_id in score_deduction_ids,
                "authorized_black_override_member": rule_id in black_override_ids,
            },
            "identity_registry": {
                "technical_identity_seeded_in_0116": rule_id in technical_identity_ids,
                "technical_identity_status_in_0116": "ACTIVE",
                "engine_alias_seeded_in_0116": rule_id in engine_alias_ids,
                "engine_alias_resolution_status_in_0116": "UNRESOLVED",
                "quarantined_candidate_seeded_in_0123": rule_id in quarantined_candidate_ids,
                "candidate_identity_status_in_0123": "QUARANTINED",
                "legacy_alias_candidate_in_0123": rule_id in legacy_alias_candidate_ids,
                "legacy_alias_resolution_status_in_0123": (
                    "UNRESOLVED" if rule_id in legacy_alias_candidate_ids else None
                ),
                "legacy_alias_excluded_by_collision_guard": rule_id in legacy_alias_exclusions,
                "effective_revision_seeded": False,
                "live_database_verified": False,
            },
            "historical_origin": "NOT_ESTABLISHED",
            "seed_check_function": check_fn,
            "runtime_evaluator_status": "CONSTRUCTOR_SITE_FOUND" if runtime_sites.get(rule_id) else "NOT_FOUND",
            "runtime_evaluator_sites": sorted(runtime_sites.get(rule_id, []), key=lambda site: (site["function_path"], site["line"])),
            "seed_fact_inputs": seed_data_points,
            "statutory_requirement": statutory_requirement,
            "statutory_definition_kind": "TYPED_STATUTORY_RULE" if rule_id in typed_statutory else "LEGACY_RULE_CONVERTED_TO_TYPED",
            "evidence_contract": evidence_contract,
            "applicability_contract": applicability_contract,
            "fact_evidence_gaps": [
                gap for gap, condition in (
                    ("SEED_DATA_POINTS_MISSING", not seed_data_points),
                    ("EVIDENCE_MAPPING_MISSING", evidence_contract["status"] == "MISSING"),
                    ("APPLICABILITY_MAPPING_MISSING", applicability_contract["status"] == "MISSING"),
                    ("RUNTIME_CONSTRUCTOR_SITE_NOT_FOUND", not runtime_sites.get(rule_id)),
                ) if condition
            ],
            "seed_vs_statutory_basis": basis_comparison,
            "source_candidates": candidates,
            "missing_artifacts": [key for key, node in observed.items() if node is None],
            "legal_review_status": legal_entries[rule_id].get("status", "MISSING"),
            "product_decision_status": product_entries[rule_id].get("product_status", "MISSING"),
            "approval_registry": {
                "legal_disposition_approved": rule_id in legal_disposition_ids,
                "legal_review_status": legal_entries[rule_id].get("status"),
                "legal_register_score_eligible": legal_entries[rule_id].get("score_eligible") == "true",
                "product_approved": rule_id in product_approved_ids,
                "product_status_approved": product_entries[rule_id].get("product_status") == "PRODUCT_APPROVED",
                "product_active": product_entries[rule_id].get("product_active") == "true",
                "product_score_eligible": product_entries[rule_id].get("score_eligible") == "true",
                "product_legal_review_status": product_entries[rule_id].get("legal_review_status"),
                "legal_review_verified": product_entries[rule_id].get("legal_review_verified") == "true",
            },
        })

    result = {
        "schema_version": "1.6.0",
        "baseline_commit": repository_commit,
        "report_type": "AST_SOURCE_DEFINITION_RECONCILIATION_NOT_LEGAL_APPROVAL",
        "rule_count": len(records),
        "approval_registry_summary": {
            "product_approved_rule_ids": len(product_approved_ids),
            "product_approved_matches_scoring": product_approved_ids == product_scoring_ids,
            "product_approval_list_missing_rule_ids": sorted(product_scoring_ids - product_approved_ids),
            "product_approval_list_extra_rule_ids": sorted(product_approved_ids - product_scoring_ids),
            "product_status_approved_rule_ids": sum(
                entry.get("product_status") == "PRODUCT_APPROVED" for entry in product_entries.values()
            ),
            "product_active_rule_ids": sum(
                entry.get("product_active") == "true" for entry in product_entries.values()
            ),
            "product_score_eligible_rule_ids": sum(
                entry.get("score_eligible") == "true" for entry in product_entries.values()
            ),
            "legal_disposition_approved_rule_ids": len(legal_disposition_ids),
            "legal_disposition_matches_verified": legal_disposition_ids == verified_ids,
            "legal_review_required_rule_ids": sum(
                entry.get("status") == "REVIEW_REQUIRED" for entry in legal_entries.values()
            ),
            "legal_review_verified_rule_ids": sum(
                entry.get("legal_review_verified") == "true" for entry in product_entries.values()
            ),
        },
        "evaluator_registry_summary": {
            "product_scoring_rule_ids": len(product_scoring_ids),
            "product_scoring_ids_match_canonical": product_scoring_ids == set(expected_ids),
            "verified_rule_ids": sorted(verified_ids),
            "verified_rule_ids_count": len(verified_ids),
            "score_deduction_rule_ids": len(score_deduction_ids),
            "score_deduction_ids_match_product_scoring": score_deduction_ids == product_scoring_ids,
            "authorized_black_override_rule_ids": sorted(black_override_ids),
        },
        "identity_registry_summary": {
            "source_scope": "MIGRATION_STATIC_EXPECTATIONS_NOT_LIVE_DATABASE_EVIDENCE",
            "technical_identity_ids_seeded_by_0116": len(technical_identity_ids),
            "engine_alias_ids_seeded_by_0116": len(engine_alias_ids),
            "engine_alias_resolution_status": "UNRESOLVED",
            "quarantined_candidate_ids_seeded_by_0123": len(quarantined_candidate_ids),
            "legacy_alias_candidates_in_0123": len(legacy_alias_candidate_ids),
            "legacy_alias_resolution_status": "UNRESOLVED",
            "legacy_alias_exclusions_in_0123": sorted(legacy_alias_exclusions),
            "expected_identity_rows_after_0116_and_0123": len(technical_identity_ids) + len(quarantined_candidate_ids),
            "expected_alias_rows_after_0116_and_0123": len(engine_alias_ids) + len(legacy_alias_ids),
            "engine_alias_exclusions_in_0116": sorted(engine_alias_exclusions),
            "effective_revision_rows_seeded": 0,
            "resolved_aliases_seeded": 0,
            "live_database_verified": False,
        },
        "coverage_summary": {
            "canonical_seed_ids": len(expected_ids),
            "effective_statutory_registry_ids": len(statutory),
            "typed_statutory_definitions": len(typed_statutory),
            "legacy_converted_statutory_definitions": len(set(legacy_statutory) - set(typed_statutory)),
            "typed_applicability_mappings": len(applicability),
            "typed_evidence_mappings": len(evidence),
            "rules_with_runtime_evaluator_sites": len(set(runtime_sites) & set(expected_ids)),
            "runtime_evaluator_site_count": sum(len(sites) for sites in runtime_sites.values()),
        },
        "applicability_missing_rule_ids": sorted(set(expected_ids) - set(applicability)),
        "evidence_missing_rule_ids": sorted(set(expected_ids) - set(evidence)),
        "statutory_missing_rule_ids": missing_statutory_ids,
        "runtime_evaluator_missing_rule_ids": missing_runtime_ids,
        "unregistered_runtime_rule_ids": unregistered_runtime_ids,
        "unresolved_runtime_constructor_sites": runtime_visitor.unresolved,
        "source_artifacts": [
            {"key": key, "path": path, "blob_sha": source_blob_shas[key]}
            for key, path in all_sources().items()
        ],
        "rules": records,
        "limitations": [
            "The baseline commit and blob SHAs pin observed repository content, not the first historical introduction of a rule.",
            "AST presence and exact-text comparison do not establish that two definitions express the same legal obligation.",
            "A ComplianceFlag constructor site identifies a possible emission location, not proof that its enclosing function is reachable or that its facts are authenticated.",
            "A missing mapping is a missing artifact in this source, not proof that the fact or evidence is not collected elsewhere.",
            "No UUID, alias, operative date, instrument, amendment chain, company scope, legal approval, or scoring approval is inferred.",
            "INC-001 remains ambiguous because the seed/engine Section 23 proposition conflicts with the separately observed production Section 9 catalogue proposition.",
        ],
    }
    rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered)


if __name__ == "__main__":
    main()
