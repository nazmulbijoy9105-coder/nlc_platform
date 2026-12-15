# Bangladesh 12-Case Pilot — Real-Company Evidence Intake Protocol v1

**Status:** intake specification only; no company evidence received or assessed.  
**Research branch:** `research/dual-gate-accountability-dossier-20261215`  
**Scope:** one permissioned, de-identified Bangladesh ordinary private limited company; Companies Act 1994 pilot duties listed below.  
**Purpose:** determine whether factual predicates can be established from records, and whether the dual-gate mechanism withholds conclusions when legal or factual sufficiency is unresolved.

## 1. Non-negotiable boundary

This protocol does not authorise NLC production scoring, legal advice to the company, or a compliance certificate. It does not treat a document's presence as proof that its contents are true, complete, legally operative, or attributable to the company.

No adverse or definitive compliance conclusion may be labelled as a gold result until:
1. two qualified Bangladesh legal reviewers independently approve the applicable legal proposition, operative source/version, company-type applicability, dependencies and exceptions;
2. two reviewers independently assess the factual bundle against an agreed evidence standard;
3. disagreements are retained, not silently reconciled; and
4. the adjudication protocol and labels are frozen before benchmark execution.

A missing document is not automatically proof of breach. An unverified assertion is not evidence. A synthetic fixture is not a company record.

## 2. Company eligibility and consent gate

Before collecting records, obtain written permission from an authorised company representative and record:
- pilot pseudonym (e.g. `BD-PILOT-001`), never the legal name in benchmark outputs;
- confirmation that the entity is a Bangladesh-incorporated **ordinary private limited company**;
- incorporation date and certificate reference (redacted in research copy);
- whether it is an OPC, public company, foreign company, regulated entity, or otherwise subject to special regimes;
- whether it may be a public-interest entity (PIE) for Financial Reporting Act 2015 purposes, with the basis for that classification;
- relevant financial years and AGM periods selected for the pilot;
- consent scope, permitted users, retention period, withdrawal contact, and whether the records may be used in publication;
- confirmation that no personal data unnecessary to the legal question will be supplied.

**Stop condition:** do not enrol an OPC in this ordinary-company pilot. Do not assume that a private company is outside the PIE overlay; classify it and obtain legal review. Do not ingest records until consent and eligibility are documented.

## 3. Secure intake and evidence handling

For each item, preserve an untouched source copy in restricted storage and create a separate redacted research copy. Never overwrite the source.

Record these fields in the evidence register:
- `evidence_id` (stable pseudonymous ID);
- `case_id` and proposition(s) supported or contradicted;
- `document_type`, `issuer_or_custodian`, `document_date`, `relevant_period`;
- `received_at_utc`, `received_from_role`, `acquisition_method`;
- `original_filename` (kept only in restricted mapping), `mime_type`, `byte_size`;
- `sha256_original`, `sha256_redacted_copy`, `redaction_log_id`;
- `signature_or_seal_status`, `authentication_method`, `verification_status`;
- `completeness_status`, `legibility_status`, `contradiction_links`;
- `reviewer_id`, `review_date`, `review_notes`, `access_classification`.

Hashing proves that bytes have not changed since the recorded hash event; it does **not** prove authorship, issuance, truth, legal effect, or completeness. Keep source URL / issuing authority / Gazette reference for legal materials separately from company factual evidence.

Do not upload national ID numbers, personal addresses, personal phone numbers, bank credentials, signatures unrelated to the issue, employee medical data, or unrelated customer records. Redact them before research access. Keep the re-identification key outside the research repository.

## 4. Case-by-case factual evidence request matrix

| Case | Duty under review | Minimum records to request (not an assertion that these alone are sufficient) |
|---|---|---|
| AGM-001 | First AGM — s.81 | Certificate of incorporation; company type/status; first AGM notice; proof of service; agenda; minutes; attendance/proxy record; any Registrar extension/application; records establishing relevant dates. |
| AGM-002 | Subsequent AGM — s.81 | Incorporation/AGM chronology; notices and service proof; minutes; attendance; Registrar extension/application and decision; records establishing each English calendar year and 15-month interval. |
| AGM-003 | AGM notice — s.85 | Notice as issued; dispatch/service logs and recipient list; meeting date; member register as at notice date; short-notice consents if relied on; minutes and attendance; applicable article provisions if relevant. |
| ACC-001 | Accounts laid before AGM — s.183 | Financial statements; directors' report; auditor's report; accounting-period dates; AGM notice/minutes; proof of availability for inspection at least 14 days before AGM; any Registrar extension and application; evidence of business/interests outside Bangladesh if 12-month period relied on. |
| ACC-002 | Filing accounts — s.190 | AGM presentation date and minutes; filed statements/reports; RJSC filing receipt and timestamp; if no AGM, records establishing latest date AGM should have been held; company/PIE classification and any relevant FRC instrument. |
| ACC-003 | Accounting books — s.181 | Books/ledgers and supporting vouchers; receipts/payments; purchases/sales; assets/liabilities; relevant overhead records; branch/location records; retention schedule and custody evidence; sample-to-ledger trace. Avoid bulk unrelated transaction data. |
| AR-001 | Annual list/return — s.36 and Schedule X | Incorporation date; general-meeting chronology; member register; annual list/summary; prescribed return and attachments; certification; RJSC submission receipt; evidence of the relevant first/only general meeting and filing date. |
| AUD-001 | First auditor appointment — s.210(6) | Incorporation date; board resolution appointing first auditor; appointment letter/acceptance; auditor identity/eligibility evidence; first AGM minutes; any evidence distinguishing later s.210(1) company notice and s.210(2) auditor notification/Form 23B. |
| BOD-001 | Board meeting frequency — s.96 | Board composition/appointment chronology; board minutes and attendance; meeting register/calendar; records of cancellations; articles only where legally relevant; company type confirmation. |
| OFF-001 | Registered office — s.77 | Incorporation record; registered-office address history; board/member resolutions where relevant; notice of change; dispatch and RJSC receipt; lease/occupancy evidence only as corroboration; effective dates. |
| CAP-002 | Registration of charges — s.159 | Executed charge/security instrument; facility and security documents; asset/collateral description; transaction chronology; charge register; RJSC filing and certificate/receipt; amendments/satisfaction records; evidence needed to classify the charge within statutory categories. |
| REG-001 | Register of members — s.34 | Register snapshots for relevant dates; share allotment/transfer instruments; board/member approvals where applicable; share certificates; annual return/member list cross-check; correction history and custody records. |

