from __future__ import annotations

import pytest

import scripts.check_rule_verification as rule_guard

from scripts.check_dependency_licenses import APPROVED_ALIASES, normalize
from scripts.check_openapi_contract import (
    REQUIRED_OPERATIONS,
    REQUIRED_RESPONSE_FIELDS,
    validate_schema,
)


def _valid_openapi() -> dict:
    paths = {}
    components = {"schemas": {}}
    for (path, method), requires_schema in REQUIRED_OPERATIONS.items():
        operation = {"responses": {"200": {"description": "OK"}}}
        if requires_schema:
            schema_name = f"Contract{len(components['schemas'])}"
            operation["responses"]["200"]["content"] = {
                "application/json": {
                    "schema": {"$ref": f"#/components/schemas/{schema_name}"}
                }
            }
            components["schemas"][schema_name] = {
                "type": "object",
                "properties": {
                    field: {"type": "string"}
                    for field in REQUIRED_RESPONSE_FIELDS.get((path, method), set())
                },
            }
        paths[path] = {method: operation}
    return {
        "openapi": "3.1.0",
        "paths": paths,
        "components": components,
    }


def test_openapi_contract_accepts_required_operations_and_response_schemas():
    validate_schema(_valid_openapi())


def test_openapi_prefix_cannot_be_satisfied_by_unrelated_substring():
    schema = _valid_openapi()
    del schema["paths"]["/api/v1/auth/login"]
    del schema["paths"]["/api/v1/auth/refresh"]
    schema["paths"]["/unrelated/api/v1/auth/login"] = {
        "post": {"responses": {"200": {"description": "not the auth route"}}}
    }
    with pytest.raises(SystemExit, match="path prefixes missing|missing client operations"):
        validate_schema(schema)


def test_openapi_contract_rejects_missing_client_response_schema():
    schema = _valid_openapi()
    schema["paths"]["/api/v1/companies"]["get"]["responses"] = {
        "200": {"description": "schema removed"}
    }
    with pytest.raises(SystemExit, match="response schemas"):
        validate_schema(schema)


def test_openapi_contract_rejects_removed_client_response_field():
    schema = _valid_openapi()
    ref = schema["paths"]["/api/v1/rules"]["get"]["responses"]["200"]["content"][
        "application/json"
    ]["schema"]["$ref"]
    component = ref.rsplit("/", 1)[-1]
    del schema["components"]["schemas"][component]["properties"]["rule_id"]
    with pytest.raises(SystemExit, match="response fields"):
        validate_schema(schema)


def test_unapproved_psfl_is_rejected_without_a_runtime_license_decision():
    from scripts.check_dependency_licenses import is_approved

    assert normalize("Python Software Foundation License") not in APPROVED_ALIASES
    assert normalize("PSFL") not in APPROVED_ALIASES
    assert not is_approved("Python Software Foundation License")
    assert not is_approved("PSFL")
    assert is_approved("Unlicense")
    assert normalize("MIT License") in APPROVED_ALIASES

def test_production_image_and_license_sbom_use_runtime_requirements():
    from pathlib import Path

    dockerfile = Path("Dockerfile").read_text(encoding="utf-8")
    license_workflow = Path(".github/workflows/license-policy.yml").read_text(encoding="utf-8")
    sbom_workflow = Path(".github/workflows/sbom.yml").read_text(encoding="utf-8")
    dependency_audit_workflow = Path(".github/workflows/security-dependency-audit.yml").read_text(encoding="utf-8")
    runtime_requirements = Path("requirements-runtime.txt").read_text(encoding="utf-8")
    development_requirements = Path("requirements.txt").read_text(encoding="utf-8")

    assert "COPY requirements-runtime.txt ." in dockerfile
    assert "defusedxml==0.7.1" not in runtime_requirements
    assert "py-serializable==1.1.2" not in runtime_requirements
    assert "boolean.py==5.0" not in runtime_requirements
    assert "CI-only module" in dockerfile
    assert "defusedxml" in dockerfile
    assert "-r requirements-runtime.txt" in dockerfile
    assert ".venv-app/bin/python -m pip install --no-deps -r requirements-runtime.txt" in license_workflow
    assert "pip uninstall -y pip setuptools" in dockerfile
    assert "python -m pip uninstall -y setuptools || true" in dockerfile
    assert 'find_spec("setuptools") is None' in dockerfile
    assert ".venv-app/bin/python -m pip uninstall -y setuptools" in license_workflow
    assert "--ignore-packages pip" in license_workflow
    assert "cyclonedx-py requirements requirements-runtime.txt" in sbom_workflow
    assert "TEMP_WHEEL_DIR" in dependency_audit_workflow
    assert '"retained_wheel": False' in dependency_audit_workflow
    assert '"distribution_approval": "NOT_GRANTED"' in dependency_audit_workflow
    assert "artifacts/security-audit/defusedxml-0.7.1-*.whl" not in dependency_audit_workflow
    assert "pytest==" not in runtime_requirements
    assert "ruff==" not in runtime_requirements
    assert "mypy==" not in runtime_requirements
    assert "pip_audit==" not in runtime_requirements
    assert "cyclonedx-python-lib==" in development_requirements
    assert "pip_audit==" in development_requirements
    assert "defusedxml==" not in development_requirements
    assert "py-serializable==" not in development_requirements
    assert "boolean.py==" not in development_requirements

