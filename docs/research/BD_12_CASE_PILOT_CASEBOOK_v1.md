# Bangladesh Companies Act — 12-case empirical pilot casebook
**Version:** 1.0  
**Snapshot:** 15 December 2026  
**Repository evidence base:** `fix/consolidated-source-neon-staging-20261214`  
**Research branch:** `research/dual-gate-accountability-dossier-20261215`  
**Status:** Candidate case selection and source map only. No legal approval, no empirical result, no scoring release.

## 1. Purpose and boundary

This casebook freezes a 12-case pilot for the proposed empirical study of dual-gate accountability in Bangladesh corporate-law compliance. It is limited to Companies Act 1994/RJSC private-company compliance as the target use case. The cases are deliberately selected to expose different failure modes; they are not a statistically representative sample of all 85 NLC rules.

The 12 cases are not yet a gold standard. All remain blocked from definitive legal labels until the source, operative interval, applicability, dependencies, exceptions and evidence package are independently adjudicated by qualified Bangladesh counsel.

## 2. Selection logic

The pilot deliberately covers:
- two different AGM timing problems under the same section, to test first-AGM versus subsequent-AGM treatment;
- a statutory amendment boundary (s.85 notice period changed by Act 24 of 2020);
- presentation versus filing of accounts (ss.183 and 190), to test anchor confusion;
- accounting books (s.181), to test composite duties and exceptions;
- annual returns (s.36/Schedule X), to test statute versus RJSC procedure;
- auditor appointment (s.210(6)), to test actor-specific duties and event triggers;
- board meeting frequency (s.96), to test rolling windows and completeness;
- registered-office changes (s.77), to test subsection precision;
- charge registration (s.159), to test charge-category applicability;
- register of members (s.34), to test overbroad rule labels and negative evidence.

## 3. Candidate case register

| Case | NLC rule | Candidate anchor | Primary research issue | Main evidence |
|---|---|---|---|---|
| AGM-001 | First AGM Default | 81(1) | First-AGM temporal exception and event-date computation | AGM_MINUTES, RJSC_FILING_ACK, OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER, AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES |
| AGM-002 | Subsequent AGM Default | 81, 81(1) | Subsequent-AGM recurrence and extension | AGM_MINUTES, RJSC_FILING_ACK, OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER, AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES |
| AGM-003 | AGM Notice Defective — Insufficient Days | 85(1)(a) | Notice period and amendment transition | AGM_MINUTES, NOTICE_SENT_PROOF, NOTICE_DEFECTIVE, AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES |
| ACC-001 | Financial Statements Not Presented at AGM | 183 | Presentation of accounts at AGM | AUDITED_ACCOUNTS, AGM_MINUTES, FINANCIAL_STATEMENTS_NOT_PRESENTED, AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES |
| ACC-002 | Financial Statements Not Filed with Registrar | 190 | Filing accounts with Registrar | AUDITED_ACCOUNTS, RJSC_FILING_ACK, BALANCE_SHEET_NOT_FILED, AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES |
| ACC-003 | Books of Account Not Kept | 181 | Accounting books, location and retention | BOOKS_OF_ACCOUNT, BOOKS_NOT_MAINTAINED, OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER, AUDITOR_APPOINTMENT_AUDIT_REPORT_AND_FINANCIAL_STATEMENTS |
| AR-001 | Annual Return Default — Single Year | 36 | Schedule X annual return filing | RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK, AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES |
| AUD-001 | First Auditor Not Appointed Within One Calendar Month | 210(6) | First auditor appointment | RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED, RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK, FIRST_AUDITOR_BOARD_RESOLUTION_AND_AUDITOR_WRITTEN_CONSENT |
| BOD-001 | Board Meeting Not Held Within Quarter | 96 | Board-meeting frequency | BOARD_MEETING_HISTORY, BOARD_MEETING_MINUTES, INCOMPLETE_BOARD_MEETING_HISTORY, OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER |
| OFF-001 | Change of Registered Office Not Filed Within 28 Days | 77 | Registered-office change notice | FORM_VI, RJSC_FILING_ACK, OFFICE_CHANGE_NOT_FILED, RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK |
| CAP-002 | Charge Not Registered With RJSC Within 21 Days | 159(1) | Registration of charge | FORM_XVIII, RJSC_FILING_ACK, CHARGE_NOT_REGISTERED, CHARGE_INSTRUMENT_REGISTER_AND_RJSC_FORM_XVIII |
| REG-001 | Statutory Registers Incomplete | 34 | Register of members | REGISTER_ENTRY, REGISTER_MISSING, OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER, COMPANY_STATUTORY_REGISTER_OR_BOOK |

