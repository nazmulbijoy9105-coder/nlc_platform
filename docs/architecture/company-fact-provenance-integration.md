# Company fact provenance and information-only source verification

## Persisted data model

Migration 0104 created company_facts as a versioned row per asserted fact. Revision 0133 adds structured source metadata: source type, source reference, source date and issuing authority. A row also records the company, fact key/value, who asserted it, observation date, trust level, optional vault document ID, uploader/upload timestamp, verification decision, reviewer and verification timestamp.

Three trust levels are supported:

- USER_ASSERTED: a company user reported a value. Structured source metadata may be present, but the fact is not independently verified and cannot authorize scoring.
- AUTHORIZED_REFERENCE_BACKED: an authorised, independent staff reviewer checked the source type/reference/date/issuer information. This version has no document ID, uploader or upload timestamp. It is created as an append-only successor to the original user assertion.
- AUTHORIZED_DOCUMENT_BACKED: optional compatibility path for an existing active documents row and its recorded uploader / creation timestamp. Upload alone leaves verification UNVERIFIED.

A reference-backed fact can become VERIFIED only through the staff verification endpoint. The reviewer must be different from the person who asserted the fact, provide a review note, and verify a complete source reference. The service appends a new immutable row with trust level AUTHORIZED_REFERENCE_BACKED; it does not silently upgrade the original user assertion. The original remains in the audit chain as SUPERSEDED.

Rejected and superseded decisions remain explicit. AI-generated drafts are not accepted as source evidence. Database insert guards verify that a reference-backed successor matches the same company, fact key, value, observation date and source metadata as its superseded user assertion. Database triggers prevent edits to source/value/uploader fields after creation. The same validated CompanyFact value object is shared by the persistence adapter and obligation-finding provenance contract.

## API

- GET /api/v1/legal-provenance/rules/information-schema: authenticated catalogue of all 85 rule input schemas, source metadata and evidence-role mapping status.
- GET /api/v1/legal-provenance/rules/{rule_id}/information-schema: one rule's structured fact and source-information contract.
- POST /api/v1/legal-provenance/rules/{rule_id}/validate-information: non-persisting validation preview for supplied fact values and source information. It never issues a legal PASS, score or release decision.
- POST /api/v1/documents/facts/company/{company_id}: record a scalar fact plus mandatory source type, source reference, source date and issuing authority. This is an information-only input; no file attachment is requested or required. It does not require the document-management entitlement.
- POST /api/v1/documents/facts/document/{document_id}: optional legacy document-backed fact path for users who already maintain a vault record.
- GET /api/v1/documents/facts/company/{company_id}: list current facts, source metadata and trust disclosures without requiring document-management entitlement.
- POST /api/v1/documents/facts/{fact_id}/verify: staff-only verification decision, restricted to assigned company scope. A USER_ASSERTED fact can be promoted only by appending an independently verified structured-source successor.

Scalar CompanyProfile fields include dates, numbers, booleans and strings. Identity fields are read-only. Compound records such as director histories, charges, share transfers, disqualification details and maintained registers use dedicated typed company-record workflows; they are information inputs, not document upload controls.

## Runtime integration

The compliance evaluator overlays current CompanyFact values onto matching CompanyProfile fields. Only fresh, independently verified AUTHORIZED_REFERENCE_BACKED or AUTHORIZED_DOCUMENT_BACKED facts populate the verified-authority key set. User assertions remain visible as unverified input but cannot satisfy a verified fact requirement. Finding evidence snapshots retain source type, reference, date and issuer alongside the trust level and verifier record.

The 85-rule metadata contract defines 214 unique scalar/compound fact keys and 304 candidate evidence roles. Each of the 292 workpack fact records maps to at least one evidence role. The source role is verification guidance; the company user enters source information, not a file.

Where existing profile fields have no explicit CompanyFact record, findings carry an UNATTRIBUTED_PROFILE_FIELDS disclosure: origin and verification status are unknown and must not be treated as verified. The current snapshot is evaluation-input provenance, not yet a rule-specific causal mapping from each individual flag to the exact subset of profile fields used by that rule.

Legacy finding rows are backfilled with an empty JSON array; this means provenance was not recorded historically, not that facts were verified.

## Tenant and audit controls

The table uses signed RLS helpers, enables and forces row-level security, binds ordinary assertions to the signed actor, scopes reads and updates to company access, and permits reference-backed successor inserts only to an authorised staff verifier in the assigned company scope. Runtime DELETE remains revoked. A database trigger enforces source-reference metadata, independent verification, immutable source fields and same-value successor linkage.

The reference-backed path does not create a second upload store or bypass the existing document authorization system. The document-backed route remains optional; it is not a prerequisite for ordinary legal-rule assessments.

## Operational note

The migration expects signed RLS helper functions and nlc_app_role to exist from the current security baseline. Revision 0133_information_only_fact_provenance adds source metadata to company facts and finding evidence, extends the trust-level constraints and preserves the existing fail-closed legal score publication gate. Run Alembic upgrade and the tenant-isolation / exact-SHA migration rehearsal in staging before any production migration.
