# 85-rule legal metadata and information-input contract

**Schema version:** 1.2.0  
**Catalogue:** pinned 85 canonical rule IDs  
**Capture model:** structured information only; document upload is not required  
**Release posture:** fail closed; no rule is legally approved or score-release eligible by this metadata layer

## 1. Design boundary

NLC stores legal authority and company evidence as structured metadata and information. A company user supplies facts, dates, statuses, identifiers and source references through ordinary form fields. The user is not required to attach PDFs, scans, certificates, minutes or other files to complete an ordinary rule assessment.

A source reference is information (for example, an RJSC filing reference, order number, date, issuing body or register identifier). It is not a file attachment. A user assertion is not automatically authenticated. The system records reported values, provenance and verification status separately.

The internal evidence workpack may describe how a source record can be authenticated by an authorised reviewer. That does not create a customer upload requirement.

## 2. Canonical inputs and source inventories

The metadata layer reconciles three distinct sources:

1. canonical_architecture/statutory_rules.py — current 85-rule identity, legal requirement and canonical candidate citation.
2. docs/legal/85_rule_source_and_evidence_workpack_v1.json — candidate fact inventory and evidence-role verification guidance.
3. docs/legal/85_rule_operating_interval_register_v1.json — candidate exact provisions, primary source URLs, amendment history, source anchors and operative-interval status.

The registries are checked for exact 85-rule ID parity. Current applicability conditions and exceptions are also included as fact inputs, so a stale workpack cannot silently omit a currently declared condition.

The workpack is a historical candidate snapshot generated from an earlier source commit. It is not treated as current legal approval and must be regenerated against the current repository head before release.

## 3. Per-rule legal authority metadata

Every canonical rule has:

- canonical rule ID, name, domain and current legal requirement;
- historical statutory basis and current canonical citation;
- candidate exact provision list and primary source URI;
- supplementary official source URLs and dated amendment candidates;
- source record IDs, issuer labels, publication dates and claimed effective dates;
- explicit source capture/authentication status;
- operative interval status, start/end dates and reason;
- source-text SHA-256 when captured from original bytes;
- legal review status and unresolved items.

A located official URL is not the same as an authenticated source or a resolved operative interval. All rule-level source statuses remain UNVERIFIED_CANDIDATE until the exact provision, amendment chain, source artifact, temporal effect and applicability are validated. No effective date is invented.

## 4. Structured company fact inputs

The source/evidence workpack currently contributes 292 candidate fact records across the 85 rules, with 214 unique fact keys before adding any current-registry-only fields.

Each fact input records:

- stable fact key and user-facing label;
- conservative primitive type (BOOLEAN, DATE, INTEGER, DECIMAL, STRING, or JSON);
- whether the field is required for assessment;
- collection prompt and validation contract;
- source mapping status and linked evidence categories;
- event-date / assessment-date basis;
- provenance requirements and verification guidance.

Type mappings are marked as explicit, key-pattern-derived or provisional string fallbacks. Provisional types must be confirmed against the rule's legal semantics before the field is treated as production-complete.

## 5. Evidence as information, not an attachment

The workpack currently contains 304 candidate evidence roles. Each is converted into structured information fields:

- evidence status: PRESENT_REPORTED, NOT_HELD_REPORTED, UNKNOWN, or NOT_APPLICABLE;
- record or filing reference;
- event / issue / filing date;
- issuing authority or record custodian;
- expected issuer class and verification standard.

A reported status is not independently verified proof. NOT_HELD_REPORTED does not by itself establish a statutory breach. Missing files never establish non-compliance.

For facts and evidence statuses, provenance is recorded separately, including source type, source reference, source date, reporter, report timestamp and verification status. VERIFIED provenance requires verifier identity and verification timestamp. Unverified provenance remains NOT_EVALUATED.

## 6. Assessment semantics

- Missing mandatory information => NOT_EVALUATED.
- Invalid or contradictory values => NOT_EVALUATED or the rule's explicit review state.
- Unverified provenance => NOT_EVALUATED.
- A reported absence is not a verified statutory breach.
- A rule can pass only after its own deterministic legal evaluator establishes the statutory condition from sufficiently verified information.
- Non-applicability requires explicit, validated scope and exception logic.
- Metadata validation itself never returns a legal compliance conclusion or score eligibility.

## 7. Current implementation inventory

| Inventory | Current count / state |
|---|---:|
| Canonical rules | 85 |
| Candidate fact records in source workpack | 292 |
| Unique candidate fact keys | 214 |
| Candidate evidence roles | 304 |
| Located primary-source anchors | 27 |
| Qualified legal-reviewed rules | 0 |
| Resolved rule-specific operative intervals | 0 |
| Independently authenticated source artifacts with SHA-256 | 0 |
| Score-release-eligible rules | 0 |
| Mandatory file uploads | 0 |

The operative interval register is dated 9 December 2026. It records Act 113 of 2026 as the current source for VAT Act 2012 section 64 from 1 October 2026 and preserves Ordinance 38 of 2026 as a superseded historical instrument. The rule remains subject to taxpayer-class, tax-period and legal review.

## 8. Completion gates still required

This schema and generated metadata inventory are a substantive implementation foundation, not a claim that all 85 legal propositions are fully validated. Production completion requires, for each rule:

1. exact provision and authenticated official source text;
2. complete amendment, repeal, savings, transitional and effective-date chain;
3. validated duty-holder, company class, trigger, deadline and exception semantics;
4. final data types and field-level validation for every fact;
5. evidence-role issuer, provenance and verification sufficiency;
6. explicit fact-to-evidence links;
7. deterministic evaluator parity and positive, negative, boundary and missing-input tests;
8. source revision selection by assessment date;
9. audit and tenant-isolation proof for submitted facts and provenance.

Until those conditions are met for an individual rule, it remains non-releaseable. The global legal score publication gate remains closed.