Full row-level fields, source IDs, byte hashes, factual predicates and statuses are in `BD_12_CASE_SOURCE_MATRIX_v1.csv`.

## 4. Case-specific legal and evidential questions

### 1. AGM-001 — First AGM Default

- **Candidate basis:** Section 81, Companies Act 1994 (Bangladesh); candidate provision(s): 81(1).
- **Research question:** Section 81(1) annual meeting obligation; first-AGM proviso and its interaction with the annual-calendar-year and 15-month rules require full-text legal adjudication.
- **Known risk:** Repository seed claims an 18-month first-AGM period. Treat as a candidate interpretation pending exact proviso transcription and counsel review; do not implement month-end clamping without adjudication.
- **Facts required by current workpack:** is_active, agm_history_verified, incorporation_date, agm_count.
- **Candidate evidence roles:** AGM_MINUTES, RJSC_FILING_ACK, OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER, AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES, RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK.
- **Official source starting point:** https://bdlaws.minlaw.gov.bd/act-788/act-part-print-355.html
- **Additional source starting points:** https://www.dpp.gov.bd/bgpress/index.php/document/extraordinary_gazettes_monthly/1994-11-03
- **Current gate state:** applicability `MODEL_CANDIDATE_NOT_LEGAL_APPROVAL`; operative interval `UNRESOLVED_RULE_SPECIFIC_INTERVAL`; legal review `REVIEW_REQUIRED`; score eligible `false`.

### 2. AGM-002 — Subsequent AGM Default

- **Candidate basis:** Section 81, Companies Act 1994 (Bangladesh); candidate provision(s): 81, 81(1).
- **Research question:** Section 81(1) requires an AGM in each English calendar year and no more than 15 months between successive AGMs; extension mechanism and its scope must be verified from complete text and any Registrar order.
- **Known risk:** Do not let a first-AGM proviso or extension for a subsequent AGM silently alter the rule for the other event type. Need event-specific date arithmetic and extension instrument.
- **Facts required by current workpack:** is_active, has_held_first_agm, agm_history_verified, incorporation_date, agm_count, last_agm_date, agm_held_this_cycle, agm_extension_application_date, agm_extension_granted_until, agm_extension_evidence_ref.
- **Candidate evidence roles:** AGM_MINUTES, RJSC_FILING_ACK, OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER, AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES, RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK.
- **Official source starting point:** https://bdlaws.minlaw.gov.bd/act-788/act-part-print-355.html
- **Additional source starting points:** https://www.dpp.gov.bd/bgpress/index.php/document/extraordinary_gazettes_monthly/1994-11-03
- **Current gate state:** applicability `MODEL_CANDIDATE_NOT_LEGAL_APPROVAL`; operative interval `UNRESOLVED_RULE_SPECIFIC_INTERVAL`; legal review `REVIEW_REQUIRED`; score eligible `false`.

### 3. AGM-003 — AGM Notice Defective — Insufficient Days

