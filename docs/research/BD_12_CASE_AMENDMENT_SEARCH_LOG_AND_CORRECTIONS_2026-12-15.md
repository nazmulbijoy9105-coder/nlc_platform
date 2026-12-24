# 12-Case Amendment Candidate Search Log and Statutory Corrections — 15 December 2026

**Purpose:** Record what was actually inspected in the first amendment-history pass, distinguish direct amendments from applicability overlays, and correct the evidence/dependency scope before counsel adjudication.

**Status:** Targeted first-pass search only. NOT an exhaustive Gazette search, NOT a certified legal opinion, and NOT a frozen gold-standard source package.

## 1. Search method and limits

Repositories/pages inspected:
1. BDLaws consolidated Companies Act 1994, Act XVIII of 1994: https://bdlaws.minlaw.gov.bd/act-print-788.html
2. BDLaws Part IV, management and administration: https://bdlaws.minlaw.gov.bd/act-788/act-part-print-355.html
3. BDLaws section pages for ss.159, 181, 183, 190 and 210.
4. Official RJSC FAQ: https://ebrs.roc.gov.bd/public/faqs
5. DPP/Bangladesh Government Press monthly Extraordinary Gazette index and Gazette search portal: https://www.dpp.gov.bd/bgpress/index.php/document/extraordinary_gazettes_monthly/1994-11-03 and https://gazettes.dpp.gov.bd/
6. Original Act 7/2020 and Act 24/2020 Gazette PDFs in GitHub Actions artifact 16908855302, inspected by page-level Bengali OCR and cross-checked against the BDLaws section footnotes.
7. Financial Reporting Act 2015 Gazette PDF and BDLaws section 62.

Queries covered the selected provision numbers, Companies Act amendment instruments and the commencement SRO. This pass has not yet produced a complete date-bounded Gazette search log for every year from 1994 through the relevant event dates. Search-engine indexing is incomplete; the post-1 July 2017 DPP portal uses a different query interface. No conclusion that an unlocated amendment does not exist may be drawn from a missing search result.

## 2. Parent Act commencement: keep dates distinct

- Companies Act 1994 is Act XVIII of 1994, dated 12 September 1994 in the consolidated BDLaws heading.
- Section 1(2) says the Act comes into force on the date appointed by Government notification.
- SRO No. 321-Law/1994, dated 10 November 1994, appoints 1 December 1994 as commencement.
- The official DPP monthly index records the SRO on 10-Nov-1994. The scanned Gazette masthead viewed in the original one-page PDF appears to show 14-Nov-1994; treat this as a separate printed/publication date requiring certified-copy confirmation if legally material.
- The Actions artifact holds the official DPP PDF: 73,337 bytes; SHA-256 `d6635802c5a1c18623cd3641d2e9905e81b4acdd57685ad1b56eeba3c3bc21ba`.

A secondary English-language library page states a different SRO 177-Law/1995 date. That conflicts with the current BDLaws footnote and the DPP-indexed SRO 321 record. Do not rely on the secondary statement; obtain the Gazette and confirm the operative commencement chain from the official instrument.

## 3. Amendment instruments directly inspected

### 3.1 Companies (Amendment) Act 2020, Act No. 7 of 2020

- Gazette publication/assent date: 25-Feb-2020.
- Section 1(2): immediate effect.
- Original DPP Gazette PDF: https://www.dpp.gov.bd/upload_file/gazettes/35520_31945.pdf
- Actions artifact bytes: 107,115; SHA-256 `e77a7a1d045cdb7d8d234aa0be7acf70055181b8e666c709d808462c8f60dfb5`.
- OCR of all three pages identifies amendments to Companies Act ss.2, 24, 31, 46, 78, 79, 85, 128, 129, 208, 225, 262, 347 and 363.
- For the 12-case pilot, the directly relevant provision is s.85(2)(ch), where the words concerning the company seal are removed. This is not the 21-day AGM notice amendment.
- The Act does not directly amend pilot provisions ss.34, 36, 77, 81, 96, 159, 181, 183, 190 or 210 in the text inspected.

### 3.2 Companies (Second Amendment) Act 2020, Act No. 24 of 2020

