# NLC Five-Rule Source and Evidence Dossiers
**Research date:** 2026-12-15  
**Repository:** `nazmulbijoy9105-coder/nlc_platform`  
**Research branch:** `research/nlc-accountability-core-20261215`  
**Source-capture workflow:** [run 48777592727](https://github.com/nazmulbijoy9105-coder/nlc_platform/actions/runs/48777592727)  
**Artifact:** `85-rule-source-capture-869218b8e4ed2e68214e97028236f01d58c9b6ed` (artifact ID `16519203795`)  
**Artifact download:** [GitHub Actions artifact endpoint](https://api.github.com/repos/nazmulbijoy9105-coder/nlc_platform/actions/artifacts/16519203795/zip)

> **Status:** Research working paper, not a legal opinion, counsel approval, authenticated Gazette collection, or production release authorization. The 11 December source archive was downloaded and unpacked in this research session. Hash checks of its selected source files establish byte integrity against that archive manifest only. The later repository hash register dated 14 December reports 84/85 rule-to-source hash mappings and a refreshed Companies Act capture; that is a separate, later snapshot. Neither hash snapshot establishes issuer authenticity, legal effect, amendment completeness, legal correctness, or factual proof.

## 1. Executive findings

The five dossiers were selected to test distinct legal-accountability transitions: a statutory deadline (AGM-001), a notice/exception rule with a material amendment (AGM-003), a recurring return with a non-obvious statutory trigger (AR-001), an event-based presentation obligation (ACC-001), and a filing deadline with an alternative trigger and an additional public-interest-entity condition (ACC-002).

The 11 December archive contains 52 entries. Its acquisition manifest reports 85 canonical rules, 54 unique source URLs, 48 captured URLs, 6 failed or rejected URLs, and 3 rules with missing source URL candidates. Its own `hash_application_report.json` records primary-source hashes for **82/85** rules (FX-001, INC-006 and TR-002 missing in that snapshot). The later dedicated repository hash register dated 14 December records **84/85** rule-to-source SHA-256 mappings across 10 unique primary-source artifacts, with INC-006 the sole missing rule. The 14 December register records a refreshed Companies Act 1994 capture at `capture/companies_act_1994/act-print-788.html`, SHA-256 `6a15465aa07f84bea0097f5bf1a3c894e51cb9543293f36fced25c8e63745c89`. These are different snapshots and must not be conflated.

For each selected rule, the relevant captured source bytes were checked against the SHA-256 values in the acquisition manifest. The selected rules have captured source hashes, but the consolidated register still marks them unresolved, the source status as bytes captured but not legally authenticated, and the operative interval as unresolved. The workpack records `legal_review: REVIEW_REQUIRED`, `product_decision: NOT_REVIEWED`, and `score_eligible: false` for all five.

### Research-critical repository findings

1. **AGM-003 has a time-version problem.** Companies (Second Amendment) Act 2020 (Act No. 24 of 2020), section 5(1)(a), substituted “twenty-one” for “fourteen” in Companies Act section 85(1)(a), effective immediately on 26 November 2020. The engine currently uses a static 21-day constant. Historical AGM notice events before the amendment must not automatically be tested against the 21-day rule.
2. **AR-001’s statutory trigger is not safely reducible to “21 days after the last AGM.”** Companies Act section 36(3) ties completion of the annual list and summary to 21 days after the first general meeting of the year or the only general meeting of the year. Section 36(1) separately requires a share-capital company to prepare its first list within 18 months of incorporation and thereafter at least annually. The current engine’s `last_agm_date + 21 days` calculation does not encode these distinctions.
3. **ACC-002 has two statutory trigger paths.** Section 190(1) uses 30 days after presentation at the AGM; where no AGM is held in a year, it uses 30 days after the latest date on or before which the AGM ought to have been held under the Act. The seed trigger’s `days_since_agm > 30` is incomplete for the no-AGM branch. The current engine deliberately emits review-only status and does not calculate a final Section 190 deadline from an unauthenticated profile Boolean.
4. **AGM-003’s exception is an electorate-wide consent condition.** A boolean saying consent was obtained is not enough unless the evidence proves written consent by every member entitled to attend and vote. Notice dispatch/service, the relevant member list, voting entitlement, and the date of the event must be independently established.
5. **ACC-001 is not the same obligation as ACC-002.** Section 183 concerns presentation of the balance sheet and profit-and-loss (or income-and-expenditure) account at the AGM, with additional audit/reporting requirements in subsection (3). Section 190 concerns copies being filed with the Registrar. The two findings require separate factual evidence and must not share a single generic “accounts missing” predicate.

## 2. Archive and integrity audit

### 2.1 Archive structure

The downloaded ZIP was 21,586,094 bytes. It expands to 34,713,825 bytes across 52 entries, including:
- `acquisition_manifest.json`;
- captured HTML, PDF and binary source artifacts;
- `85_rule_consolidated_authority_register_v1.json`;
- `85_rule_operating_interval_register_v1.json`;
- `85_rule_source_and_evidence_workpack_v1.json`;
- `hash_application_report.json`.

The archive was unpacked to a working research directory and the five rule families’ source records were matched to their `artifact_path` entries. SHA-256 was recomputed over the extracted bytes and compared to the manifest’s recorded `sha256`. The selected artifacts listed below matched.

### 2.2 Coverage counts — keep denominators separate

| Measure | Archive/register value | What it means |
|---|---:|---|
| Canonical rules | 85 | Rule IDs in the catalogue |
| Unique recorded source URLs | 54 | Distinct candidate URLs in acquisition manifest |
| Captured source URLs | 48 | URL captures marked successful |
| Failed/rejected URLs | 6 | Candidate URLs not captured successfully |
| 11-Dec archive hash-application report | 82/85 | Archive snapshot; FX-001, INC-006 and TR-002 missing in that snapshot |
| 14-Dec dedicated source-hash register | 84/85 | Later repository snapshot; 10 unique primary-source byte artifacts; INC-006 missing |
| Candidate exact provision mappings in the consolidated authority register | 78/85 | Candidate provision mappings, not confirmed anchors |
| Independently authenticated issuers | 0 | No independent issuer authentication recorded |
| Complete fact-to-evidence mappings | 0 | No rule has a complete, verified fact-to-evidence chain |
| Approved legal rules | 0 | No rule has qualified legal approval |
| Resolved operative intervals | 0 | No rule-specific interval is marked resolved |

**Do not conflate source-hash coverage with legal mapping coverage.** The current 14-Dec source-hash register reports 84/85 rule-to-source byte mappings. Separately, the 15-Dec consolidated authority register reconciles the workpack’s exact candidate-provision count to 78/85; the earlier 84/85 provision-mapping claim is not reproducible. Hash coverage and exact legal-anchor mapping are different metrics.

## 3. Dossier A — AGM-001: First AGM Default

### A.1 Rule identity and legal proposition

- **Repository rule ID:** `AGM-001`
- **Name:** First AGM Default
- **Candidate anchor:** Companies Act 1994, section 81(1), first proviso.
- **Proposition recorded in code/workpack:** First AGM must be held within 18 months from incorporation; use calendar-month arithmetic, not a fixed-day approximation.
- **Primary statutory text:** [BDLaws section 81](https://bdlaws.minlaw.gov.bd/act-788/act-part-print-355.html).
- **Commencement:** Companies Act 1994 section 1(2), read with SRO No. 321-Law/1994; BDLaws states commencement on 1 December 1994. The register preserves a publication-date discrepancy: the index/footnote says 10 November 1994 while the original Gazette page is recorded as 14 November 1994.

Section 81(1) contains more than the first-AGM period. It also requires an AGM in each Gregorian calendar year and ordinarily no more than 15 months between consecutive AGMs. The first-AGM proviso allows the first AGM within 18 months of incorporation and, if held within that period, removes the need for another AGM in the incorporation year or following year. A separate extension proviso is expressly framed for AGMs other than the first AGM. Do not apply the ordinary subsequent-AGM extension to the first AGM without a distinct legal basis.

### A.2 Captured sources and integrity

| Source | Role | SHA-256 | Result |
|---|---|---|---|
| `SRC-618b6f0bce839c6c.html` — Companies Act 1994 consolidated BDLaws text | Primary-instrument text capture | `c383e1154a5a1e5bc2cce000116068b6ea58f151f9c1ff44eb0c3d65d300de3f` | Extracted bytes match manifest |
| `BD_DPP_SRO_321_LAW_1994.pdf` — SRO 321-Law/1994 | Commencement instrument | `d6635802c5a1c18623cd3641d2e9905e81b4acdd57685ad1b56eeba3c3bc21ba` | Register says bytes captured; issuer/authenticity and date discrepancy remain open |

The SRO is a separate commencement instrument. A captured copy and hash do not resolve the conflicting Gazette/index publication dates or independently authenticate the issuer. The operative commencement date is recorded as 1 December 1994, but the rule-specific operative interval remains unresolved.

### A.3 Applicability and exception facts

The statute uses “every company”; the product’s current RJSC scope is narrower and should not be confused with the statute’s general legal scope. The backend applicability registry declares `ALL` company types and `is_active` as the condition. The workpack itself has no adjudicated company-type candidates and marks applicability as a model candidate, not legal approval.

Minimum factual package:
- authenticated incorporation date / RJSC certificate or certified extract;
- complete AGM history and evidence of the search scope;
- whether any first AGM has occurred, its date, and whether it was adjourned or later corrected;
- any court order or other legally relevant order affecting the AGM obligation;
- operative Articles only where they affect the relevant event or interpretation.

The first-AGM deadline must be calculated by calendar-month arithmetic. The engine helper `_add_months` clamps to the last valid day of the target month. That is an implementation choice requiring documented legal approval for edge cases (e.g., incorporation on the 29th, 30th or 31st); it is not made legally authoritative by a unit test.

### A.4 Backend trace

Relevant code locations on the research branch:
- `canonical_architecture/statutory_rules.py`: legacy rule entry remains `UNVERIFIED CANDIDATE`, `ProvisionStatus.RECONCILE`, zero score impact.
- `canonical_architecture/applicability_model.py`: `AGM-001` declared for `ALL`, condition `is_active`; descriptive note says first AGM within 18 months.
- `canonical_architecture/evidence_model.py`: candidate evidence uses AGM minutes and RJSC filing acknowledgement, but the negative evidence type is a missing filing acknowledgement; that is not, by itself, proof that no AGM occurred.
- `app/rule_engine/engine.py`: AGM history is gated by `_agm_history_is_verified` (evidence reference, verifier and timestamp); where history is verified and AGM count is zero, the engine computes an 18-calendar-month deadline and emits a finding only after the deadline.

### A.5 Accountability gaps and tests

1. Distinguish “no AGM event occurred” from “no AGM record was found in the current NLC profile.”
2. Require a sufficiently complete AGM-history source and explicit search scope before treating absence as verified.
3. Test calendar-month end-of-month cases and historical first-AGM lateness.
4. Confirm that the engine detects a first AGM held late, rather than clearing the first-AGM obligation merely because `agm_count > 0`.
5. Preserve the no-second-AGM consequence in the incorporation year/following year when first AGM is held within 18 months.
6. Do not infer legal compliance or default from an empty document upload area.

**Provisional disposition:** `UNRESOLVED`; source bytes hash-verified; commencement date located but publication-date discrepancy open; no rule-specific operative interval; not score-eligible.

## 4. Dossier B — AGM-003: AGM Notice Defective — Insufficient Days

### B.1 Rule identity and legal proposition

- **Repository rule ID:** `AGM-003`
- **Candidate anchor:** Companies Act 1994, section 85(1)(a).
- **Current rule:** at least 21 days’ written notice for an AGM, subject to the statutory short-notice consent proviso.
- **Short-notice exception:** for an AGM, shorter notice is permitted where all members entitled to attend and vote at the meeting consent in writing.
- **Primary statutory text:** [BDLaws Companies Act, section 85](https://bdlaws.minlaw.gov.bd/act-print-788.html) and [section 85 within the management/administration part](https://bdlaws.minlaw.gov.bd/act-788/act-part-print-355.html).

### B.2 Amendment chronology — essential for temporal correctness

The repository’s source workpack records two 2020 amendment candidates:

1. **Companies (Amendment) Act, 2020 (Act No. 7 of 2020).** Its section 8 amended section 85(2)(f) by removing wording about the company seal. It did **not** change the AGM notice period in section 85(1)(a). Its section 1(2) says the Act came into force immediately on publication, recorded as 25 February 2020.
2. **Companies (Second Amendment) Act, 2020 (Act No. 24 of 2020).** Section 5(1)(a) substituted “twenty-one” for “fourteen” in section 85(1)(a), effective immediately on publication, recorded as 26 November 2020. This is the material change for AGM-003.

Consequently, a historical event before 26 November 2020 must not automatically be evaluated using 21 days. The prior 14-day text and the amendment’s commencement must be selected by the meeting’s legally relevant date. The current engine’s `AGM_NOTICE_MINIMUM_DAYS = 21` is a static constant; no event-date version selection is visible in the inspected path. This is a material temporal-reasoning test, not a cosmetic metadata issue.

### B.3 Captured sources and integrity

| Source | Role | SHA-256 | Result |
|---|---|---|---|
| Companies Act consolidated HTML `SRC-618b6f0bce839c6c.html` | Primary statute | `c383e1154a5a1e5bc2cce000116068b6ea58f151f9c1ff44eb0c3d65d300de3f` | Match |
| Act 7/2020 HTML | Amendment candidate | `70079cd19004b88d0c86657f9d7e03c439fe31e78c38cbb8ff12f3d6d6538083` | Match |
| Act 7/2020 PDF | Amendment Gazette capture | `e77a7a1d045cdb7d8d234aa0be7acf70055181b8e666c709d808462c8f60dfb5` | Match |
| Act 24/2020 HTML | Material amendment candidate | `563499475f181b5b9ad68364b43280495f545d423bf7d2d2affd71098192802a` | Match |
| Act 24/2020 PDF | Material amendment Gazette capture | `66634fe8f2d520585f39e89a87346898fc2e39daaa4f5cb38343582e37cb5d13` | Match |

These hashes establish captured-byte integrity only. The source register still records issuer authentication and rule-specific legal review as incomplete.

### B.4 Facts and evidence required

Minimum fact chain:
- meeting classification (AGM, not another general meeting);
- meeting date;
- date and method of notice dispatch/service, not merely a manually entered “sent” date;
- versioned register of members and identification of every member entitled to attend and vote at that AGM;
- written consent from every such member if notice was shorter than the applicable statutory minimum;
- proof of consent authenticity, date and link to the specific meeting;
- any relevant Articles, adjournment, re-convening or other event that changes the notice analysis.

A bare `short_notice_consent_obtained = true` cannot establish the exception unless the consent evidence proves the complete statutory electorate. A missing upload is not proof that no consent exists.

### B.5 Backend trace

- `canonical_architecture/applicability_model.py` describes “21 clear days” and says shorter notice is valid if all members agree in writing. “Clear days” should not be treated as a settled statutory interpretation unless counsel establishes the counting convention; the statutory wording in the Bangla text is “not less than twenty-one days’ written notice.”
- `canonical_architecture/evidence_model.py` maps AGM minutes and notice-sent proof as positive evidence, and `NOTICE_DEFECTIVE` as negative evidence; it identifies section 85 broadly.
- `app/rule_engine/engine.py` calculates `notice_days = (agm_scheduled_date - notice_sent_date).days`; when below the configured minimum, it withholds a violation if consent is not verified, and emits an AGM-003 finding only when consent is verified and `short_notice_consent_obtained is False`.

### B.6 Accountability gaps and tests

1. Introduce effective-date-aware selection: 14 days before the 2020 amendment’s effective date; 21 days from 26 November 2020, subject to verification of the authoritative Gazette date and legal counting rule.
2. Replace an unqualified “clear days” assertion with a counsel-adjudicated day-counting rule.
3. Test all-member consent against a versioned member/entitlement set, not a boolean alone.
4. Distinguish dispatch, deemed service, actual receipt and legally effective notice under the applicable notice-service method.
5. Test missing/partial member records, disputed entitlement, contradictory consents and late/unsigned consent.
6. Verify that no Yellow finding or deduction can issue when the exception’s electorate-wide consent status is unresolved.

**Provisional disposition:** `UNRESOLVED`; amendment source bytes hash-verified; 21-day rule is a current candidate only; historical interval selection and consent evidence remain unapproved.

## 5. Dossier C — AR-001: Annual Return Default — Single Year

### C.1 Rule identity and legal proposition

- **Repository rule ID:** `AR-001`
- **Candidate anchor:** Companies Act 1994, section 36, read with Schedule X.
- **Primary statutory text:** [BDLaws section 36 in the Companies Act share-capital part](https://bdlaws.minlaw.gov.bd/act-788/act-part-print-354.html), lines 102–226 in the opened official text.
- **Statutory scope:** section 36(1) applies to every company having share capital. It requires the prescribed list of members and summary to be prepared within 18 months of incorporation and thereafter at least once every year.
- **Timing:** section 36(3) requires the list and summary to be completed within 21 days after the first general meeting of the year or the only general meeting of the year, followed by filing the required copy/certificate with the Registrar within the same period.

The engine’s description “21 days of AGM” is a useful shorthand only where the AGM is in fact the first general meeting of the year or the only general meeting. The statutory trigger should be represented from the actual text, not assumed from the common corporate calendar.

### C.2 Captured sources and integrity

- Companies Act consolidated HTML: `SRC-618b6f0bce839c6c.html`, SHA-256 `c383e1154a5a1e5bc2cce000116068b6ea58f151f9c1ff44eb0c3d65d300de3f`; extracted bytes match the acquisition manifest.
- The acquisition manifest associates this captured Act text with AR-001. No amendment event is currently recorded in the rule’s workpack, but amendment completeness remains `OPEN_NOT_EXHAUSTIVE`. Absence of a recorded amendment event is not proof that the full legal history has been checked.

### C.3 Applicability and required facts

The statute’s wording is share-capital companies, not an unrestricted “all entities” category. NLC’s private-limited RJSC product population may ordinarily have share capital, but the legal predicate still needs to be encoded and evidenced rather than assumed from a broad product label.

Minimum facts:
- incorporation date and share-capital status;
- first general meeting and all general meetings in the relevant calendar year, including whether one or more occurred before the AGM;
- meeting date, member list and summary as at the legally relevant date;
- whether the list was prepared and completed;
- date and status of filing with RJSC;
- required signature/certification and supporting Schedule X data;
- prior annual return date and the first-return 18-month requirement.

### C.4 Backend trace and identified mismatch

- `canonical_architecture/statutory_rules.py` stores AR-001 as `ProvisionStatus.RECONCILE`, `UNVERIFIED CANDIDATE`, `NOT_EVALUATED`, zero score impact.
- `canonical_architecture/applicability_model.py` currently assigns `ALL_ACTIVE_COMPANIES` and a dormant/strike-off exception. The legal section’s express share-capital scope and the product exception require reconciliation.
- `canonical_architecture/evidence_model.py` uses RJSC filing acknowledgement/certified extract and AGM history as candidate evidence.
- `app/rule_engine/engine.py` sets `deadline = c.last_agm_date + timedelta(days=21)`. It requires filing-status verification, evidence reference, verifier and timestamp before emitting a default or late-filing finding. This is safer than treating an absent upload as proof, but the trigger calculation remains narrower than the text of section 36.

### C.5 Accountability gaps and tests

1. Encode section 36(1)’s first-list deadline: within 18 months of incorporation.
2. Encode the annual recurrence (“at least once every year”) independently from the 21-day filing window.
3. Use the first general meeting of the year or the only general meeting of the year as the event trigger under section 36(3); do not always substitute `last_agm_date`.
4. Add a test where an EGM precedes the AGM in the same year.
5. Add a test for no meeting held, and determine from the text and counsel review what event/trigger applies; do not silently borrow section 190’s fallback.
6. Distinguish preparing/completing the list from filing the certified copy with RJSC.
7. Define a complete RJSC search/certified extract protocol before asserting non-filing. No acknowledgement in a customer upload folder is not proof of non-filing.
8. Confirm the annual list’s exact contents, signatories and private-company certificate under section 36(4), and the applicable Schedule X form/version.

**Provisional disposition:** `UNRESOLVED`; statute bytes hash-verified; legal trigger, share-capital scope, first-return rule and filing evidence remain unapproved.

## 6. Dossier D — ACC-001: Financial Statements Not Presented at AGM

### D.1 Rule identity and legal proposition

- **Repository rule ID:** `ACC-001`
- **Candidate anchor:** Companies Act 1994, section 183.
- **Primary statutory text:** [BDLaws section 183](https://bdlaws.minlaw.gov.bd/act-788/section-33572.html?lang=bn).
- **Core obligation:** at every AGM held under section 81, the board must lay before the company a balance sheet and profit-and-loss account, or (for a non-profit company) an income-and-expenditure account, prepared for the period described in section 183(2).
- **Additional subsection (3) obligations:** the balance sheet and relevant account must be audited under the Act; the auditor’s report must be annexed or referred to; the report must be read at the general meeting and be open to member inspection.

The current rule title and binary fact (`financial_statements_presented`) capture only part of the statutory structure. A future matrix should not collapse presentation, audit, attachment/reference of the auditor’s report, reading of the report, and member inspection into one undifferentiated “accounts presented” flag.

### D.2 Captured sources and integrity

- Companies Act consolidated HTML: `SRC-618b6f0bce839c6c.html`, SHA-256 `c383e1154a5a1e5bc2cce000116068b6ea58f151f9c1ff44eb0c3d65d300de3f`; extracted bytes match the manifest.
- The workpack records section 183 as the candidate provision, but identity, amendment completeness and operative interval remain unresolved. No rule-specific amendment event is listed; that is not a completed amendment search.

### D.3 Facts and evidence required

Minimum evidence:
- authenticated AGM notice, minutes and attendance/member record establishing that the relevant AGM occurred;
- the exact financial period and version of the balance sheet and profit-and-loss/income-and-expenditure account;
- auditor identity/appointment and signed audit report;
- board approval/authorisation and evidence of what was actually laid before the meeting;
- minutes or other contemporaneous record confirming presentation and reading of the auditor’s report;
- any adjournment, correction, re-presentation or replacement financial statements.

A customer profile value `financial_statements_presented = false` is only an assertion. Missing audited accounts from NLC storage does not prove they were not presented at the AGM.

### D.4 Backend trace

- `canonical_architecture/statutory_rules.py` and seed catalogue preserve the section 183 candidate and zero-score/NOT_EVALUATED posture.
- `canonical_architecture/evidence_model.py` maps `AUDITED_ACCOUNTS` and `AGM_MINUTES` as positive evidence and `FINANCIAL_STATEMENTS_NOT_PRESENTED` as a candidate negative type.
- `app/rule_engine/engine.py` currently emits a NOT_EVALUATED review finding if the profile reports an AGM held and financial statements not presented. Its code comment explicitly notes that the profile has no authenticated AGM-minute or accounts-presentation verification fields; the engine asks for signed AGM minutes, audited statements and any corrected/adjourned meeting record.

### D.5 Accountability gaps and tests

1. Split section 183(1) presentation from subsection (3) audit/report/reading/inspection obligations, or document a justified aggregation.
2. Bind each document to company, AGM, accounting period, version and approval state.
3. Test an AGM held with financial statements presented but auditor report not read/attached.
4. Test an adjourned AGM and corrected or re-presented accounts.
5. Preserve contradictory minutes/accounts and require reviewer resolution.
6. Keep missing uploads as UNKNOWN, not violation.
7. Ensure ACC-001 never inherits ACC-002’s 30-day filing deadline.

**Provisional disposition:** `UNRESOLVED`; primary statute bytes hash-verified; evidence design is candidate only; not score-eligible.

## 7. Dossier E — ACC-002: Financial Statements Not Filed with Registrar

### E.1 Rule identity and legal proposition

- **Repository rule ID:** `ACC-002`
- **Candidate anchor:** Companies Act 1994, section 190(1), with subsection (1A) as a separate conditional requirement.
- **Primary statutory text:** [BDLaws section 190](https://bdlaws.minlaw.gov.bd/act-788/section-33579.html?lang=en).
- **Section 190(1) filing deadline:** three copies of the balance sheet and profit-and-loss/income-and-expenditure account, signed by the prescribed officer (or a director if no such office-holder exists), together with documents required by the Act, must be filed within 30 days:
  - from the date on which the balance sheet and account are presented at the AGM; or
  - if no AGM is held in a year, from the latest date on or before which the AGM ought to have been held under the Act.
- **Private-company treatment:** the section requires the balance sheet and profit-and-loss account to be filed separately.
- **Section 190(2):** where the balance sheet is not approved at the AGM or the AGM is not held, a statement explaining the non-approval/non-holding and reasons must accompany the filing.
- **Section 190(1A):** for a company established as a public interest entity under Financial Reporting Act 2015 section 2(8), financial statements cannot be filed unless the relevant FRC standards under section 40 are followed.

### E.2 Captured sources and integrity

| Source | Role | SHA-256 | Result |
|---|---|---|---|
| Companies Act consolidated HTML `SRC-618b6f0bce839c6c.html` | Primary statute | `c383e1154a5a1e5bc2cce000116068b6ea58f151f9c1ff44eb0c3d65d300de3f` | Match |
| Financial Reporting Act 2015 HTML `BD_ACT_16_2015_FINANCIAL_REPORTING.html` | Related amendment/instrument | `d35ed55a845836ce394fa5bf819ac52c1783f8776657d5adabb3d551b1d09346` | Match |
| Financial Reporting Act 2015 Gazette PDF | Original Gazette candidate | `4521930145d4d1af972f12bce4e16d7b9c92393ef1993578f3270c3940e66242` | Match |

The official section 190 footnote attributes subsection (1A) to section 62(b) of the Financial Reporting Act 2015. This additional rule branch must not be confused with the 30-day filing deadline in subsection (1). Whether a particular private company is a public interest entity is a separate legal classification question requiring the statutory definition and facts; do not assume either inclusion or exclusion from company type alone.

### E.3 Facts and evidence required

Minimum fact package:
- verified AGM date and proof that the financial statements were actually presented;
- if no AGM occurred, legally computed latest date on or before which it ought to have occurred, including any valid extension/order and relevant section 81 facts;
- exact financial statements and auditor-report version;
- company number, filing form/version, RJSC submission/receipt/acceptance/registration timestamps and any rejection/correction history;
- proof of the statutory signatory and three-copy/separate-private-company filing requirements where relevant;
- public-interest-entity classification and applicable FRC standards, if subsection (1A) is engaged.

An RJSC acknowledgement proves a particular filing event/status, not necessarily completeness or acceptance. Conversely, absence of an acknowledgement in NLC’s customer upload does not prove non-filing. A negative filing proposition requires a sufficiently complete, dated and authenticated RJSC registry search or certified extract.

### E.4 Backend trace

- `canonical_architecture/statutory_rules.py` preserves section 190 as an unverified candidate, NOT_EVALUATED and zero score.
- `canonical_architecture/evidence_model.py` maps audited accounts and RJSC filing acknowledgement as positive evidence and `BALANCE_SHEET_NOT_FILED` as a candidate negative type.
- `canonical_architecture/applicability_model.py` currently conditions ACC-002 on `agm_held` and describes filing within 30 days of AGM; this omits the no-AGM alternative trigger.
- `scripts/seed_rules.py` has a simplified seed trigger based on `financial_statements_filed == False` and `days_since_agm > 30`; this is a source-code claim, not legal approval.
- `app/rule_engine/engine.py` deliberately emits NOT_EVALUATED if the profile says statements were not filed, because there is no authenticated RJSC search/receipt provenance bound to the Boolean. The inspected code comment says the deadline should only be calculated from a legally established trigger. This is a sound withholding control, but the complete trigger and fact model remain unfinished.

### E.5 Accountability gaps and tests

1. Implement the alternative no-AGM trigger in section 190(1); do not use a null or stale AGM date as an implicit trigger.
2. Derive the latest lawful AGM date from section 81 and authenticated extensions/orders, not a manually entered profile field.
3. Separate “presented at AGM” from “AGM not held”; these invoke different trigger paths.
4. Keep the 30-day period anchored to presentation date when an AGM occurred.
5. Model section 190(1A) as a separate conditional legal requirement dependent on verified PIE status and the applicable FRC standard version.
6. Distinguish filing submission, receipt, acceptance, registration and rejection; a submitted-but-rejected package is not necessarily a completed filing.
7. Preserve the section 190(2) statement and reasons where AGM not held or balance sheet not approved.
8. Test private-company separate filing requirements and prescribed signatory.
9. Keep missing evidence as UNKNOWN; do not infer non-filing from absent customer uploads.

**Provisional disposition:** `UNRESOLVED`; primary and related instrument bytes hash-verified; 30-day trigger, PIE branch and company-specific applicability require legal review; not score-eligible.

## 8. Cross-rule evidence matrix

| Rule | Legal event / proposition | Minimum positive evidence | Minimum negative evidence | Key exception/unknown |
|---|---|---|---|---|
| AGM-001 | First AGM due within 18 calendar months | RJSC incorporation record; authenticated AGM history/minutes | Complete authenticated AGM-history search for the relevant period | Court order, event correction, uncertain AGM history |
| AGM-003 | Notice period applicable to AGM | Notice copy + proof of legally effective service; meeting date; versioned member list | Proof of notice date shorter than applicable period + verified absence of unanimous written consent | Pre/post-26 Nov 2020 rule version; incomplete electorate; consent disputed |
| AR-001 | Section 36 annual list and summary | Member register/list, Schedule X return, RJSC filing receipt/status | Authenticated RJSC search/certified extract for exact period and filing class | Share-capital scope; first 18-month return; first/only general meeting trigger |
| ACC-001 | Section 183 presentation at AGM | AGM minutes, exact financial statements, audit report and meeting record | Authenticated minutes and corroborating evidence establishing non-presentation | Adjournment/correction; separate audit/report duties |
| ACC-002 | Section 190 filing within 30 days | AGM presentation record + RJSC filing receipt/accepted record | Complete RJSC registry search/certified extract for exact company and period | No-AGM alternative deadline; s.190(1A) PIE/FRC branch; rejection/correction |

## 9. Research-ready propositions and hypotheses

The five dossiers support a falsifiable study design, not a result claim.

### Proposed propositions

- **P1 — Source integrity is necessary but insufficient:** a correct hash does not establish issuer authenticity, legal effect or operative interval.
- **P2 — Legal dependency completeness is independently necessary:** a rule may cite the correct section but still omit an amendment, alternative trigger, exception or scope condition.
- **P3 — Event identity controls deadline correctness:** using an approximate proxy event (e.g., “last AGM”) can misstate a deadline whose statute names a different event (e.g., first/only general meeting).
- **P4 — Negative factual conclusions require affirmative search evidence:** absence of an uploaded document cannot establish that a meeting, consent or filing did not occur.
- **P5 — Historical evaluation requires temporal version selection:** a rule engine using only the current threshold can misclassify earlier events after an amendment.
- **P6 — Human legal review must be bound to a specific scope and source snapshot:** generic reviewer sign-off is insufficient if the reviewed proposition, time interval, source universe or evidence set changes.

### Candidate benchmark cases

Build at least 30 blinded cases from these five rules, with synthetic or properly anonymised records:
- 6 AGM-001 cases: first AGM on time, just beyond deadline, month-end date, missing incorporation proof, missing AGM-history coverage, court-order uncertainty.
- 6 AGM-003 cases: 14-day notice before amendment; 14-day notice after amendment; 20-day notice after amendment; unanimous written consent; one eligible member missing consent; member entitlement disputed.
- 6 AR-001 cases: share-capital company first return within 18 months; annual list due after first general meeting; EGM precedes AGM; only one general meeting; no RJSC receipt but complete registry search; no meeting and unclear statutory trigger.
- 6 ACC-001 cases: statements presented; statements not presented; accounts presented but auditor report not read; adjourned/corrected AGM; contradictory minutes; missing upload only.
- 6 ACC-002 cases: AGM presentation and timely filing; late filing; no AGM and statutory latest-date trigger; valid extension/order; rejected submission; PIE/FRC condition.

Freeze the case corpus, evidence packets and ground-truth legal adjudications before testing. Use independent Bangladesh company-law reviewers who are not the code authors for ground truth. Report inter-reviewer disagreement and unresolved cases rather than forcing consensus.

### Outcomes

Measure:
- operative legal anchor accuracy;
- amendment/version selection accuracy;
- scope and exception accuracy;
- fact-to-evidence completeness;
- unsupported violation approval rate;
- correct abstention/withholding rate;
- false withholding rate;
- trigger/date calculation accuracy;
- correction-impact recall (whether changed source/evidence reopens prior outputs);
- reviewer time and audit reconstruction success.

Do not claim superiority over LegalGraph, ARCCS, DataLex, LegalRuleML or lawyer-assisted LLM review without a controlled common task set, identical source packets, blinded adjudication and reproducible metrics.

## 10. Immediate engineering and research backlog

| Priority | Task | Acceptance criterion |
|---|---|---|
| P0 | AGM-003 temporal versioning | Historical events select 14/21-day rule by verified effective date; regression tests pass |
| P0 | AR-001 statutory trigger correction | First-list 18-month rule, annual recurrence and first/only general meeting trigger represented separately |
| P0 | ACC-002 alternative trigger | No-AGM branch derives statutory latest AGM date and then 30-day period from verified inputs |
| P0 | Evidence negative-proof protocol | No “not filed/no consent/no meeting” violation from missing upload or bare false Boolean |
| P1 | AGM-001 first-event historical audit | Late first AGM remains detectable after the meeting is subsequently held |
| P1 | ACC-001 obligation decomposition | Presentation, audit report, reading and inspection duties represented distinctly or explicitly justified |
| P1 | PIE classification | Section 190(1A) conditional branch uses verified Financial Reporting Act definition and versioned FRC standards |
| P1 | Rule-scoped legal approval | Reviewer decision bound to exact rule, proposition, source universe, hashes, operative period, scope and evidence manifest |
| P1 | Historical reassessment | Source/evidence corrections invalidate or reopen all affected past evaluations and scores |

## 11. Source and code register

### Official legal sources
- Companies Act 1994, section 81: https://bdlaws.minlaw.gov.bd/act-788/act-part-print-355.html
- Companies Act 1994, section 85 / full Act: https://bdlaws.minlaw.gov.bd/act-print-788.html
- Companies Act 1994, section 36 and Schedule X trigger: https://bdlaws.minlaw.gov.bd/act-788/act-part-print-354.html
- Companies Act 1994, section 183: https://bdlaws.minlaw.gov.bd/act-788/section-33572.html?lang=bn
- Companies Act 1994, section 190: https://bdlaws.minlaw.gov.bd/act-788/section-33579.html?lang=en
- Companies (Amendment) Act 2020, Act 7: https://bdlaws.minlaw.gov.bd/act-print-1308.html
- Companies (Second Amendment) Act 2020, Act 24: https://bdlaws.minlaw.gov.bd/act-print-1353.html
- Financial Reporting Act 2015: https://bdlaws.minlaw.gov.bd/act-print-1169.html
- RJSC official forms/downloads: https://ebrs.roc.gov.bd/public/downloads

### Repository code inspected on research branch
- `app/rule_engine/engine.py` — AGM evaluation, annual-return calculation and accounts review-only path.
- `canonical_architecture/statutory_rules.py` — legacy rule definitions and candidate status.
- `canonical_architecture/applicability_model.py` — product scope predicates.
- `canonical_architecture/evidence_model.py` — evidence type mappings.
- `scripts/seed_rules.py` — seed claims and trigger expressions.
- `docs/legal/85_rule_consolidated_authority_register_v1.json`
- `docs/legal/85_rule_operating_interval_register_v1.json`
- `docs/legal/85_rule_source_and_evidence_workpack_v1.json`
- `docs/research/M27_2_BOUNDED_DEPENDENCY_COMPLETENESS.md`

## 12. Limitations and publication controls

- The archive is a snapshot captured on 11 December 2026; it is not proof that the legal source universe is complete as of publication.
- The archive contains source bytes and candidate amendment materials; independent issuer authentication has not been recorded.
- The official consolidated statute may not by itself establish every historical version. Original Gazette instruments, commencement, corrigenda, savings, transitional provisions, repeals and later amendments must be checked for the relevant event date.
- The source workpack has unresolved identity, applicability, evidence and operative-period fields. Those fields must remain unresolved until reviewed.
- The research branch is separate from production. No migration, deployment, production rule activation or scoring release was performed by this dossier work.
- The file does not constitute legal approval or a customer-facing compliance conclusion.
- No empirical result is claimed. The proposed benchmark is a plan only.

---
**Document control:** Five-rule source/evidence research dossier, version 1.0, 2026-12-15. Reconcile with the latest repository and official legal sources before relying on it.