- **Candidate basis:** Section 85, Companies Act 1994 (Bangladesh); candidate provision(s): 85(1)(a).
- **Research question:** Section 85(1)(a) current text states at least 21 days' written notice. Act No. 24 of 2020, section 5(a), substituted 21 days for 14 days in section 85(1)(a). The separate Companies (Amendment) Act 2020, Act No. 7 of 2020, also amended other parts of section 85; do not conflate the instruments. The precise operative date must be confirmed from the full Gazette/commencement clause for each event-date analysis.
- **Known risk:** Historical cases before and after 26-Nov-2020 require separate rule versions. Short-notice written consent and accidental failure to notify a member are statutory qualifications; absence of upload alone is not proof of non-service.
- **Facts required by current workpack:** agm_scheduled, notice_sent_date, agm_date, short_notice_consent_obtained, short_notice_consent_verified, short_notice_consent_evidence_ref.
- **Candidate evidence roles:** AGM_MINUTES, NOTICE_SENT_PROOF, NOTICE_DEFECTIVE, AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES, UNDERLYING_EVENT_RECORD_AND_TIMESTAMP, RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED, WRITTEN_SHORT_NOTICE_CONSENT_AND_AGM_NOTICE_SERVICE_PROOF.
- **Official source starting point:** https://bdlaws.minlaw.gov.bd/act-print-788.html
- **Additional source starting points:** https://www.dpp.gov.bd/bgpress/index.php/document/get_extraordinary/37932; https://bdlaws.minlaw.gov.bd/act-print-1353.html
- **Current gate state:** applicability `MODEL_CANDIDATE_NOT_LEGAL_APPROVAL`; operative interval `UNRESOLVED_RULE_SPECIFIC_INTERVAL`; legal review `REVIEW_REQUIRED`; score eligible `false`.

### 4. ACC-001 — Financial Statements Not Presented at AGM

- **Candidate basis:** Section 183, Companies Act 1994 (Bangladesh); candidate provision(s): 183.
- **Research question:** Section 183(1) requires the board to present a balance sheet and profit/loss or income/expenditure account at each AGM under section 81; subsection (2) controls accounting-period coverage and contains timing qualifications.
- **Known risk:** The rule must distinguish preparation, audit completion, approval and actual presentation. Section 183 is not the filing deadline provision; do not reuse it as a filing anchor.
- **Facts required by current workpack:** agm_held, financial_statements_presented.
- **Candidate evidence roles:** AUDITED_ACCOUNTS, AGM_MINUTES, FINANCIAL_STATEMENTS_NOT_PRESENTED, AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES, AUDITOR_APPOINTMENT_AUDIT_REPORT_AND_FINANCIAL_STATEMENTS.
- **Official source starting point:** https://bdlaws.minlaw.gov.bd/act-print-788/section-print-33572.html
- **Additional source starting points:** https://bdlaws.minlaw.gov.bd/act-788/act-part-print-355.html
- **Current gate state:** applicability `MODEL_CANDIDATE_NOT_LEGAL_APPROVAL`; operative interval `UNRESOLVED_RULE_SPECIFIC_INTERVAL`; legal review `REVIEW_REQUIRED`; score eligible `false`.

### 5. ACC-002 — Financial Statements Not Filed with Registrar

- **Candidate basis:** Section 190, Companies Act 1994 (Bangladesh); candidate provision(s): 190.
- **Research question:** Section 190(1) requires signed accounts and accompanying documents within 30 days after presentation at AGM, or within 30 days after the latest date by which the AGM should have occurred where no AGM was held. Private-company filing and access provisos also matter.
- **Known risk:** Deadline basis must be event-specific: presentation date if AGM held; statutory fallback date if no AGM. Separate s.183 presentation from s.190 filing. RJSC FAQ is administrative guidance, not a substitute for statutory text.
- **Facts required by current workpack:** agm_held, financial_statements_filed.
- **Candidate evidence roles:** AUDITED_ACCOUNTS, RJSC_FILING_ACK, BALANCE_SHEET_NOT_FILED, AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES, AUDITOR_APPOINTMENT_AUDIT_REPORT_AND_FINANCIAL_STATEMENTS.
- **Official source starting point:** https://bdlaws.minlaw.gov.bd/act-788/section-33579.html?lang=en
- **Additional source starting points:** https://ebrs.roc.gov.bd/public/faqs
- **Current gate state:** applicability `MODEL_CANDIDATE_NOT_LEGAL_APPROVAL`; operative interval `UNRESOLVED_RULE_SPECIFIC_INTERVAL`; legal review `REVIEW_REQUIRED`; score eligible `false`.

