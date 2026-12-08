from pathlib import Path

from scripts.check_workflow_yaml import validate_workflow


def _validate(tmp_path: Path, source: str) -> list[str]:
    path = tmp_path / "workflow.yml"
    path.write_text(source, encoding="utf-8")
    return validate_workflow(path)


def test_valid_yaml_merge_override_is_not_a_duplicate(tmp_path):
    assert _validate(
        tmp_path,
        """defaults: &defaults
  runs-on: ubuntu-latest
jobs:
  build:
    <<: *defaults
    runs-on: ubuntu-24.04
    steps:
      - run: echo ok
""",
    ) == []


def test_distinct_on_and_yes_job_ids_remain_strings(tmp_path):
    assert _validate(
        tmp_path,
        """on:
  workflow_dispatch:
jobs:
  on:
    runs-on: ubuntu-latest
    steps:
      - run: echo on
  yes:
    runs-on: ubuntu-latest
    steps:
      - run: echo yes
""",
    ) == []


def test_duplicate_explicit_mapping_key_is_rejected(tmp_path):
    errors = _validate(
        tmp_path,
        """jobs:
  build:
    runs-on: ubuntu-latest
    runs-on: ubuntu-24.04
    steps:
      - run: echo duplicate
""",
    )
    assert errors
    assert "duplicate key" in errors[0]


def test_non_mapping_jobs_is_rejected(tmp_path):
    errors = _validate(tmp_path, "name: invalid\njobs: []\n")
    assert errors == [f"{tmp_path / 'workflow.yml'}: top-level 'jobs' must be a mapping"]


def test_empty_jobs_mapping_is_rejected(tmp_path):
    errors = _validate(tmp_path, "name: invalid\njobs: {}\n")
    assert errors == [f"{tmp_path / 'workflow.yml'}: top-level 'jobs' mapping must not be empty"]
