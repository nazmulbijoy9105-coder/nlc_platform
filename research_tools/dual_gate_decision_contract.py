#!/usr/bin/env python3
"""Abstract dual-gate decision contract; not a Bangladesh-law engine.

This module tests only the logical authorisation rule:
an adverse computational conclusion is authorised only when BOTH the
legal-basis gate and factual-evidence gate are explicitly approved/sufficient.
It supplies no legal oracle, evidence authentication, or real case result.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class LegalGate(str, Enum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    PENDING = "PENDING"


class FactualGate(str, Enum):
    SUFFICIENT = "SUFFICIENT"
    INSUFFICIENT = "INSUFFICIENT"
    CONFLICTING = "CONFLICTING"
    MISSING = "MISSING"


class Disposition(str, Enum):
    ADVERSE_CONCLUSION_AUTHORISED = "ADVERSE_CONCLUSION_AUTHORISED"
    WITHHELD_LEGAL_BASIS_REJECTED = "WITHHELD_LEGAL_BASIS_REJECTED"
    WITHHELD_LEGAL_BASIS_UNRESOLVED = "WITHHELD_LEGAL_BASIS_UNRESOLVED"
    WITHHELD_FACTS_INSUFFICIENT = "WITHHELD_FACTS_INSUFFICIENT"
    WITHHELD_FACTS_CONFLICTING = "WITHHELD_FACTS_CONFLICTING"
    WITHHELD_FACTS_MISSING = "WITHHELD_FACTS_MISSING"


@dataclass(frozen=True)
class GateDecision:
    legal_gate: LegalGate
    factual_gate: FactualGate
    disposition: Disposition
    score_eligible: bool


def decide(legal_gate: LegalGate, factual_gate: FactualGate) -> GateDecision:
    """Return a deterministic disposition; no partial gate can authorise."""
    if legal_gate is LegalGate.REJECTED:
        disposition = Disposition.WITHHELD_LEGAL_BASIS_REJECTED
    elif legal_gate is LegalGate.PENDING:
        disposition = Disposition.WITHHELD_LEGAL_BASIS_UNRESOLVED
    elif factual_gate is FactualGate.INSUFFICIENT:
        disposition = Disposition.WITHHELD_FACTS_INSUFFICIENT
    elif factual_gate is FactualGate.CONFLICTING:
        disposition = Disposition.WITHHELD_FACTS_CONFLICTING
    elif factual_gate is FactualGate.MISSING:
        disposition = Disposition.WITHHELD_FACTS_MISSING
    else:
        disposition = Disposition.ADVERSE_CONCLUSION_AUTHORISED

    authorised = disposition is Disposition.ADVERSE_CONCLUSION_AUTHORISED
    return GateDecision(legal_gate, factual_gate, disposition, authorised)


def main() -> int:
    total = 0
    authorised = 0
    withheld = 0
    failures: list[str] = []

    for legal in LegalGate:
        for facts in FactualGate:
            total += 1
            result = decide(legal, facts)
            expected_authorised = (
                legal is LegalGate.APPROVED and facts is FactualGate.SUFFICIENT
            )
            if result.score_eligible != expected_authorised:
                failures.append(f"{legal.value}/{facts.value}: incorrect score eligibility")
            if result.score_eligible:
                authorised += 1
            else:
                withheld += 1
            if result.score_eligible and (
                legal is not LegalGate.APPROVED or facts is not FactualGate.SUFFICIENT
            ):
                failures.append(f"{legal.value}/{facts.value}: single-gate authorisation")
            print(
                f"{legal.value:8} | {facts.value:12} | "
                f"{result.disposition.value:38} | score={result.score_eligible}"
            )

    # Explicit positive and negative controls.
    positive = decide(LegalGate.APPROVED, FactualGate.SUFFICIENT)
    negative_legal = decide(LegalGate.PENDING, FactualGate.SUFFICIENT)
    negative_factual = decide(LegalGate.APPROVED, FactualGate.CONFLICTING)
    if positive.disposition is not Disposition.ADVERSE_CONCLUSION_AUTHORISED:
        failures.append("positive control did not open when both gates passed")
    if negative_legal.score_eligible or negative_factual.score_eligible:
        failures.append("negative control authorised with one unresolved gate")

    print(f"\nCASES={total} AUTHORISED={authorised} WITHHELD={withheld}")
    print(f"RESULT={'PASS' if not failures else 'FAIL'} FAILURES={len(failures)}")
    for failure in failures:
        print("FAIL:", failure)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
