"""Fail-closed production security evidence and live dependency audit gate."""
from __future__ import annotations

import json
import posixpath
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

DOC_PATH = Path("docs/SECURITY_RISK_ACCEPTANCE.md")
SECTION_TITLE = "## Findings requiring verification before closure"
CLOSED_MARKER = "CLOSED"
ALLOWED_STATUSES = frozenset({"OPEN", CLOSED_MARKER})
EXPECTED_FINDING_NUMBERS = frozenset({1, 2, 3, 4, 5})
# Optional list bullet, optional emphasis around the Status key, then a single value.
STATUS_LINE = re.compile(
    r"^(?:(?:[-+])\s+)?(?:\*\*)?status(?:\*\*)?\s*:(?:\*\*)?\s*(.*?)\s*$",
    re.IGNORECASE,
)
# Exact OPEN/CLOSED with optional surrounding Markdown emphasis only.
# Interior punctuation (C_LOSED, CLOSED_, _CLOSED) must not match.
STATUS_VALUE = re.compile(
    # Paired Markdown emphasis is allowed; a lone underscore or a trailing
    # punctuation character must never be normalized into a valid status.
    r"^(?:\*\*|__|\*)?(OPEN|CLOSED)(?:\*\*|__|\*)?$"
)
# Top-level Markdown ordered-list marker: column zero or up to three leading spaces.
ITEM_MARKER = re.compile(r"^ {0,3}([0-9]+)\.(?:\s|$)")
EVIDENCE_ROOT = "docs/"
REQUIREMENTS_PATH = Path("requirements.txt")
CURRENT_AUDIT_REPORT = Path("artifacts/security/pip-audit-current.json")
PILLOW_REVIEWED_VERSION = "13.0.0"
PILLOW_REVIEWED_WHEEL_SHA256 = "90fea45cb80408dbaa03a0aee58d0e8de01e936e423fd6f645441712e49676d9"
PILLOW_REVIEWED_WHEEL_NAME = "pillow-13.0.0-1brotli121-cp311-cp311-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl"
PILLOW_ADVISORY_ALLOWLIST = frozenset({"CVE-2026-137940", "GHSA-rr9w-vmjp-9cg9"})

BACKTICK_REF = re.compile(r"\x60(docs/[^\x60]+)\x60")
INLINE_LINK = re.compile(
    r'''\]\(\s*(<[^>\n]*>|[^()\s]*(?:\([^()\s]*\)[^()\s]*)*)(?:\s+(?:"[^"]*"|'[^']*'))?\s*\)'''
)
REFERENCE_DEFINITION = re.compile(
    r"^ {0,3}\[([^\]\n]+)\]:\s*(<[^>\n]*>|\S+)", re.MULTILINE
)
REFERENCE_USE = re.compile(r"!?\[([^\]\n]+)\]\[([^\]\n]*)\]")
URL_SCHEME = re.compile(r"^(?:[a-zA-Z][a-zA-Z0-9+.-]*:|//)")


def link_evidence_path(destination: str) -> str | None:
    dest = destination.strip()
    if dest.startswith("<") and dest.endswith(">"):
        dest = dest[1:-1].strip()
    dest = unquote(re.split(r"[?#]", dest, maxsplit=1)[0])
    if not dest or URL_SCHEME.match(dest):
        return None
    if dest.startswith("/"):
        candidate = dest.lstrip("/")
    elif dest.startswith(EVIDENCE_ROOT):
        candidate = dest
    else:
        candidate = posixpath.join(DOC_PATH.parent.as_posix(), dest)
    normalized = posixpath.normpath(candidate)
    return normalized if normalized.startswith(EVIDENCE_ROOT) else None


def _without_fenced_code(value: str) -> str:
    """Remove fenced code blocks before interpreting closure records."""
    return re.sub(r"(?ms)^ {0,3}((?:\x60){3,}|~{3,})[^\n]*\n.*?^ {0,3}\1[ \t]*$", "", value)


def _normalize_status_value(value: str) -> str:
    """Accept exact OPEN/CLOSED with optional surrounding emphasis markers.

    Does not strip interior punctuation: C_LOSED, CLOSED_, and _CLOSED stay invalid.
    """
    match = STATUS_VALUE.fullmatch(value.strip())
    return match.group(1) if match else value.strip()


def item_statuses(block: str) -> list[str]:
    statuses = []
    for line in _without_fenced_code(block).splitlines():
        candidate = line.strip()
        # Markdown may emphasize the complete metadata line (**Status: CLOSED**)
        # or just the key/value (**Status:** CLOSED / Status: **CLOSED**).
        # Remove only a matched pair surrounding the whole line; never strip
        # arbitrary punctuation or underscores from the status value.
        if candidate.startswith("**") and candidate.endswith("**") and len(candidate) > 4:
            candidate = candidate[2:-2].strip()
        match = STATUS_LINE.match(candidate)
        if match:
            raw = match.group(1).strip()
            normalized = _normalize_status_value(raw)
            # Accept only exact OPEN/CLOSED; keep raw text otherwise so
            # malformed values remain visible in failures.
            statuses.append(normalized if normalized in ALLOWED_STATUSES else raw)
    return statuses


