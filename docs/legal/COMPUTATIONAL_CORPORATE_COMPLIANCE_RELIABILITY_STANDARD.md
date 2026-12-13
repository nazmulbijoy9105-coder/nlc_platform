# Computational Corporate Compliance Reliability Standard

**Status:** Engineering control standard; not a legal approval or release authorization.  
**Applies to:** The NLC 85-rule corporate-compliance catalogue, its fact/evidence contracts, evaluator, persistence layer, score publication and rescue workflows.

## 1. Reliability proposition

A computational compliance result is reliable only when the system can establish, for the relevant company and legal event:

1. **Authority and time:** the relied-upon obligation is supported by an authenticated, competent primary source and was in force on the legally relevant date, after accounting for commencement, amendment, repeal, savings, transition and supersession.
2. **Entity applicability:** the obligation applied to this particular company at that date, having regard to company type, listed/subsidiary status, sector, registration, transaction, territorial and other legally material scope facts.
3. **Trigger:** the obligation's legal trigger and any exceptions are expressed as adjudicated, deterministic predicates, and the facts required to evaluate them are established from sufficiently authenticated, current and non-conflicting evidence.
4. **Conclusion:** the result follows from the established authority, temporal version, entity scope, trigger facts, exceptions and evidence. The result must be reproducible and attributable to the exact rule revision, fact versions and evidence records used.

Accurate statutory text, source hashes, provenance records and legal-change monitoring are necessary controls. They are not, individually or together, a substitute for these four determinations.

## 2. Mandatory determination states

The evaluator must preserve uncertainty as a first-class result. At minimum, it must distinguish:

- `NOT_EVALUATED`: a required fact, date, source, mapping or adjudication is missing or unverified.
- `REVIEW_REQUIRED`: an interpretation, scope or evidence issue requires authorised human determination.
- `CONFLICTED`: authenticated facts or authorities materially conflict and no controlling disposition is recorded.
- `OUT_OF_TEMPORAL_SCOPE`: the event date is outside a resolved, half-open operative interval.
- `NOT_APPLICABLE`: verified entity/scope facts establish that the obligation does not apply.
- `READY_FOR_RULE_EVALUATION`: every prerequisite is established and the deterministic trigger may be evaluated. This is not itself a breach or compliance conclusion.
- `COMPLIANT` / `NON_COMPLIANT`: permitted only after the legal proposition, temporal version, applicability, trigger, exceptions and required evidence have all been resolved.

Missing or unverified information must never be coerced to `false`, `compliant`, `not applicable`, `GREEN` or a definitive breach. Conflicting evidence must not be silently resolved by recency, majority, OCR, model inference or a default value.

## 3. Evaluation contract

Each assessment must retain:

- canonical rule identity and effective-dated legal revision;
- primary-source identifiers, exact source bytes/hash, issuer and authentication state;
- inclusive effective start and exclusive effective end;
- legal event date, selected fact key, verification state and provenance;
- company identity and the verified facts supporting applicability;
- adjudicated trigger/condition and exception mappings;
- evidence-role mapping, issuer, reference, source date, verification and contradiction status;
- decision state, unresolved reasons, reviewer disposition and exact engine version.

A legal event date must not be replaced by the evaluation date. A candidate date is not an adjudicated event-date mapping. A source URL or SHA-256 proves neither legal authenticity nor legal effect.

## 4. Publication and action controls

- An unresolved authority, operative interval, entity applicability, trigger fact, exception or evidence conflict withholds a definitive legal conclusion.
- A verified `NOT_APPLICABLE` result is excluded from findings and score deductions.
- `UNKNOWN`, `NOT_EVALUATED`, `REVIEW_REQUIRED` and `CONFLICTED` results cannot generate statutory breach conclusions, score deductions, GREEN status or automatic legal action.
- The score-release gate must also require complete, resolved applicability for the scoring population and must be bound to the exact catalogue, legal revision, fact-version and engine snapshots.
- Audit and customer views must distinguish an internal review signal from a legally determined compliance status.
- Rescue workflows may preserve proposed next steps for human review, but must not represent unresolved legal uncertainty as a confirmed statutory violation.

## 5. Current NLC evidence position

The 85-rule authority and interval registers remain candidate research records. The current release-blocker register records, among other matters, 84/85 exact provision candidates (with FX-001 explicitly outside RJSC scope), 0/85 final operative intervals, incomplete amendment histories, unauthenticated source captures, candidate fact/evidence mappings and no rule-specific product-owner legal dispositions. Those gaps remain blockers; this standard does not convert candidate records into approvals.

The source-hash register's 85/85 row coverage is byte-integrity coverage across 11 unique source artifacts. It is not 85 independently authenticated statutes or 85 legally resolved rule propositions.

## 6. Change control and acceptance

Any transition from a candidate state to a legally determined state must be recorded as a rule-specific, versioned disposition with its supporting primary sources, event interval, entity-scope analysis, trigger/exception semantics, evidence requirements, reviewer identity, rationale and date. A product owner may not override a missing primary source or unresolved matter that requires qualified legal judgment.

Acceptance requires unit and integration tests for positive, negative, missing, stale, contradictory, out-of-scope and out-of-interval cases, plus tenant-isolation, provenance/hash integrity and fail-closed publication tests on the exact release SHA.

## 7. Runtime enforcement points

The current implementation binds the standard to the evaluation path:

- `canonical_architecture/legal_proposition.py` requires an adjudicated event-date mapping, resolved operative interval, authenticated authority, resolved applicability mapping, adjudicated conditions/exceptions, evidence-role coverage and contradiction assessment before a proposition can be authorised.
- `app/compliance/rule_applicability.py` evaluates entity class, verified scope conditions and exceptions from verified facts only; missing or unverified inputs remain `UNKNOWN`.
- `app/services/compliance_service.py` now consumes those applicability results before persistence/publication: verified `NOT_APPLICABLE` findings are removed from the finding set, `UNKNOWN` findings are marked non-definitive with zero score impact, and unresolved applicability blocks score release. The applicability result and fact evidence are persisted in the evaluation audit snapshot.
- Immutable mapping wrappers in rule/evidence snapshots are converted to JSON-compatible structures at the persistence boundary; serialization failure must fail the evaluation transaction rather than drop provenance.

These controls do not make any of the 85 candidate propositions legally validated. They enforce the required refusal to produce a definitive result while the authority, scope, time, trigger or evidence conditions remain unresolved.
