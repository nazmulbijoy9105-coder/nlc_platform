# PIE temporal applicability matrix — ACC-002 (research draft v1)

**Research branch:** `research/dual-gate-accountability-dossier-20261215`  
**Prepared:** 19 December 2026  
**Status:** `SOURCE_INVENTORY_RECONCILED; TEMPORAL_LEGAL_EFFECT_OPEN; COUNSEL_APPROVAL_PENDING`  
**Purpose:** preserve the identified source sequence and prevent a static PIE threshold from being applied across reporting periods. This is a research control, not a legal opinion, a company-specific PIE determination, or an approved rule configuration.

## 1. Controlling separation

Companies Act 1994 s.190(1) remains the filing-timing proposition: filing within 30 days after the accounts are presented at the AGM, with the statutory no-AGM fallback. Section 190(1A), inserted by Financial Reporting Act 2015 s.62(b), is a separate PIE standards condition. It does not replace or change the s.190(1) 30-day trigger.

The PIE screen under FRA 2015 s.2(8) must separately test:
- statutory status categories;
- preceding-financial-year revenue against the threshold legally applicable to that measurement period;
- the combined route, including the statutory any-two structure for workforce, assets and liabilities excluding shareholders' equity; and
- other statutory inclusions under s.2(8)(b).

Private-company status alone neither establishes nor excludes PIE status. Missing facts or unresolved temporal law produce `PIE_STATUS_UNRESOLVED`, not a negative classification.

## 2. Source sequence and temporal controls

| Source | Verified archive identity / locator | Stated rule or threshold | Date information presently recorded | Temporal treatment |
|---|---|---|---|---|
| SRO 179/FRC/FRM/Notification/2020-01 | `BD_FRC_SRO_179_2020_Gazette.pdf`; Gazette p.6771; SHA-256 in binary manifest | Revenue Tk 5 crore; assets Tk 3 crore; liabilities excluding equity Tk 1 crore | Instrument dated 11-Mar-2020; Gazette publication 06-Jul-2020 | Earlier threshold set. Exact legal commencement, interaction with later instruments, and relevant preceding-year measurement date require counsel determination. Do not use instrument date and Gazette date interchangeably. |
| SRO 34-Ain/2023 | `BD_FRC_SRO_34_2023_Gazette.pdf`; Gazette p.2325; SHA-256 in binary manifest | Preceding-year annual revenue threshold Tk 50 crore | Instrument dated 08-Feb-2023; Gazette publication 16-Feb-2023; instrument described as taking immediate effect | Later revenue threshold source. Preserve the immediate-effect wording; counsel must determine its temporal application to a financial year/measurement date already underway or completed. |
| SRO 35-Ain/2023 | `BD_FRC_SRO_35_2023_Gazette.pdf`; Gazette p.2327; SHA-256 in binary manifest | Total assets Tk 30 crore | Instrument dated 08-Feb-2023; Gazette publication 16-Feb-2023; instrument described as taking immediate effect | Later assets threshold source. Same temporal issue; do not assume selection based only on assessment date or data-ingestion date. |
| SRO 36-Ain/2023 | `BD_FRC_SRO_36_2023_Gazette.pdf`; Gazette p.2329; SHA-256 in binary manifest | Total liabilities excluding shareholders' equity Tk 10 crore | Instrument dated 08-Feb-2023; Gazette publication 16-Feb-2023; instrument described as taking immediate effect | Later liabilities threshold source. Same temporal issue; do not assume selection based only on assessment date or data-ingestion date. |
| Draft SRO 223-Ain/2023 | `BD_FRC_SRO_223_2023_DRAFT_Gazette.pdf`; Gazette pp.9975–9976 | Proposed minimum-workforce rule | Instrument dated 12-Jul-2023; Gazette publication 26-Jul-2023 | Draft only. Exclude from operative rule selection. Retain solely as legislative/regulatory history. |
| SRO 291-Ain/2023 | `BD_FRC_SRO_291_2023_FINAL_Gazette.pdf`; printed Gazette pp.14639–14640 (corrected after visual inspection; prior reference 14111–14112 was erroneous); SHA-256 in binary manifest | Final minimum-workforce regulation; 50 persons; described workforce includes permanent, temporary, casual, contractual and outsourced paid/profit-sharing persons; FRC scrutiny/record-demand and listing powers are reported | Instrument dated 19-Oct-2023; Gazette publication 23-Oct-2023 | Final instrument, not the draft. Independent SHA-256, byte-count and two-page PDF checks passed. Rendered page images visually show Bangladesh Gazette (Extra), 23-Oct-2023, SRO 291-Ain/2023 dated 19-Oct-2023, and the 50-person minimum-workforce clause; Bengali numeric-marker extraction was a false negative. Official-register cross-check, qualified translation, commencement/effective-date analysis and counsel determination of FRC listing effect remain open. |

**Important:** the exact SHA-256 values, HTTP 200 responses, PDF magic bytes and page counts are recorded in `source_archive/fra_frc/FRC_GAZETTE_BINARY_MANIFEST.json`. They establish archived-byte integrity only. They do not establish the correct temporal rule, legal effect, authenticity of every textual proposition, completeness of amendments, or counsel approval.

