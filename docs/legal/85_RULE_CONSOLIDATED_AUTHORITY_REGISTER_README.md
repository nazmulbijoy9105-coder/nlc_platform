# Consolidated 85-rule legal authority register

This register consolidates the pinned 85-rule provenance manifest, rule-specific source/evidence workpack, operative-interval research register and the 59-row legacy authority evidence workpaper. It is a research and verification control record, not a legal opinion.

## Status semantics

- Candidate source/provision claims remain candidates until source bytes, issuer competence, exact text and legal effect are authenticated.
- Every row is unresolved and score-ineligible at this snapshot.
- The structural check rejects identity drift and premature promotion.
- The strict release check exits non-zero unless all 85 rows pass every legal gate.

## Required per-rule gates

Canonical identity; primary authority and original artifact hash; legal proposition; company applicability; fact-to-evidence mapping; evidence issuer authentication; operative interval and exhaustive amendment history; runtime mapping and tests; qualified Bangladesh legal-practitioner review; authorised product-owner disposition.

A legal-review record must identify the reviewer and qualification, date, reasoning and reviewed-payload hash. External counsel is optional; a qualified internal Bangladesh legal practitioner may perform the review. A product-owner decision cannot replace source authentication or a required legal interpretation.

## Commands

    python scripts/validate_85_rule_authority_register.py --report artifacts/85-rule-authority-register-check.json --scope-source-completeness-check
    python scripts/validate_85_rule_authority_register.py --captured-bytes-check --report artifacts/85-rule-captured-byte-integrity.json
    python scripts/validate_85_rule_authority_register.py --legal-completeness-check  # Full legal verification; distinct from product-scope/source completeness
    python scripts/validate_85_rule_authority_register.py --release-check

The legal-completeness command remains blocked until all 85 rule records and the source-snapshot discrepancy are reconciled. The release command additionally requires explicit legal and score-release dispositions. Do not weaken it by treating candidate records as verified.

## Known source-reconciliation discrepancy

The pinned source workpack reports 78/85 candidate exact-provision mappings and seven rows without a candidate provision. The 2026-12-09 blocker register reports 84/85 and identifies FX-001 as the only missing provision. These source records are not silently reconciled. The register preserves both claims and lists the seven workpack rows: FX-001, INC-005, INC-006, TL-001, TL-002, TR-002 and VAT-003. Refresh/reconcile the underlying workpack before treating the provision count as current.

## AGM invariant

AGM-001 and AGM-002 remain distinct. The seed implementation claim for AGM-001 uses 18 calendar months; AGM-002 uses the annual-calendar-year and 15-month subsequent-meeting test. The register preserves these as source-code claims, not as proof of legal correctness. The invariant is tested in tests/unit/test_85_rule_authority_register.py.

## Court-order evidence guardrail

For AGM-related court orders, retain event-specific source/certification, appeal, stay, variation, discharge and successor-order evidence. Evidence older than 30 days must be refreshed before relying on current order status. An undecided order, stale status or unverified successor must withhold the affected published risk band; it must not automatically clear a verified operative hold. A qualified reviewer must record a timely, reasoned, event-scoped decision.


## Scope and court-order controls

The RJSC-only scope registry currently classifies 26 rules OUT_OF_SCOPE. The existing parameterized injection test runs once for each of those IDs and includes an in-scope positive control. This is runtime isolation evidence only; it is not a legal-validity finding. The consolidated register checker verifies that the test and 26-ID scope inventory remain present.

The fact-provenance policy assigns AGM court-order status a 30-day maximum age. Stale status is not a discharge of the order and the affected risk band remains withheld. The AGM interpretation matrix also requires a reasoned, event-scoped decision before the next affected score publication; a missing decision keeps publication withheld.


The captured-byte check reads each `artifact_path` from
`docs/legal/85_rule_source_hash_register_v1.json` inside the repository,
recomputes SHA-256 from the actual file bytes, checks the recorded byte length,
and rejects missing files or paths escaping the repository. A passing byte
check establishes byte integrity only. It does not establish issuer
authenticity, legal effect, operative dates, or reviewer approval. Do not mark
a source legally verified merely because its hash matches.


## Source capture and reviewer-binding controls

The captured-byte check also reconciles the 85 rule-to-source references against
the registered source IDs and the independent source-URL capture summary. The
2026-12-18 snapshot records 50 unique source URLs, 49 captured URLs and one
failed URL. Consequently, even if every retained artifact file passes its
SHA-256 and byte-length check, overall source-acquisition completeness remains
false until the failed INC-006 BIDA-hosted Guideline2023.pdf URL is retrieved
and reconciled as its own document. The separately captured DPP Gazette BIDA
Procedure is not a substitute.

A VERIFIED source-review record must bind the exact official URI, captured-byte
SHA-256, exact ordered source-record IDs, exact candidate provision list,
reviewer identity/date/rationale, and the current amendment-chain fingerprint.
The fingerprint is SHA-256 over canonical JSON for the rule's current amendment
candidate chain. Any chain edit invalidates the prior approval and requires a
new review. The approval must also bind the operative interval and temporal
rationale. Empty approval registries remain empty; no reviewer approval is
inferred or generated by this validator.
