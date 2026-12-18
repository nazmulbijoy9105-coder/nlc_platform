# 12-case legal-source closure audit — 19 December 2026

**Repository:** `nazmulbijoy9105-coder/nlc_platform`  
**Branch:** `research/dual-gate-accountability-dossier-20261215`  
**Purpose:** operational source-closure triage for the preregistered Bangladesh Companies Act pilot.  
**Disposition:** audit register only; no gold labels, no legal approval, no benchmark execution, no score release.

## 1. Audit rule

A case is not source-closed merely because a consolidated statute page exists or a PDF hash matches. Closure requires separate evidence for:

1. **Identity and authority:** exact instrument, issuer, Gazette/register locator and source form.
2. **Byte integrity:** preserved original bytes, independently recomputed hash, stable archive path and acquisition record.
3. **Legal version:** enactment, publication, commencement, amendment/substitution, repeal, savings and transition.
4. **Proposition:** exact operative subsection and a legally sufficient statement of the duty, actor, trigger, period, exception and consequence.
5. **Applicability:** company class, transaction/event and temporal connecting factor.
6. **Adjudication:** independent qualified Bangladesh legal review; disagreements remain visible.
7. **Factual testability:** actual evidence bytes and custody metadata, or explicitly synthetic fixtures kept separate from real-world claims.

A failure at any material gate means `GOLD_REVIEW`, `EXCLUDED_SOURCE_FAILURE` or `NOT_READY` as appropriate. It does not permit a definitive compliance result.

## 2. Cross-cutting source-chain findings

### 2.1 Companies Act XVIII of 1994

- BDLaws currently provides a consolidated Bangla text and identifies the Act as Act XVIII of 1994, dated 12 September 1994. Its section 1(2) footnote identifies SRO 321-Law/1994 and commencement on 1 December 1994.
- The source-version ledger records three distinct SHA-256 values for the consolidated HTML capture: `SHA256SUMS=6a15465...`, prior source register `c383e115...`, and Actions artifact `2db897f1...`. They must not be silently reconciled by choosing the newest value.
- SRO 321-Law/1994 bytes were re-downloaded and independently re-hashed on 18 December 2026 (73,337 bytes; SHA-256 `d6635802c5a1c18623cd3641d2e9905e81b4acdd57685ad1b56eeba3c3bc21ba`), but the binary is not yet permanently archived in the research branch.
- The original promulgation Gazette for Act XVIII of 1994 has not been located in the indexes inspected. The DPP September 1994 extraordinary index inspected so far did not show the Act; that search is not exhaustive.
- The reported SRO 177-Law/95 English-text publication notice remains unauthenticated at primary-instrument level. Section 404 says the Bangla Act prevails in conflict. Do not use an unverified English reproduction as the controlling text.
- **Result:** the consolidated text is a useful cross-check, not a closed original-source and amendment chain.

### 2.2 Amendments and FRC instruments

- Act 7/2020 and Act 24/2020 are distinct instruments. Act 7 must not be conflated with the Act 24 amendment that changed section 85(1)(a)'s notice period from 14 to 21 days.
- Act 24/2020 is identified in the official DPP Gazette index as published 26 November 2020, pages 12417–12427. Its downloaded artifact bytes were independently re-hashed, but the committed repository PDF still requires binary comparison.
- The Financial Reporting Act 2015 Gazette bytes were re-downloaded and re-hashed, but the permanent research-branch archive is still outstanding. Its section 62(b) amendment inserts Companies Act section 190(1A), a separate PIE-specific condition.
- Six FRC Gazette PDFs (SRO 179/2020, 34/2023, 35/2023, 36/2023, draft 223/2023 and final 291/2023) have archived binaries and independent hash/signature/page-count verification.
- DPP's October 2023 extraordinary Gazette index lists SRO 291-Ain/2023 on pages 14639–14640. This independently corroborates the corrected page reference. The SRO 291 binary/visual review still does not supply a certified translation, full workforce interpretation, or counsel-approved temporal rule.
- SRO 223 is draft history only; it must never be treated as the operative final rule where SRO 291 governs.

## 3. Case-by-case closure register