## 3. Temporal decision table — do not silently resolve

| Question | Present status | Required evidence / reviewer decision | Engine state until resolved |
|---|---|---|---|
| Does SRO 179's threshold continue until the 2023 instruments' legally effective transition point? | OPEN | Bangla operative clauses; relevant Gazette publication and commencement rules; counsel analysis of repeal, substitution or supersession | `PIE_THRESHOLD_VERSION_UNRESOLVED` |
| For each 2023 instrument stating immediate effect, what is the legally relevant effective date? | OPEN | Authenticated complete Gazette text and counsel determination of instrument date versus publication/commencement | `PIE_THRESHOLD_VERSION_UNRESOLVED` |
| Which threshold version applies where the preceding financial year-end predates, coincides with, or follows 16-Feb-2023? | OPEN | Counsel-selected temporal connecting factor: measurement date, financial-year period, determination date, or other legally supported rule | `PIE_TEMPORAL_BOUNDARY_REVIEW` |
| Does the revenue route use the threshold at the end of the preceding financial year or another legally selected date? | OPEN | FRA s.2(8)(a)(vi) Bangla text, SRO text and counsel interpretation | `PIE_TEMPORAL_BOUNDARY_REVIEW` |
| How do the asset/liability threshold criteria interact with the statutory any-two formula and workforce criterion? | OPEN | Exact Bangla text of FRA s.2(8), each SRO, and final SRO 291; independent reviewer signoff | `PIE_COMBINED_ROUTE_UNRESOLVED` |
| Is FRC listing constitutive, declaratory, evidentiary or administrative for PIE status? | OPEN | FRA and SRO 291 full text, relevant authoritative decisions/practice, counsel opinion | `PIE_LISTING_EFFECT_UNRESOLVED` |
| Does SRO 291 apply to workforce measured at a prior financial-year end before its commencement/publication? | OPEN | Final regulation commencement clause, transition wording (if any), and counsel analysis | `PIE_WORKFORCE_TEMPORAL_UNRESOLVED` |
| Can SRO 223 be used as the operative workforce rule? | NO | Draft/final source comparison; final SRO 291 is the candidate operative instrument | Exclude SRO 223 from operative evaluation |

## 4. Required synthetic boundary cases

Keep the existing `BD_PIE_THRESHOLD_BOUNDARY_TEST_PLAN_v1.md` vectors, but do not freeze their expected legal labels until counsel resolves the temporal and interpretive questions above. At minimum, run the same values across:
1. measurement periods wholly before the 2023 threshold change;
2. measurement periods wholly after the 2023 threshold change;
3. a preceding financial year ending before 16-Feb-2023 but assessed after that date;
4. a preceding financial year ending on 16-Feb-2023;
5. a preceding financial year ending after 16-Feb-2023;
6. workforce measurement before and after the legally determined commencement of SRO 291;
7. equality and one-unit-above/below boundaries for every monetary threshold; and
8. incomplete or contradictory workforce evidence, including outsourced and non-payroll workers.

For each vector preserve the input measurement date, reporting period, assessment date, selected source version, legal reviewer rationale, evidence provenance and abstention state. Do not hard-code a threshold solely from the current calendar date.

## 5. Source-integrity follow-up required before closure

- Recompute SHA-256 from each committed PDF byte stream and compare against the manifest, independently of the acquisition-time hash.
- COMPLETED 19-Dec-2026: rendered both archived SRO 291 pages and visually confirmed Gazette title/date, SRO number/date, printed pages 14639-14640 and the visible 50-person minimum-workforce clause. Still required: compare against the official Legislative Division register and obtain qualified Bangla legal interpretation of the full workforce definition and commencement/effect.
- Record the reviewer, inspection date, page-level observations and any OCR/text-extraction discrepancy. A marker mismatch alone is not proof of an invalid instrument.
- Confirm the source register's SRO 291 title and identifier against the Gazette image, not merely the filename.
- Keep SRO 223 as draft history and SRO 291 as the final instrument.
- Reconcile all six manifest entries with the source-version ledger and preserve any discrepancy as a separate unresolved item.
- Obtain independent Bangladesh counsel approval of the temporal connecting factor and legal effect before promoting any status to an approved rule.

## 6. ACC-002 decision and release guard

ACC-002-L1 (Companies Act s.190(1) filing deadline) and ACC-002-L2 (s.190(1A) PIE standards condition) remain separate adjudication propositions.

A company must not be labelled non-PIE merely because one threshold fact is missing. A PIE classification must not be approved until the applicable route, threshold version, relevant measurement period, source text, factual evidence and any FRC listing issue have been resolved. Where the legal or factual gate is incomplete, preserve `PIE_STATUS_UNRESOLVED` and withhold the dependent s.190(1A) conclusion. This does not prevent a separately supported s.190(1) filing-deadline assessment.

**No production rules, migrations, score release flags, production data or deployments are changed by this research matrix.**
