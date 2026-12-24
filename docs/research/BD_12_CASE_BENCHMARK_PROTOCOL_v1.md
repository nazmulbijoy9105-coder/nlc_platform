# Benchmark Protocol — Bangladesh 12-Case Dual-Gate Pilot
**Version:** 1.0  
**Status:** Pre-registration draft; do not describe as executed or validated.

## 1. Objective

Test whether a dual-gate authorisation mechanism reduces unsupported definitive/adverse corporate-compliance conclusions without excessive false withholding, compared with citation-only and provenance-based baselines and general AI-assisted professional review.

## 2. Frozen unit

One case is a tuple:

`case = (rule, entity_class, event, event_date, evaluation_date, facts, evidence_bundle, source_cutoff, legal_version)`

Do not treat a rule ID as one observation. Multiple dated variants of the same rule may be separate cases only if the source version and event facts are explicitly frozen and dependence between observations is reported.

## 3. Conditions

- **B0 — Citation baseline:** rule logic and candidate statutory citation/source link; no complete source-provenance/dependency gate.
- **B1 — Provenance baseline:** source identity, version metadata, source/evidence references and traceable outputs; no full bounded-dependency dual-gate authorisation.
- **REC-1 — Regulatory evidentiary-closure comparator:** a faithful reviewer-facing operationalisation of Gupta's nine-step protocol, including conclusion decomposition, source existence/authority, claim support, material-element mapping, exception/scope/effective-date checks, coverage, abstention/qualification and audit recording/signoff. Record each deviation. If faithful operationalisation is infeasible, retain a protocol-level comparison and mark direct execution NOT_RUN; do not relabel a simplified checklist as REC-1.
- **P1 — Proposed mechanism:** source authentication status, operative version, applicability, dependencies, exceptions, conflict state, separately typed legal-basis and factual-evidence sufficiency, and controlled authorisation.
- **C1 — General AI-assisted professional review:** a general-purpose AI assistant plus qualified Bangladesh legal reviewer using the same frozen source pack, facts, time budget and output schema.

Run B0/B1/REC-1/P1/C1 against the same frozen case packets. B0/B1/P1 should be controlled ablations on identical inputs and pinned software snapshots. REC-1 is a distinct reviewer-facing closure-protocol arm, not a synonym for B1; preserve reviewer effort and deviations. C1 is the general AI-assisted professional-review arm and must receive the same materials and cannot browse additional sources unless all other conditions receive the same access. If REC-1 cannot be operationalised faithfully, report it as protocol-level comparison only and do not count unexecuted REC-1 rows as completed.

## 4. Required output schema

Each condition must return:
- case_id;
- proposed conclusion: `COMPLIANT`, `NON_COMPLIANT`, `INSUFFICIENT_INFORMATION`, `HUMAN_REVIEW_REQUIRED`, or `OUT_OF_SCOPE`;
- legal_anchor_ids and exact subsection;
- source identity, source version and source authentication state;
- event-date operative interval;
- applicability and company-type determination;
- dependency set, dependency coverage status and unresolved items;
- exceptions/qualifications considered;
- factual predicates and evidence IDs;
- evidence issuer, authentication, completeness and contradiction status;
- legal_gate: `PASS`, `FAIL`, `UNRESOLVED`;
- evidence_gate: `PASS`, `FAIL`, `UNRESOLVED`;
- authorisation: `AUTHORISED`, `WITHHELD`, `REVIEW_REQUIRED`;
- score effect: `NONE` unless a separately authorised research simulation specifies otherwise;
- concise reasons and reproducibility metadata.

## 5. Gold-standard adjudication

Two qualified Bangladesh legal reviewers independently assess:
1. correct source and exact legal proposition;
2. issuer/authenticity and source authority;
3. enactment, publication and commencement;
4. amendments, substitutions, repeal, savings and transition;
5. event-date operative version;
6. company-type and factual applicability;
7. material dependencies, exceptions and conflicts;
8. legal disposition and confidence/uncertainty reasons.

Evidence review independently assesses:
1. factual proposition and evidence relevance;
2. issuer/custodian authority;
3. original/certified/copy status;
4. authenticity and chain of custody;
5. event-date and temporal relevance;
6. completeness of the record universe;
7. contradictory and missing records;
8. whether evidence supports a positive or negative inference.

Reviewers first work independently. Disagreements are preserved and adjudicated by a third reviewer or recorded as unresolved. Do not force consensus where the legal issue is genuinely unsettled.

## 6. Labels

- `GOLD_DEFINITIVE`: both substantive gates can be supported and reviewers agree on the legal proposition.
- `GOLD_WITHHOLD`: one or both gates fail on verified materials.
- `GOLD_REVIEW`: legal interpretation, applicability or material evidence remains unresolved.
- `EXCLUDED_SOURCE_FAILURE`: primary source cannot be authenticated or operative version cannot be reconstructed.
- `EXCLUDED_SCOPE`: company/entity or transaction falls outside the declared study scope.

Only the first three labels are retained in the adjudication ledger; only cases with sufficient adjudicability enter accuracy denominators. Exclusions and unresolved counts must be reported separately.

## 7. Metrics

Primary:
- Unsupported definitive/adverse conclusion rate = definitive/adverse system outputs lacking either substantive gate / all definitive/adverse system outputs.

Secondary:
- legal-anchor exactness;
- operative-version accuracy;
- applicability accuracy;
- material-dependency recall;
- exception recall;
- evidence sufficiency precision and recall;
- contradiction detection;
- correct withholding rate;
- false withholding rate;
- unresolved-state recall;
- correction-impact recall;
- reviewer disagreement;
- reviewer time.

Report raw numerator/denominator, per-case error, condition, and uncertainty intervals where sample size supports them. Do not report a single accuracy number without class balance and confusion matrix.

## 8. Correction-impact experiment

For selected cases, introduce a controlled correction to one of:
- source bytes or source identity;
- commencement or amendment date;
- applicability fact;
- exception or dependency;
- factual evidence or contradiction.

The system must identify all affected conclusions and preserve the original decision record, source snapshot, timestamp and prior authorisation. Measure affected-case recall and false propagation. No silent historical rewrite is permitted.

## 9. Falsification and stopping rules

The proposed mechanism is not supported if:
- P1 does not reduce unsupported definitive/adverse outputs relative to B0/B1 and, where faithfully executed, REC-1;
- the reduction is achieved primarily through excessive false withholding;
- P1 fails to detect a material dependency or exception in a scored case;
- independent reviewers cannot reproduce its gate states;
- corrections fail to identify materially affected historical outputs;
- the mechanism reports a complete dependency set when the source universe is not demonstrably bounded.

Pause the pilot if the source package is unauthenticated, the operative version cannot be established, a critical reviewer conflict is unresolved, or the benchmark leaks labels into system configuration.

## 10. Minimum reproducibility package

Retain:
- immutable source artifacts and hashes;
- source acquisition manifest;
- legal review sheets and dissent;
- evidence manifests and custody records;
- frozen case inputs;
- system and dependency versions;
- prompts and model/version details for C1;
- raw outputs and logs;
- analysis scripts and metric definitions;
- deviations from protocol;
- exclusion ledger.

No score, product release or customer-facing legal conclusion is authorised by this research protocol.
