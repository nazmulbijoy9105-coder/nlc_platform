# 85-rule legal metadata and information-input contract

**Schema version:** 1.2.0  
**Catalogue:** pinned 85 canonical rule IDs  
**Capture model:** structured information only; document upload is not required  
**Release posture:** fail closed; no rule is legally approved or score-release eligible by this metadata layer

## 1. Design boundary

NLC stores legal authority and company evidence as structured metadata and information. A company user supplies facts, dates, statuses, identifiers and source references through ordinary form fields. The user is not required to attach PDFs, scans, certificates, minutes or other files to complete an ordinary rule assessment.

A source reference is information (for example, an RJSC filing reference, order number, date, issuing body or register identifier). It is not a file attachment. A user assertion is not automatically authenticated. The system records reported values, source metadata and verification status separately.

The internal evidence workpack may describe how an authorised reviewer retrieves and checks a source. That does not create a customer upload requirement.

## 2. Canonical inputs and source inventories

The metadata layer reconciles three distinct sources:

1. canonical_architecture/statutory_rules.py — current 85-rule identity, legal requirement and canonical candidate citation.
2. docs/legal/85_rule_source_and_evidence_workpack_v1.json — candidate fact inventory and evidence-role verification guidance.
3. docs/legal/85_rule_operating_interval_register_v1.json — candidate exact provisions, primary source URLs, amendment history, source anchors and operative-interval status.

The registries are checked for exact 85-rule ID parity. Current applicability conditions and exceptions are also included as fact inputs. All 214 unique fact keys are present on the runtime CompanyProfile, including 81 fields added by this implementation. Primitive types are tested against the runtime profile annotations.

The source/evidence workpack is a historical candidate snapshot generated from an earlier source commit. It is not treated as current legal approval and must be regenerated against the current repository head before release.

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

A located official URL is not the same as an authenticated source or a resolved operative interval. All rule-level source statuses remain UNVERIFIED_CANDIDATE until the exact provision, amendment chain, source artifact hash and temporal effect are validated and recorded in the rule-owner source-verification registry. This is a source/rule-owner verification record, not a separate independent-counsel approval gate. No effective date is invented.

## 4. Structured company fact inputs

The source/evidence workpack contributes 292 candidate fact records across the 85 rules, representing 214 unique fact keys before current-registry-only fields are added.

Each fact input records:

- stable fact key and user-facing label;
- primitive type (BOOLEAN, DATE, INTEGER, DECIMAL, STRING, or JSON);
- whether the field is required for assessment;
- collection prompt and validation contract;
- source mapping status and linked evidence categories;
- event-date / assessment-date basis;
- source provenance requirements and verification guidance;
- input channel: company fact ledger for scalar facts or an existing typed company-record workflow for compound records.

All 214 unique fact keys have a non-provisional type mapping and match the runtime CompanyProfile type. Compound values such as charges, director changes, share transfers and maintained registers use typed company-record workflows rather than arbitrary JSON fact submissions.

## 5. Evidence as source information, not a separate file field

The workpack contains 304 candidate evidence roles. Every one of the 292 fact records links to at least one candidate evidence role. Of the 304 role records, 154 have explicit candidate links to structured fact inputs, 109 have semantic candidate suggestions generated from role/fact terminology, and 41 have curated rule-specific candidate links. The 41 curated links cover all 40 previously unmapped roles and replace one weaker semantic suggestion with a more complete multi-fact candidate. No role remains structurally unmapped. Explicit, semantic and curated links are still candidate mappings, not approved legal conclusions. All 304 role mappings remain PENDING review; the 41 curated links carry a written rationale and must be reviewed before approval. Evidence roles describe the source class, expected issuer, verification standard and internal retrieval guidance; they are not 304 additional upload controls or separate mandatory document fields.

For each fact, the company user supplies structured source information:

- source type;
- source reference / filing / register / order number;
- source date;
- issuing authority or record custodian.

The server records who reported the fact and when; the verification status, reviewer identity and verification timestamp are server-managed audit fields and cannot be asserted by the client. An authorised reviewer distinct from the submitting user can check the reference and create an append-only AUTHORIZED_REFERENCE_BACKED fact version. The verified version stores verifier identity, verification time and a review note. It has no document ID, uploader or upload timestamp.

User-entered source details remain UNVERIFIED until that review. Missing source information or unverified provenance produces NOT_EVALUATED. A reported absence does not by itself establish a statutory breach. The evidence role's internal retrieval guidance is not shown as a requirement to upload the source file.

## 6. Assessment semantics

- Missing mandatory fact or source metadata => NOT_EVALUATED.
- Invalid or contradictory values => NOT_EVALUATED or the rule's explicit review state.
- Unverified source reference => NOT_EVALUATED.
- A reported absence is not a verified statutory breach.
- A rule can pass only after its own deterministic legal evaluator establishes the statutory condition from sufficiently verified information.
- Non-applicability requires explicit, validated scope and exception logic.
- Metadata validation itself never returns a legal compliance conclusion or score eligibility.

## 7. Current implementation inventory

| Inventory | Current count / state |
|---|---:|
| Canonical rules | 85 |
| Candidate fact records | 292 |
| Unique fact keys | 214 |
| Newly exposed CompanyProfile fields | 81 |
| Fact keys with non-provisional type mappings | 214 / 214 |
| Candidate evidence roles | 304 |
| Evidence roles with explicit candidate fact links | 154 / 304 |
| Additional semantic candidate links requiring review | 110 / 304 |
| Unmapped evidence roles requiring rule-specific resolution | 40 / 304 |
| Evidence-role mappings approved by rule owner | 0 / 304 |
| Candidate fact records with at least one evidence link | 292 / 292 |
| Candidate primary-source URLs recorded | 85 / 85 |
| Located primary-source anchors | 27 |
| Rule-owner source/temporal verification records approved | 0 |
| Resolved rule-specific operative intervals | 0 / 85 |
| Independently authenticated source artifacts with SHA-256 | 0 |
| Score-release-eligible rules | 0 |
| Mandatory file uploads | 0 |

The operative interval register is dated 9 December 2026. It records Act 113 of 2026 as the current source candidate for VAT Act 2012 section 64 from 1 October 2026 and preserves Ordinance 38 of 2026 as a superseded historical instrument. The 85 rule-specific operative intervals remain unresolved; the recorded VAT amendment date is not a substitute for each rule's complete legal applicability analysis. FX-001 now points to the current BDLaws FERA Act page and sections 4(1)-(3) and 5(1)-(4) as related parent-Act leads, but the generic 'foreign exchange violation' label is not a sufficiently specific legal proposition. It remains an explicit source/scope gap until the transaction type and corresponding GFET clause are identified.

## 8. Completion gates still required

This schema and information-input layer are a substantive implementation foundation, not a claim that all 85 legal propositions are fully validated. Production completion requires, for each rule:

1. exact provision and authenticated official source text;
2. complete amendment, repeal, savings, transitional and effective-date chain;
3. validated duty-holder, company class, trigger, deadline and exception semantics;
4. final data types and field-level validation for every fact;
5. evidence-role issuer, provenance and verification sufficiency;
6. complete fact-to-evidence links and source-revision selection by assessment date;
7. deterministic evaluator parity and positive, negative, boundary and missing-input tests;
8. audit and tenant-isolation proof for submitted facts and provenance.

Until those conditions are met for an individual rule, it remains non-releaseable. The global legal score publication gate remains closed.
