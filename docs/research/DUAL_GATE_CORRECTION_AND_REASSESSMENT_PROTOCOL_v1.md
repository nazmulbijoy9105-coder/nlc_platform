# Dual-gate correction and reassessment protocol — v1

**Classification:** research-only protocol and synthetic software test specification.  
**Status:** implementation prototype; pending CI execution and legal/evidentiary review.  
**No production scoring, legal approval, factual finding, or customer-record processing is authorised.**

## 1. Research question

When a legal source/proposition or a factual evidence object is corrected after an assessment, can the system identify every potentially affected case, preserve the exact historical assessment, and require a separately identifiable reassessment?

This is a necessary accountability property. A system that updates the current object but leaves prior conclusions untouched without marking them for review can preserve stale errors. A system that rewrites prior assessments destroys the audit trail. The protocol therefore requires both immutable history and explicit impact propagation.

## 2. Object-version rules

1. Every legal proposition and evidence object has a stable identity and monotonically increasing integer version.
2. A correction creates a new version; it never edits the bytes or fields of an earlier version in place.
3. The new version records a supersedes relationship to the prior version in the durable implementation. The current prototype's correction event carries prior_version, new_version, and new_object_ref; storage-level enforcement remains future work.
4. A correction event is itself append-only and records a unique correction ID, object type/identity, prior/new versions, reason, recorded time, and reference to the new object.
5. An assessment references the exact legal-proposition and evidence-object versions used. An assessment is not re-pointed to a newer object after correction.

## 3. Impact propagation

### Legal proposition correction

A changed proposition may affect cases directly linked to that proposition and cases linked to propositions that depend, directly or transitively, on the corrected proposition.

The dependency direction is recorded on the dependent proposition. The impact planner therefore traverses the reverse dependency graph from the corrected proposition to its dependants, then finds case links referencing any impacted proposition.

### Evidence correction

A changed evidence object affects every case link that references that evidence identity. A later implementation may need additional links for evidence-derived facts, contradictions, or shared exhibits. The prototype only uses declared case links.

### Incomplete graph limitation

Impact recall cannot exceed dependency/case-link completeness. A result of 'no affected cases' is not proof that no real-world assessment is affected unless the graph's coverage and completeness have been independently established. This limitation must be reported in the paper and measured in the evaluation.

## 4. Reassessment state transition

For each affected case, the planner emits a new instruction with:
- status: REASSESSMENT_REQUIRED;
- the triggering correction ID;
- references to prior assessment IDs;
- new_assessment_id: null until a reviewer/system creates a distinct assessment; and
- new_outcome: NOT_YET_ASSESSED.

The planner does not determine the new legal or factual outcome. A later assessment must re-evaluate both gates, dependencies, exceptions, contradictions, temporal relevance, and any changed factual predicate. It must not automatically inherit a prior approval.

## 5. Historical immutability

The correction planner accepts prior assessments as input and emits references to them. It does not mutate those records. A production-grade implementation must enforce append-only persistence, access control, tamper evidence, event ordering, idempotency, and durable links between correction events, object versions, impact results, and reassessments. The current Python prototype tests the planning semantics only; it is not a database or cryptographic audit-log implementation.

## 6. Prototype files

- research_tools/correction_impact.py — correction validation and impact planner.
- research_tools/test_correction_impact.py — synthetic dependency, evidence-link, version-jump, and immutability tests.
- .github/workflows/research-synthetic-check.yml — runs the new tests alongside the existing research-only checks.

## 7. Required evaluation measures

- Impact recall: adjudicated affected cases identified / all adjudicated affected cases.
- Impact precision: adjudicated affected cases identified / all cases flagged.
- Dependency recall: relevant dependency edges recovered / adjudicated relevant edges.
- Stale-assessment detection: prior assessments correctly marked for reassessment after a material correction.
- Historical preservation: prior assessment records and their exact object-version references unchanged after correction.
- Over-propagation: unaffected cases incorrectly marked for reassessment.

Gold-standard impact labels must be independently adjudicated before measuring these metrics. Synthetic unit tests do not supply empirical performance results.

## 8. Threats and unresolved design questions

- Missing or mis-specified dependency edges cause false negatives.
- Over-broad dependencies cause unnecessary reassessment and reviewer burden.
- Corrections may be prospective, retrospective, clarificatory, or evidentiary; legal effect cannot be inferred from a generic correction event.
- A source correction does not automatically mean the old source was invalid for an earlier temporal period.
- Evidence replacement, retraction, authentication failure, and newly discovered contradiction are different event classes and should be distinguished in a later protocol.
- A legal proposition can be corrected without the underlying instrument changing (for example, interpretative review); source-version and proposition-version changes must remain distinguishable.
- Human reviewer authority, conflict resolution, notice, appeal, and customer-facing communication require separate governance rules.

## 9. Claim boundary

This artifact establishes a testable design proposal and a small synthetic prototype. It does not establish that the NLC platform currently implements these controls, that the dependency graph is complete, or that the method improves legal correctness. Those claims require inspection of production code and a completed, independently reviewed evaluation.