def test_dependency_license_expression_parser_preserves_fail_closed_policy():
    from scripts.check_dependency_licenses import is_approved

    assert is_approved("Apache-2.0 OR BSD-3-Clause")
    assert is_approved("Apache-2.0 AND BSD-2-Clause")
    assert is_approved("MIT OR (Apache-2.0 AND BSD-3-Clause)")
    assert not is_approved("Python Software Foundation License")
    assert is_approved("BSD-2-Clause AND Unlicense AND MIT")
    assert is_approved("3-Clause BSD License")
    assert is_approved("The Unlicense (Unlicense)")
    assert is_approved("ISC License (ISCL)")
    assert not is_approved("BSD License")
    assert not is_approved("Apache Software License; BSD License")
    assert is_approved("Apache 2; Apache Software License")
    assert is_approved("Apache License, Version 2.0; Apache Software License")
    assert is_approved("Apache Software License; MIT License")
    assert not is_approved("MPL-2.0 AND (Apache-2.0 OR MIT)")
    assert not is_approved("MIT OR GPL-3.0-only")
    assert not is_approved("Apache-2.0 OR (MIT AND GPL-3.0-only)")
    assert not is_approved("(MIT OR GPL-3.0-only) AND BSD-3-Clause")
    assert is_approved("MIT AND Python-2.0")
    assert is_approved("Python License, Version 2")
    assert is_approved("MIT-CMU")
    assert is_approved("BSD-3-Clause AND TCL")
    assert not is_approved("UNKNOWN")
    assert not is_approved("MIT OR")


def test_dependency_license_metadata_aliases_do_not_expand_approved_families():
    from scripts.check_dependency_licenses import is_approved

    assert is_approved("Apache 2")
    assert is_approved("Apache License, Version 2.0")
    assert is_approved("New BSD")
    assert is_approved("BSD; BSD License")
    assert not is_approved("Apache Software License; BSD License; Dual License")
    assert not is_approved("MIT; Dual License")
    assert not is_approved("MIT;")
    assert not is_approved("BSD")
    assert not is_approved("Dual License")
def test_legacy_bsd_metadata_requires_exact_package_version_and_label():
    from scripts.check_dependency_licenses import is_row_approved

    assert is_row_approved({
        "Name": "amqp",
        "Version": "5.3.1",
        "License": "BSD; BSD License",
    })
    assert is_row_approved({
        "Name": "pyasn1-modules",
        "Version": "0.4.2",
        "License": "BSD; BSD License",
    })
    assert is_row_approved({
        "Name": "Jinja2",
        "Version": "3.1.6",
        "License": "BSD License",
    })
    assert is_row_approved({
        "Name": "python-dateutil",
        "Version": "2.9.0",
        "License": "Apache Software License; BSD License; Dual License",
    })
    assert is_row_approved({
        "Name": "weasyprint",
        "Version": "70.0",
        "License": "BSD License",
    })
    assert not is_row_approved({
        "Name": "amqp",
        "Version": "5.3.2",
        "License": "BSD; BSD License",
    })
    assert not is_row_approved({
        "Name": "unreviewed-package",
        "Version": "1.0.0",
        "License": "BSD; BSD License",
    })
    assert not is_row_approved({
        "Name": "amqp",
        "Version": "5.3.1",
        "License": "BSD License",
    })



def test_runtime_image_and_license_audit_remove_bootstrap_setuptools():
    from pathlib import Path

    dockerfile = Path("Dockerfile").read_text(encoding="utf-8")
    license_workflow = Path(".github/workflows/license-policy.yml").read_text(encoding="utf-8")

    assert "pip uninstall -y pip setuptools" in dockerfile
    assert ".venv-app/bin/python -m pip uninstall -y setuptools" in license_workflow



def test_weasyprint_hard_pyphen_dependency_is_pinned_in_runtime_manifest():
    from pathlib import Path

    runtime_requirements = Path("requirements-runtime.txt").read_text(encoding="utf-8")
    full_requirements = Path("requirements.txt").read_text(encoding="utf-8")

    assert "pyphen==0.19.0" in runtime_requirements
    assert "pyphen==0.19.0" in full_requirements
    assert "certifi==2026.11.20" in runtime_requirements
    assert "certifi==2026.11.20" in full_requirements
    assert "release licence blocker" in runtime_requirements
    assert "release licence blocker" in full_requirements



def test_smmap_legacy_metadata_requires_exact_release_mapping():
    from scripts.check_dependency_licenses import is_row_approved

    assert is_row_approved({
        "Name": "smmap",
        "Version": "5.0.3",
        "License": "BSD License; BSD-3-Clause",
    })
    assert not is_row_approved({
        "Name": "smmap",
        "Version": "5.0.4",
        "License": "BSD License; BSD-3-Clause",
    })


@pytest.mark.parametrize(
    "source",
    [
        "VERIFIED_RULE_IDS: frozenset[str] = frozenset()",
        "VERIFIED_RULE_IDS = frozenset()",
    ],
)
def test_rule_verification_guard_accepts_only_empty_literal_allowlist(source):
    assert rule_guard._verified_rule_ids_empty(source) is True


@pytest.mark.parametrize(
    "source",
    [
        "VERIFIED_RULE_IDS = frozenset({'AGM-001'})",
        "VERIFIED_RULE_IDS = frozenset(['AGM-001'])",
        "VERIFIED_RULE_IDS = frozenset(tuple())",
        "VERIFIED_RULE_IDS = build_verified_ids()",
        "VERIFIED_RULE_IDS = frozenset()\nVERIFIED_RULE_IDS = frozenset()",
    ],
)
def test_rule_verification_guard_rejects_populated_or_dynamic_allowlist(source):
    assert rule_guard._verified_rule_ids_empty(source) is False