- Gazette publication/assent date: 26-Nov-2020.
- Section 1(2): immediate effect.
- Original DPP Gazette PDF: https://www.dpp.gov.bd/upload_file/gazettes/37932_40268.pdf
- Actions artifact bytes: 205,042; SHA-256 `66634fe8f2d520585f39e89a87346898fc2e39daaa4f5cb38343582e37cb5d13`.
- Section 5(a) substitutes “twenty-one” for “fourteen” in s.85(1)(a).
- Section 5(b) changes s.85(1)(b) wording; section 5(c) adds s.85(3)(ch), (chh) and (j) on special business at extraordinary general meetings, inspection of supporting documents, and the right of shareholders with at least 5% of share capital to propose AGM agenda items.
- Other changes include OPC provisions (new Part X-A, ss.392A onward), s.38 share-transfer provisions, s.255, s.262, s.327, s.400 and s.401A.
- The Act does not directly amend pilot provisions ss.34, 36, 77, 81, 96, 159, 181, 183, 190 or 210 in the text inspected.
- Important scope caveat: new OPC provision s.392ট applies ss.159–175 to an OPC with necessary adaptations. New OPC meeting provision s.392চ specifies at least one directors' meeting in each half-year. If a pilot company is an OPC, do not automatically apply the ordinary private-company s.96 or s.159 analysis without resolving the special OPC provisions. The pilot must explicitly state whether OPCs are excluded.

### 3.3 Financial Reporting Act 2015, Act No. 16 of 2015

- Gazette publication/assent date: 9-Sep-2015.
- Section 1(2): immediate effect.
- Original DPP Gazette PDF: https://www.dpp.gov.bd/upload_file/gazettes/14042_23447.pdf
- Actions artifact bytes: 252,664; SHA-256 `4521930145d4d1af972f12bce4e16d7b9c92393ef1993578f3270c3940e66242`.
- Section 62(a) inserts Companies Act s.185(2A)–(2B); section 62(b) inserts s.190(1A); section 62(c) and (d) also amend ss.212 and 220.
- The s.190(1A) overlay applies to companies established as public-interest entities defined by FRA 2015 s.2(8). Entity status and applicable FRC standards must be proved for the tested company and period.

## 4. Case-level corrections and dependencies

### AGM-001 and AGM-002 — s.81

The first AGM and subsequent AGM branches must be modelled separately:
- First AGM: within 18 months of incorporation; if held within that period, no other AGM is required in the incorporation year or following year.
- Subsequent AGMs: one in each English calendar year and no more than 15 months between successive AGMs.
- Registrar extension for a subsequent AGM: application within 30 days after the prescribed date; extension is limited to the earlier of 90 days or 31 December of the relevant calendar year. The statutory text excludes the first AGM from this extension route.

A single 15-month rule is an incomplete representation. Need incorporation date, prior AGM dates, relevant calendar year, and any written Registrar extension.

### AGM-003 — s.85

The correct amendment chronology is:
- 25-Feb-2020 Act 7: seal-related amendment to s.85(2)(ch), not the 21-day change.
- 26-Nov-2020 Act 24: 14-to-21-day change in s.85(1)(a), plus amendments/additions in s.85(1)(b) and s.85(3).

The evidence bundle must include notice date and content, recipient/member population, dispatch/service/receipt evidence, meeting type and business, short-notice consent evidence and denominator, supporting-document inspection arrangements, and any agenda proposal. The effective-version boundary for the 21-day period is 26-Nov-2020.

### ACC-001 — s.183 (scope materially expanded)

The previous first-pass summary was too narrow. The statutory test is not merely whether accounts were presented at an AGM:
- s.183(1): board presents balance sheet and profit-and-loss/income-and-expenditure account at each AGM.
- s.183(2): accounting period rules differ for the first AGM and subsequent AGMs; the ordinary period is linked to the nine months preceding the AGM, with a 12-month alternative where the company has business or interests outside Bangladesh; the Registrar may extend the nine-/12-month period by up to three months on a timely application, subject to s.81.
- s.183(3)–(5): audit and related director responsibilities must be considered.
- s.183(6): accounts, auditor's report and directors' report must be open for inspection at the registered office for at least 14 days before the general meeting.

The case bundle must therefore capture financial year-end, accounting-period start/end, overseas business/interests, any Registrar extension, completed signed accounts, auditor's report, directors' report, AGM notice, pre-AGM inspection availability and minutes/presentation evidence. Section 183 presentation and section 190 filing remain separate obligations.

### AR-001 — s.36 and Schedule X

The previous summary should expressly include:
- first annual list: within 18 months after incorporation;
- thereafter: at least once each year;
- list is of members on the first/only general meeting day of the year, with prescribed historical member/share-transfer details;
- annual list and summary to be completed within 21 days after the first or only general meeting, with the prescribed extract/certificate filed in the same period.