### 6. ACC-003 — Books of Account Not Kept

- **Candidate basis:** Section 181, Companies Act 1994 (Bangladesh); candidate provision(s): 181.
- **Research question:** Section 181 covers proper books, a true and fair description and adequate explanation, location, branch records, and retention of books/vouchers for at least 12 years, subject to statutory qualifications.
- **Known risk:** The NLC label 'Books of Account Not Kept' is broader than a single boolean. The case must test distinct duties in subsections (1)-(5), including permitted alternative storage location and branch-office treatment.
- **Facts required by current workpack:** is_active, books_of_account_kept.
- **Candidate evidence roles:** BOOKS_OF_ACCOUNT, BOOKS_NOT_MAINTAINED, OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER, AUDITOR_APPOINTMENT_AUDIT_REPORT_AND_FINANCIAL_STATEMENTS.
- **Official source starting point:** https://bdlaws.minlaw.gov.bd/act-788/section-33570.html?lang=en
- **Additional source starting points:** https://bdlaws.minlaw.gov.bd/act-print-788.html
- **Current gate state:** applicability `MODEL_CANDIDATE_NOT_LEGAL_APPROVAL`; operative interval `UNRESOLVED_RULE_SPECIFIC_INTERVAL`; legal review `REVIEW_REQUIRED`; score eligible `false`.

### 7. AR-001 — Annual Return Default — Single Year

- **Candidate basis:** Section 36 (Schedule X), Companies Act 1994 (Bangladesh); candidate provision(s): 36.
- **Research question:** Section 36 read with Schedule X. RJSC's official FAQ states Schedule X annual summary of share capital and list of shareholders/directors is filed within 21 days of AGM; the official Schedule X form identifies itself as made under section 36.
- **Known risk:** Keep the statutory duty (s.36/Schedule X) separate from RJSC procedural filing mechanics. Validate the precise deadline wording and applicable company class against the Act, form and current official procedure. Do not cite s.190 for this 21-day interval.
- **Facts required by current workpack:** annual_return_filed, last_agm_date, unfiled_returns_count.
- **Candidate evidence roles:** RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK, AGM_NOTICE_MINUTES_ATTENDANCE_REGISTER_AND_ARTICLES.
- **Official source starting point:** https://bdlaws.minlaw.gov.bd/act-print-788.html
- **Additional source starting points:** https://ebrs.roc.gov.bd/public/faqs; https://roc.gov.bd/sites/default/files/files/roc.portal.gov.bd/forms/6ad39f2f_1cd0_4910_acce_7f477f3def68/RJSC_Schedule%20X.pdf
- **Current gate state:** applicability `APPLICABILITY_MODEL_MISSING`; operative interval `UNRESOLVED_RULE_SPECIFIC_INTERVAL`; legal review `REVIEW_REQUIRED`; score eligible `false`.

### 8. AUD-001 — First Auditor Not Appointed Within One Calendar Month

- **Candidate basis:** Section 210(6), Companies Act 1994 (Bangladesh); candidate provision(s): 210(6).
- **Research question:** NLC workpack maps first auditor appointment within one calendar month to section 210(6); verify the complete subsection, exceptions, company class and interaction with auditor consent and notification duties before scoring.
- **Known risk:** Do not confuse the company's appointment deadline with the separate notification and auditor response periods in section 210(1)/(2). Candidate mapping is not a confirmed legal conclusion.
- **Facts required by current workpack:** first_auditor_appointed, incorporation_date.
- **Candidate evidence roles:** RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED, RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK, FIRST_AUDITOR_BOARD_RESOLUTION_AND_AUDITOR_WRITTEN_CONSENT.
- **Official source starting point:** https://bdlaws.minlaw.gov.bd/act-788/section-33854.html?lang=en
- **Additional source starting points:** https://ebrs.roc.gov.bd/public/faqs
- **Current gate state:** applicability `APPLICABILITY_MODEL_MISSING`; operative interval `UNRESOLVED_RULE_SPECIFIC_INTERVAL`; legal review `REVIEW_REQUIRED`; score eligible `false`.

