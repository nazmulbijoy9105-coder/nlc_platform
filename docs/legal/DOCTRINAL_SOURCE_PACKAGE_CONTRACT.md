# Doctrinal source package contract

This contract governs the source-backed legal package for the pinned 85-rule candidate catalogue. The count is a catalogue constraint, not evidence that 85 rules are legally verified or in scope.

## Per-rule record

Each canonical rule has a versioned record containing:

1. Stable canonical rule ID and identity history, including each historical alias, source namespace, validity interval and resolution evidence.
2. Original primary source artifact or official-source URI. Retained artifacts require SHA-256, retrieval timestamp and source metadata. Secondary commentary may explain but cannot silently replace primary authority.
3. Instrument title, jurisdiction, issuing authority, provision, subsection, schedule/form where relevant, and precise locator.
4. Atomic legal proposition, interpretation and exact rule fields it authorises. Distinguish statutory text from interpretation and product policy.
5. Temporal chain: enactment, commencement, amendment, repeal, saving and transitional provisions. Store effective dates only when supported by authority. Unknown or disputed temporal facts are explicit unresolved states.
6. Applicability and scope: entity class, status, triggering event, frequency, exceptions, exemptions and RJSC product-scope decision with reasons.
7. Structured fact contract: field name, type, allowed values, provenance, freshness, source trust, conflict policy and whether mandatory.
8. Deadline contract: calendar or business-day basis, timezone, start event, extension/holiday rules and boundary inclusivity, each tied to authority.
9. Reviewer decision, review timestamp, reviewer role, disposition and supporting evidence reference.

## Allowed dispositions

- VERIFIED_IN_SCOPE: source and proposition adjudicated; temporal and scope rules determined; ready for implementation verification.
- VERIFIED_OUT_OF_SCOPE: authority reviewed and excluded from RJSC scoring, with rationale retained.
- CONDITIONAL: applicability depends on a stated, testable condition.
- UNRESOLVED: missing, conflicting or insufficient authority; must not score.

A source-candidate record is not one of these dispositions. Candidate staging must not create legal sources, canonical mappings, revisions, effective dates or score eligibility by inference.

## Catalogue invariants

- The active product catalogue is exactly 85 canonical IDs after identity reconciliation; inactive historical identities remain archived.
- Every alias resolves to one canonical identity over a non-overlapping validity interval, or remains explicitly unresolved and blocks completion.
- Each active rule has an explicit product-scope disposition.
- Non-RJSC obligations cannot change an RJSC score unless a versioned scope authority explicitly includes them.
- INC-001 and INC-002 are distinct canonical identities; no collision repair may change the pinned active count.
- Legal source records, rule revisions, evaluator releases and score-release approvals are separate records with separate evidence.

## Evidence boundary

A generated statutory registry, source URL string, migration report, passing static audit or AI-generated summary is not proof that the original source was obtained and adjudicated. Preserve the source artifact and review decision. If an official source cannot be obtained or its legal effect cannot be determined, report the rule as unresolved and retain fail-closed behaviour.