| Case | Candidate proposition | Source-chain status | Principal unresolved legal gate | Factual/evidence gate | Disposition |
|---|---|---|---|---|---|
| AGM-001 | Companies Act s.81(1), first AGM | Consolidated text candidate; original Gazette and full amendment chain not closed | Exact first-AGM proviso, 18-month claim, interaction with calendar-year/15-month rule, extension scope and event-date computation | Incorporation date, complete AGM history, minutes, service and any Registrar/court extension | NOT_READY |
| AGM-002 | Companies Act s.81(1), subsequent AGM | Same base-source gap as AGM-001 | Annual calendar-year test and 15-month interval must be separately expressed; establish who may extend, grounds, instrument and period | Complete AGM history and authenticated extension order/application where relevant | NOT_READY |
| AGM-003 | Companies Act s.85(1)(a), notice period | Act 24/2020 identified; Act 7/2020 distinct; Act 24 repository binary comparison and permanent archive of amendment bytes remain | 14-to-21-day transition, precise commencement, short-notice consent and accidental omission qualifications | Proof of dispatch/service to every entitled member; consent and exception evidence; missing upload alone is not proof of non-service | NOT_READY |
| ACC-001 | Companies Act s.183, presentation of accounts | Consolidated text candidate; original Act source chain not closed | Distinguish preparation, audit, board approval and actual presentation; inspect s.183(1)-(2) qualifications and accounting-period coverage | Audited statements plus AGM minutes/agenda and proof of what was tabled/presented | NOT_READY |
| ACC-002 | Companies Act s.190(1) and separate s.190(1A) PIE overlay | FRC Gazette binaries archived and re-hashed; FRA 2015 binary not permanently archived; base Act chain unresolved | Separate 30-day filing trigger from PIE-only standards condition; resolve FRA s.2(8), any-two test, thresholds, workforce route, SRO 291 interpretation and relevant measurement period | Filing acknowledgement/certified RJSC record; accounts; period-specific revenue/assets/liabilities/workforce evidence; evidence completeness and contradictions | NOT_READY — highest-priority adjudication |
| ACC-003 | Companies Act s.181, books of account | Consolidated text candidate; original Act source chain not closed | Break composite rule into distinct duties: proper books, explanation, location/branch records and retention; identify exceptions and responsible actor | Complete books/records universe, permitted location evidence, branch records and retention evidence; no inference from missing upload alone | NOT_READY |
| AR-001 | Companies Act s.36 read with Schedule X | Consolidated Act candidate; official Schedule X form and RJSC guidance are supplementary leads | Verify statutory duty and exact deadline wording against s.36/Schedule X; distinguish statutory source from RJSC procedural mechanics; validate entity applicability | Certified RJSC extract/filing acknowledgement, AGM date and complete return history | NOT_READY |
| AUD-001 | Companies Act s.210(6), first auditor | Consolidated Act candidate; original Act source chain not closed | Verify exact subsection, one-calendar-month trigger, actor, company class, exceptions and distinction from other s.210 notification/response periods | Incorporation record, board resolution, auditor written consent and any prescribed filing/notice | NOT_READY |
| BOD-001 | Companies Act s.96, board meeting frequency | Consolidated Act candidate; original Act source chain not closed | Preserve both tests: at least once every three months and at least four times each year; clarify rolling/calendar period and entity exceptions | Complete board-meeting history and minutes for the entire tested period; a last-meeting date is insufficient | NOT_READY |
| OFF-001 | Companies Act s.77, registered-office change | Consolidated Act candidate; exact procedural/form source chain incomplete | Verify exact subsection, triggering event, 28-day period, recipient and prescribed form; do not anchor to general registered-office maintenance duty | Evidence of actual change date, Form VI, RJSC receipt and certified register extract | NOT_READY — high mapping risk |
| CAP-002 | Companies Act s.159(1), charge registration | Consolidated Act candidate; original Act source chain not closed | Classify charge against statutory categories and exclusions before applying 21 days; determine extension and overseas-property qualifications; keep 2026 draft changes non-operative | Charge instrument, creation date, registrability analysis, Form XVIII and RJSC receipt, any court extension | NOT_READY — high applicability risk |
| REG-001 | Companies Act s.34(1), register of members | Consolidated Act candidate; original Act source chain not closed | Restrict pilot proposition to register of members and prescribed particulars; do not let product label imply all statutory registers | Inspect register and prescribed particulars; establish complete record universe and distinguish no upload from actual absence | NOT_READY — scope narrowed |