### 9. BOD-001 — Board Meeting Not Held Within Quarter

- **Candidate basis:** Section 96, Companies Act 1994 (Bangladesh); candidate provision(s): 96.
- **Research question:** Section 96 states that every company's board shall meet at least once every three months and at least four times in each year.
- **Known risk:** The engine label 'not held within quarter' is only a shorthand. The legal test must preserve both statutory frequency requirements and clarify whether the annual four-meeting requirement is independently tested. Evidence requires a complete meeting-history window, not merely one last-meeting date.
- **Facts required by current workpack:** is_active, last_board_meeting_date.
- **Candidate evidence roles:** BOARD_MEETING_HISTORY, BOARD_MEETING_MINUTES, INCOMPLETE_BOARD_MEETING_HISTORY, OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER, UNDERLYING_EVENT_RECORD_AND_TIMESTAMP.
- **Official source starting point:** https://bdlaws.minlaw.gov.bd/act-788/act-part-print-355.html

- **Current gate state:** applicability `MODEL_CANDIDATE_NOT_LEGAL_APPROVAL`; operative interval `UNRESOLVED_RULE_SPECIFIC_INTERVAL`; legal review `REVIEW_REQUIRED`; score eligible `false`.

### 10. OFF-001 — Change of Registered Office Not Filed Within 28 Days

- **Candidate basis:** Section 77, Companies Act 1994 (Bangladesh); candidate provision(s): 77.
- **Research question:** NLC maps a 28-day filing duty to section 77. The precise subsection, triggering event, form, notice recipient and any procedural requirements must be checked against the full section and current RJSC instructions.
- **Known risk:** Section 77(1) concerns the registered office; the 28-day change-notice proposition must be anchored to the exact operative subsection, not the general office-maintenance clause. Treat as a deliberately high-risk mapping until independently verified.
- **Facts required by current workpack:** registered_office_changed, registered_office_change_date, form_vi_filed.
- **Candidate evidence roles:** FORM_VI, RJSC_FILING_ACK, OFFICE_CHANGE_NOT_FILED, RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK.
- **Official source starting point:** https://bdlaws.minlaw.gov.bd/act-788/act-part-print-355.html

- **Current gate state:** applicability `MODEL_CANDIDATE_NOT_LEGAL_APPROVAL`; operative interval `UNRESOLVED_RULE_SPECIFIC_INTERVAL`; legal review `REVIEW_REQUIRED`; score eligible `false`.

### 11. CAP-002 — Charge Not Registered With RJSC Within 21 Days

- **Candidate basis:** Section 159(1), Companies Act 1994 (Bangladesh); candidate provision(s): 159(1).
- **Research question:** Section 159(1) requires prescribed particulars and the charge instrument (or certified copy) to be filed for registration within 21 days for specified categories of mortgage/charge.
- **Known risk:** Not every charge is automatically within s.159(1). The rule must classify the charge against statutory categories (including exclusions/qualifications) before applying the 21-day period; court extension and overseas-property provisos need separate treatment.
- **Facts required by current workpack:** charge_created, charge_creation_date, creation_date_evidence_ref, registrability_evidence_ref, form_xviii_filing_evidence_ref, form_xviii_filed_date, registrar_extension_evidence_ref.
- **Candidate evidence roles:** FORM_XVIII, RJSC_FILING_ACK, CHARGE_NOT_REGISTERED, CHARGE_INSTRUMENT_REGISTER_AND_RJSC_FORM_XVIII, RJSC_CERTIFIED_EXTRACT_OR_FILING_ACK, RULE_SPECIFIC_PRIMARY_EVIDENCE_REQUIRED, COURT_ORDER_EXTENDING_CHARGE_REGISTRATION_PERIOD.
- **Official source starting point:** https://bdlaws.minlaw.gov.bd/act-788/section-33506.html?lang=en

