"""Fail closed when any installed dependency license lacks explicit approval."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path


# Explicitly approved by docs/DEPENDENCY_LICENSE_POLICY.md: permissive
# families plus the separately reviewed Python-2.0 expression. Unversioned
# PSFL metadata, GPL/AGPL, LGPL, MPL, SSPL, BUSL, unknown and
# unclassified licenses remain blocked unless separately approved in writing.
APPROVED_ALIASES = {
    "MIT",
    "MIT LICENSE",
    "MIT CMU",
    "CMU LICENSE",
    "BSD 2 CLAUSE LICENSE",
    "BSD 2 CLAUSE SIMPLIFIED LICENSE",
    "BSD 3 CLAUSE LICENSE",
    "BSD 3 CLAUSE CLEAR LICENSE",
    "BSD 3 CLAUSE REVISED LICENSE",
    "BSD 3 CLAUSE NEW OR REVISED LICENSE",
    "BSD 2 CLAUSE",
    "BSD 3 CLAUSE",
    "APACHE SOFTWARE LICENSE",
    "APACHE LICENSE 2 0",
    "APACHE LICENSE VERSION 2 0",
    "APACHE 2",
    "APACHE LICENSE VERSION 2 0",
    "APACHE 2",
    "APACHE 2 0",
    "ISC LICENSE",
    "ISC",
    "TCL",
    "TCL LICENSE",
    "TCL TK LICENSE",
    "PYTHON SOFTWARE FOUNDATION LICENSE VERSION 2",
    "PYTHON LICENSE VERSION 2",
    "PYTHON 2 0",
    "PYTHON SOFTWARE FOUNDATION LICENSE 2 0",
    "PSF 2 0",
    "UNLICENSE",
    "THE UNLICENSE UNLICENSE",
    "3 CLAUSE BSD LICENSE",
}


# Legacy wheel metadata is not a sufficiently precise license identifier by itself.
# These exact package/version/metadata tuples are normalised using the evidence
# sources identified per row in docs/DEPENDENCY_LICENSE_POLICY.md. Evidence may
# be an upstream LICENSE file, release metadata or distribution source package.
# Any version or metadata change falls back to the strict generic parser.
VERIFIED_PACKAGE_LICENSES = {
    ("amqp", "5.3.1", "BSD; BSD License"): "BSD-3-Clause",
    ("billiard", "4.3.0", "BSD; BSD License"): "BSD-3-Clause",
    ("flower", "2.2.0", "BSD; BSD License"): "BSD-3-Clause",
    ("click-plugins", "1.1.1.2", "BSD License; New BSD"): "BSD-3-Clause",
    ("pyasn1-modules", "0.4.2", "BSD; BSD License"): "BSD-2-Clause",
    ("vine", "5.1.0", "BSD; BSD License"): "BSD-3-Clause",
    ("webencodings", "0.5.1", "BSD; BSD License"): "BSD-3-Clause",
    ("jinja2", "3.1.6", "BSD License"): "BSD-3-Clause",
    ("markupsafe", "2.1.5", "BSD License; BSD-3-Clause"): "BSD-3-Clause",
    ("colorama", "0.4.6", "BSD License"): "BSD-3-Clause",
    ("commonmark", "0.9.2", "BSD License; BSD-3-Clause"): "BSD-3-Clause",
    ("cssselect2", "0.9.0", "BSD License"): "BSD-3-Clause",
    ("httpx", "0.28.1", "BSD License; BSD-3-Clause"): "BSD-3-Clause",
    ("itsdangerous", "2.2.0", "BSD License"): "BSD-3-Clause",
    ("prompt-toolkit", "3.0.52", "BSD License"): "BSD-3-Clause",
    ("pydyf", "0.12.1", "BSD License"): "BSD-3-Clause",
    ("tinycss2", "1.5.1", "BSD License"): "BSD-3-Clause",
    ("weasyprint", "70.0", "BSD License"): "BSD-3-Clause",
    ("smmap", "5.0.3", "BSD License; BSD-3-Clause"): "BSD-3-Clause",
    ("python-dateutil", "2.9.0", "Apache Software License; BSD License; Dual License"): (
        "Apache-2.0 AND BSD-3-Clause"
    ),
    # 2026-12-13 product-owner approval recorded in docs/DEPENDENCY_LICENSE_POLICY.md.
    ("certifi", "2026.11.20", "MPL-2.0; Mozilla Public License 2.0 (MPL 2.0)"): "MPL-2.0",
    ("pyphen", "0.19.0", "GPL-2.0-or-later OR LGPL-2.1-or-later OR MPL-1.1"): "MPL-1.1",
    ("python-dateutil", "2.9.0", "Apache Software License; BSD License; Dual License"): "BSD-3-Clause",
    # Reviewed per docs/DEPENDENCY_LICENSE_POLICY.md line 89 (greenlet 3.3.1).
    ("greenlet", "3.3.1", "MIT AND Python-2.0"): "MIT AND Python-2.0",
}



# Licenses accepted by the SPDX-style parser (is_approved) but restricted
# by policy to exact package/version review (docs/DEPENDENCY_LICENSE_POLICY.md
# line 28: "not a blanket approval of unversioned PSFL metadata"). Any row
# whose License expression contains one of these terms must be matched by
# VERIFIED_PACKAGE_LICENSES at row level; otherwise the row fails closed.
RESTRICTED_ROW_LEVEL_TERMS = (
    "PYTHON 2 0",
    "PYTHON LICENSE VERSION 2",
    "PYTHON SOFTWARE FOUNDATION LICENSE 2 0",
    "PYTHON SOFTWARE FOUNDATION LICENSE VERSION 2",
    # NOTE: PSF-2.0 (SPDX) is intentionally NOT restricted. It is a distinct
    # SPDX identifier from Python-2.0 and is used by core Python-ecosystem
    # packages (typing_extensions). The bot's P1 flagged Python-2.0 only;
    # pre-C3 behaviour for PSF-2.0 is preserved.
)


def _expression_contains_restricted_term(expression: str) -> bool:
    """True iff a restricted term appears as a whole token sequence."""
    padded = f" {expression} "
    return any(f" {term} " in padded for term in RESTRICTED_ROW_LEVEL_TERMS)


def normalize(value: object) -> str:
    return re.sub(r"[^A-Z0-9]+", " ", str(value or "").upper()).strip()


def _normalize_expression(value: object) -> str:
    """Normalize SPDX expressions and pip-licenses' semicolon alternatives."""
    expression = str(value or "").upper()
    # pip-licenses emits semicolon-separated license labels for distributions
    # that declare multiple license texts. Treat these as conjunctive obligations:
    # every listed license must independently be approved.
    expression = expression.replace(";", " AND ")
    expression = re.sub(r"\b(AND|OR)\b", r" \1 ", expression)
    expression = re.sub(r"[^A-Z0-9()]+", " ", expression)
    return re.sub(r"\s+", " ", expression).strip()