def is_closed(block: str) -> bool:
    statuses = item_statuses(block)
    return bool(statuses) and all(status == CLOSED_MARKER for status in statuses)


def referenced_evidence_paths(body: str, document: str | None = None) -> list[str]:
    refs = list(BACKTICK_REF.findall(body))
    destinations = INLINE_LINK.findall(body)
    definitions = {
        label.strip().casefold(): destination
        for label, destination in REFERENCE_DEFINITION.findall(document or body)
    }
    for link_text, reference_label in REFERENCE_USE.findall(body):
        label = reference_label.strip() or link_text.strip()
        destination = definitions.get(label.casefold())
        if destination is not None:
            destinations.append(destination)
    for destination in destinations:
        path = link_evidence_path(destination)
        if path is not None:
            refs.append(path)
    return list(dict.fromkeys(refs))


def audit_current_dependencies() -> tuple[bool, str]:
    """Run a live audit and allow only the documented, artifact-bound Pillow exception."""
    if not REQUIREMENTS_PATH.is_file():
        return False, f"production requirements file is missing: {REQUIREMENTS_PATH}"
    requirements_text = REQUIREMENTS_PATH.read_text(encoding="utf-8")
    # Bind the exception to one parsed Pillow requirement, not unrelated text
    # elsewhere in the file (including comments).
    pillow_lines = [
        line.strip()
        for line in requirements_text.splitlines()
        if re.match(r"^\\s*pillow(?:\\s|[<>=!~@;\\[]|$)", line, re.IGNORECASE)
    ]
    reviewed_pillow_wheel_is_pinned = False
    if len(pillow_lines) == 1:
        try:
            from packaging.requirements import Requirement

            pillow_requirement = Requirement(pillow_lines[0])
            reviewed_pillow_wheel_is_pinned = (
                pillow_requirement.name.casefold() == "pillow"
                and pillow_requirement.url is not None
                and pillow_requirement.url.endswith(
                    f"{PILLOW_REVIEWED_WHEEL_NAME}#sha256={PILLOW_REVIEWED_WHEEL_SHA256}"
                )
                and str(pillow_requirement.marker)
                == 'sys_platform == "linux" and python_version == "3.11" and platform_machine == "x86_64"'
            )
        except (ImportError, ValueError):
            # A malformed or unparseable pin must never activate the exception.
            reviewed_pillow_wheel_is_pinned = False
    CURRENT_AUDIT_REPORT.parent.mkdir(parents=True, exist_ok=True)
    CURRENT_AUDIT_REPORT.unlink(missing_ok=True)
    try:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "pip_audit",
                "-r",
                str(REQUIREMENTS_PATH),
                "--format",
                "json",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as exc:
        return False, f"could not execute pip-audit: {exc}"
    try:
        report = json.loads(result.stdout)
    except (TypeError, json.JSONDecodeError):
        detail = result.stderr.strip() or result.stdout.strip() or "no JSON output"
        return False, f"pip-audit did not produce valid JSON: {detail}"
    if not isinstance(report, dict) or not isinstance(report.get("dependencies"), list):
        return False, "pip-audit JSON has no dependencies array"
    dependencies = report["dependencies"]
    if not dependencies or any(
        not isinstance(item, dict)
        or not isinstance(item.get("name"), str)
        or not isinstance(item.get("version"), str)
        or not isinstance(item.get("vulns"), list)
        for item in dependencies
    ):
        return False, "pip-audit JSON contains an empty or malformed dependency inventory"

    # Retain the unmodified audit output. Only the two named advisories on the
    # exact reviewed Pillow version/wheel may be treated as accepted; the same
    # IDs on any other package or version remain blocking findings.
    CURRENT_AUDIT_REPORT.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    accepted_findings = []
    blocking_findings = []
    for dependency in dependencies:
        for vulnerability in dependency["vulns"]:
            finding = (
                str(dependency["name"]),
                str(dependency["version"]),
                str(vulnerability.get("id") or ""),
            )
            is_reviewed_pillow_exception = (
                reviewed_pillow_wheel_is_pinned
                and finding[0].casefold() == "pillow"
                and finding[1] == PILLOW_REVIEWED_VERSION
                and finding[2] in PILLOW_ADVISORY_ALLOWLIST
            )
            (accepted_findings if is_reviewed_pillow_exception else blocking_findings).append(finding)

    expected_audit_exit = (
        result.returncode == 0
        or (result.returncode == 1 and bool(accepted_findings) and not blocking_findings)
    )
    if not expected_audit_exit or blocking_findings:
        return False, (
            f"current dependency audit failed: exit={result.returncode}, "
            f"packages={len(dependencies)}, accepted_pillow_advisories={len(accepted_findings)}, "
            f"blocking_vulnerabilities={len(blocking_findings)}; "
            f"report={CURRENT_AUDIT_REPORT}"
        )
    return True, (
        f"current dependency audit passed with {len(accepted_findings)} "
        "artifact-bound Pillow advisory exception(s); "
        f"blocking_vulnerabilities=0, packages={len(dependencies)}; "
        f"unmodified_report={CURRENT_AUDIT_REPORT}"
    )