## 4. Priority order for actual closure work

### P0 — Close common foundational sources

1. Reconcile the three Companies Act consolidated-capture hashes from the exact bytes, timestamps, encodings and capture routes. Preserve all three records and document which bytes each represents.
2. Permanently archive SRO 321-Law/1994 and the Financial Reporting Act 2015 original Gazette PDFs; independently recompute hashes after committing.
3. Locate the original promulgation Gazette for Act XVIII of 1994 and the primary Gazette page for the reported SRO 177-Law/95 English-text publication notice. Record search coverage and unresolved absence; do not imply the indexes searched are exhaustive.
4. Build a clause-level amendment ledger for every pilot provision, not merely a list of Acts. Include the relevant amendment text, effective date, savings/transition, and whether it actually changes the provision.
5. For each provision, capture the complete Bangla statutory text and a reviewed translation. Where Bangla and English differ, preserve the Bangla controlling text and record the translation issue.

### P1 — Resolve proposition-specific legal questions

- AGM-001/002: s.81 first-AGM proviso, recurring AGM rule and extension.
- AGM-003: s.85 historical notice period and qualifications.
- ACC-001/002: keep s.183 presentation and s.190 filing separate; separately adjudicate s.190(1A).
- AR-001: s.36/Schedule X statutory obligation versus RJSC filing procedure.
- OFF-001 and CAP-002: exact subsection, trigger, class of instrument/charge, exceptions and prescribed form.
- BOD-001: both statutory frequency tests and observation window.
- REG-001: narrow the label to s.34 register of members.
- AUD-001 and ACC-003: exact actor, sub-duty, exceptions and evidence completeness.

### P2 — Evidence and gold-standard preparation

1. Replace synthetic fixture specifications with actual byte-bearing, permissioned evidence bundles where the study claims real-world performance. Synthetic fixtures may remain as controlled test vectors but must be reported separately.
2. For each evidence object, record issuer/custodian, original/certified/copy status, acquisition route, SHA-256, event date, completeness, contradictions and chain of custody.
3. Obtain two independent qualified Bangladesh legal reviews per case; use a third reviewer or preserve unresolved disagreement.
4. Freeze gold labels only after the source and evidence reviews are complete. No label is inferred from the NLC engine's current disposition.

## 5. Current research status — hard boundary

- 12 candidate cases mapped.
- 12/12 remain `score_eligible=false` in the current source matrix.
- 0/12 legal gold labels approved.
- 60 synthetic fixture specifications exist; this audit does not establish that their evidence bytes are populated or that any represent real-company evidence.
- 300 benchmark condition/fixture rows remain planned/NOT_RUN under the five-condition protocol.
- No benchmark metrics are computable from this audit.
- No production rule, migration, score-release flag, customer data or deployment is changed by this audit.

## 6. External primary-source cross-checks made on 19 December 2026

- BDLaws Companies Act 1994 consolidated text and section 1 commencement footnote: https://bdlaws.minlaw.gov.bd/act-print-788.html
- DPP November 2020 extraordinary Gazette index for Act 24/2020: https://www.dpp.gov.bd/bgpress/index.php/document/get_extraordinary/37932
- DPP October 2023 extraordinary Gazette index for SRO 291-Ain/2023 and pages 14639–14640: https://www.dpp.gov.bd/bgpress/index.php/document/extraordinary_gazettes_monthly/2023-10-26
- DPP original Financial Reporting Act 2015 Gazette PDF: https://www.dpp.gov.bd/upload_file/gazettes/14042_23447.pdf

These public-source checks corroborate the cited identifiers and index entries. They do not replace inspection of every original Gazette binary, clause-level legal analysis, certified translation, or independent counsel signoff.

**Final audit disposition:** source closure has advanced, but no case is ready for a frozen legal gold standard. The next productive work is foundational source reconciliation and proposition-specific adjudication—not another conceptual framework document and not benchmark execution.


