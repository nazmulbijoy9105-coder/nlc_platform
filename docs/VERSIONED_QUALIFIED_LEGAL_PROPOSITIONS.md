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
