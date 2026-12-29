# 85-rule legal mapping closure ledger

## Purpose

This ledger makes the legal-mapping completion criteria explicit for every
canonical NLC rule. It is generated from the canonical statutory registry,
legal source catalogue, operating-interval register, fact/evidence metadata,
applicability metadata and rule-owner approval registries.

It is a diagnostic and release-control artifact. It does not manufacture legal
authority, authenticate a source, resolve an operative date, approve an
evidence mapping or assert a legal conclusion.

## Closure gates (per rule)

A rule is not marked mapping-complete unless all of the following are present:

1. Exact provision mapping (not merely a candidate instrument title).
2. A located official primary-source URI and an authenticated primary source.
3. A source-text SHA-256, verifier identity/date and verification rationale.
4. A rule-specific operative interval with evidenced inclusive start and
   exclusive end, where applicable, and amendment/commencement/savings analysis.
5. Validated company-class scope, applicability conditions and exceptions.
6. Typed information inputs with no provisional type fallbacks.
7. Complete fact-to-evidence links and rule-owner-approved evidence-role
   mappings, with reviewer, date and rationale.
8. A rule-specific deterministic evaluator tested against positive, negative,
   missing, contradictory, exception and not-applicable cases.
9. A validated rule-specific information contract.

The report exposes each rule's candidate citation, source identifiers,
revision count, source and interval status, fact keys needing type/link review,
evidence roles awaiting approval and every remaining closure blocker.

## Information-only evidence collection

Company users provide structured values and source metadata (source type,
reference, date and issuer). File upload is not required. Verification status,
reviewer identity, verification time and legal approval remain server-managed;
a user cannot self-certify a source as verified.

## Fail-closed behavior

- Candidate citations and URLs are not authenticated legal authority.
- Candidate evidence links and semantic matches are not approved mappings.
- Missing or unresolved operative dates are not inferred from publication dates.
- Missing mandatory facts, source provenance or approvals remain NOT_EVALUATED.
- The completion ledger does not enable scoring. LEGAL_SCORE_RELEASED remains
  false until the separate release controls are satisfied.

## Runtime interface

The per-rule report is available from legal_mapping_completion_report() and
rule_mapping_completion(rule_id). It is computed from the pinned 85-rule
registry and is tested for exact rule identity parity.
