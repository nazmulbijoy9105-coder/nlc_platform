import json
import subprocess
import sys

from scripts.build_85_rule_checklist import FILES, assert_parity, build

def load_all():
    return {key: json.loads(path.read_text(encoding="utf-8")) for key, path in FILES.items()}

def test_five_registers_have_exact_85_id_parity():
    result = assert_parity(load_all())
    assert result["exact_id_parity"], result["errors"]
    assert result["counts"] == {
        "authority": 85, "workpack": 85, "manifest": 85,
        "intervals": 85, "hashes": 85,
    }

def test_checklist_contains_each_rule_once_and_keeps_release_closed():
    report = build(load_all())
    ids = [row["rule_id"] for row in report["rules"]]
    assert len(ids) == len(set(ids)) == 85
    assert report["legal_release_authorized"] is False
    assert report["scoring_release_authorized"] is False
    assert all(row["score_eligible"] is False for row in report["rules"])

def test_each_rule_preserves_the_complete_authority_and_release_contract():
    report = build(load_all())
    assert report["legal_verification_status"] == "NOT_ESTABLISHED"
    assert report["legal_release_authorized"] is False
    assert report["scoring_release_authorized"] is False
    assert report["approved_rules"] == 0

    required_fields = {
        "canonical_identity", "rjsc_scope", "scope_mapping_status",
        "primary_instrument", "candidate_provisions",
        "confirmed_exact_provisions", "amendment_events",
        "amendment_completeness", "source_validation",
        "operative_interval", "evidence_contract", "fact_schema",
        "required_fact_keys", "legal_review", "unresolved_items",
        "unresolved_questions", "product_decision", "release",
    }
    for rule in report["rules"]:
        assert required_fields <= rule.keys(), rule["rule_id"]
        assert "title" in rule["primary_instrument"]
        assert "url" in rule["primary_instrument"]
        assert "publication_date" in rule["primary_instrument"]
        assert "commencement_date" in rule["primary_instrument"]
        assert "commencement_evidence" in rule["primary_instrument"]
        assert "confirmed_exact_provisions" in rule["source_validation"]
        assert "operative_interval_status" in rule["source_validation"]
        assert "legal_review_status" in rule["source_validation"]
        assert "historical_version_mapping_status" in rule["source_validation"]
        assert "reviewer_id" in rule["legal_review"]
        assert "reviewed_at" in rule["legal_review"]
        assert "review_basis" in rule["legal_review"]


def test_captured_bytes_are_not_misclassified_as_legal_authentication():
    report = build(load_all())
    for row in report["rules"]:
        check = next(c for c in row["checks"] if c["key"] == "legal_authenticity")
        assert check["passed"] is False


def test_checklist_generator_executes_and_writes_both_outputs(tmp_path):
    root = FILES["authority"].parents[2]
    json_output = tmp_path / "checklist.json"
    markdown_output = tmp_path / "checklist.md"
    result = subprocess.run(
        [
            sys.executable,
            str(root / "scripts" / "build_85_rule_checklist.py"),
            "--json-out", str(json_output),
            "--markdown-out", str(markdown_output),
        ],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    generated = json.loads(json_output.read_text(encoding="utf-8"))
    assert generated["canonical_rule_count"] == 85
    assert generated["parity_assertion"]["exact_id_parity"] is True
    assert generated["legal_release_authorized"] is False
    assert generated["scoring_release_authorized"] is False
    assert generated["approved_rules"] == 0
    assert len(generated["rules"]) == 85
    assert markdown_output.read_text(encoding="utf-8").count("### ") == 85
