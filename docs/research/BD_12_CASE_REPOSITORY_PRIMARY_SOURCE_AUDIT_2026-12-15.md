# Repository primary-source and factual-bundle audit — 15 December 2026

**Repository:** `nazmulbijoy9105-coder/nlc_platform`  
**Audited branch:** `main` for source/code inventory; research files are committed separately on `research/dual-gate-accountability-dossier-20261215`.  
**Purpose:** determine what primary instruments, captured bytes, source-version metadata and factual evidence already exist before acquiring duplicates.

## Executive result

The repo contains more primary-source material than the earlier research pack reflected, but it does **not** contain a complete original-Gazette archive or actual company evidence for the 12 pilot cases.

- Captured consolidated Companies Act 1994 HTML: present at `capture/companies_act_1994/act-print-788.html`.
- Original Act 24/2020 Gazette PDF: present at `capture/companies_act_1994/amendments/Act-24-2020-Gazette.pdf` (205,042 bytes; companion metadata says SHA-256 `66634fe8f2d520585f39e89a87346898fc2e39daaa4f5cb38343582e37cb5d13`, captured 2026-12-14, product-owner authenticated status).
- Act 7/2020: original 3-page DPP Gazette PDF successfully opened from the official DPP host (https://www.dpp.gov.bd/upload_file/gazettes/35520_31945.pdf); metadata file is present, but PDF is not archived in the repository capture tree. DPP Gazette page confirms 25-Feb-2020; s.1(2) immediate effect and s.8 changes s.85(2)(ch) seal wording.
- SRO 321-Law/1994: official DPP one-page PDF URL recorded and PDF is viewable through the official source; no binary in the repository capture tree; source-acquisition artifact run #485 successfully fetched all recorded source URLs and hashed 85/85 rule rows, but per-file mapping must be exported from its manifest.
- Financial Reporting Act 2015: official DPP Gazette PDF URL recorded in the interval register; no binary in the repository capture tree and no SHA-256.
- No original Companies Act 1994 promulgation Gazette PDF was located in the capture tree. The captured BDLaws consolidated HTML is a cross-check/source snapshot, not the original 1994 Gazette.
- No real company factual evidence bundles were found. Repository evidence models and unit tests provide synthetic fixtures and candidate evidence categories only.



## 1A. Existing GitHub Actions source-acquisition run (verified 15-Dec-2026)

The repository already ran its `85-rule issuer source acquisition` workflow successfully:

- Workflow run: [run #485](https://github.com/nazmulbijoy9105-coder/nlc_platform/actions/runs/49598119235)
- Head branch: `fix/consolidated-source-neon-staging-20261214`; head commit `e60aab59a8904fc22ba92e7a97cd9611190fda85`.
- Job `acquire-official-source-bytes`: completed successfully. The source acquisition, hash-application, 85/85 completeness gate and artifact-retention steps all report success.
- Artifact: `85-rule-source-capture-49b671d9cd64059e5e7e754cd963129d2dc94fff`; 22,237,250 bytes; artifact digest `sha256:83f4ea182a89848b51cc3a3042e6b49c14a10704d720691aa156d8b2ff90d7eb`; expires 15-Mar-2027.
- The workflow's final gate requires 0 failed/rejected source URLs, 0 rule rows missing source URLs and 85/85 primary-source hashes. The successful run therefore establishes that all **recorded** source candidates in that run's interval register were fetched and hashed.

**Important limitation:** this is a downloadable Actions artifact, not a committed source directory on the Git branch. The artifact has not been unpacked and each file has not been individually inspected in this conversation. Its manifest and per-file SHA-256 values must be exported into the research branch and reconciled against the source-version ledger before declaring any particular instrument individually authenticated. The artifact covers recorded URL candidates; it does not prove the register itself is complete or that a source is legally authentic/operative.

## 1. Primary source inventory

| Instrument/source | Repo location / locator | Status | Integrity/version finding |
|---|---|---|---|
| Companies Act 1994 consolidated Bangla text | `capture/companies_act_1994/act-print-788.html`; official URL https://bdlaws.minlaw.gov.bd/act-print-788.html | Captured HTML, not original promulgation Gazette | `capture/companies_act_1994/SHA256SUMS.txt` says SHA-256 `6a15465aa07f84bea0097f5bf1a3c894e51cb9543293f36fced25c8e63745c89`; the 14-Dec source-hash register lists `c383e1154a5a1e5bc2cce000116068b6ea58f151f9c1ff44eb0c3d65d300de3f` for same URL and 2,030,544 bytes. **Mismatch: must reconcile exact bytes/snapshot.** |
| SRO 321-Law/1994 commencement | DPP index https://www.dpp.gov.bd/bgpress/index.php/document/extraordinary_gazettes_monthly/1994-11-03; PDF https://www.dpp.gov.bd/upload_file/gazettes/321-Law-1994.pdf | Official original one-page scan successfully opened and page-image inspected; not stored in repo | DPP index says 10-Nov-1994, p.5033; repo visual review says printed Gazette page date 14-Nov-1994; BDLaws s.1 footnote says SRO dated 10-Nov and commencement 1-Dec-1994. Preserve index-vs-page date discrepancy. PDF OCR is garbled; page-image/manual or certified-copy comparison required. |
| Companies (Amendment) Act 2020, Act 7 | Official DPP index https://www.dpp.gov.bd/bgpress/index.php/document/get_extraordinary/35520; BDLaws-hosted Gazette PDF https://bdlaws.minlaw.gov.bd/upload/act/2020-10-28-11-09-18-Act-No-7-of-2020.pdf; repo metadata `capture/companies_act_1994/amendments/CAPTURE_METADATA_ACT_7_2020_GAZETTE.json` | Gazette text and official index located; metadata says product-owner authenticated; PDF absent from repo capture tree | Act dated 25-Feb-2020; s.1(2) immediate effect. s.8 changes s.85(2)(ch) seal wording; it is not the 14-to-21-day notice amendment. Metadata lacks a PDF SHA-256. |
| Companies (Second Amendment) Act 2020, Act 24 | Repo binary `capture/companies_act_1994/amendments/Act-24-2020-Gazette.pdf`; DPP index https://www.dpp.gov.bd/bgpress/index.php/document/get_extraordinary/37932; official DPP PDF https://www.dpp.gov.bd/upload_file/gazettes/37932_40268.pdf | Original 11-page Gazette binary is in repo; official index identifies 26-Nov-2020, pp.12417–12427 | Companion metadata says 205,042? The repo tree reports 205,042 bytes; metadata's SHA-256 is `66634fe8f2d520585f39e89a87346898fc2e39daaa4f5cb38343582e37cb5d13`. Recompute from the exact committed PDF bytes before relying on the metadata. s.1(2) immediate effect; s.5 amends s.85(1), including notice period. |
| Financial Reporting Act 2015, Act 16 | Interval register source ID `BD_ACT_16_2015_FINANCIAL_REPORTING`; DPP index https://www.dpp.gov.bd/bgpress/index.php/document/extraordinary_gazettes_monthly/2015-09-01; PDF https://www.dpp.gov.bd/upload_file/gazettes/14042_23447.pdf | Original 31-page DPP Gazette PDF successfully opened; binary absent from repo capture tree | Act dated 9-Sep-2015; s.1(2) immediate effect; s.62(b) inserts Companies Act s.190(1A) for public-interest entities. No local binary SHA. |
| English-text publication notification (reported as SRO 177-Law/95, 1-Oct-1995) | Secondary English reproductions cite SRO 177; official DPP October 1995 extraordinary-Gazette index lists SRO 175-Law/95 on 1-Oct-1995, not SRO 177, among its displayed entries | DISCREPANCY — NOT AUTHENTICATED | Do not treat SRO 177 as verified. The index result does not conclusively disprove the secondary citation because the online index may be incomplete; obtain the actual Gazette page/notification and reconcile serial number, date, issuing ministry and text. This concerns s.404 English-text publication, not commencement. |

### Critical source-version correction

There are at least two distinct Companies Act consolidated HTML snapshots in the repository's records. The committed `capture/companies_act_1994/SHA256SUMS.txt` hash and the 14-Dec source-hash-register hash differ despite identical byte count. Do not pick one by recency or propagate either into the 12 case rows until the exact artifact bytes, retrieval metadata and content version are compared. A SHA-256 proves byte identity, not official legal authenticity.

## 2. Twelve-case source/amendment coverage

All 12 cases use the Companies Act 1994 as the candidate principal statute. The 9-Dec operating-interval register still marks every one of these rule-specific operative intervals `UNRESOLVED_RULE_SPECIFIC_INTERVAL`; most rows have no amendment candidates recorded. “No candidate listed” is **not** evidence that no amendment occurred.

| Case | Candidate section | Additional amendment/instrument lead already in repo | Current gap |
|---|---|---|---|
| AGM-001 | s.81 first AGM | SRO 321 commencement only | No amendment candidates in interval register; complete s.81 history and original Gazette chain not closed; confirm proviso and calendar arithmetic |
| AGM-002 | s.81 subsequent AGM | SRO 321 commencement only | Same; separately adjudicate annual-calendar-year, 15-month and Registrar extension |
| AGM-003 | s.85(1)(a) notice | Act 7/2020 s.8 affects s.85(2)(ch) seal wording only; Act 24/2020 s.5(a) amends s.85(1)(a) and replaces 14 with 21 days | Act 24 PDF exists in repo and the official Gazette page-image confirms s.5(a); Act 7 original DPP PDF is web-accessed but not archived locally |
| ACC-001 | s.183 presentation | SRO 321 commencement only | No amendment candidate recorded; check all historical amending Acts and s.183 subclauses |
| ACC-002 | s.190 filing | Financial Reporting Act 2015 s.62(b) inserts s.190(1A) for PIEs | Original Act 16 Gazette inspected: s.62(b) inserts s.190(1A) for PIEs; archive its bytes/hash, screen PIE threshold notifications and later s.190 changes; 30-day trigger remains a separate Companies Act s.190(1) proposition |
| ACC-003 | s.181 books | Official consolidated BDLaws s.181 page opened and reviewed; DPP November 1994 index identifies SRO 321-Law/94 (10-Nov-1994, p.5033), and its official one-page PDF was opened; SRO 321 is commencement only, not the original Act promulgation text | s.181(1)(a)–(d), (2)–(7) decomposed in provisional ACC-003 sheet; no amendment candidate identified in this first pass, but exhaustive amendment/effective-date history and original Act Gazette remain unverified; no per-case Gazette binary/hash assertion |
| AR-001 | s.36 + Schedule X | SRO 321 commencement only; RJSC FAQ/form are procedural sources | No amendment candidate recorded; authenticate Schedule X versions and any delegated filing rules/changes |
| AUD-001 | s.210(6) first auditor | SRO 321 commencement only | No amendment candidate recorded; obtain authoritative full subsection and check any amendment; separate appointment from notification |
| BOD-001 | s.96 board meetings | SRO 321 commencement only | No amendment candidate recorded; complete s.96 amendment history and any company-class exceptions |
| OFF-001 | s.77 office notice | SRO 321 commencement only | No amendment candidate recorded; exact notice subsection, trigger, current prescribed form and delegated procedural changes unresolved |
| CAP-002 | s.159 charge registration | SRO 321 commencement only | No amendment candidate recorded; verify all registrable charge categories, exceptions, extensions and any changes |
| REG-001 | s.34 register of members | SRO 321 commencement only | No amendment candidate recorded; exact register contents, inspection and amendment history unresolved |

**Known cross-case instrument effects:** Act 24/2020 is material to AGM-003's s.85(1)(a) notice proposition. Act 7/2020 also touches s.85 but changes seal wording in s.85(2)(ch), not the notice-day period. Financial Reporting Act 2015 affects ACC-002 via s.190(1A) only for a company qualifying as a PIE; do not apply that overlay to every private company.

## 3. What factual evidence already exists in the repo?

### Actual evidence: none for the 12 company cases

The audited paths contain no permissioned company-specific incorporation certificates, AGM minutes, member registers, notices, courier logs, signed accounts, RJSC receipts, ledgers, auditor appointments, board minutes, office-change filings, charge instruments or register-of-members snapshots for the 12 cases.

### Reusable test evidence / candidate mappings

- `canonical_architecture/evidence_model.py`: candidate document types for AGM, RJSC filings, accounts, books, board minutes, Form VI, Form XVIII and register entries. It is a mapping registry, not proof that evidence exists.
- `canonical_architecture/applicability_model.py`: candidate facts and company-scope conditions; comments explicitly say mappings are not legally verified.
- `tests/unit/test_agm001_deadline_boundaries.py` and `tests/unit/test_agm_statutory_calendar_deadlines.py`: synthetic date vectors, including 31-Jan-2024 → 31-Jul-2025 and deadline+1 day; missing/unknown AGM history tests.
- `tests/unit/test_agm_notice_evidence_gating.py`: synthetic member-roster, notice delivery, written-consent and accidental-omission scenarios.
- `tests/unit/test_accounting_rules_require_verified_evidence.py`: explicit test that raw profile booleans for presentation, filing and books do not prove breach.
- `tests/unit/test_company_charge_profile_mapping.py`: synthetic charge event and provenance completeness tests.
- `tests/unit/test_company_fact_provenance_model.py`: synthetic document-backed and reference-backed facts; uploaded document remains UNVERIFIED until reviewer, timestamp and evidence reference are present.
- `tests/unit/test_legal_evidence_scoring_gates.py`: synthetic test-only release monkeypatches; must never be treated as production legal approval or empirical observations.

## 4. Newly assembled synthetic factual bundles

Companion file: `BD_12_CASE_SYNTHETIC_FACTUAL_FIXTURES_v1.json`.

It contains 12 case packs × 5 scenario fixtures = 60 fixtures:
- sufficient positive;
- sufficient adverse;
- missing material evidence;
- contradictory evidence;
- corrected source/fact requiring reassessment.

Each simulated evidence item is explicitly marked `SYNTHETIC_FIXTURE_ONLY`, `bytes_present=false`, `sha256=null`. Expected outputs are `TEST_EXPECTED_*`, never gold labels. The data is useful for testing input contracts, missingness, contradiction handling and correction propagation, but it is **not a real Bangladesh company dataset** and cannot support empirical accuracy claims.

## 5. Acquisition priority / next source work

1. Reconcile the two Companies Act HTML hashes using exact bytes and capture timestamps; do not overwrite either.
2. Archive SRO 321-Law/1994 original DPP PDF bytes and SHA-256; visual inspection now confirms printed Gazette date 14-Nov-1994, while the DPP index entry is 10-Nov-1994 and the SRO instrument date is 10-Nov-1994. Preserve the three date fields separately.
3. For ACC-003, locate the original Companies Act XVIII of 1994 promulgation Gazette (not merely SRO 321 commencement), reconcile the English SRO 177-Law/95 publication lead, and complete a provision-specific s.181 amendment/corrigendum/transitional search through the relevant case date. The official consolidated s.181 text and DPP November 1994 index were opened for the ACC-003 research sheet; this does not close the source-authentication gate.
3. Add the Act 7/2020 original DPP Gazette PDF to the capture directory and compute SHA-256; official PDF has been opened, but no local copy/hash is yet archived.
4. Verify/recompute Act 24/2020 PDF SHA-256 from the exact committed binary; compare against metadata hash.
5. Archive the opened Financial Reporting Act 2015 Act 16 Gazette PDF and compute SHA-256; s.62(b) and immediate commencement are visible in the official Gazette.
6. For each of the 12 sections, run a Gazette-level search for amendments, substitutions, repeals, corrigenda, delegated rules and saving/transition clauses. Do not infer “no amendments” from an empty candidate array.
7. Populate real evidence only from a permissioned de-identified case corpus or certified issuer/company records. If none can be obtained, label the empirical study a synthetic technical evaluation, not an empirical study of company compliance outcomes.

## 6. Research and production boundary

This audit and fixture pack are research-only. No production rules, score states, release flags, migrations, deployments, customer records or company data are changed.

## 1B. Source-authentication follow-up — 18-Dec-2026

A targeted check of the official Bangladesh Government Press extraordinary-Gazette index produced the following additional findings:

- Official October 1995 index: https://www.dpp.gov.bd/bgpress/index.php/document/extraordinary_gazettes_monthly/1995-10-10. Its displayed entries include SRO 175-Law/95 dated 01-Oct-1995, Ministry of Finance, Gazette page 3177. The displayed October list does not include SRO 177-Law/95.
- Two secondary English reproductions of the Companies Act identify SRO 177-Law dated 01-Oct-1995 as the publication notification: ICNL (https://www.icnl.org/research/library/bangladesh_comp/) and Lawyers & Jurists (https://www.lawyersnjurists.com/article/companies-act-1994-act-no-18-1994-published-notification-no-sro-177-law-dated-1-10-95-ministry-commerce/).
- Section 404 of the official BDLaws consolidated Act says the Government shall publish an English translation by Gazette notification as the Authentic English Text, while the Bangla Act prevails in case of conflict: https://bdlaws.minlaw.gov.bd/act-print-788/section-print-34686.html.
- Official DPP November 1994 extraordinary-Gazette index: https://dpp.gov.bd/bgpress/index.php/document/extraordinary_gazettes_monthly/1994-11-26. Its displayed list identifies SRO 321-Law/94 dated 10-Nov-1994, Ministry of Commerce, page 5033, but does not display the Companies Act itself. This is an extraordinary-Gazette index; absence from this one monthly list is not proof that the Act was not published in another Gazette series or date.
- The official DPP September 1994 extraordinary-Gazette index (https://www.dpp.gov.bd/bgpress/index.php/document/extraordinary_gazettes_monthly/1994-09-15) displays entries from 01-Sep through 29-Sep-1994, but does not display Act XVIII of 1994 or a 12-Sep-1994 Act entry. This is still only the extraordinary-Gazette index; the Act could be in another Gazette series or an incompletely indexed issue.\n- Targeted official-domain searches did not locate the original promulgation Gazette for Act XVIII of 1994 or an official SRO 177 record. This is a bounded negative search, not proof of non-publication or non-existence.

**Disposition:** (1) SRO 321-Law/94 remains the identified commencement instrument; (2) the original Act promulgation Gazette remains NOT LOCATED; (3) the s.404 English-text publication notification has a serial-number discrepancy (SRO 177 secondary citation vs SRO 175 in the official index on the same date); (4) neither SRO 175 nor SRO 177 may be substituted for the other without inspecting the Gazette instrument itself. Keep both propositions unresolved pending primary-page inspection or certified Government Press/Legislative Division copy.

**Source boundary:** index metadata and consolidated statutory text establish what those pages display; they do not establish the complete contents of an uninspected Gazette issue. No PDF bytes or SHA-256 for the original Act Gazette or either SRO 175/177 notice were obtained in this follow-up.


## 5. Official DPP index follow-up — 18-Dec-2026

The October 1995 DPP extraordinary-Gazette month index was inspected directly:
https://dpp.gov.bd/bgpress/index.php/document/extraordinary_gazettes_monthly/1995-10-10

The displayed 1-Oct-1995 entry is SRO 175-Law/95, Ministry of Finance, p.3177. The displayed October list also includes SRO 178 and 180 on 10-Oct, SRO 182/183 on 23-Oct, SRO 184 on 28-Oct, SRO 179/185 on 29-Oct and SRO 74 on 30-Oct. It does **not** display SRO 177-Law/95 dated 1-Oct-1995 from the Ministry of Commerce, as repeatedly asserted in secondary English reproductions of the Act.

This is a confirmed discrepancy in the displayed DPP index, not proof that SRO 177 never existed. The index may be incomplete or the notice may be in another Gazette series/date. The s.404 English-text publication notification therefore remains unauthenticated; do not replace it with SRO 175 or another nearby serial without inspecting the actual Gazette page and matching subject, ministry and text.

The DPP September 1994 extraordinary-Gazette index was also inspected:
https://www.dpp.gov.bd/bgpress/index.php/document/extraordinary_gazettes_monthly/1994-09-15

Its displayed entries run from 1-Sep (SRO 264-Law/94) through 29-Sep (SRO 282-Law/94) and do not identify the promulgation Gazette for Companies Act XVIII of 1994. This does not exhaust the regular Gazette series, bound volumes or physical archive. The original promulgation Gazette remains NOT LOCATED.

**Corrected parent-statute source status:**
- Enactment: Act XVIII of 1994; BDLaws heading states 12-Sep-1994; original Gazette page not obtained.
- Commencement: SRO 321-Law/1994; DPP index/instrument date 10-Nov-1994; scanned masthead previously read as 14-Nov-1994; commencement 1-Dec-1994. Preserve all three date fields.
- English translation: s.404 publication notice repeatedly cited as SRO 177-Law/95 dated 1-Oct-1995; primary instrument not authenticated and DPP October index does not display that entry.
- The Bangla enacted text remains the controlling text in any conflict under s.404.

No change to the source-completeness gate: 12-case legal-source completeness remains NOT PASSED; no gold-standard labels or benchmark execution are authorised.


## 6. Proposed Companies Act 2026 — prospective impact review (18-Dec-2026)

A later comparative draft PDF bearing a Government of Bangladesh / Ministry of Commerce masthead was reviewed. The retrieved copy is hosted on a non-government website; official Ministry-hosted binary, document identifier, revision metadata and hash have not been authenticated. FBCCI's official website confirms a 7-Sep-2026 consultation on a proposal titled “Company Act, 1994 (Third Amendment-2026)”; the Financial Express reported on 28-Nov-2026 that the Ministry had unveiled a draft Companies Act 2026. The exact relationship between the September consultation draft and later replacement-Act comparative PDF is unresolved.

The comparative draft proposes changes relevant to the pilot:
- s.81 extension-application wording;
- s.85 express electronic notice/meeting modes;
- s.159 charge-registration period from 21 to 30 days;
- new s.181A electronic accounting and immutable audit-trail records;
- new s.183A financial-reporting standards framework and s.183B small-company reporting route;
- penalty/enforcement changes in ss.36 and 77;
- deletion of s.210(3), while the visible s.210(1)-(2) wording is retained.

The comparative text appears to preserve core s.181 duties and its 12-year retention wording. The new s.181A retention cross-reference to proposed s.339 (five years in the draft rationale) requires careful reconciliation with s.181(5) and the longest-period rule. No direct s.96 or s.34 amendment was identified in the text reviewed; absence from the inspected comparative table is not proof of no amendment.

**Disposition:** all proposed changes are draft-only and non-operative. They must not alter historical benchmark legal labels or current compliance conclusions. Record the proposal in a separate proposal layer and require official Ministry copy, revision history, final enactment and commencement/savings clauses before updating the operative source resolver.

Detailed case-by-case impact: `docs/research/BD_COMPANIES_ACT_2026_DRAFT_IMPACT_ON_12_CASES_v1.md`.


## 9. Primary-source artifact integrity reconciliation — 18-Dec-2026

The existing Actions artifact #16908855302 was downloaded again on 18-Dec-2026. Its 22,237,250-byte ZIP SHA-256 was independently reproduced as `83f4ea182a89848b51cc3a3042e6b49c14a10704d720691aa156d8b2ff90d7eb`. The ZIP contains 56 files; its acquisition manifest records 51 unique URLs captured and zero failed/rejected URLs. Its hash-application report records 85/85 rule rows with a primary-source hash but expressly warns that hashes do not establish authenticity or legal effect. Artifact expiry is 15-Mar-2027; this is not permanent archival.

Four PDF binaries were extracted, verified as PDFs and re-hashed:
- SRO 321-Law/1994: 73,337 bytes; `d6635802c5a1c18623cd3641d2e9905e81b4acdd57685ad1b56eeba3c3bc21ba`.
- Act 7/2020: 107,115 bytes; `e77a7a1d045cdb7d8d234aa0be7acf70055181b8e666c709d808462c8f60dfb5`.
- Act 24/2020: 205,042 bytes; `66634fe8f2d520585f39e89a87346898fc2e39daaa4f5cb38343582e37cb5d13`.
- FRA 2015: 252,664 bytes; `4521930145d4d1af972f12bce4e16d7b9c92393ef1993578f3270c3940e66242`.

The artifact's Companies Act consolidated HTML copy `SRC-618b6f0bce839c6c.html` is 2,030,544 bytes and hashes to `2db897f169eb0753435b21b816e5eef13b29351ae49a45705b90ad5fa08146b8`, matching the prior source-register/Actions value. This does not reconcile the different `SHA256SUMS.txt` value or the other historical source-register value; those exact snapshots remain to be retrieved and compared.

The artifact does not contain named binary captures for SRO 179/2020, SRO 34/2023, SRO 35/2023, SRO 36/2023, SRO 291/2023 or draft SRO 223/2023. Those remain binary/hash pending. The current container's direct DNS download attempt to DPP and Legislative Division object-storage hosts failed; this is an environment limitation, not proof that the sources are unavailable.

Detailed per-file provenance, limitations and gate table: `docs/research/BD_PRIMARY_SOURCE_CAPTURE_INTEGRITY_RECONCILIATION_2026-12-18.md`.
