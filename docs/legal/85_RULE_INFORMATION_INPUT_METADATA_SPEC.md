# 85-rule legal metadata and information-input contract

**Schema version:** 1.0.0  
**Catalogue:** pinned 85 canonical rule IDs  
**Capture model:** structured information only; document upload is not required  
**Release posture:** fail closed; no rule is approved or score-release eligible by this metadata layer

## 1. Design boundary

NLC stores legal authority and company evidence as structured metadata and information. A company user supplies facts, dates, statuses, identifiers and source references through ordinary form fields. The user is not required to attach PDFs, scans, certificates, minutes or other files to complete an ordinary rule assessment.

A source reference is information (for example, an RJSC filing reference, order number, date, issuing body or register identifier). It is not a file attachment. This does not mean that a user assertion is automatically authenticated. The system records provenance and verification status separately from the entered value.

## 2. Per-rule metadata

Every canonical rule has a metadata record containing:

- immutable canonical rule ID and legal domain;
- legal requirement text currently held by the canonical registry;
- candidate instrument title and provision citation;
- jurisdiction and issuing authority label;
- official source URI and Gazette reference (nullable until established);
- publication, commencement and effective-from/effective-to dates (nullable until established from an authoritative source);
- source-text SHA-256 (nullable until an authentic source text is captured);
- source verification status;
- applicability company classes, predicates and exceptions;
- structured information-input contracts;
- legacy evidence categories retained for traceability;
- evaluator mapping status and legal validation status;
- explicit file_upload_required=false and scoring_release_eligible=false.

## 3. Information-input contract

Each input records:

- stable fact key and user-facing label;
- input kind: fact, evidence status or provenance reference;
- collection prompt;
- requiredness for assessment;
- validation contract;
- temporal basis;
- provenance fields (source_type, source_reference, source_date, verified_by, verified_at).

The current metadata projection preserves existing seed, applicability and evidence registry declarations. It does not silently claim that a generic legacy evidence category is a fully typed legal fact. Rule-specific data types, event semantics, boundary validation, issuer validation and fact-to-source sufficiency must be completed against the authoritative provision and the runtime evaluator.

## 4. Legal source status

A candidate citation is not an authenticated source. The metadata layer therefore keeps source status UNVERIFIED_CANDIDATE unless the official source URI, source digest and effective-date record have been established. It never invents publication, commencement or amendment dates.

Where two sources or provisions conflict, preserve the conflict and mark it CONFLICTED; do not choose a convenient citation to make the evaluator pass.

## 5. Assessment semantics

- Missing required information => NOT_EVALUATED.
- Contradictory or invalid information => UNKNOWN or the rule's explicit review state.
- A rule can pass only after its own deterministic validator establishes the statutory condition from sufficiently verified information.
- A negative result cannot be inferred from absence of an uploaded file.
- Non-applicability requires the rule's explicit applicability/exception logic.
- No metadata record itself grants score eligibility.

## 6. Completion gates still required

This schema is the common 85-rule metadata layer, not a claim that all 85 legal propositions are fully source-verified or that every runtime evaluator is complete. Production legal-rule completion requires, for each rule:

1. authenticated official source and exact provision text;
2. publication, commencement, amendment and transitional/effective-period metadata;
3. duty-holder, company class, trigger, deadline and exception semantics;
4. fully typed structured information fields and rule-specific validation;
5. source/provenance verification rules without file-upload dependency;
6. evaluator-to-contract parity and positive, negative, boundary and missing-input tests;
7. legal disposition and product-owner approval recorded separately;
8. active revision selection by assessment date.

Until those conditions are met for an individual rule, it remains non-releaseable. The global legal score publication gate remains closed.