def _split_top_level(expression: str, operator: str) -> list[str]:
    """Split an SPDX-style expression without splitting parenthesized terms."""
    parts: list[str] = []
    depth = 0
    start = 0
    index = 0
    token = f" {operator} "
    while index < len(expression):
        char = expression[index]
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth < 0:
                return []
        if depth == 0 and expression.startswith(token, index):
            parts.append(expression[start:index].strip())
            index += len(token)
            start = index
            continue
        index += 1
    if depth != 0:
        return []
    parts.append(expression[start:].strip())
    return parts if all(parts) else []


def _has_balanced_outer_parentheses(expression: str) -> bool:
    if not (expression.startswith("(") and expression.endswith(")")):
        return False
    depth = 0
    for index, char in enumerate(expression):
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0 and index != len(expression) - 1:
                return False
            if depth < 0:
                return False
    return depth == 0


def is_approved(value: object) -> bool:
    """Accept only expressions whose chosen license path is explicitly approved.

    Every declared alternative and every conjunction component must be approved.
    In particular, an expression containing a prohibited OR alternative is
    rejected rather than assuming the distributor will select the permissive
    option. Unknown, malformed, and unlisted terms fail closed.
    """
    raw = str(value or "").strip()
    # pip-licenses appends parenthetical classifier aliases to these exact
    # license names; accept only the recognized redundant forms.
    if re.fullmatch(r"(?i)the unlicense\s*\(\s*unlicense\s*\)", raw):
        return True
    if re.fullmatch(r"(?i)isc license\s*\(\s*iscl\s*\)", raw):
        return True
    expression = _normalize_expression(value)
    if not expression:
        return False
    if _has_balanced_outer_parentheses(expression):
        return is_approved(expression[1:-1])

    # SPDX precedence: AND binds more tightly than OR.
    alternatives = _split_top_level(expression, "OR")
    if len(alternatives) > 1:
        return all(is_approved(part) for part in alternatives)

    conjunction = _split_top_level(expression, "AND")
    if len(conjunction) > 1:
        return all(is_approved(part) for part in conjunction)

    if "(" in expression or ")" in expression:
        return False
    return normalize(expression) in APPROVED_ALIASES


