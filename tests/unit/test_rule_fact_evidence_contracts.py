from __future__ import annotations

import json
import runpy
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SOURCE_AUDIT = ROOT / "tools" / "audit_rule_source_reconciliation.py"
CONTRACT_BUILDER = ROOT / "tools" / "build_rule_fact_evidence_contracts.py"


def test_85_rule_fact_evidence_contracts_are_complete_and_fail_closed(tmp_path: Path) -> None:
    source_report = tmp_path / "source_reconciliation.json"
    contract_report = tmp_path / "fact_evidence_contracts.json"

    subprocess.run(
        [sys.executable, str(SOURCE_AUDIT), "--output", str(source_report)],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        [
            sys.executable,
            str(CONTRACT_BUILDER),
            "--input",
            str(source_report),
            "--output",
            str(contract_report),
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )

    source = json.loads(source_report.read_text(encoding="utf-8"))
    report = json.loads(contract_report.read_text(encoding="utf-8"))
    assert report["baseline_commit"] == source["baseline_commit"]
    source_by_id = {rule["historical_rule_id"]: rule for rule in source["rules"]}
    contract_by_id = {rule["historical_rule_id"]: rule for rule in report["rules"]}
    for rule_id, source_rule in source_by_id.items():
        declared_inputs = {
            condition.strip("'\\\"")
            for condition in source_rule["applicability_contract"]["required_conditions"]
        }
        contract_fact_keys = {
            fact["fact_key"] for fact in contract_by_id[rule_id]["facts"]
        }
        assert declared_inputs <= contract_fact_keys, (
            f"{rule_id} omits applicability-required facts: "
            f"{sorted(declared_inputs - contract_fact_keys)}"
        )

    current_commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout.strip()
    assert report["baseline_commit"] == current_commit
    assert report["report_type"] == "FAIL_CLOSED_FACT_EVIDENCE_CONTRACT_DRAFTS_NOT_APPROVED"
    assert report["rule_count"] == 85
    assert report["contract_status"] == "DRAFT_INCOMPLETE"

    ids = [rule["historical_rule_id"] for rule in report["rules"]]
    assert ids == sorted(set(ids))
    for rule in report["rules"]:
        assert rule["contract_status"] == "DRAFT_INCOMPLETE"
        assert rule["legal_review_status"] == "REVIEW_REQUIRED"
        assert rule["product_decision_status"] == "PRODUCT_APPROVED"
        source_rule = source_by_id[rule["historical_rule_id"]]
        assert rule["approval_registry"] == source_rule["approval_registry"]
        assert rule["evaluator_registry"] == source_rule["evaluator_registry"]
        assert rule["identity_registry"] == source_rule["identity_registry"]
        assert all(fact["data_type"] == "UNSPECIFIED" for fact in rule["facts"])
        assert all(fact["mapping_status"] == "REQUIRES_DOMAIN_MAPPING" for fact in rule["facts"])
        assert all(item["issuer"] == "UNSPECIFIED" for item in rule["evidence_items"])
        assert all(item["verification_method"] == "UNSPECIFIED" for item in rule["evidence_items"])
        assert all(item["fact_keys_supported"] == [] for item in rule["evidence_items"])

    source_rules_by_id = {
        rule["historical_rule_id"]: rule
        for rule in json.loads(source_report.read_text(encoding="utf-8"))["rules"]
    }
    for rule in report["rules"]:
        actual_fact_keys = {fact["fact_key"] for fact in rule["facts"]}
        required_applicability_facts = {
            condition[1:-1]
            if len(condition) >= 2
            and condition[0] == condition[-1]
            and condition[0] in {"'", '"'}
            else condition
            for condition in source_rules_by_id[rule["historical_rule_id"]][
                "applicability_contract"
            ]["required_conditions"]
        }
        assert required_applicability_facts <= actual_fact_keys, (
            f"{rule['historical_rule_id']} missing applicability facts: "
            f"{sorted(required_applicability_facts - actual_fact_keys)}"
        )

    agm005 = next(rule for rule in report["rules"] if rule["historical_rule_id"] == "AGM-005")
    source_rules = json.loads(source_report.read_text(encoding="utf-8"))["rules"]
    agm005_source = next(
        rule for rule in source_rules if rule["historical_rule_id"] == "AGM-005"
    )
    agm005_fact_keys = {fact["fact_key"] for fact in agm005["facts"]}

    agm005_source = source_by_id["AGM-005"]
    agm005_fact_keys = {fact["fact_key"] for fact in agm005["facts"]}

    # Assert the complete quorum fact contract in one place. This catches a
    # partial repair where one newly required input is added while another is
    # accidentally dropped.
    expected_agm005_facts = {
        "agm_held",
        "member_count",
        "members_present_at_agm",
        "quorum_required",
        "agm_quorum_evidence_ref",
    }
    assert expected_agm005_facts <= agm005_fact_keys, (
        "AGM-005 is missing required quorum facts: "
        f"{sorted(expected_agm005_facts - agm005_fact_keys)}"
    )

    # The builder must append derived/applicability facts, never replace or
    # discard the original seed inputs.
    seed_fact_keys = {
        fact[1:-1]
        if len(fact) >= 2 and fact[0] == fact[-1] and fact[0] in {"'", '"'}
        else fact
        for fact in agm005_source["seed_fact_inputs"]
    }
    assert seed_fact_keys <= agm005_fact_keys, (
        "AGM-005 dropped original seed facts: "
        f"{sorted(seed_fact_keys - agm005_fact_keys)}"
    )
    assert any(
        fact["fact_key"] == "member_count"
        and "not more than six members" in fact["source_evidence"]
        and fact["data_type"] == "UNSPECIFIED"
        and fact["evidence_links"] == []
        and fact["mapping_status"] == "REQUIRES_DOMAIN_MAPPING"
        for fact in agm005["facts"]
    )
    assert "member_count" in {fact["fact_key"] for fact in agm005["facts"]}
    member_count = next(
        fact for fact in agm005["facts"] if fact["fact_key"] == "member_count"
    )
    assert member_count["source_expression"] == "statutory_registry.requirement"
    assert "not more than six members" in member_count["source_evidence"]
    assert member_count["data_type"] == "UNSPECIFIED"
    assert member_count["mapping_status"] == "REQUIRES_DOMAIN_MAPPING"
    assert member_count["evidence_links"] == []
    assert "agm_quorum_evidence_ref" in {fact["fact_key"] for fact in agm005["facts"]}
    assert "REQUIRES_DOMAIN_MAPPING" in {
        condition["mapping_status"] for condition in agm005["applicability_conditions"]
    }

    inc001 = next(rule for rule in report["rules"] if rule["historical_rule_id"] == "INC-001")
    assert inc001["approval_registry"]["product_approved"] is True
    assert inc001["approval_registry"]["product_status_approved"] is True
    assert inc001["approval_registry"]["legal_disposition_approved"] is False
    assert inc001["identity_resolution"] == "AMBIGUOUS_KNOWN_PRODUCTION_SEED_COLLISION"
    assert inc001["contract_status"] == "DRAFT_INCOMPLETE"


def test_builder_rejects_non_pinned_or_incomplete_source_report(tmp_path: Path) -> None:
    source_report = tmp_path / "bad_source.json"
    output = tmp_path / "out.json"
    source_report.write_text(
        json.dumps(
            {
                "baseline_commit": "wrong",
                "report_type": "AST_SOURCE_DEFINITION_RECONCILIATION_NOT_LEGAL_APPROVAL",
                "rules": [],
            }
        ),
        encoding="utf-8",
    )
    result = subprocess.run(
        [
            sys.executable,
            str(CONTRACT_BUILDER),
            "--input",
            str(source_report),
            "--output",
            str(output),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "unexpected AST audit baseline" in result.stderr



def test_builder_rejects_nonexistent_but_well_formed_git_commit(tmp_path: Path) -> None:
    source_report = tmp_path / "stale_source.json"
    output = tmp_path / "out.json"
    source_report.write_text(
        json.dumps({
            "baseline_commit": "a" * 40,
            "report_type": "AST_SOURCE_DEFINITION_RECONCILIATION_NOT_LEGAL_APPROVAL",
            "source_artifacts": [],
            "rules": [],
        }),
        encoding="utf-8",
    )
    result = subprocess.run(
        [
            sys.executable, str(CONTRACT_BUILDER),
            "--input", str(source_report), "--output", str(output),
        ],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "not a resolvable Git commit" in result.stderr



def test_builder_rejects_omitted_source_artifacts_and_tampered_candidate_hashes(
    tmp_path: Path,
) -> None:
    source_report = tmp_path / "source.json"
    output = tmp_path / "out.json"
    subprocess.run(
        [sys.executable, str(SOURCE_AUDIT), "--output", str(source_report)],
        cwd=ROOT, check=True, capture_output=True, text=True,
    )
    original = json.loads(source_report.read_text(encoding="utf-8"))

    omitted = json.loads(json.dumps(original))
    omitted["source_artifacts"].pop()
    source_report.write_text(json.dumps(omitted), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(CONTRACT_BUILDER), "--input", str(source_report),
         "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "source artifact coverage mismatch" in result.stderr

    tampered = json.loads(json.dumps(original))
    tampered["rules"][0]["source_candidates"][0]["blob_sha"] = "0" * 40
    source_report.write_text(json.dumps(tampered), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(CONTRACT_BUILDER), "--input", str(source_report),
         "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert result.returncode != 0
    assert "source candidate provenance mismatch" in result.stderr



def test_builder_rejects_dirty_pinned_source_artifacts(
    tmp_path: Path, monkeypatch,
) -> None:
    import pytest

    source_report = tmp_path / "source.json"
    output = tmp_path / "out.json"
    subprocess.run(
        [sys.executable, str(SOURCE_AUDIT), "--output", str(source_report)],
        cwd=ROOT, check=True, capture_output=True, text=True,
    )
    module = runpy.run_path(str(CONTRACT_BUILDER), run_name="contract_builder_test")
    original_run = subprocess.run

    def report_dirty_source(args, *positional, **kwargs):
        if isinstance(args, (list, tuple)) and args[:4] == [
            "git", "diff", "--quiet", "HEAD",
        ]:
            return subprocess.CompletedProcess(args, 1, "", "")
        return original_run(args, *positional, **kwargs)

    monkeypatch.setattr(subprocess, "run", report_dirty_source)
    monkeypatch.setattr(
        sys, "argv",
        [str(CONTRACT_BUILDER), "--input", str(source_report), "--output", str(output)],
    )
    with pytest.raises(SystemExit, match="uncommitted changes"):
        module["main"]()
    assert not output.exists()
