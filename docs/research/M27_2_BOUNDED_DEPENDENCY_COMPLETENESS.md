# M27.2 — Bounded Dependency Completeness Specification

Status: research design specification; not yet implemented or independently validated.

## 1. Purpose

M27.1 reconciles declared dependency identifiers with identifiers extracted from a supplied inventory artifact. That is an integrity check over a declared set. It does not, by itself, establish that the declared set contains every legally material dependency.

M27.2 defines the evidence needed to support a bounded completeness claim. It deliberately does not claim that a computational system can prove that it has discovered every potentially relevant legal source in the abstract.

## 2. Core distinction

The following propositions are different and must never be collapsed:

1. **Artifact integrity** — the bytes reviewed are the bytes whose digest is recorded.
2. **Extraction integrity** — the dependency identifiers used by the assessment were derived from the reviewed artifact.
3. **Inventory reconciliation** — every declared dependency identifier reconciles with the extracted inventory, without unexplained duplicates or omissions.
4. **Scope coverage** — the source universe and search protocol cover the defined legal question, jurisdiction, entity, event and time.
5. **Legal completeness judgement** — a suitably authorised reviewer has examined the scope, sources, inclusion decisions, exclusions and unresolved issues and accepts the bounded inventory as complete for that scope.
6. **Legal correctness** — each included proposition has been interpreted correctly and applies to the facts. This is a separate validation question, not a consequence of inventory completeness.

M27.1 primarily addresses propositions 1–3 through trusted-ingestion assertions. M27.2 must address propositions 4–5 through structured evidence and independent review. Proposition 6 remains a separate gate.

## 3. Bounded scope definition

Every completeness assessment must be bound to a versioned scope containing, at minimum:

- jurisdiction;
- legal domain and sub-domain;
- entity class and relevant legal status;
- triggering event or transaction;
- question/output type;
- evaluation date or period;
- source cut-off date;
- territorial or institutional limits, where relevant;
- material factual assumptions; and
- explicit exclusions from the research scope.

A scope that omits a field necessary to decide applicability is not eligible for a definitive output. A broad label such as RJSC_COMPANY_COMPLIANCE is not, by itself, an adequate scope definition.

Scope changes create a new scope version and invalidate any completeness attestation that is not expressly carried forward by a documented review.

## 4. Source universe and coverage evidence

The inventory artifact must identify the source universe searched, not merely list the dependencies found. It must include:

- source-register identifier and version;
- source classes searched (primary legislation, amendments, commencement instruments, delegated legislation, authoritative regulatory instruments, relevant judgments and other expressly justified classes);
- repositories or official publication channels consulted;
- search date and source cut-off;
- search terms, citation strategies or retrieval protocol;
- source coverage results, including inaccessible or unavailable sources;
- source-level inclusion decisions;
- source-level exclusion decisions with reasons;
- unresolved source conflicts and missing instruments;
- amendment, repeal, commencement and transitional checks; and
- links from each included source to the legal propositions and dependency records derived from it.

A source class may be excluded only where the exclusion is justified against the research question and scope. An inaccessible source cannot be silently treated as containing no relevant dependency.

## 5. Dependency candidate classification

Each candidate must receive one of these explicit dispositions:

- INCLUDED_MATERIAL;
- INCLUDED_NON_MATERIAL_WITH_REASON;
- EXCLUDED_OUT_OF_SCOPE_WITH_REASON;
- UNRESOLVED_REQUIRES_REVIEW;
- SOURCE_UNAVAILABLE;
- CONFLICTING_SOURCE.

An unresolved candidate, unavailable material source, or unresolved conflict prevents a bounded-complete status where it could materially affect the output. Exclusions remain visible and auditable; they are not deleted from the inventory.

The inventory must distinguish legal dependencies from factual/evidential dependencies. It must also preserve dependencies that are conditional on facts not yet established.

## 6. Completeness status model

Replace an unqualified Boolean completeness flag with a controlled status:

- NOT_ASSESSED;
- INCOMPLETE;
- INDETERMINATE;
- BOUNDED_COMPLETE_PENDING_REVIEW;
- BOUNDED_COMPLETE_REVIEWED.

Only BOUNDED_COMPLETE_REVIEWED can satisfy the dependency-completeness gate, and only for the exact scope version, source-universe artifact digest and evaluation period reviewed.

An empty dependency list is not evidence of completeness. It may be accepted only where the source-universe record documents the search and coverage, the reviewer expressly confirms that no material dependency was identified within the defined scope, and all unavailable/conflicting sources and exclusions have been resolved or justified. If the scope is genuinely dependency-free, that is a positive, evidenced conclusion—not a default.

## 7. Independent review attestation

The completeness attestation must bind to:

- exact scope identifier and version;
- exact source-universe artifact digest;
- exact extracted dependency-manifest digest;
- reviewer identity and verified professional/organisational authority;
- authority scope and jurisdiction;
- authorisation reference and validity period;
- review method and review date;
- declared conflicts of interest;
- unresolved issues and dissenting views; and
- reviewer conclusion and reasons.

A reviewer credential check and a legal-completeness review are distinct operations. A verified identity does not establish competence, independence, authority for the relevant jurisdiction, or correctness of the review.

Where two reviewers disagree, the disagreement must be retained. Adjudication may determine the operational status, but must not erase the original views.

## 8. Decision rule

For output O and bounded scope S, a definitive result is permitted only if:

    DEFINITIVE(O, S) requires:
      scope_is_specific_and_versioned(S)
      AND source_universe_is_documented(S)
      AND source_coverage_is_adequate(S)
      AND artifact_integrity_is_verified
      AND extraction_integrity_is_verified
      AND dependency_reconciliation_is_exact
      AND all_material_candidates_are_resolved_or_properly_disposed
      AND independent_completeness_review_is_authorised_and_scope_bound
      AND legal_interpretation_is_separately_authorised
      AND evidence_is_sufficient_for_the_factual_application
      AND technical_execution_is_validated
      AND no_material_conflict_or_unresolved_issue_remains

This is a proposed research decision rule, not a statement of existing statutory law. “Adequate source coverage” and “material” must be operationalised for each benchmark domain and reviewed by independent legal experts.

## 9. Required adversarial tests

The M27.2 implementation and benchmark must test at least:

1. Empty dependency list with no source-universe coverage record → INDETERMINATE / REVIEW_REQUIRED.
2. Empty list with documented, reviewed coverage and no material candidate → potentially BOUNDED_COMPLETE_REVIEWED.
3. A known amendment omitted from the source classes searched → not complete.
4. A source repository unavailable at review time → indeterminate if material.
5. A source excluded without reasons → not complete.
6. A source excluded with a reason inconsistent with scope → not complete.
7. A dependency candidate marked non-material without rationale → review required.
8. An unresolved commencement date → review required where temporal applicability matters.
9. A repeal or transitional provision not searched → not complete.
10. A legal dependency conditional on a factual trigger → preserve as conditional, do not drop.
11. Scope version changes after review → prior attestation invalid for the new scope.
12. Evaluation date outside the reviewed period → prior attestation cannot authorise definitive output.
13. Correctly shaped but content-mismatched digest → reject at ingestion.
14. Extracted IDs supplied independently by the caller rather than derived from verified artifact bytes → reject at trust boundary.
15. Reviewer identity valid but authority scope wrong → reject.
16. Reviewer authority valid but expired at review time → reject.
17. Reviewer has a conflict of interest not disclosed or resolved → review required.
18. Two reviewers disagree on a material dependency → preserve dissent and require adjudication or withhold.
19. An apparently complete inventory includes a source conflict → not definitive until resolved.
20. A source correction changes a dependency → identify affected outputs while preserving original snapshots.

## 10. Research benchmark protocol

The same frozen cases must be executed under:

- B0: citation/source-link baseline;
- B1: provenance/versioning baseline;
- P1: proposed bounded-dependency accountability mechanism.

Before execution, freeze case inputs, scope definitions, source cut-offs, gold-standard dependency dispositions, expected output status and scoring rules. The gold standard must be produced or adjudicated by independent reviewers, not solely by the P1 developer.

Report at least:

- material dependency recall;
- omitted-material-dependency rate;
- unsupported definitive-output rate;
- correct withholding rate;
- false withholding rate;
- unresolved-conflict detection rate;
- correction-impact recall; and
- reviewer disagreement and adjudication rate.

Report denominators, confidence intervals where appropriate, case-level errors and all deviations from the protocol. Do not describe a test suite passing as proof of legal completeness.

## 11. Known limitations and falsifiability

The model cannot guarantee completeness beyond its defined scope, source cut-off, source access and review method. It may fail because an authoritative source is unpublished, inaccessible, misindexed, misclassified or not anticipated by the search protocol. It may also over-withhold outputs where dependencies are immaterial.

The proposal is falsifiable. It is weakened or refuted if P1 does not materially reduce unsupported definitive outputs or omitted material dependencies compared with B0 and B1, or if its false-withholding cost is disproportionate. A case in which an omitted material dependency still passes the completeness gate is a critical counterexample.

## 12. Implementation boundary

The current M27.1 Python module is a pure reference contract. It does not itself retrieve source materials, authenticate credentials, derive dependency candidates from source bytes, establish legal completeness, persist immutable audit events or integrate with the live scoring engine.