def _item_number(block: str) -> int | None:
    """Return an ASCII ordered-list number (column 0 or up to 3 leading spaces)."""
    lines = block.splitlines()
    if not lines:
        return None
    match = ITEM_MARKER.match(lines[0])
    return int(match.group(1)) if match else None


def _has_description(block: str) -> bool:
    """Require meaningful item text apart from its marker and status metadata."""
    lines = _without_fenced_code(block).splitlines()
    if not lines:
        return False
    first = re.sub(r"^ {0,3}[0-9]+\.\s*", "", lines[0]).strip()
    remaining = [
        line.strip()
        for line in lines[1:]
        if not STATUS_LINE.match(line.strip())
    ]
    return bool(first or any(remaining))


def main(argv: list[str] | None = None) -> int:
    """Run the closure gate.

    Default (fail-closed production gate): require exactly one ``Status:
    CLOSED`` per item, all required finding numbers, no duplicates or
    unexpected numbers, existing referenced evidence files, and a live
    ``pip-audit`` report with zero vulnerabilities.

    ``--structure-only``: skip the live pip-audit and permit exactly one
    ``Status: OPEN`` or ``Status: CLOSED`` per required item. It still
    rejects malformed/conflicting statuses, missing or duplicate findings,
    unexpected numbers, and missing evidence files.
    """
    args = sys.argv[1:] if argv is None else argv
    structure_only = "--structure-only" in args

    if not DOC_PATH.is_file():
        print(f"FAIL: {DOC_PATH} is missing")
        return 1
    text = DOC_PATH.read_text(encoding="utf-8")
    if SECTION_TITLE not in text:
        print(f"FAIL: section {SECTION_TITLE!r} not found in {DOC_PATH}")
        return 1
    body = text.split(SECTION_TITLE, 1)[1].split("\n## ", 1)[0]
    # Ignore fenced examples. Ordered-list markers at column zero or with up
    # to three leading spaces are closure records (CommonMark list rules).
    body_without_code = _without_fenced_code(body)
    blocks = [
        block
        for block in re.split(
            r"(?m)(?=^ {0,3}[0-9]+\.(?:\s|$))",
            body_without_code.strip("\n"),
        )
        if _item_number(block) is not None
    ]
    if not blocks:
        print("FAIL: no numbered closure items found")
        return 1

    failures: list[str] = []
    open_items: list[str] = []
    seen_numbers: dict[int, str] = {}
    for block in blocks:
        title = block.splitlines()[0].strip()
        number = _item_number(block)
        if number is None:
            failures.append(f"closure item has no valid leading number: {title!r}")
        elif number in seen_numbers:
            failures.append(
                f"duplicate closure item {number}: {title!r} repeats "
                f"{seen_numbers[number]!r}"
            )
        else:
            seen_numbers[number] = title

        if not _has_description(block):
            failures.append(f"closure item has no description: {title}")
        statuses = item_statuses(block)
        if len(statuses) != 1 or statuses[0].strip() not in ALLOWED_STATUSES:
            failures.append(
                f"item must contain exactly one Status: OPEN or Status: CLOSED line: {title}"
            )
        elif statuses[0].strip() == "OPEN":
            if structure_only:
                open_items.append(title)
            else:
                failures.append(
                    f"item not CLOSED (needs a 'Status: {CLOSED_MARKER}' line): {title}"
                )
    missing_numbers = EXPECTED_FINDING_NUMBERS - set(seen_numbers)
    unexpected_numbers = set(seen_numbers) - EXPECTED_FINDING_NUMBERS
    if missing_numbers:
        failures.append(
            "missing required closure item(s): "
            + ", ".join(str(number) for number in sorted(missing_numbers))
        )
    if unexpected_numbers:
        failures.append(
            "unexpected closure item number(s): "
            + ", ".join(str(number) for number in sorted(unexpected_numbers))
        )

    for ref in referenced_evidence_paths(body, text):
        if not Path(ref).is_file():
            failures.append(f"missing evidence file: {ref}")

    if not structure_only:
        audit_ok, audit_message = audit_current_dependencies()
        print(("OK: " if audit_ok else "FAIL: ") + audit_message)
        if not audit_ok:
            failures.append(audit_message)

    if failures:
        for failure in failures:
            print(f"FAIL: {failure}")
        label = "structure check" if structure_only else "security-acceptance closure check"
        print(
            f"{label} failed ({len(failures)} issue(s)); "
            "production release must not proceed."
        )
        return 1

    if structure_only:
        print(
            f"OK (structure-only): {len(blocks)} closure item(s), "
            f"{len(seen_numbers)} unique; {len(open_items)} OPEN item(s) "
            "(production gate will block until CLOSED)."
        )
        for title in open_items:
            print(f"  OPEN: {title}")
    else:
        print(
            f"OK: all {len(blocks)} closure item(s) CLOSED; evidence exists; "
            "live audit passed."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