RJSC FAQ is a current procedural cross-check; the legal anchor remains s.36 and Schedule X. Keep the statutory list-preparation/completion duty distinct from the filing/receipt evidence.

### ACC-002 — s.190

The 30-day trigger is:
- 30 days after accounts are presented at AGM; or
- where no AGM occurred, 30 days after the latest date on or before which AGM should have been held under the Act.

The FRA 2015 s.190(1A) overlay is a financial-statement standards condition for a PIE. It is not a replacement filing deadline and is not automatically applicable to every private limited company.

### CAP-002 and BOD-001 — OPC scope trap

Act 24/2020 added a special OPC regime:
- s.392চ: OPC directors' meeting at least once in each half-year.
- s.392ট: ss.159–175 apply to OPC borrowing/repayment with necessary adaptations.

Therefore, the pilot must either (a) explicitly exclude OPCs and verify each case is an ordinary private company, or (b) create a separate OPC legal pathway. Do not silently score an OPC using only ordinary-company s.96 or s.159 logic.

## 5. What this search does and does not prove

**Established in this pass:**
- The original Gazette bytes for SRO 321, Act 7, Act 24 and FRA 2015 are in the downloaded Actions artifact and match the recorded per-file hashes.
- Act 7 and Act 24 have been read across their full Gazette PDFs by page-level OCR.
- Their direct amendments to selected pilot provisions have been distinguished.
- The current BDLaws text confirms the statutory text used for the initial proposition map.

**Not established:**
- Exhaustive amendment, corrigendum, saving, commencement and delegated-instrument history for every pilot provision from 1994 through each relevant event date.
- Original Companies Act 1994 promulgation Gazette permanently archived in the research branch.
- Complete Schedule X historical form/version history.
- Full FRC PIE threshold/standard notifications and temporal application.
- Two independent qualified Bangladesh counsel approvals.
- Authentic company evidence or benchmark results.

## 6. Mandatory next steps

1. Freeze pilot scope as ordinary private limited companies only, or add a separate OPC pathway. Record company-type evidence in every case.
2. Complete a year-bounded DPP Gazette search for each provision and its cross-references; preserve query strings, index pages, instrument IDs, downloaded bytes and negative-search limitations.
3. Retrieve original Companies Act 1994 Gazette and reconcile the commencement SRO against official DPP copy and BDLaws footnote.
4. Verify the historical Schedule X form and any rules/notifications.
5. Complete s.183 and s.190 dependency packages, including FRC PIE standards where applicable.
6. Obtain two independent Bangladesh counsel adjudications. Any unresolved conflict remains unresolved; do not force a gold label.
7. Acquire permissioned de-identified factual records; synthetic fixtures remain test-only.

**Gate:** targeted amendment review has identified material temporal and applicability constraints, but the 12-case legal-source completeness gate remains NOT PASSED.

## 6. Additional PIE-source reconciliation — 16-Dec-2026

An additional source pass materially refined ACC-002. The earlier note that FRA s.62(b) inserts a PIE-only s.190(1A) overlay was directionally correct but insufficiently specific. The exact inserted provision is a condition on filing PIE financial statements: the statements must have been prepared following FRC standards under FRA s.40. It does not replace or amend the 30-day filing trigger in Companies Act s.190(1).

### 6.1 Official Gazette sources newly inspected

- Financial Reporting Act 2015 original DPP Gazette PDF: https://www.dpp.gov.bd/upload_file/gazettes/14042_23447.pdf. The official PDF is 31 pages. At Gazette pages 7055–7056 (PDF page 26–27), s.62(a) inserts Companies Act s.185(2A)–(2B), s.62(b) inserts s.190(1A), and s.62(c)–(d) amend ss.212 and 220. The s.190(1A) text makes FRC s.40 standards compliance a PIE financial-statement filing condition.
- FRC SRO 179/2020 official DPP index: https://www.dpp.gov.bd/bgpress/index.php/document/get_extraordinary/36269; official one-page Gazette PDF: https://www.dpp.gov.bd/upload_file/gazettes/36269_13623.pdf. DPP index publication date is 6-Jul-2020; instrument date is 11-Mar-2020. It sets annual revenue at Tk 5 crore and the combined size thresholds at assets Tk 3 crore and liabilities excluding shareholders' equity Tk 1 crore.
- FRC SRO 34-Ain/2023 official DPP-hosted one-page Gazette PDF: https://www.dpp.gov.bd/upload_file/gazettes/47829_74988.pdf. The PDF body identifies Gazette publication 16-Feb-2023, instrument date 8-Feb-2023, revenue threshold Tk 50 crore, and immediate effect. The cited statutory subclause is visible in Bengali encoded OCR but should be confirmed by image/manual transcription before final legal mapping.

