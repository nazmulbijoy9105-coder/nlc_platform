# Canonical identity and revision-candidate implementation

**Status:** engineering staging layer; not a legal opinion or production migration execution. Product activation may be authorised by the product owner; that authorisation does not itself prove statutory source text, legal effect, or commencement dates.

## What this change adds

Migrations `0129_canonical_rule_revision_candidate_ledger` through `0132_merge_legal_traceability_and_candidate_ledger` add an append-only staging table and supporting fail-closed audit/binding controls for source-backed revision candidates. It deliberately does not convert unresolved aliases into resolved aliases and does not create active rows in `legal_rule_revisions`.

Each candidate is namespaced by source system, historical rule ID, and source revision key. It can retain:
- an optional canonical identity link (nullable while identity remains unresolved);
- a candidate definition and SHA-256 digest;
- the exact legal-source reference and source digest;
- evaluator name/version and evaluator artifact digest;
- proposed effective dates, which remain nullable until authoritative evidence establishes them;
- a controlled candidate review state and supporting evidence.

## Why candidates are separate from canonical revisions

The production resolver requires one exact source alias, one active canonical identity, one effective-dated revision, a matching canonical definition hash, and valid evaluator metadata (name, version, and a full SHA-256 artifact digest). Missing or invalid evaluator metadata returns `INVALID_EVALUATOR_METADATA`. These metadata validate the evaluator artifact; they do not authorise scoring. A candidate is not sufficient to satisfy any of those gates. In particular, a seed file's current contents or a migration creation date must not be misrepresented as a statutory commencement date.

The candidate ledger is append-only, protected by forced RLS, and has no runtime or audit-role grants. Updates and deletes are rejected at the database boundary. Corrections must be recorded as superseding candidate rows, preserving provenance.

## Outstanding source-backed decisions

1. Reconcile each source namespace and legacy identifier independently. The historical `INC-001` collision remains ambiguous; `INC-002` remains outside the pinned 85-rule engine catalogue unless separately approved.
2. Authenticate the 85 source propositions against current Bangladesh primary instruments, Gazette amendments, commencement and transitional provisions.
3. Establish legal effective intervals from those instruments—not from code dates, database insertion times, or migration timestamps.
4. Link each candidate to the correct canonical identity only where semantic equivalence is evidenced.
5. Bind evaluator name, version and immutable artifact hash to the exact deterministic implementation.
6. Record the product owner's explicit release decision and its scope. A separate counsel sign-off is not a product-release prerequisite; unresolved statutory source or commencement evidence must nevertheless remain visible and must not be represented as verified.

## Release behaviour

No candidate row grants score eligibility. The canonical resolver returns a non-resolved status when identity, interval, definition hash, or evaluator metadata is missing or conflicting; callers must handle that status explicitly. The product scoring switch and product allowlist remain separate product-governance controls and do not, by themselves, prove that a canonical legal revision has resolved. This candidate-ledger change does not modify those release controls. Product-owner activation is an explicit product-governance decision, not a substitute for missing statutory evidence. No production data is changed until migration rehearsal and explicit deployment approval.

## Deterministic 85-rule candidate export

The read-only exporter is `scripts/build_canonical_revision_candidates.py`. Run it from a clean checkout after the source has been committed:

```bash
python scripts/build_canonical_revision_candidates.py --output artifacts/canonical-revision-candidates.json
```

The exporter requires exactly 85 unique registry keys, pins the current commit and the tracked source blob, and emits one candidate definition per source rule. It refuses to describe an uncommitted statutory-registry file as a committed source snapshot. The manifest intentionally leaves canonical identity, legal-source digest, evaluator linkage, revision number and both operative dates unset. It performs no database writes.

The candidate definitions are engineering snapshots of the current static registry, including its existing `RECONCILE` status. They are not counsel-reviewed statutory definitions. A controlled staging-loader may import them into `legal_rule_revision_candidates`; they must not be copied directly into `legal_rule_revisions`.

## Controlled 85-row staging load

`scripts/load_canonical_revision_candidates.py` is the only supported writer for this table. It validates exact canonical JSON text against `canonical_definition_json`, verifies the SHA-256 digest, pins every source dependency blob and refuses dirty source files before inserting. Direct SQL inserts or operator-authored candidate rows are unsupported; the database trigger independently verifies JSON equivalence and digest integrity, while the table remains migration-owner-only and append-only.

Set `NLC_STAGING_MIGRATION_DATABASE_URL` to the restricted migration-login URL for the exact disposable Neon child branch before running the commands below. Do not use the production branch or paste credentials into logs.

After migrations 0129 through 0132 have been rehearsed successfully on a disposable/staging database, generate the pinned manifest and load it using the dedicated migration connection:

```bash
python scripts/build_canonical_revision_candidates.py --output artifacts/canonical-revision-candidates.json
NLC_CANDIDATE_TARGET=isolated \
NLC_TARGET_BRANCH_ID=br-<exact-disposable-neon-branch-id> \
NLC_CANDIDATE_LOAD_CONFIRMATION=LOAD_85_CANDIDATE_RECORDS \
ENVIRONMENT=staging \
MIGRATION_DATABASE_URL="$NLC_STAGING_MIGRATION_DATABASE_URL" \
python scripts/load_canonical_revision_candidates.py --manifest artifacts/canonical-revision-candidates.json
```

The loader requires `MIGRATION_DATABASE_URL`, the controlled `nlc_migration_user` / `nlc_migration_owner` role, the exact single 0132 Alembic head, the pinned Neon project ID, an explicitly supplied non-production `NLC_TARGET_BRANCH_ID` that matches the connected branch, forced RLS, the migration-owner policy, and an exact 85-ID match. It is idempotent for the same source commit/blob and verifies every stored definition hash and candidate status before committing. It refuses production environments and never writes aliases, active revisions, legal dates, evaluator links, or scoring flags. Retain the emitted JSON result with the source manifest and exact commit SHA.