- **Current gate state:** applicability `MODEL_CANDIDATE_NOT_LEGAL_APPROVAL`; operative interval `UNRESOLVED_RULE_SPECIFIC_INTERVAL`; legal review `REVIEW_REQUIRED`; score eligible `false`.

### 12. REG-001 — Statutory Registers Incomplete

- **Candidate basis:** Section 34, Companies Act 1994 (Bangladesh); candidate provision(s): 34.
- **Research question:** Section 34(1) requires a company to keep a register of members with prescribed particulars. Other statutory registers arise under different provisions and should not be collapsed into this single anchor.
- **Known risk:** The product label 'Statutory Registers Incomplete' is broader than the candidate section 34 duty. Restrict the initial case to the register of members and its prescribed contents; do not infer absence from a missing upload.
- **Facts required by current workpack:** is_active, maintained_registers.
- **Candidate evidence roles:** REGISTER_ENTRY, REGISTER_MISSING, OFFICIAL_AUTHORITY_RECORD_OR_COMPANY_STATUTORY_REGISTER, COMPANY_STATUTORY_REGISTER_OR_BOOK.
- **Official source starting point:** https://bdlaws.minlaw.gov.bd/act-print-788.html

- **Current gate state:** applicability `MODEL_CANDIDATE_NOT_LEGAL_APPROVAL`; operative interval `UNRESOLVED_RULE_SPECIFIC_INTERVAL`; legal review `REVIEW_REQUIRED`; score eligible `false`.


## 5. Cross-case source integrity finding

All 12 selected rule rows currently use the case-matrix source alias `SRC-618b6f0bce839c6c`; the source-version ledger uses canonical ID `BD_COMPANIES_ACT_1994_CONSOLIDATED`. The explicit row-level join is provided in `BD_12_CASE_SOURCE_ID_CROSSWALK_v1.csv`. Consumers should join case rows to the crosswalk by `case_id`, then join `canonical_source_version_ledger_id` to the source-version ledger by `source_id`. This resolves the identifier join, not the underlying source-authentication or amendment-history gaps. The case-matrix hash `6a15465aa07f84bea0097f5bf1a3c894e51cb9543293f36fced25c8e63745c89` remains one of three competing recorded hashes for the consolidated Companies Act capture; exact-byte reconciliation remains open.

This means:
- the hash identifies the captured byte artifact;
- it does not authenticate the government publisher, Gazette instrument, completeness or current legal effect;
- it does not prove that each exact provision excerpt was independently captured or that the rule-to-section mapping is correct;
- it does not establish the full amendment history or rule-specific operative interval.

The matrix intentionally repeats the source ID and hash for auditability but does not label the source legally verified.

## 6. Source verification priorities

1. Capture and preserve the complete official Companies Act text and section-level excerpts with retrieval timestamp, final URL, content type, byte count and SHA-256.
2. Obtain the original Gazette copy of SRO 321-Law/1994 and resolve the publication-date discrepancy recorded in the repository; confirm commencement separately from enactment/publication.
3. For s.85, preserve the original DPP Gazette for Act 24/2020 and verify the amendment's exact commencement and textual substitution. Do not confuse Act 7/2020's separate s.85 amendment with the 21-day notice change.
4. For s.36/Schedule X, preserve the Act text, official Schedule X form and current RJSC procedure/FAQ as distinct source classes.
5. For ss.181, 183, 190, 210, 96, 77, 159 and 34, obtain provision-level excerpts and search the amendment/corrigendum/commencement history, recording both positive findings and bounded negative searches.
6. Obtain applicable company Articles and certified RJSC company records for each case where they determine applicability or factual status.

## 7. Evidence protocol