### 6.2 Later threshold instruments and unresolved authentication

- SRO 35-Ain/2023 is reported to set total assets at Tk 30 crore; SRO 36-Ain/2023 is reported to set liabilities excluding shareholders' equity at Tk 10 crore. Current evidence is a professional/chamber Gazette reproduction, not yet a matched DPP-hosted original binary. Keep publisher authentication open.
- An ICAB-hosted extract labels the revenue threshold instrument SRO 04-Ain/2023, while the DPP-hosted original located in this pass is SRO 34-Ain/2023 and expressly sets the Tk 50 crore annual-revenue threshold. This is a source-citation discrepancy. Use the DPP original as the primary source for SRO 34; preserve the conflicting SRO 04 reference in the search log until its provenance and legal subject are resolved. Do not silently normalize it.
- SRO 223-Ain/2023 is the draft/proposal dated 12-Jul-2023 and published 26-Jul-2023. The final regulation is SRO 291-Ain/2023, dated 19-Oct-2023 and published 23-Oct-2023. The official Legislative Division register and final Gazette PDF have been inspected. The final regulation sets minimum workforce at 50 persons and empowers FRC to demand employment/payroll records, scrutinise them and list the entity as a PIE.

### 6.3 PIE decision logic required for ACC-002

FRA s.2(8) requires separate status routes and threshold routes. At minimum, screen statutory categories, prior-year annual revenue, and the combined employee/assets/liabilities route using the exact statutory 'any two' wording and operative rules. A company can qualify as a PIE even if it is an ordinary private limited company. Conversely, private-company status alone does not establish PIE status.

Required facts include the relevant preceding financial year's revenue, total assets, total liabilities excluding shareholders' equity, employee headcount and basis/date, sector/status licences, securities-reporting obligations and other statutory inclusion categories. Each route must be recorded as SATISFIED, NOT_SATISFIED_ON_SUFFICIENT_EVIDENCE, or UNRESOLVED. Missing evidence must not be converted into non-PIE status.

### 6.4 Research correction

ACC-002 must contain two separately adjudicated legal propositions:
1. Companies Act s.190(1): filing duty and 30-day trigger (AGM presentation date or statutory no-AGM fallback).
2. Companies Act s.190(1A), read with FRA ss.2(8), 40 and s.62(b) of the FRA: PIE-specific FRC-standards condition for filing.

The second proposition does not change the first proposition's deadline. The pilot must not freeze an ACC-002 gold label until the PIE route, operative thresholds, final workforce rule (if relevant), and company-period facts are adjudicated. If no real PIE company is available, a synthetic boundary case may test the rule logic but must be labelled as synthetic, not as an observed company outcome.
### 6.5 Official Legislative Division Gazette verification — SRO 35, 36 and 291

The official Legislative Division 2023 SRO register has now been searched and the primary Gazette PDFs opened:

- SRO 34-Ain/2023, dated 08-Feb-2023, revenue Tk 50 crore; official DPP PDF: https://www.dpp.gov.bd/upload_file/gazettes/47829_74988.pdf.
- SRO 35-Ain/2023, dated 08-Feb-2023, assets Tk 30 crore; official Legislative Division Gazette PDF: https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com/n/axvjbnqprylg/b/V2Ministry/o/office-legislativediv/2024/12/2a691fffc1b343289e09581107d8fa42.pdf.
- SRO 36-Ain/2023, dated 08-Feb-2023, liabilities excluding shareholders' equity Tk 10 crore; official Legislative Division Gazette PDF: https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com/n/axvjbnqprylg/b/V2Ministry/o/office-legislativediv/2024/12/36a73b90080f44268ac5190e528b5426.pdf.
- The SRO 04/SRO 34 discrepancy is resolved: the official SRO register lists SRO 04-Ain/2023 dated 03-Jan-2023 as an unrelated Home Affairs instrument; the FRC revenue threshold is SRO 34-Ain/2023. The ICAB-hosted SRO 04 label is a secondary-source misidentification.
- SRO 223-Ain/2023 is the proposed draft (dated 12-Jul-2023, Gazette publication 26-Jul-2023). SRO 291-Ain/2023 is the final minimum-workforce regulation (dated 19-Oct-2023, Gazette publication 23-Oct-2023), official Gazette PDF: https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com/n/axvjbnqprylg/b/V2Ministry/o/office-legislativediv/2024/12/6b58fbfa0e4445979d64ab02ba3248ff.pdf. It fixes minimum workforce at 50 and defines workforce broadly to include permanent, temporary, casual, contractual and outsourced paid/profit-sharing persons. It permits FRC to demand employment/payroll/accounting material, scrutinise it and list the entity as PIE.

