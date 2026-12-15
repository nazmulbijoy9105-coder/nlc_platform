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
