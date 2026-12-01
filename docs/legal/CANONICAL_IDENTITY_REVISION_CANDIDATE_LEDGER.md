# Canonical identity and revision-candidate implementation

**Status:** engineering staging layer; not a legal opinion, not counsel approval, and not a production migration execution.

## What this change adds

Migration `0129_canonical_rule_revision_candidate_ledger` adds an append-only staging table for source-backed revision candidates. It deliberately does not convert unresolved aliases into resolved aliases and does not create active rows in `legal_rule_revisions`.

Each candidate is namespaced by source system, historical rule ID, and source revision key. It can retain:
- an optional canonical identity link (nullable while identity remains unresolved);
- a candidate definition and SHA-256 digest;
- the exact legal-source reference and source digest;
- evaluator name/version and evaluator artifact digest;
- proposed effective dates, which remain nullable until authoritative evidence establishes them;
- a controlled candidate review state and supporting evidence.

## Why candidates are separate from canonical revisions

The production resolver requires one exact source alias, one active canonical identity, one effective-dated revision, a matching canonical definition hash, and an evaluator link. A candidate is not sufficient to satisfy any of those gates. In particular, a seed file's current contents or a migration creation date must not be misrepresented as a statutory commencement date.

The candidate ledger is append-only, protected by forced RLS, and has no runtime or audit-role grants. Updates and deletes are rejected at the database boundary. Corrections must be recorded as superseding candidate rows, preserving provenance.

## Outstanding source-backed decisions

1. Reconcile each source namespace and legacy identifier independently. The historical `INC-001` collision remains ambiguous; `INC-002` remains outside the pinned 85-rule engine catalogue unless separately approved.
2. Authenticate the 85 source propositions against current Bangladesh primary instruments, Gazette amendments, commencement and transitional provisions.
3. Establish legal effective intervals from those instruments—not from code dates, database insertion times, or migration timestamps.
4. Link each candidate to the correct canonical identity only where semantic equivalence is evidenced.
5. Bind evaluator name, version and immutable artifact hash to the exact deterministic implementation.
6. Obtain independent Bangladesh counsel review. Product-owner approval does not satisfy this step.

## Release behaviour

No candidate row grants score eligibility. The existing resolver and legal release gate remain authoritative. Missing or conflicting identity, source, interval, definition hash, evaluator linkage, or counsel evidence must continue to block statutory release. No production data is changed until migration rehearsal and explicit deployment approval.
