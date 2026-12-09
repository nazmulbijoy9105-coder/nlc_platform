import json
import sys

import pytest

from scripts import check_dependency_licenses as checker


def _run_inventory(monkeypatch, tmp_path, rows):
    inventory = tmp_path / "licenses.json"
    inventory.write_text(json.dumps(rows), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["check_dependency_licenses.py", str(inventory)])
    return checker.main()


def test_inventory_requires_package_name_version_and_license(monkeypatch, tmp_path):
    with pytest.raises(SystemExit, match="UNKNOWN / INCOMPLETE INVENTORY METADATA"):
        _run_inventory(monkeypatch, tmp_path, [
            {"Name": "example", "License": "MIT"}
        ])


def test_inventory_rejects_non_object_rows(monkeypatch, tmp_path):
    with pytest.raises(SystemExit, match="MALFORMED INVENTORY RECORD"):
        _run_inventory(monkeypatch, tmp_path, [
            {"Name": "example", "Version": "1.0", "License": "MIT"},
            "not-an-inventory-object",
        ])


def test_inventory_rejects_duplicate_package_versions(monkeypatch, tmp_path):
    row = {"Name": "example_pkg", "Version": "1.0", "License": "MIT"}
    with pytest.raises(SystemExit, match="DUPLICATE INVENTORY RECORD"):
        _run_inventory(monkeypatch, tmp_path, [row, dict(row, Name="example-pkg")])


def test_inventory_accepts_complete_explicitly_approved_package(monkeypatch, tmp_path):
    assert _run_inventory(monkeypatch, tmp_path, [
        {"Name": "example", "Version": "1.0", "License": "MIT"}
    ]) == 0


@pytest.mark.parametrize("expression", [
    "GPL-2.0-or-later OR LGPL-2.1-or-later OR MPL-1.1",
    "MPL-2.0",
])
def test_copyleft_pyphen_and_certifi_license_paths_remain_blocked(expression):
    assert checker.is_approved(expression) is False
