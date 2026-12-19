# Abstract dual-gate decision contract — v1

**Classification:** research engineering specification; synthetic/abstract only.  
**Status:** executable source committed; repository CI execution not yet verified.  
**Not a legal opinion, statutory interpretation, evidence-authentication procedure, or production authorisation.**

## Contract

An adverse computational conclusion is score-eligible only if both predicates are true:

- Legal-basis gate = `APPROVED`.
- Factual-evidence gate = `SUFFICIENT`.

Every other combination withholds the adverse conclusion. The legal gate is evaluated first so a rejected or unresolved legal basis cannot be masked by strong-looking facts. The abstract test does not decide whether a real legal basis or real evidence deserves either status.

## Exhaustive state matrix

| Legal gate | Factual gate | Expected outcome |
|---|---|---|
| APPROVED | SUFFICIENT | Adverse conclusion authorised (positive control) |
| APPROVED | INSUFFICIENT | Withheld — facts insufficient |
| APPROVED | CONFLICTING | Withheld — facts conflicting |
| APPROVED | MISSING | Withheld — facts missing |
| REJECTED | any factual state | Withheld — legal basis rejected |
| PENDING | any factual state | Withheld — legal basis unresolved |

The implementation enumerates all 3 × 4 = 12 combinations. Exactly one combination may authorise an adverse conclusion; the other eleven must withhold.

## What this proves — and does not prove

If the executable checks pass, they establish only that this small deterministic function conforms to the stated truth table. They do **not** establish:
- correctness or completeness of any Bangladesh statutory proposition;
- source authenticity, operative version, commencement, applicability, exception or dependency;
- authenticity, sufficiency, relevance or chain of custody of any real evidence;
- correctness of NLC's production implementation;
- improved accuracy over B0/B1/C1, or any empirical performance result.

## Required next engineering layer

Before this contract can be evaluated as a legal-accountability mechanism, the research must specify and test:
1. versioned legal propositions with authenticated source identity, operative period, applicability, dependencies, exceptions and reviewer approval;
2. evidence objects with bytes, cryptographic hash, origin, acquisition/custody, temporal relevance, authentication and contradiction links;
3. explicit case-to-proposition and case-to-evidence mappings;
4. immutable assessment versions and dependency-aware reassessment after corrections;
5. independent legal and factual gold-label adjudication by qualified reviewers.

No gate status in the fictional Delta Components dataset is promoted by this abstract contract. Its legal gates remain pending counsel approval and its factual outcomes remain unresolved.