These official PDFs were viewed but exact binary files and SHA-256 hashes have not yet been committed to the research branch. The source register must not mark binary capture/hash complete until that is done. The legal issue of whether FRC listing is constitutive or evidentiary/administrative confirmation requires counsel review.

## 7. Official DPP index follow-up — 18-Dec-2026

### 7.1 SRO 177-Law/95 lead: official monthly index check

The DPP extraordinary-Gazette archive was opened directly for October 1995:

- Annual archive: https://dpp.gov.bd/bgpress/index.php/document/extraordinary_gazettes_month_wise/1995
- October 1995 index: https://dpp.gov.bd/bgpress/index.php/document/extraordinary_gazettes_monthly/1995-10-10

The October index's displayed entries are:

| DPP index date | SRO displayed | Ministry | Gazette pages |
|---|---|---|---:|
| 01-Oct-1995 | 175-Law/95 | Finance | 3177 |
| 08-Oct-1995 | 148-Law/95 | Youth and Sports | 3195–3230 |
| 10-Oct-1995 | 178-Law/95 | Public Administration | 3237–3238 |
| 10-Oct-1995 | 180-Law/95 | Public Administration | 3299 |
| 11-Oct-1995 | 35-Law-95, sa/10/ray-3/95 | Labour and Employment | 3243–3267 |
| 23-Oct-1995 | 182-Law/95 | Industries | 3327–3328 |
| 23-Oct-1995 | 183-Law/95 | Power, Energy and Mineral Resources | 3329–3357 |
| 28-Oct-1995 | 184-Law/95 | Cultural Affairs | 3399–3400 |
| 29-Oct-1995 | 179-Law/95 | LGRD | 3405–3406 |
| 29-Oct-1995 | 185-Law/95 | Environment and Forest | 3407–3408 |
| 30-Oct-1995 | 74-Law/95 | Labour and Employment | 3411–3453 |

**Finding:** the displayed official October 1995 extraordinary-Gazette index does not list SRO 177-Law/95 dated 1-Oct-1995. It lists SRO 175-Law/95 on that date, issued by the Ministry of Finance. It separately lists SRO 178 and 180 on 10-Oct-1995. This is a concrete discrepancy with the repeated secondary-source header attributing the English Companies Act text to “SRO 177-Law dated 1-10-95 of Ministry of Commerce”.

**What this proves:** only that the currently displayed DPP October 1995 extraordinary-Gazette index does not show the alleged SRO 177 entry. It does not conclusively prove that no SRO 177 was issued or that the secondary header is false: the index may be incomplete, the notification may have appeared in another Gazette series/date, or the secondary citation may contain a serial/date transcription error.

**Required disposition:** keep the s.404 English-text publication notification as `UNAUTHENTICATED_PRIMARY_INSTRUMENT`. Do not substitute SRO 175, 178, 179 or another displayed instrument without inspecting its Gazette pages and confirming the text, issuing ministry, subject and statutory authority. Request the actual 1-Oct-1995 Gazette page or a certified copy from DPP/Ministry of Commerce. Until then, use the Bangla enacted text as controlling; s.404 itself says the English translation is the “Authentic English Text” and that the Act prevails in case of conflict.

### 7.2 Original Act XVIII of 1994 promulgation Gazette: archive check

The DPP extraordinary-Gazette annual index for 1994 was opened, and its September 1994 month index was inspected:

- Annual archive: https://dpp.gov.bd/bgpress/index.php/document/extraordinary_gazettes_month_wise/1994
- September 1994 index: https://dpp.gov.bd/bgpress/index.php/document/extraordinary_gazettes_monthly/1994-09-15

