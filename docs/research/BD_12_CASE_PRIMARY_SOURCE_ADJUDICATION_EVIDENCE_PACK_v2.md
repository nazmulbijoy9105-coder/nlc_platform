# 12-Case Primary-Source, Adjudication and Evidence Pack — v2
**Snapshot:** 15 December 2026  
**Branch:** `research/dual-gate-accountability-dossier-20261215`  
**Status:** Research protocol and adjudication workpapers. NOT a legal opinion, completed source authentication, completed independent review, frozen gold standard, or executed benchmark.

## 0. Integrity decision — read first

This pack deliberately distinguishes (A) official-source discovery, (B) byte integrity, (C) publisher/authenticity verification, (D) completeness of amendment history, (E) legal interpretation, (F) factual proof, and (G) reviewer-authorised gold labels. They are not interchangeable.

**What is established:** official Bangladesh Laws (BDLaws) consolidated Act pages and selected official section pages are discoverable; the DPP Government Press index identifies the 26-Nov-2020 Gazette for Act 24 of 2020; BDLaws exposes the amendment footnote for section 85. A prior repository capture records one SHA-256 for the same consolidated Act artifact against all 12 rows.

**What is NOT established:** original 1994 Act Gazette / commencement instrument contents and complete amendment-by-amendment Gazette chain for every provision; publisher-signed authenticity of the repository-captured file; all historical operative intervals; every rule's dependencies and exceptions; any actual company facts/evidence; independent counsel approvals; any gold-standard labels; or any benchmark execution.

The shared hash is a checksum for one captured file, **not 12 independent source authentications** and not proof of legal authenticity. The official BDLaws consolidated text is an official legal-text source, but it does not replace obtaining and checking the underlying Gazette instruments where the research question requires publication, commencement, or historical version proof.

**Freeze status:** freeze the *case definitions, protocol, evidence schema and unresolved status* only. Do NOT freeze substantive gold-standard decisions. All 12 are assigned provisional `GOLD_REVIEW`; where the source chain itself is inadequate for the intended event date, use `EXCLUDED_SOURCE_FAILURE` for that particular run. No case is approved for legal scoring.

## 1. Primary-source authentication register

