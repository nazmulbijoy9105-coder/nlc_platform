# Versioned qualified legal propositions

## Purpose

The legal proposition is a first-class, append-only, versioned object. A citation
or a candidate source record is not itself a validated proposition. Each revision
preserves authority, applicability, conditions, dependencies, temporal validity,
exceptions, interpretive uncertainty, supporting evidence, contradictory evidence,
and the adjudication record.

## Object lifecycle

- `CANDIDATE`: source/proposition not yet legally adjudicated.
- `REVIEW_REQUIRED`: a qualification, dependency, fact mapping, or interpretation
  remains unresolved.
- `CONFLICTED`: material contradictory authority or evidence requires adjudication.
- `VALIDATED`: permitted only when the database integrity gate confirms a
  proposition, authenticated source URI and SHA-256, resolved dependencies,
  resolved uncertainty, assessed contradictions, and named approval rationale.
- `DEPRECATED`: retained historical revision; never silently overwritten.

A new revision supersedes an earlier revision; prior rows are immutable.

## Qualification semantics

Conditions and exceptions are stored as structured fact-key objects, not merely
free-text summaries. Dependencies are separate from conditions. Temporal data
distinguishes publication, commencement, effective-from and exclusive effective-to.
Evidence links record source identity, issuer, date, verification state and polarity.
Contradictory evidence is retained, not discarded. An empty contradiction array
does not mean there are no contradictions unless its assessment status is
`ASSESSED`.

## Assessment boundary

The assessment gate returns only a readiness state. It does not decide legal
compliance. Missing or unverified facts produce `NOT_EVALUATED`; unresolved
authority, dependencies or interpretation produce `REVIEW_REQUIRED`; conflicts
produce `CONFLICTED`; dates outside the operative interval produce
`OUT_OF_TEMPORAL_SCOPE`. Every state keeps score release disabled.

## 85-rule population

The adapter creates 85 candidate objects from the canonical registry. It does
not fabricate proposition text, authority authentication, commencement dates,
dependency relationships, counsel approvals, or contradiction clearance.
These fields remain explicitly pending until source-backed adjudication.

## Access and tenancy boundary

The proposition table is a shared legal master-data catalogue, not a company
record table, so it intentionally has no tenant/company identifier. Its rows
contain legal-source and adjudication metadata, not company facts. Only validated
revisions are generally readable by the application; staff can inspect only
candidate revisions they created. Company-specific facts and evidence remain in
the existing tenant-scoped fact/evidence tables and must continue to pass their
own RLS and authorization checks.


## Event-date-specific provision selection

Every rule finding emitted by the rule engine now carries a
`legal_temporal_resolution` trace. The trace:

1. records candidate date-valued company facts and their verification/source metadata;
2. refuses to choose an event date until the rule's event-date fact mapping has an
   adjudicated `RESOLVED` mapping and the selected fact is verified;
3. enumerates the original provision and every amendment candidate retained in the
   source register;
4. evaluates commencement/effective intervals, transitional status, amendment
   effects, repeal effects and amendment-chain completeness;
5. records selected, rejected and unresolved candidate versions separately; and
6. remains `REVIEW_REQUIRED` when any source, date, transition, amendment, repeal,
   interval or event-date mapping remains unresolved.

A publication date or claimed effective date is not automatically treated as a
commencement date. A source candidate is not treated as an operative amendment
until its original authority is authenticated and its rule-specific legal effect
is adjudicated. Multiple overlapping versions are never resolved by arbitrary
ordering.

Every compliance evaluation persists a `LEGAL_TEMPORAL_SELECTION_AUDIT` record in
the evaluation run fact-provenance snapshot for all 85 canonical rules, including
rules that emitted no finding. Each finding also carries its own trace in its
detail for the compliance/rescue evidence path. The append-only
`legal_temporal_selection_audits` table provides a normalized, company-scoped RLS
storage contract for future row-level consumers; the evaluation-run snapshot is
the currently wired persistence path. Neither grants score publication.

## Current data limitation

All 85 event-date fact mappings remain `NOT_ADJUDICATED` until a rule-specific
legal source docket establishes which fact represents the legally relevant event.
Accordingly the new engine trace will identify observed date candidates but will
not guess which one controls. The current amendment and operative-interval register
also remains unresolved; this implementation creates the deterministic selection
mechanism, not a claim that the 85 historical legal chains have been completed.


The proposition table also persists the full `temporal_versions` candidate chain
and the adjudicated `event_date_mapping` separately from the current temporal
interval. A proposition cannot pass the database `VALIDATED` constraint unless
its temporal interval, candidate chain and controlling event-date fact mapping
are all resolved. The event-date fact identity is retained in the evaluation
audit trace.