## 7. Official-text proposition spot-checks — 19 December 2026

The following are spot-checks against the currently displayed BDLaws Bangla text. They improve proposition precision but do not close the underlying Gazette/amendment chain or replace counsel review.

### AGM-003 — section 85(1)(a): notice and short-notice consent

The current displayed text states at least 21 days' written notice for an AGM. Shorter notice is permitted only with written consent from **all members entitled to attend and vote at the AGM**. For other general meetings, the consent threshold differs: members holding at least 95% of the voting power (for a share-capital company) or at least 95% of total voting power (for a company without share capital). The Act also says accidental omission to give notice to, or non-receipt by, a member does not invalidate the meeting proceedings. The case must not collapse these distinct rules into a single generic "short notice consent" boolean. Source: https://bdlaws.minlaw.gov.bd/act-print-788/section-print-32909.html

### ACC-001 — section 183: presentation and accounting-period coverage

The current text confirms presentation by the board at each AGM under section 81. It also specifies accounting-period coverage: first AGM accounts run from incorporation to a date within the nine months preceding the AGM; later periods are subject to nine months, or twelve months where the company has business/interests outside Bangladesh, with a further Registrar extension mechanism of up to three months in the stated circumstances. The gold proposition must distinguish failure to present from an accounting-period defect. Source: https://bdlaws.minlaw.gov.bd/act-788/section-33572.html?lang=bn

### ACC-002 — section 190(1) and (1A): separate propositions

The displayed text confirms the 30-day trigger: from presentation at the AGM, or where no AGM was held, from the latest date on or before which the AGM should have been held. It identifies the persons required to sign/file and requires three copies of the balance sheet, profit/loss or income/expenditure account and accompanying documents. Private-company provisos govern separate filing and inspection rights. Subsection (1A), inserted by FRA 2015 section 62(b), is a distinct PIE-only standards condition. The pilot must not merge filing deadline compliance with PIE accounting-standards compliance. Source: https://bdlaws.minlaw.gov.bd/act-788/section-33579.html?lang=en

### ACC-003 — section 181: composite-duty decomposition

The BDLaws section-specific page confirms the subject is the keeping of books of account. The current case label still needs decomposition into the exact statutory sub-duties, permitted location/branch treatment and retention requirements before one factual predicate can stand for a breach. Source: https://bdlaws.minlaw.gov.bd/act-788/section-33570.html?lang=en

### AUD-001 — section 210(6): candidate trigger confirmed, scope still open

The displayed text states that the board must appoint the first auditor(s) within one month from the date the company is registered; the auditor(s) remain in office until conclusion of the first AGM. The provision also contains company-general-meeting replacement and member-nomination qualifications. The current workpack's one-month trigger is supported by the text, but applicability, exact event date, company class and evidence of appointment/consent remain to be adjudicated. Source: https://bdlaws.minlaw.gov.bd/act-print-788/section-print-33854.html

### CAP-002 — section 159(1): materially narrower than a generic charge rule

The displayed text enumerates registrable charge categories in paragraphs (a)–(f), including debenture security, uncalled share capital, immovable property, book debts, specified movable property and floating charges. It requires prescribed particulars and the instrument (or prescribed certified copy) to be filed within 21 days. The stated consequence is that the charge is void against the liquidator and any creditor to the extent specified; it is not a safe basis for a generic claim that every charge is invalid or that every charge category is automatically caught. The factual/legal gate must first classify the charge under the enumerated categories and test the provisos. Source: https://bdlaws.minlaw.gov.bd/act-788/section-33506.html?lang=en

### REG-001 — section 34(1): narrow register-of-members scope

The displayed text requires a register of members and lists particulars including names/addresses (and occupation, if any), plus share-specific particulars where the company has share capital. The pilot's proposed narrowing to the register of members is correct; it must not use section 34 as an anchor for all statutory registers. Source: https://bdlaws.minlaw.gov.bd/act-788/act-part-print-354.html

### OFF-001 and AGM-001/002: unresolved rather than inferred

The section-specific retrieval in this pass did not establish the exact 28-day registered-office change proposition, nor did the available page excerpts independently establish all section 81 timing/extension language. These remain open; do not infer them from product labels, secondary commentary or an incomplete page extract.