For every fact predicate, record:
- fact key and proposition;
- company and event identifier;
- source document ID and evidence type;
- issuer/custodian identity and authority;
- original/certified/copy status;
- signature/seal or digital-verification result where applicable;
- creation, issue, service, receipt and retrieval dates separately;
- chain of custody and hash;
- completeness and expected-document universe;
- contradictory records and missing evidence;
- reviewer and disposition.

**Negative evidence rule:** a missing upload or missing record in an incomplete search is not proof that an event did not occur or a document does not exist. A negative finding requires a defined record universe, an authenticated custodian/search, search scope, date and result.

## 8. Important corrections and controls

- **s.183 versus s.190:** presentation of financial statements at AGM and filing with Registrar are distinct obligations. Do not cite s.183 for the s.190 filing deadline.
- **s.36/Schedule X versus s.190:** annual return filing within 21 days is a different filing stream from accounts filing within 30 days.
- **s.85 historical version:** the 21-day notice text is not the correct version for all historical cases. Act 24/2020 amended s.85(1)(a) from 14 to 21 days with immediate effect on 26-Nov-2020.
- **s.159 scope:** the 21-day charge-registration requirement applies to statutory categories, not every instrument labelled a charge.
- **s.34 scope:** section 34 is the register of members. A broad "all statutory registers" rule needs separate anchors and evidence for each register.
- **s.181 scope:** proper books, location, branch-office handling and 12-year retention are separate components.
- **s.96 scope:** the statutory wording contains both at-least-once-every-three-months and at-least-four-times-per-year requirements.
- **s.77 scope:** the exact subsection for the 28-day change-notice proposition must be confirmed; do not rely on s.77(1)'s registered-office requirement alone.

## 9. Gold-standard status

At this stage, **0 of 12 cases are approved gold-standard cases**. This is consistent with the repository's current state: 0/85 qualified legal approvals and 0/85 final rule-specific operative intervals.

A case may enter the scored benchmark only after:
1. primary source authentication and exact text capture;
2. commencement and complete relevant amendment history;
3. event-date-specific operative version;
4. legal applicability, dependencies, exceptions and conflicts;
5. independent legal adjudication;
6. fact/evidence adjudication and negative-evidence protocol;
7. two-reviewer agreement or documented adjudication of disagreement.

If any of these cannot be completed, retain the case as `UNRESOLVED_NOT_IN_GOLD_SET`.

## 10. Official source starting points

- Companies Act 1994, BDLaws: https://bdlaws.minlaw.gov.bd/act-print-788.html
- Companies Act 1994, section 181: https://bdlaws.minlaw.gov.bd/act-788/section-33570.html?lang=en
- Companies Act 1994, section 183: https://bdlaws.minlaw.gov.bd/act-print-788/section-print-33572.html
- Companies Act 1994, section 190: https://bdlaws.minlaw.gov.bd/act-788/section-33579.html?lang=en
- Companies Act 1994, section 159: https://bdlaws.minlaw.gov.bd/act-788/section-33506.html?lang=en
- Companies Act 1994, section 210: https://bdlaws.minlaw.gov.bd/act-788/section-33854.html?lang=en
- Companies (Second Amendment) Act 2020, DPP Gazette index: https://www.dpp.gov.bd/bgpress/index.php/document/get_extraordinary/37932
- Companies (Second Amendment) Act 2020, BDLaws: https://bdlaws.minlaw.gov.bd/act-print-1353.html
- RJSC e-services FAQs: https://ebrs.roc.gov.bd/public/faqs
- Official Schedule X form: https://roc.gov.bd/sites/default/files/files/roc.portal.gov.bd/forms/6ad39f2f_1cd0_4910_acce_7f477f3def68/RJSC_Schedule%20X.pdf

---
**Document control:** Candidate research material only. Re-fetch all source records and verify current law before legal reliance, empirical scoring or publication.


## 8. Errata and legal-scope update — 15 December 2026

This section supersedes any earlier statement in this casebook that is inconsistent with the following corrections. The casebook remains a candidate case-selection document, not legal approval.