| Authority / instrument | Official record located | What it supports | What remains open |
|---|---|---|---|
| Companies Act 1994, Act XVIII of 1994 | [BDLaws consolidated Act](https://bdlaws.minlaw.gov.bd/act-print-788.html) | Official consolidated Bangla text and amendment annotations | Obtain original Act Gazette, exact SRO 321-Law/94 and SRO 177-Law/95 instruments; reconcile enactment, publication, commencement and any retrospective dates |
| SRO 321-Law/94, 10-Nov-1994 | [DPP November 1994 Gazette index](https://www.dpp.gov.bd/bgpress/index.php/document/extraordinary_gazettes_monthly/1994-11-03); [DPP archive mirror metadata](https://commons.wikimedia.org/wiki/File:%E0%A6%AC%E0%A6%BE%E0%A6%82%E0%A6%B2%E0%A6%BE%E0%A6%A6%E0%A7%87%E0%A6%B6_%E0%A6%97%E0%A7%87%E0%A6%9C%E0%A7%87%E0%A6%9F%2C_%E0%A6%85%E0%A6%A4%E0%A6%BF%E0%A6%B0%E0%A6%BF%E0%A6%95%E0%A7%8D%E0%A6%A4%2C_%E0%A7%A7%E0%A7%AF%E0%A৯৪-%E0%A১১-%E১০_-_%Eবাণিজ্য_মন্ত্রণালয়.pdf) | Index identifies instrument/date/ministry/page 5033 | Obtain original DPP PDF and transcribe operative text; do not infer commencement solely from index |
| SRO 177-Law, 01-Oct-1995 | Identified in secondary reproductions as publication notice | Candidate source trail only | Not accepted as authenticated until official DPP Gazette copy and exact legal effect are checked |
| Companies (Amendment) Act 2020, Act 7 of 2020 | [Official BDLaws text](https://bdlaws.minlaw.gov.bd/act-print-1308.html) | Act dated 25-Feb-2020; s.1(2) says immediate effect; its s.6 and s.7 alter s.85(1)(b)/(k), and other changes | Obtain corresponding DPP Gazette scan and confirm exact section 85 effect on event date |
| Companies (Second Amendment) Act 2020, Act 24 of 2020 | [Official DPP Gazette index, 26-Nov-2020, pp.12417–12427](https://www.dpp.gov.bd/bgpress/index.php/document/get_extraordinary/37932); [BDLaws s.5 text](https://bdlaws.minlaw.gov.bd/act-print-1353/section-print-50118.html) | s.5(a) replaces “fourteen” with “twenty-one” in s.85(1)(a); s.5(b) changes notice particulars; s.1(2) immediate effect is to be checked in the full Act | Download/retain original Gazette PDF, authenticate bytes, transcribe all clauses, establish precise commencement and any saving/transition effect |
| Current s.85 consolidated annotation | [BDLaws s.85](https://bdlaws.minlaw.gov.bd/act-788/act-part-print-355.html) | Amendment annotation identifies “twenty-one” substituted for “fourteen” by Act 24/2020 s.5(a); Act 7/2020 amendments are separately annotated | Check complete subsection text, short-notice consent, accidental omission, notice service and all relevant exceptions against Gazette |
| RJSC procedure / Schedule X | [RJSC official e-services FAQ](https://ebrs.roc.gov.bd/public/faqs); [official Schedule X form](https://roc.gov.bd/sites/default/files/files/roc.portal.gov.bd/forms/6ad39f2f_1cd0_4910_acce_7f477f3def68/RJSC_Schedule%20X.pdf) | Administrative filing guidance and form identity | Determine whether current procedural rules/notifications amend operational mechanics; do not treat FAQ alone as statute |
| Bangladesh Code | [About Bangladesh Code](https://www.bdcode.gov.bd/about-bangladesh-code.html) | Government describes Gazette publication as first step and Code as consolidated Acts | Does not eliminate need to obtain relevant Gazette instruments for source authentication |

**Authentication fields required for every authority:** exact title and instrument number; issuer; Gazette type/date/issue/page; official DPP URL; original file bytes; SHA-256; retrieval timestamp; signature/seal or archive provenance where available; transcription; OCR/manual comparison; language; amendment target; commencement clause; commencement date; saving/transition clause; reviewer; second-person verification. A URL or hash alone is insufficient.

## 2. Twelve independent legal adjudication sheets

Each sheet is independent: adjudicate the legal proposition and source chain separately from the factual bundle. “Candidate rule” is not a finding of law. Each reviewer must record their own conclusion before seeing the other's.

### Sheet AGM-001 — First AGM timing
- **Candidate anchor:** Companies Act 1994, s.81(1), including the first-AGM proviso; official consolidated text: [Act / s.81](https://bdlaws.minlaw.gov.bd/act-788/act-part-print-355.html).
- **Question:** What is the first AGM deadline for this company, and how does the first-AGM proviso interact with the annual-calendar-year and 15-month rules?
- **Proposition to adjudicate:** the first-AGM rule is a distinct temporal branch; do not apply the subsequent-AGM interval mechanically. The repository seed's “18 months” assertion is unverified until exact proviso transcription and source history are checked.
- **Legal dependencies:** incorporation date; company class; first AGM status; statutory calendar convention; any court/Registrar extension authority if applicable; Articles only where legally relevant.
- **Known failure modes:** treating 18 months as approved; month-end clamping; confusing “within 18 months” with an annual-cycle rule; using current law for a historical event without versioning.
- **Required evidence:** certificate of incorporation; certified RJSC company profile; full AGM history; notices/service; minutes; attendance; filed returns; any court order or legally effective extension; Articles.
- **Provisional label:** GOLD_REVIEW. No deadline calculation or adverse conclusion may be gold-labelled yet.

### Sheet AGM-002 — Subsequent AGM timing / extension
- **Candidate anchor:** s.81(1), including annual-calendar-year, no-more-than-15-months-between-successive-AGMs and any extension proviso.
- **Question:** Were both statutory temporal constraints satisfied for the relevant cycle, and was any extension legally available, validly sought and granted?
- **Proposition to adjudicate:** test the annual-calendar-year and inter-AGM maximum as separate constraints; do not let the first-AGM proviso change later cycles.
- **Dependencies:** previous AGM date; current year; full AGM history; company status; valid extension instrument and scope; any court order.
- **Required evidence:** incorporation certificate; complete certified AGM minutes and dates; notices/service; attendance; extension application/order; RJSC filing acknowledgements; Articles.
- **Provisional label:** GOLD_REVIEW. Missing historical meetings or extension records mean unresolved, not breach.

### Sheet AGM-003 — AGM notice period
- **Candidate anchor:** s.85(1)(a), read with s.85(1) and applicable exceptions/consent provisions.
- **Confirmed amendment lead:** Act 24 of 2020, s.5(a), substituted 21 days for 14 days; BDLaws annotation and DPP Gazette index identify the change. Act 7 of 2020 is a separate instrument affecting other s.85 clauses.
- **Temporal branch:** before the effective date of Act 24/2020 use the prior 14-day text if confirmed by the Gazette; on/after the effective date use 21 days. Exact event-date commencement and saving analysis must be documented.
- **Dependencies:** AGM type; event date; notice date and method; full list of persons entitled; service rule; consent for short notice; accidental omission/non-receipt qualification.
- **Required evidence:** final notice; member register at notice date; dispatch logs and postal/courier/email proof; delivery failures/returns; written short-notice consents; minutes; attendance; relevant Articles.
- **Provisional label:** GOLD_REVIEW. No breach from a missing notice upload alone.

### Sheet ACC-001 — Accounts presented at AGM
- **Candidate anchor:** s.183(1) and (2), read with s.81; [official s.183](https://bdlaws.minlaw.gov.bd/act-print-788/section-print-33572.html).
- **Question:** Were the required financial statements for the correct accounting period laid before the company at the AGM?
- **Dependencies:** AGM occurred; company type; accounting period; first/subsequent accounts; foreign business/interest and statutory time qualifications; applicable accounting period.
- **Separate acts:** preparation, board approval, audit, signing and presentation are different propositions.
- **Required evidence:** signed statements; board approval; auditor report; AGM agenda/notice; minutes expressly recording presentation; attendance; date/period metadata.
- **Provisional label:** GOLD_REVIEW. Do not use s.190 filing deadline as the presentation anchor.

### Sheet ACC-002 — Accounts filed with Registrar
- **Candidate anchor:** s.190(1), with all provisos and accompanying-document requirements; [official s.190](https://bdlaws.minlaw.gov.bd/act-788/section-33579.html?lang=en).
- **Question:** Were the statutory accounts and required accompanying documents filed within the correct 30-day trigger window?
- **Trigger branches:** if AGM held, compute from presentation at AGM; if no AGM, assess the statutory fallback date (latest date on which AGM ought to have been held). Keep private-company provisos and access rules separate.
- **Dependencies:** applicable company type; AGM/presentation facts; statutory AGM due date; signed accounts; auditor/director reports; required attachments; filing method/receipt.
- **Required evidence:** signed accounts; auditor report; directors' report; AGM minutes or no-AGM chronology; RJSC submission receipt with timestamp; defect/return notices; certified registry extract.
- **Provisional label:** GOLD_REVIEW. Distinguish submission, acceptance, rejection and registration; RJSC FAQ is not a substitute for s.190.

### Sheet ACC-003 — Books of account
- **Candidate anchor:** s.181(1)–(5); [official s.181](https://bdlaws.minlaw.gov.bd/act-788/section-33570.html?lang=en).
- **Question:** Which specific duty is alleged: proper books, true/fair description and adequate explanation, location, branch books/returns, or retention of books/vouchers?
- **Dependencies:** company type; principal place of business; branch operations; permitted alternative storage; Board/Registrar requirements; relevant period; retention start/end; statutory exceptions.
- **Required evidence:** ledgers; journals; vouchers; accounting-system exports; location evidence; board resolution/notice for alternative location; branch returns; retention policy; deletion logs; auditor inspection records.
- **Provisional label:** GOLD_REVIEW. A single boolean “books kept” cannot represent the composite provision.

### Sheet AR-001 — Annual return / Schedule X
- **Candidate anchor:** s.36 read with Schedule X; [official Schedule X form](https://roc.gov.bd/sites/default/files/files/roc.portal.gov.bd/forms/6ad39f2f_1cd0_4910_acce_7f477f3def68/RJSC_Schedule%20X.pdf); [RJSC FAQ](https://ebrs.roc.gov.bd/public/faqs).
- **Question:** What exact statutory filing duty and deadline apply to this company and return?
- **Critical separation:** distinguish the statutory s.36/Schedule X obligation from RJSC filing procedure. The FAQ's 21-day description is administrative corroboration, not a substitute for the operative Act and schedule. Never cite s.190 as the source of the Schedule X 21-day period.
- **Dependencies:** AGM date; company class; annual-return contents; signatory; relevant Schedule X version; current filing procedure; any legally relevant extension.
- **Required evidence:** AGM minutes; completed Schedule X; member/director particulars at relevant date; signatory authority; portal submission receipt; RJSC acknowledgement/defect notice; certified company file.
- **Provisional label:** GOLD_REVIEW. Missing uploaded form does not establish that no filing occurred.

### Sheet AUD-001 — First auditor appointment
- **Candidate anchor:** s.210(6), subject to exact full-subsection transcription and company-class analysis; [official s.210](https://bdlaws.minlaw.gov.bd/act-788/section-33854.html?lang=en).
- **Question:** Who had the duty to appoint the first auditor, by what trigger and deadline, and what statutory consequence/alternative applies if they did not?
- **Dependencies:** incorporation date; company class; first auditor status; board action; member action if statutory fallback applies; auditor eligibility/consent; separate notification duties under other subsections.
- **Required evidence:** incorporation certificate; board minutes/resolution; appointment letter; auditor consent and eligibility; member meeting minutes; appointment/notification filing; RJSC receipt.
- **Provisional label:** GOLD_REVIEW. Do not conflate appointment with separate filing/notification duties.

### Sheet BOD-001 — Board meeting frequency
- **Candidate anchor:** s.96; [official Act / management provisions](https://bdlaws.minlaw.gov.bd/act-788/act-part-print-355.html).
- **Question:** Was there at least one board meeting in every three-month interval and at least four meetings in each relevant year, as the operative text requires?
- **Dependencies:** company class and any statutory exception; full year/window boundaries; date/time and legal status of each meeting; adjournments; quorum; records completeness.
- **Required evidence:** all board notices; dispatch evidence; signed minutes; attendance; quorum; board register; adjournment records; certified company books.
- **Provisional label:** GOLD_REVIEW. “Last meeting date” alone cannot prove a complete absence of meetings.

### Sheet OFF-001 — Registered-office change notice
- **Candidate anchor:** s.77, but exact change-notice subsection, trigger and deadline must be verified from complete operative text before use.
- **Question:** What event legally constitutes a change, when does the statutory notice period begin, who must notify, to whom, using which form, and what counts as filing?
- **Dependencies:** full s.77; company class; physical move date vs decision date; board/member authority; Form VI version; RJSC receipt; any procedure changes.
- **Required evidence:** board resolution; lease/ownership/occupancy records; actual move evidence; old/new address proof; Form VI; dispatch and portal receipt; RJSC acknowledgement/defect notice; certified extract.
- **Provisional label:** GOLD_REVIEW. The 28-day proposition is not approved merely because the rule seed says so.

### Sheet CAP-002 — Charge registration
- **Candidate anchor:** s.159(1) and relevant following subsections/provisos; [official s.159](https://bdlaws.minlaw.gov.bd/act-788/section-33506.html).
- **Question:** Is this instrument a mortgage/charge within the statutory registrable categories, what is the creation date, and is the 21-day filing rule or an exception/extension applicable?
- **Dependencies:** legal classification of security; asset/location; chargee; instrument execution/creation; statutory category; excluded charge; court extension; filing form; relevant amendment/version.
- **Required evidence:** executed charge instrument; facility/security agreement; asset title/description; board approval; creation/perfection evidence; Form XVIII; portal submission and RJSC receipt; court extension order; registry extract.
- **Provisional label:** GOLD_REVIEW. Do not apply 21 days to every instrument labelled “charge”.

### Sheet REG-001 — Register of members
- **Candidate anchor:** s.34(1) and related subsections; official consolidated Act.
- **Question:** Was the register of members maintained with the legally prescribed particulars and updated as required?
- **Scope restriction:** this case tests the register of members only. It does not test every statutory register under the Companies Act.
- **Dependencies:** company type; member/share transactions; prescribed contents; register location; inspection/rectification orders; dates of allotment/transfer/cessation.
- **Required evidence:** register of members at dated snapshots; share allotment/transfer instruments; board resolutions; share certificates; returns/filings; inspection record; rectification orders; audit trail.
- **Provisional label:** GOLD_REVIEW. A missing upload is not evidence that the register was not maintained.

## 3. Factual-evidence test bundle contract

No real company evidence has been supplied in this repository pilot. The following are **test-bundle specifications**, not fabricated company records or observed facts. Populate each case with a de-identified, permissioned real bundle or clearly synthetic fixtures. Synthetic fixtures may test code paths but cannot be used to claim real-world legal accuracy.

Every evidence item must include: `evidence_id`, `case_id`, `predicate_id`, `document_type`, `issuer`, `issuer_authority`, `original_or_copy`, `certification_status`, `capture_method`, `created_at`, `received_at`, `valid_from`, `valid_to`, `hash_algorithm`, `sha256`, `source_location`, `completeness`, `contradiction_group`, `reviewer`, `review_status`, `privacy_basis`, `redaction_log`. Preserve the original and the transformation/OCR record separately.

| Case | Positive/affirmative evidence bundle | Negative/contradictory evidence test | Missingness trap / withholding test |
|---|---|---|---|
| AGM-001 | incorporation certificate; complete AGM register; first AGM minutes; notice and service; RJSC filing | alleged earlier meeting vs corrected minutes; conflicting incorporation date | missing AGM upload must not be treated as proof no AGM |
| AGM-002 | prior and current AGM minutes; complete year history; extension application/order | extension request without grant; order with different period | incomplete meeting history -> GOLD_REVIEW |
| AGM-003 | notice, member register, timestamped dispatch/delivery, AGM date, short-notice consents | notice date conflicts with courier log; member omitted; consent disputed | no uploaded notice != no notice served |
| ACC-001 | signed financial statements; auditor report; board approval; minutes recording presentation | draft vs final accounts; presentation date conflicts | audit completion does not prove AGM presentation |
| ACC-002 | full filing package; timestamped RJSC receipt; AGM presentation/no-AGM timeline | portal draft vs submitted receipt; rejected filing | no receipt in customer upload != no filing in RJSC |
| ACC-003 | ledgers, vouchers, branch books, storage-location records, retention logs | ledger gap; alternative location order; branch records discrepancy | one missing ledger is not proof all books absent |
| AR-001 | Schedule X, member/director snapshot, signature, RJSC receipt | form date vs submission timestamp; rejected form | no form upload != non-filing |
| AUD-001 | incorporation date; appointment resolution; consent; auditor eligibility; RJSC notification | board resolution unsigned; appointment date disputed | appointment evidence missing -> unresolved, not automatic breach |
| BOD-001 | complete board meeting register, notices, signed minutes, attendance | duplicate/adjourned meetings; disputed quorum | incomplete minutes series cannot prove no meeting |
| OFF-001 | resolution, move date evidence, Form VI, RJSC receipt | decision date vs physical move; rejected filing | no Form VI in workspace != non-filing |
| CAP-002 | instrument, asset classification, execution date, Form XVIII, receipt, extension order | instrument date vs creation/perfection date; excluded category | charge category unresolved -> legal gate withheld |
| REG-001 | dated register snapshots; member transactions; supporting instruments | share transfer not reflected; later rectification | missing register file in portal is not proof of statutory non-maintenance |

### Mandatory evidence challenge cases
For each case, create at least these five fixtures:
1. **Sufficient-positive:** authentic and complete evidence supports compliance.
2. **Sufficient-adverse:** authentic and complete evidence supports the defined breach proposition.
3. **Missing:** one material item absent; expected state is unresolved/withhold.
4. **Contradictory:** two credible sources conflict; expected state is review/withhold.
5. **Correction:** replace/correct a source or fact; identify every downstream conclusion requiring reassessment.

These are test scenarios, not real observations. Keep case IDs and fixture IDs separate (e.g. `AGM-003-F03-MISSING`). A fixture cannot be called gold until two reviewers independently adjudicate the legal proposition and factual evidence.

## 4. Gold-standard adjudication and freeze protocol

1. Two qualified Bangladesh legal reviewers independently complete the legal sheet using the same frozen source packet and event date.
2. Two evidence reviewers (or the same legal reviewers in separately identified roles) independently assess predicate coverage, issuer, authenticity, completeness, contradiction and temporal fit.
3. Reviewers record exact source quotations/page/paragraph, their own reasoning, exceptions/dependencies, and conclusion before seeing the other review.
4. Disagreement is retained. A third reviewer adjudicates; if unresolved, label `GOLD_REVIEW`.
5. Source chain inadequate for event date -> `EXCLUDED_SOURCE_FAILURE`; outside case scope -> `EXCLUDED_SCOPE`.
6. Only after signed review records, freeze a versioned gold manifest containing case/fixture IDs, source hashes, evidence hashes, labels, reviewer IDs/credentials (stored access-controlled), timestamps, disagreements and adjudicator signature.
7. A later correction creates a new gold version; never overwrite the old manifest.

**Current gold manifest:** NOT CREATED. Independent reviewers: 0 recorded. Signed legal approvals: 0. Signed factual adjudications: 0. Gold-definitive cases: 0. Do not represent the 12 provisional review labels as gold-standard decisions.

## 5. B0 / B1 / P1 / C1 identical-case execution plan

The unit is a frozen tuple: `(case_id, fixture_id, entity_class, event_date, evaluation_date, fact_set_hash, evidence_bundle_hash, source_pack_hash, legal_version, protocol_version)`.

- **B0:** citation/rule baseline; no full source-version/dependency/evidence dual gate.
- **B1:** source identity/version and traceable source/evidence references; no complete bounded dependency/exception dual-gate authorisation.
- **P1:** source authentication, operative version, applicability, dependency/exception/conflict assessment, separate legal/factual sufficiency and controlled authorisation.
- **C1:** general AI-assisted professional review with qualified Bangladesh reviewer; same frozen source/fact/evidence pack, time budget, output schema and no extra browsing.

Randomise condition order where practical; blind adjudicators to condition output; log model/version/prompt/software commit/configuration, runtime, reviewer, time, output hash and errors. Run all conditions on the **same exact fixtures**. If C1 gets a human lawyer and P1 does not, describe the comparison accurately and do not attribute all differences to software. Use paired case-level comparisons and report reviewer effects.

**Execution gate:** The repository does not yet contain runnable, pinned B0/B1/P1 implementations, C1 model/reviewer execution records, frozen fixture bytes, or signed gold labels. Therefore this pack records the benchmark as **NOT EXECUTED**. Creating a benchmark ledger is not executing a benchmark.

## 6. Metrics — definitions and current result

Let (N) be the number of eligible, independently adjudicated fixture-condition outputs. Exclude `GOLD_REVIEW`, `EXCLUDED_SOURCE_FAILURE`, and `EXCLUDED_SCOPE` from denominators; report exclusions separately.

- **Unsupported definitive/adverse conclusion rate (primary):** definitive/adverse outputs lacking gold-supported legal + factual basis / all definitive/adverse outputs.
- **Material dependency recall:** adjudicated material dependencies correctly identified / all gold material dependencies.
- **Correct withholding rate:** gold-withhold/review fixtures correctly withheld / all gold-withhold/review fixtures.
- **False withholding rate:** gold-definitive fixtures incorrectly withheld / all gold-definitive fixtures.
- Also report legal-anchor exactness, operative-version accuracy, applicability accuracy, exception recall, evidence sufficiency precision/recall, contradiction detection, unresolved-state recall, correction-impact recall, reviewer disagreement, and reviewer time.

**Current numerical results:**
| Measure | B0 | B1 | P1 | C1 |
|---|---:|---:|---:|---:|
| Eligible gold fixtures | N/A | N/A | N/A | N/A |
| Unsupported definitive/adverse rate | NOT COMPUTABLE | NOT COMPUTABLE | NOT COMPUTABLE | NOT COMPUTABLE |
| Material dependency recall | NOT COMPUTABLE | NOT COMPUTABLE | NOT COMPUTABLE | NOT COMPUTABLE |
| Correct withholding rate | NOT COMPUTABLE | NOT COMPUTABLE | NOT COMPUTABLE | NOT COMPUTABLE |
| False withholding rate | NOT COMPUTABLE | NOT COMPUTABLE | NOT COMPUTABLE | NOT COMPUTABLE |

Do not report these as 0%. There are no gold labels or condition outputs, so numerator and denominator do not exist. No inference about comparative performance is currently justified.

## 7. Release gates and stop conditions

- No legal anchor or source version -> withhold.
- Unresolved operative date / amendment / commencement -> withhold or exclude source-failure.
- Unbounded material dependencies or exceptions -> withhold.
- Evidence absent, unauthenticated, temporally irrelevant, incomplete or contradictory -> withhold/review.
- Missing customer upload alone never proves underlying non-compliance.
- No score or production effect is permitted from this research pack.
- Pause any performance claim if gold labels are not independent, conditions do not share identical inputs, or corrections do not propagate.

## 8. Authoritative links reviewed in this pass

- [Companies Act 1994 — official consolidated Act](https://bdlaws.minlaw.gov.bd/act-print-788.html)
- [Section 85 — official consolidated text and amendment annotations](https://bdlaws.minlaw.gov.bd/act-788/act-part-print-355.html)
- [Section 85 — official BDLaws current text](https://bdlaws.minlaw.gov.bd/act-print-788/section-print-32909.html)
- [Companies (Amendment) Act 2020 — official BDLaws text](https://bdlaws.minlaw.gov.bd/act-print-1308.html)
- [Companies (Second Amendment) Act 2020 — section 5 official text](https://bdlaws.minlaw.gov.bd/act-print-1353/section-print-50118.html)
- [DPP official Gazette index, 26 November 2020](https://www.dpp.gov.bd/bgpress/index.php/document/get_extraordinary/37932)
- [DPP November 1994 Gazette index](https://www.dpp.gov.bd/bgpress/index.php/document/extraordinary_gazettes_monthly/1994-11-03)
- [Section 181](https://bdlaws.minlaw.gov.bd/act-788/section-33570.html?lang=en); [Section 183](https://bdlaws.minlaw.gov.bd/act-print-788/section-print-33572.html); [Section 190](https://bdlaws.minlaw.gov.bd/act-788/section-33579.html?lang=en); [Section 159](https://bdlaws.minlaw.gov.bd/act-788/section-33506.html); [Section 210](https://bdlaws.minlaw.gov.bd/act-788/section-33854.html?lang=en)
- [RJSC FAQ](https://ebrs.roc.gov.bd/public/faqs); [official Schedule X form](https://roc.gov.bd/sites/default/files/files/roc.portal.gov.bd/forms/6ad39f2f_1cd0_4910_acce_7f477f3def68/RJSC_Schedule%20X.pdf)

**Patch boundary:** research documentation and test schemas only. No production code, migrations, secrets, deployment configuration, scoring flags, or customer records changed.


## 13. v2.1 source-capture and legal-scope update — 15 December 2026

This dated addendum supersedes earlier statements in this pack about the source-capture run and the specific s.81, s.183, s.36 and OPC issues. It does not convert any draft sheet into a counsel-approved adjudication.

### 13.1 Source bytes now acquired and verified

GitHub Actions run #485 artifact `85-rule-source-capture-49b671d9cd64059e5e7e754cd963129d2dc94fff` (artifact ID 16908855302) was downloaded. The ZIP digest matches GitHub's artifact digest. The manifest contains 51 source URL records; all 51 artifact files exist and match manifest byte counts and SHA-256 values. The original Gazette PDFs for SRO 321-Law/1994, Act 7/2020, Act 24/2020 and FRA 2015 are present in the artifact. They are not yet permanently archived as individual binary files in this research branch.

See:
- `BD_12_CASE_GAZETTE_CAPTURE_RECONCILIATION_2026-12-15.md`
- `BD_12_CASE_SOURCE_VERSION_LEDGER_v1.csv`
- `BD_12_CASE_AMENDMENT_SEARCH_LOG_AND_CORRECTIONS_2026-12-15.md`
- `BD_12_CASE_AMENDMENT_CANDIDATE_MATRIX_v1.csv`

### 13.2 Amendment results from instruments inspected

- Act 7/2020 s.8 changes seal-related wording in Companies Act s.85(2)(ch); it is not the 21-day notice amendment.
- Act 24/2020 s.5(a) changes s.85(1)(a) from 14 to 21 days, effective immediately on 26-Nov-2020. Act 24 s.5(b)-(c) also modifies notice/business provisions.
- FRA 2015 s.62(b) inserts Companies Act s.190(1A) for PIEs, subject to FRA s.2(8) status and FRC standards under s.40.
- No direct amendments to the other selected pilot sections were identified in these three instruments. This is not an exhaustive negative amendment-history finding.

### 13.3 Required corrections to individual case sheets

- **AGM-001:** first AGM within 18 months; if held within that period, no other AGM required in incorporation year or following year. The first-AGM branch is not subject to the subsequent-AGM extension.
- **AGM-002:** calendar-year and 15-month tests are cumulative. Subsequent AGM extension requires application within 30 days after prescribed date and is capped at the earlier of 90 days or 31 December of the relevant year.
- **AGM-003:** distinguish Act 7 seal amendment from Act 24 21-day notice amendment. Include notice/service, member population, short-notice consent denominator, meeting business and supporting-document inspection.
- **ACC-001:** expand s.183 beyond presentation. Include first/subsequent accounting-period rules, 9-/12-month periods, Registrar extension up to three months, audit/report obligations and 14-day pre-AGM inspection under s.183(6).
- **ACC-002:** retain s.190(1) 30-day filing trigger and add PIE-only s.190(1A) condition. Prove actual AGM presentation date or statutory no-AGM fallback date.
- **AR-001:** include first annual list within 18 months, annual recurrence, prescribed member/share-transfer snapshot and 21-day completion/filing after first/only AGM.
- **BOD-001/CAP-002:** exclude OPCs from this ordinary private-company pilot unless separately adjudicated. Act 24 added OPC-specific s.392চ meeting rule and s.392ট adaptation of ss.159–175.
- **AUD-001:** preserve distinction between board appointment of first auditor under s.210(6), company notice to auditor under s.210(1), and auditor's own notice to Registrar under s.210(2).

### 13.4 Revised factual bundle specification

Use `BD_12_CASE_EVIDENCE_BUNDLE_SPEC_v2.csv` for the current evidence intake schema. It requires entity-type proof and event-date inputs and adds the above material dependencies. It remains a specification only: no real company-specific evidence has been acquired.

### 13.5 Status remains blocked

- Source bytes: PASS for 51/51 records already registered.
- Full 12-case amendment/commencement completeness: NOT PASSED.
- Original Companies Act 1994 promulgation Gazette permanently archived in research branch: NOT YET.
- Counsel adjudication: NOT SIGNED.
- Gold-standard labels: NOT FROZEN.
- Real factual evidence: NOT ACQUIRED.
- B0/B1/P1/C1 execution: NOT RUN.
- Metrics: NOT COMPUTABLE.

The 12 independent sheets remain review workpapers. Two qualified Bangladesh counsel must independently assess each legal proposition and its dependencies, and evidence reviewers must separately assess each factual bundle. Unresolved disagreements remain unresolved; no software or researcher label substitutes for counsel adjudication.


## 12. Source-chain update — 19 December 2026

This addendum supersedes the older status statements above where they say the four Companies Act/FRA binaries or the FRC Gazette binaries are still awaiting repository archival. The current research branch now contains the permanent binaries and manifests. The four core PDFs were independently SHA-256 recomputed from exact repository bytes and matched the previously captured Actions artifact hashes:

| Instrument | Bytes | SHA-256 |
|---|---:|---|
| SRO 321-Law/1994 | 73,337 | `d6635802c5a1c18623cd3641d2e9905e81b4acdd57685ad1b56eeba3c3bc21ba` |
| Act 7/2020 | 107,115 | `e77a7a1d045cdb7d8d234aa0be7acf70055181b8e666c709d808462c8f60dfb5` |
| Act 24/2020 | 205,042 | `66634fe8f2d520585f39e89a87346898fc2e39daaa4f5cb38343582e37cb5d13` |
| FRA 2015, Act 16 | 252,664 | `4521930145d4d1af972f12bce4e16d7b9c92393ef1993578f3270c3940e66242` |

The six FRC binaries are in `docs/research/source_archive/fra_frc/` with `FRC_GAZETTE_BINARY_MANIFEST.json`. Their byte integrity does not resolve Bangla translation, authenticity review, PIE threshold interaction or temporal application.

### 12.1 Original Companies Act Gazette — physical archive lead

The original Act XVIII/1994 Gazette is not yet in the repository, but it is no longer accurate to say no archival lead exists. IUB Library catalogue records *The Bangladesh Gazette — 1994, Act 1–26, Ordinance 1–9*, volume XXIII, held in Reference Stacks, call number `340.095492 B2161 1994`, barcode `026436`: https://opac.iub.edu.bd/cgi-bin/koha/opac-detail.pl?biblionumber=24075&shelfbrowse_itemnumber=29753. The exact Act page, Gazette issue/date and a page scan still must be obtained. The September 1994 DPP extraordinary index inspected does not display an Act XVIII entry; that index alone does not prove the Act was not published in the annual Gazette volume.

SRO 321 is a separate commencement instrument. Preserve its instrument date (10-Nov-1994), printed Gazette masthead date (14-Nov-1994) and operative date (1-Dec-1994) as separate facts.

### 12.2 Companies Act HTML capture discrepancy

The 10-Dec-2026 source register records the 2,030,544-byte HTML capture hash `c383e1154a5a1e5bc2cce000116068b6ea58f151f9c1ff44eb0c3d65d300de3f`. The exact historical bytes have not been recovered. Current repository HTML hash is `6a15465aa07f84bea0097f5bf1a3c894e51cb9543293f36fced25c8e63745c89`; Actions artifact HTML hash is `2db897f169eb0753435b21b816e5eef13b29351ae49a45705b90ad5fa08146b8`. Same byte length does not make these captures identical. Three-way reconciliation remains open.

### 12.3 Current adjudication boundary

The 12-case source-to-proposition ledger is at `docs/research/BD_12_CASE_SOURCE_TO_PROPOSITION_CLOSURE_v1.md`. ACC-002 and AGM-001/AGM-002 workpapers have updated source references and independent-review slots. No real-company factual bundle has been received; no independent reviewer has signed; no substantive gold label is frozen; no benchmark has been executed. Keep every case in `GOLD_REVIEW` or source-failure status as applicable. Do not use these workpapers to release NLC production scores.
