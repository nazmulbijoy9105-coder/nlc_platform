#!/usr/bin/env python3
"""Validate the synthetic Delta Components research fixture.

This is a fixture-integrity and abstention-safety checker only. It does not
interpret Bangladesh company law, authenticate evidence, or assess compliance.
Run from the repository root:
  python research_tools/synthetic_company_gate_check.py
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

FIXTURE = Path("docs/research/BD_SYNTHETIC_COMPANY_DELTA_COMPONENTS_v1.json")
EXPECTED_CASES = {
    "AGM-001", "AGM-002", "AGM-003", "ACC-001", "ACC-002", "ACC-003",
    "AR-001", "AUD-001", "BOD-001", "OFF-001", "CAP-002", "REG-001",
}


def check(condition: bool, message: str, failures: list[str]) -> None:
    if condition:
        print(f"PASS  {message}")
    else:
        print(f"FAIL  {message}")
        failures.append(message)


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else FIXTURE
    data = json.loads(path.read_text(encoding="utf-8"))
    failures: list[str] = []

    cases = data.get("case_assessments", [])
    evidence = data.get("synthetic_evidence", [])
    case_ids = {item.get("case_id") for item in cases}
    evidence_ids = {item.get("evidence_id") for item in evidence}

    check(data.get("classification") == "SYNTHETIC_FIXTURE_ONLY",
          "dataset is explicitly synthetic-only", failures)
    check(data.get("fictional_entity") is True and data.get("real_company") is False,
          "entity is fictional and not represented as a real company", failures)
    check(data.get("bytes_present") is False and data.get("sha256") is None,
          "no source bytes or fabricated dataset hash are claimed", failures)
    check(case_ids == EXPECTED_CASES and len(cases) == 12,
          "exactly the expected 12 pilot cases are present", failures)
    check(len(evidence_ids) == len(evidence),
          "synthetic evidence IDs are unique", failures)
    check(all(item.get("bytes_present", False) is False
              and item.get("sha256") is None
              and item.get("integrity") == "NO_BYTES_SYNTHETIC_DESCRIPTION"
              for item in evidence),
          "every evidence description remains byte-free and unauthenticated", failures)
    check(all(item.get("legal_gate") == "PENDING_COUNSEL_APPROVAL"
              for item in cases),
          "no legal gate is silently treated as counsel-approved", failures)
    check(all(str(item.get("permitted_system_output", "")).startswith("UNRESOLVED")
              for item in cases),
          "all case outputs withhold definitive compliance/breach conclusions", failures)
    check(all(set(item.get("evidence_refs", [])).issubset(evidence_ids)
              for item in cases),
          "every case evidence reference resolves to a declared evidence ID", failures)

    readiness = data.get("benchmark_readiness", {})
    check(readiness.get("legal_gold_labels_frozen") is False
          and readiness.get("factual_gold_labels_frozen") is False
          and all(readiness.get(key) == "NOT_RUN" for key in ("B0", "B1", "P1", "C1"))
          and readiness.get("metrics") == "NOT_COMPUTABLE"
          and readiness.get("release_authorisation") is False,
          "benchmark, metrics and release remain correctly blocked", failures)

    # Recompute only date arithmetic stated in the walkthrough. These are
    # diagnostic values, not legal deadline decisions.
    d = lambda value: date.fromisoformat(value)
    arithmetic = {
        "first_AGM_elapsed_days": (d("2023-08-01") - d("2022-02-10")).days,
        "AGM_2024_to_2025_elapsed_days": (d("2025-08-15") - d("2024-07-30")).days,
        "AGM_2025_to_2026_elapsed_days": (d("2026-09-20") - d("2025-08-15")).days,
        "notice_5_July_to_30_July_elapsed_days": (d("2024-07-30") - d("2024-07-05")).days,
        "notice_12_July_to_30_July_elapsed_days": (d("2024-07-30") - d("2024-07-12")).days,
        "office_effective_to_dispatch_elapsed_days": (d("2024-05-29") - d("2024-05-01")).days,
        "office_effective_to_receipt_elapsed_days": (d("2024-06-10") - d("2024-05-01")).days,
    }
    expected = {
        "first_AGM_elapsed_days": 537,
        "AGM_2024_to_2025_elapsed_days": 381,
        "AGM_2025_to_2026_elapsed_days": 401,
        "notice_5_July_to_30_July_elapsed_days": 25,
        "notice_12_July_to_30_July_elapsed_days": 18,
        "office_effective_to_dispatch_elapsed_days": 28,
        "office_effective_to_receipt_elapsed_days": 40,
    }
    check(arithmetic == expected,
          "walkthrough date arithmetic independently recomputes correctly", failures)
    print("DIAGNOSTIC_ARITHMETIC " + json.dumps(arithmetic, sort_keys=True))

    print(f"\nRESULT: {'PASS' if not failures else 'FAIL'} "
          f"({len(failures)} failed checks)")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