### 8.1 Entity scope

For this pilot, select **ordinary private limited companies only**. Exclude One Person Companies (OPCs) unless a separate OPC case pathway is expressly designed and adjudicated. Record documentary proof of company type for each case. Act 24/2020 introduced OPC-specific provisions: s.392চ provides an OPC directors' meeting rule of at least one meeting in each half-year; s.392ট applies ss.159–175 to OPCs with necessary adaptations. Do not apply ordinary-company s.96 or s.159 logic to an OPC without resolving these special provisions.

### 8.2 AGM-001 and AGM-002 — corrected s.81 rule

- First AGM: may be held within 18 months of incorporation; if held within that period, no other AGM is required in the incorporation year or the following year.
- Subsequent AGMs: one in each English calendar year and no more than 15 months between successive AGMs.
- Registrar extension: for a subsequent AGM, application must be made within 30 days after the prescribed date; the extension is limited to the earlier of 90 days or 31 December of the relevant calendar year. The first-AGM case is excluded from this extension route.

The earlier text describing the first-AGM period as merely a “repository seed claim” is superseded. These are the current BDLaws consolidated-text provisions; event-date historical versions and any actual Registrar order still require verification.

### 8.3 AGM-003 — corrected amendment chain

- Act 7/2020 s.8 removes seal-related wording in Companies Act s.85(2)(ch); it is not the source of the 21-day notice period.
- Act 24/2020 s.5(a) substitutes 21 days for 14 days in s.85(1)(a), effective immediately on 26-Nov-2020 under s.1(2).
- Act 24/2020 s.5(b)-(c) also changes s.85(1)(b) and adds provisions concerning special business at extraordinary general meetings, supporting-document inspection and shareholder agenda proposals.

The 21-day notice boundary is therefore 26-Nov-2020, not an unresolved commencement date.

### 8.4 ACC-001 — corrected s.183 scope

The earlier summary is incomplete if it tests only whether accounts were presented. The case must account for:
- s.183(1): presentation of accounts at each AGM;
- s.183(2): first-AGM and subsequent-AGM accounting periods; ordinarily nine months before the AGM, or twelve months where the company has business/interests outside Bangladesh; Registrar extension up to three months on timely application;
- s.183(3)-(5): audit/report and director responsibilities; and
- s.183(6): accounts, auditor's report and directors' report open for inspection at the registered office for at least 14 days before the general meeting.

The factual bundle must capture financial year-end, accounting period, overseas business/interests, any Registrar extension, signed accounts, auditor's report, directors' report, inspection availability, AGM notice and minutes/presentation evidence. Section 183 presentation is distinct from section 190 filing.

### 8.5 AR-001 — corrected s.36 scope

Section 36 includes the first annual list within 18 months after incorporation, annual recurrence thereafter, prescribed member/share-transfer snapshot particulars, and completion of the list/summary within 21 days after the first or only general meeting of the year, with the prescribed extract and certification filed in the same period. Verify Schedule X version and company share-capital applicability. Do not anchor the 21-day return deadline to s.190.

### 8.6 ACC-002 — PIE qualification

FRA 2015 s.62(b) inserts Companies Act s.190(1A) for a company established as a public-interest entity under FRA s.2(8). The overlay requires the relevant FRC standards under FRA s.40. Prove PIE status and temporal applicability for the tested company; do not apply it to every private limited company.

### 8.7 Source and benchmark status

The targeted amendment search has inspected the full Gazette PDFs for Act 7/2020 and Act 24/2020 and the FRA 2015 Act. It has not completed a year-bounded Gazette search for every pilot provision from 1994 to each relevant event date. For provisions where no direct amendment appeared in those three instruments, record “no direct amendment identified in instruments reviewed” rather than “never amended.”

No independent counsel gold labels are frozen. No real company evidence corpus has been acquired. Synthetic fixtures remain test-only. B0/B1/P1/C1 remains NOT EXECUTED.