## 8. 2026 Companies Act proposal — current legal-status check

The DPP extraordinary Gazette index for December 2026 was checked through the entries displayed for 17 December 2026. No Companies Act 2026 or Companies (Third Amendment) Act 2026 enactment appears in the returned December entries. Contemporary reporting still describes the Companies Act 2026 text as a draft, not enacted law. This is a bounded index check, not proof that no later or differently indexed instrument exists. Keep the proposed 21-to-30-day charge filing change and other draft amendments out of operative historical rule versions unless an enacted Gazette instrument is located and authenticated.

Sources:
- DPP December 2026 extraordinary Gazette index: https://www.dpp.gov.bd/bgpress/index.php/document/extraordinary_gazettes_monthly/2026-12-02
- 3 December 2026 draft-status explainer: https://trw.co/companies-act-2026-bangladesh/
- 28 November 2026 report describing the proposed draft: https://today.thefinancialexpress.com.bd/public/index.php/last-page/draft-cos-act-tightens-noose-around-transgressors-1795803641

**Updated audit disposition:** the text-level spot-checks confirm several candidate elements and expose a material CAP-002 overbreadth risk. They do not change the 0/12 gold-label status or authorise any benchmark run.


## 8. Operational correction — repository binary archive and independent re-hash, 19-Dec-2026

This dated addendum supersedes the earlier statements in sections 2.1 and 2.2 that SRO 321, Act 7, Act 24 and the Financial Reporting Act 2015 binaries were not permanently archived. The exact binary paths were present in the research-branch tree at the inspected PR head. Their repository bytes have now been fetched as base64 from the repository and independently SHA-256 recomputed from the decoded byte arrays; byte counts and hashes match the retained Actions artifact values.

| Instrument | Permanent repository path | Bytes | Independent repository SHA-256 | Result |
|---|---|---:|---|---|
| SRO 321-Law/1994 | `docs/research/source_archive/companies_law/BD_DPP_SRO_321_LAW_1994_Gazette.pdf` | 73,337 | `d6635802c5a1c18623cd3641d2e9905e81b4acdd57685ad1b56eeba3c3bc21ba` | PASS — matches Actions artifact |
| Act 7/2020 | `docs/research/source_archive/companies_law/BD_Companies_Amendment_Act_7_2020_Gazette.pdf` | 107,115 | `e77a7a1d045cdb7d8d234aa0be7acf70055181b8e666c709d808462c8f60dfb5` | PASS — matches Actions artifact |
| Act 24/2020 | `docs/research/source_archive/companies_law/BD_Companies_Second_Amendment_Act_24_2020_Gazette.pdf` | 205,042 | `66634fe8f2d520585f39e89a87346898fc2e39daaa4f5cb38343582e37cb5d13` | PASS — matches Actions artifact |
| Financial Reporting Act 2015 | `docs/research/source_archive/companies_law/BD_Financial_Reporting_Act_16_2015_Gazette.pdf` | 252,664 | `4521930145d4d1af972f12bce4e16d7b9c92393ef1993578f3270c3940e66242` | PASS — matches Actions artifact |

The Companies Act consolidated HTML discrepancy is partially reconciled:

- The permanent repository copy `capture/companies_act_1994/act-print-788.html` is 2,030,544 bytes and independently hashes to `6a15465aa07f84bea0097f5bf1a3c894e51cb9543293f36fced25c8e63745c89`, exactly matching `capture/companies_act_1994/SHA256SUMS.txt`.
- The exact Actions artifact copy `SRC-618b6f0bce839c6c.html` is also 2,030,544 bytes but independently hashes to `2db897f169eb0753435b21b816e5eef13b29351ae49a45705b90ad5fa08146b8`.
- These are two different byte objects with the same length. Neither should overwrite the other or be described as a mere hash-format difference.
- A third historical value, `c383e1154a5a1e5bc2cce000116068b6ea58f151f9c1ff44eb0c3d65d300de3f`, remains in the prior source register but has not yet been tied to a retrieved byte object. The three-way reconciliation is therefore **PARTIAL, NOT CLOSED**.