M27.2 must not disguise these missing trust-boundary functions as Boolean fields supplied by an API caller. Any future adapter must derive verification outcomes from controlled operations and retain evidence of those operations. Until then, the prototype must be labelled shadow/reference-only and must not issue customer-facing definitive legal conclusions.


## 13. Formal semantics of bounded completeness

Let:

- S = the versioned legal-question scope;
- C = the frozen source corpus/register and its source cut-off;
- T = the documented retrieval and coverage protocol;
- D = the dependency manifest derived from C under S and T;
- R = the independent reviewer attestation;
- U = the set of unresolved material candidates, conflicts or unavailable sources.

Define:

```
BC(D | S, C, T, R) =
    I(C)
  AND X(D, C)
  AND Reconcile(D, C)
  AND Coverage(S, C, T)
  AND Review(R, S, C, D)
  AND (U = empty)
```

Where:

- I(C) means the source-corpus artifact integrity is verified;
- X(D,C) means the dependency manifest was extracted from the verified corpus through a controlled process;
- Reconcile(D,C) means the manifest and extracted candidate identifiers reconcile exactly;
- Coverage(S,C,T) means the documented source classes, repositories, search protocol, temporal checks and inclusion/exclusion decisions are adequate for S;
- Review(R,S,C,D) means an authorised independent reviewer reviewed and attested to that exact scope, corpus and manifest; and
- U = empty means no unresolved material candidate, source conflict or material source-access gap remains.

A definitive computational output additionally requires legal interpretation, factual evidence and technical execution gates. Therefore:

```
DEFINITIVE(O) => BC(D_O | S, C, T, R)
                 AND LegalValidation(O)
                 AND EvidenceSufficiency(O)
                 AND TechnicalValidation(O)
                 AND InstitutionalAuthorisation(O)
```

This implication is a proposed system-design condition. It is not a claim that any particular statute currently imposes this exact formula.

### Important epistemic limitation

Coverage(S,C,T) is not derivable from a hash, identifier reconciliation or a passing unit test. It is a defeasible judgement supported by a documented search method, source coverage evidence, independent legal review and challenge cases. The corpus C and protocol T bound the claim. A source omitted from C, unavailable at the source cut-off, or not anticipated by T may defeat the claim. The system must preserve that possibility and must be capable of downgrading a prior completeness status when new sources or corrections emerge.

The model therefore claims **reviewed bounded completeness under stated conditions**, not absolute completeness of law.


## 14. M27.2.1 reference-contract implementation

The M27.2.1 branch adds a pure Python reference contract to `app/rule_engine/accountability.py`:

- `BoundedScope` binds the assessment to jurisdiction, legal domain, entity class, triggering event, output type, evaluation period and source cut-off.
- `SourceCoverageEvidence` records source classes, repositories, retrieval protocol, source cut-off, discovered candidate IDs, candidate dispositions, and amendment/commencement/repeal/transitional checks.
- `CandidateDispositionRecord` requires a reasoned disposition for each discovered candidate. Unresolved, unavailable or conflicting material candidates fail the completeness gate.
- `DependencyInventory` must reconcile its candidate IDs with both the reviewed IDs and IDs extracted from the artifact, and must bind to the exact bounded scope and source-coverage evidence.
- `ReviewProvenance` binds the review to the inventory digest, scope version and coverage digest, and requires competence reference, independence confirmation and disclosed conflict status.
- A zero-candidate inventory requires an explicit `ZERO_MATERIAL_DEPENDENCIES` conclusion and a written rationale, together with documented source coverage and review.
- Each dependency's materiality must agree with its reviewed disposition.

The contract is intentionally fail-closed. It does not itself recompute any digest, parse source artifacts, query official legal repositories, validate a professional credential, establish reviewer independence, or determine whether the search protocol was legally adequate. The verification booleans and reviewer facts are trusted-ingestion outputs; caller-supplied values must never be accepted as proof in a production adapter.

### Implementation-level adversarial cases

The unit tests now include cases for absent source coverage, unsupported zero-dependency conclusions, empty source classes, unresolved material sources, unresolved conflicts, mismatched candidate sets, missing amendment/commencement/transitional checks, mismatched scope version or coverage digest, evaluation outside the reviewed period, source cut-off before evaluation, materiality/disposition mismatch, unresolved candidate disposition, and reviewer independence/conflict-disclosure failure.

These tests are contract tests. They do not establish that the source coverage record is truthful or complete, and they do not replace independent legal review or the B0/B1/P1 experiment.


M27.2.1 additionally introduces source-level dispositions. Every source recorded in the source universe must be classified as included or excluded from scope with a reason; unavailable or conflicting sources fail closed in this initial contract. This is separate from candidate-level dispositions, which classify the legal dependency candidates derived from the reviewed source universe.