## 5. Evidence quality and contradiction rules

Use the following factual states; do not collapse them into a binary present/absent field:
- `SUFFICIENT`: authenticated and relevant evidence supports the required factual predicate to the approved standard;
- `ADVERSE_SUPPORTED`: authenticated and relevant evidence supports the adverse predicate to the approved standard;
- `MISSING_MATERIAL`: a necessary fact cannot be established from the received bundle;
- `CONTRADICTORY`: material records or testimony conflict and the conflict is unresolved;
- `CORRECTION_PENDING`: a correction, replacement filing, or reassessment is in progress;
- `NOT_APPLICABLE`: applicability is excluded by an approved legal determination, with reasons;
- `UNVERIFIED`: source, authorship, integrity, or relevance has not been adequately checked.

For every contradiction, link both records, state the exact conflicting propositions, identify what additional evidence could resolve it, and preserve the unresolved status until a reviewer decides. A later correction must create a new versioned evidence event; it must not erase the original record or prior assessment.

## 6. Pilot workflow and stop/go gates

1. **Consent and eligibility:** signed permission; ordinary private limited status; OPC exclusion; PIE status classified or explicitly unresolved.
2. **Evidence inventory:** complete the register; identify absent records; no inference of breach from absence alone.
3. **Authentication:** verify issuing source/custodian, signature/seal where relevant, filing receipts, dates, integrity and completeness.
4. **Legal adjudication:** counsel approves the legal anchor, operative interval, company applicability, dependencies and exceptions for each case. Legal questions remain unresolved where primary source or amendment history is incomplete.
5. **Factual adjudication:** two reviewers independently assign factual states and cite evidence IDs/page or record locations.
6. **Disagreement preservation:** record both assessments and reasons; third reviewer only under the pre-registered protocol.
7. **Gold-label freeze:** freeze only after legal and factual adjudication; retain unresolved cases as unresolved rather than manufacturing a label.
8. **Benchmark execution:** only then run B0/B1/P1/C1 against identical inputs, time limits and output schema.

**Stop** if consent is absent, company type is uncertain, records are not permissioned, key evidence is unauthenticated, or the legal source interval is unresolved. A stopped case remains an informative abstention case; it is not a failed company.

## 7. Data package structure

Use this structure outside the public repository for actual company records:

```text
BD-PILOT-001/
  consent/
    consent_record_redacted.pdf
    eligibility_and_scope.json
  originals_restricted/
    [source documents; access-controlled]
  research_redacted/
    [redacted copies]
  manifests/
    evidence_register.csv
    acquisition_log.csv
    redaction_log.csv
    sha256_manifest.txt
  adjudication/
    legal_review_A/
    legal_review_B/
    factual_review_A/
    factual_review_B/
    disagreement_register.csv
  benchmark/
    frozen_gold_labels.csv
    execution_outputs/
```

Do not commit actual company documents, personal data, the re-identification key, or confidential filings to GitHub. The repository should contain only templates, synthetic fixtures, protocol versions, and properly anonymised aggregate outputs approved for publication.

## 8. Intake completion criteria

The intake is complete only when:
- consent and eligibility are documented;
- all 12 case rows have an evidence inventory, including explicit `NOT_RECEIVED` entries;
- every received item has a stable ID and integrity record;
- authentication and redaction status are recorded;
- missing and contradictory facts are visible;
- legal review and factual review are separate;
- no gold label is inferred from a blank, missing, or unverified record.

## 9. Current execution status

| Gate | Status |
|---|---|
| Research branch verified | PASS — branch head checked before this file was added |
| Intake protocol drafted | PASS |
| Company selected / permission obtained | NOT_STARTED |
| Company evidence received | NOT_RECEIVED |
| Evidence authenticated | NOT_STARTED |
| Counsel legal adjudication | NOT_SIGNED |
| Independent factual adjudication | NOT_STARTED |
| Gold labels frozen | NOT_FROZEN |
| B0/B1/P1/C1 benchmark | NOT_RUN |

**Research integrity statement:** this document is a prospective protocol. It reports no company findings, no legal accuracy rate, no benchmark result, and no production implementation outcome.