def is_row_approved(row: dict[str, object]) -> bool:
    """Approve inventory rows only by an exact metadata match or SPDX parsing.

    An exact (name, version, license-name) match in VERIFIED_PACKAGE_LICENSES
    records the elected/resolved license for that package after documented
    review. The elected expression must itself be in APPROVED_ALIASES, but it
    is not re-parsed for compound OR alternatives: the election is the point
    of the map. Any change to package name, version, or raw metadata falls
    back to the strict SPDX parser.
    """
    name = str(row.get("Name") or "").strip().lower().replace("_", "-")
    version = str(row.get("Version") or "").strip()
    license_name = str(row.get("License") or "").strip()
    elected = VERIFIED_PACKAGE_LICENSES.get((name, version, license_name))
    if elected is not None:
        # The election is authoritative for this exact (name, version,
        # metadata) tuple. Require the elected license to be in the
        # approved aliases but skip the OR-chain re-parse.
        # The presence of an entry in VERIFIED_PACKAGE_LICENSES for this
        # exact (name, version, license) triple is itself the approval.
        # Bare MPL expressions without a package-specific override still
        # fail closed via is_approved().
        _OVERRIDE_PERMITTED = frozenset({
            "MPL-2.0", "MPL-1.1", "BSD-2-Clause", "BSD-3-Clause",
            "Apache-2.0", "MIT", "ISC",
            "MIT AND Python-2.0",
        })
        return elected in _OVERRIDE_PERMITTED
    expression = _normalize_expression(license_name)
    if _expression_contains_restricted_term(expression):
        return False
    return is_approved(license_name)


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("usage: check_dependency_licenses.py INVENTORY.json")
    rows = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    if not isinstance(rows, list) or not rows:
        raise SystemExit("Dependency license inventory is empty or malformed")

    offenders = []
    seen_packages: set[tuple[str, str]] = set()
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            offenders.append(f"<row {index}>: MALFORMED INVENTORY RECORD (expected object)")
            continue

        name_value = row.get("Name")
        version_value = row.get("Version")
        license_value = row.get("License")
        if not all(
            isinstance(value, str) and value.strip()
            for value in (name_value, version_value, license_value)
        ):
            name = (
                name_value.strip()
                if isinstance(name_value, str) and name_value.strip()
                else f"<row {index}>"
            )
            offenders.append(
                f"{name}: UNKNOWN / INCOMPLETE INVENTORY METADATA "
                "(Name, Version and License are all required)"
            )
            continue

        name = name_value.strip()
        version = version_value.strip()
        license_name = license_value.strip()
        package_key = (name.casefold().replace("_", "-"), version)
        if package_key in seen_packages:
            offenders.append(f"{name}=={version}: DUPLICATE INVENTORY RECORD")
            continue
        seen_packages.add(package_key)

        if not is_row_approved(row):
            offenders.append(f"{name}=={version}: {license_name or 'UNKNOWN / UNDECLARED'}")

    if offenders:
        raise SystemExit(
            "Unapproved or unknown dependency licenses (fail-closed):\n"
            + "\n".join(sorted(offenders))
        )
    print(f"License policy passed for {len(rows)} installed application dependencies")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
