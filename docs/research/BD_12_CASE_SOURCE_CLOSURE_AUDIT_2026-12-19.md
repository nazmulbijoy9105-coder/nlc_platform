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