The displayed September entries run from 1-Sep-1994 (SRO 264-Law/94) through 29-Sep-1994 (SRO 282-Law/94). The displayed list does not identify Act XVIII of 1994 or a Companies Act promulgation Gazette. The BDLaws consolidated Act identifies Act XVIII of 1994 and gives 12-Sep-1994 as its date; that consolidated entry is not a substitute for the original Gazette page.

**Finding:** the original promulgation Gazette has still not been located in the DPP extraordinary-Gazette index pages inspected. The search is not exhaustive of the regular Gazette series, bound Gazette volumes, Parliament records or physical archive. Do not state that the Act was never gazetted or that the DPP archive definitively lacks it.

### 7.3 Corrected source chronology and case impact

Keep these source functions separate:

1. **Enactment:** Companies Act XVIII of 1994, dated 12-Sep-1994 in the BDLaws consolidated heading; original promulgation Gazette page not yet obtained.
2. **Commencement:** SRO 321-Law/1994, instrument/index date 10-Nov-1994; scanned masthead has previously been read as 14-Nov-1994; operative commencement stated as 1-Dec-1994. These are three distinct dates and must not be collapsed.
3. **English translation publication:** Companies Act s.404 requires a Gazette-published English translation and gives the Bangla Act priority in a conflict. The often-repeated SRO 177-Law/95 citation is not authenticated; official October index does not display it.
4. **Later amendments:** Acts 7/2020 and 24/2020 are separate amending Acts with distinct effects; FRA 2015 is a separate PIE-related overlay for ACC-001/ACC-002 propositions.

The SRO 177 issue is a parent-statute translation/publication provenance issue, not a basis to change the operative commencement date or to treat the English reproduction as superior to the enacted Bangla text.

### 7.4 Gate status after this follow-up

- Official DPP October 1995 index inspected: **YES**.
- SRO 177-Law/95 authenticated: **NO**.
- Original Companies Act XVIII/1994 promulgation Gazette obtained: **NO**.
- SRO 321 commencement chronology recorded with date distinctions: **YES, subject to certified-copy confirmation of masthead/publication date**.
- Exhaustive amendment/corrigendum/savings/delegated-instrument search for all 12 cases: **NO**.
- Gold-standard legal labels or empirical benchmark authorised: **NO**.

This follow-up narrows the SRO 177 search and prevents an unsupported citation from propagating. It does not close the 12-case legal-source completeness gate.


## 8. Prospective legislative watch — Companies Act 2026 draft (18-Dec-2026)

The 2026 draft-impact pass identified a comparative PDF bearing a Government of Bangladesh / Ministry of Commerce masthead, hosted at:
https://trw.co/wp-content/uploads/2026/12/companies-act-2026-draft-bangladesh-ministry-of-commerce.pdf

The PDF is not an enacted Gazette. Its retrieved host is non-governmental and its original Ministry upload/version history has not yet been authenticated. FBCCI confirms that a Ministry of Commerce representative presented a “Company Act, 1994 (Third Amendment-2026)” proposal at its 7-Sep-2026 consultation:
https://www.fbcci.org/web/news/fbcci-organized-a-meeting-on-the-proposed-amendments-of-the-companies-act-1994

The Financial Express reported on 28-Nov-2026 that the Ministry had unveiled a draft Companies Act 2026:
https://thefinancialexpress.com.bd/home/draft-cos-act-tightens-noose-around-transgressors

The relationship between the September “Third Amendment” consultation version and the later “Companies Act, 2026” draft is not established. Treat as separate draft version records until official revision metadata proves otherwise.

Observed proposal impacts on the 12-case pilot:
- s.81: extension-application wording;
- s.85: express electronic notices and meeting modalities;
- s.159: 21-to-30-day charge-registration proposal;
- new s.181A: electronic accounting records and immutable audit trail;
- s.183 terminology plus new s.183A/183B reporting standards and small-company route;
- s.36 and s.77: penalty/enforcement changes;
- s.210(3): proposed deletion.
No direct s.96 or s.34 amendment was identified in the text searched; this is not confirmation that the final draft leaves them unchanged. No s.190 heading was located in the retrieved PDF text; no inference about s.190 is permitted.

**Research control:** draft text is not an operative legal anchor. Preserve current enacted law for event-date adjudication; store proposal separately; require official Ministry source, revision history, final Gazette and commencement/savings analysis before changing the source resolver.

Detailed mapping: `docs/research/BD_COMPANIES_ACT_2026_DRAFT_IMPACT_ON_12_CASES_v1.md`.
