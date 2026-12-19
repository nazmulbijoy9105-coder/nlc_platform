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
    assert len(generated["rules"]) == 85
    assert markdown_output.read_text(encoding="utf-8").count("### ") == 85