The source-version ledger was updated to reflect the permanent paths and independently recomputed hashes (commit `0b2d52e518bbf02f4bec0be0ece48f8f7afdb03b`). The ACC-002 workpaper was corrected for the now-archived six FRC instruments (commit `12d1977481c6db8bc1641b9d4b86b6c0699690e0`). The combined AGM-001/AGM-002 workpaper was updated with the archived SRO 321 hash and independent-review requirements (commit `5a2a6fc70c18138ca585734fdefd2480e5bc8461`).

### Updated gates

| Gate | Current status |
|---|---|
| SRO 321 / Act 7 / Act 24 / FRA 2015 permanent binary archive | PASS |
| Independent re-hash of the four repository PDFs | PASS |
| Repository PDF hashes match prior Actions artifact hashes | PASS |
| Companies Act HTML repository copy reconciled to SHA256SUMS | PASS |
| Actions HTML capture copy separately re-hashed | PASS |
| Three Companies Act HTML values all tied to exact bytes | OPEN — historical `c383...` object missing |
| Clause-level amendment ledger | INTERIM 12-case matrix exists; not exhaustive |
| ACC-002 legal workpaper | Updated; still provisional and unsigned |
| AGM-001/AGM-002 legal workpaper | Updated; still provisional and unsigned |
| Independent legal reviewers | 0/2 received for these sheets |
| Real factual bundles | Not received |
| Gold labels / benchmark execution | 0 approved / NOT RUN |

**Boundary:** this operation changes research documentation only. It does not establish legal authenticity, complete the original 1994 promulgation search, approve a legal proposition, adjudicate a real company, or authorise benchmark/production scoring.


## 9. Original Companies Act Gazette — new archival lead (19-Dec-2026)

The prior wording “original promulgation Gazette not located” requires qualification. A search of the DPP **September 1994 extraordinary-Gazette index** displays SRO entries but no Act XVIII/1994 entry. That bounded index result does not prove the Act was not gazetted there or elsewhere. A separate bibliographic record at the Independent University, Bangladesh (IUB) Library identifies a physical Government of Bangladesh Gazette volume:

- Title: *The Bangladesh Gazette — 1994, Act 1–26, Ordinance 1–9*, volume XXIII.
- Publisher: Bangladesh Government Press, 1994.
- Holding: IUB Library, Reference Stacks.
- Call number: `340.095492 B2161 1994`.
- Barcode: `026436`.
- Catalogue record: https://opac.iub.edu.bd/cgi-bin/koha/opac-detail.pl?biblionumber=24075&shelfbrowse_itemnumber=29753

The catalogue establishes a physical archival lead, not the Act's exact page, Gazette issue/date, or a digital copy. A secondary professional bibliography reports the Companies Act as published in the Bangladesh Gazette Extraordinary on 12-Sep-1994; this is a locator lead only and must be verified against the bound volume or a certified Government Press copy. The DPP September extraordinary index remains a distinct source and is not a complete substitute for the annual bound Gazette volume.

The SRO 321 file's Commons metadata/OCR identifies the Gazette issue date as 10-Nov-1994, the printed masthead date as 14-Nov-1994, and the operative commencement date as 1-Dec-1994. The DPP November index lists SRO 321-Law/94 under 10-Nov-1994. Preserve these as separate date fields; do not collapse instrument date, Gazette publication/issue date and commencement.

### Updated original-Act source gate

| Requirement | Status |
|---|---|
| September 1994 DPP extraordinary index searched | PASS — no Act XVIII entry displayed in the inspected index |
| Physical 1994 bound Gazette volume identified | PASS — IUB catalogue record and shelf/call-number lead |
| Act XVIII/1994 exact Gazette page/issue identified from the bound volume | OPEN |
| Certified Government Press copy or verified page scan obtained | OPEN |
| Exact original Act binary archived and SHA-256 recomputed | OPEN |
| Bangla text compared to BDLaws consolidated text and amendment annotations | OPEN |

**Next archival action:** request inspection or a page-level scan of Act XVIII/1994 from IUB Library Reference Stacks using the call number above, or request a certified copy from Bangladesh Government Press. Record the page range and all adjacent Gazette masthead/issue pages so that the page is not detached from its publication context. No claim of original Gazette authentication is made until this is done.
