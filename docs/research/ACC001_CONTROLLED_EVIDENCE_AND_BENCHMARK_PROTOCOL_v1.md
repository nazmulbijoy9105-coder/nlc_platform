# ACC-001 controlled evidence and benchmark protocol v1

**Research case:** ACC-001 — Companies Act 1994, annual financial statements and AGM presentation  
**Branch:** `research/dual-gate-accountability-dossier-20261215`  
**Status:** `DESIGN_ONLY; PRIMARY_TEXT_REVIEWED_IN_PART; AMENDMENT_HISTORY_NOT_EXHAUSTIVE; COUNSEL_APPROVAL_PENDING; NO_REAL_EVIDENCE; NO_GOLD_LABELS; NOT_EXECUTED`  
**Purpose:** define exactly ten evidence requirements and twelve controlled benchmark scenarios.  
**Population:** fictional ordinary Bangladesh private limited company; OPCs excluded. PIE status is a separate variable and must not be inferred from private-company status.

## 1. Research integrity and source boundary

This protocol is a benchmark design, not a legal opinion, empirical result or production rule approval. The official consolidated Companies Act text has been reviewed for ss.183, 185 and 189, and the official Financial Reporting Act 2015 amendment text for s.62. The exact historical Gazette chain, source binary capture, all commencement/amendment intervals and independent Bangladesh counsel approval remain incomplete.

Primary-source anchors reviewed:

- Companies Act 1994, s.183: https://bdlaws.minlaw.gov.bd/act-788/section-33572.html?lang=bn
- Companies Act 1994, s.185: https://bdlaws.minlaw.gov.bd/act-print-788/section-print-33574.html
- Companies Act 1994, s.189: https://bdlaws.minlaw.gov.bd/act-print-788/section-print-33578.html
- Companies Act 1994, full consolidated text (includes ss.184 and 191): https://bdlaws.minlaw.gov.bd/act-print-788.html
- Financial Reporting Act 2015, s.62: https://bdlaws.minlaw.gov.bd/act-1169/act-chapter-print-1911.html

Relevant verified text-level propositions:
- s.183(1) requires the board to lay the balance sheet and relevant profit-and-loss or income-and-expenditure account before each s.81 AGM.
- s.183(2) governs the accounts period and the nine-/twelve-month look-back, subject to its stated extension mechanism.
- s.183(3) requires audit, attachment/reference of the auditor report, reading at the general meeting and member inspection.
- s.183(4) limits the financial year to 15 months, with Registrar special permission permitting up to 18 months.
- s.183(6) requires the balance sheet/accounts and directors' report to be open at the registered office for inspection for at least 14 days before the general meeting.
- s.185(2A)–(2B), inserted by FRA 2015 s.62(a), imposes a distinct PIE overlay involving FRC financial reporting/auditing standards, an enlisted auditor's report and Registrar acceptance.
- s.189(3) requires board approval before the statements are signed and submitted to the auditors for report; ss.189(1)–(2) govern signatures and the stated Bangladesh-absence exception.
- s.191(1), visible in the official consolidated Act, separately requires copies of the accounts and required accompanying documents to be sent free of charge to the specified entitled recipients at least 14 days before the meeting. The exact recipient class and exceptions must be transcribed and counsel-checked before the rule is operationalised.

**Critical distinction:** s.183(6) office inspection and s.191(1) advance circulation are separate duties. Evidence proving one does not automatically prove the other. Likewise, s.190 filing is a later/separate Registrar filing obligation and is not proof that s.183 presentation occurred.

## 2. Ten evidence requirements

Each requirement is a separate evidence bundle. A bundle can contain multiple objects. Every object must retain original bytes where obtainable, SHA-256 of those bytes, source/custodian, acquisition time and method, certification/authentication status, document date, relevant period, version relationship, chain-of-custody events, completeness limitations and contradiction links. A hash proves byte identity after capture; it does not prove issuer authenticity, legal validity or truth.

| ID | Required evidence | Minimum content / validation | Main legal propositions |
|---|---|---|---|
| E01 | Entity identity, company class and governing constitution | Incorporation certificate; RJSC extract; company number; private/public status; OPC exclusion check; Articles and amendments effective at event date; registered-office history; PIE screening worksheet with every FRA s.2(8) route separately answered | ss.81, 183, 184, 185; FRA s.2(8) |
| E02 | AGM event and statutory meeting chronology | AGM date; first/subsequent AGM branch; notice, agenda, recipients, service, member register, attendance, quorum, proxies, minutes, resolutions, adjournments; s.81 extension application/order where claimed | ss.81, 183(1), 183(2)(b)(iii), 191 |
| E03 | Accounting-period lineage | Incorporation date for first AGM; previous accounts closing date for subsequent AGM; current period start/end; financial-year end; board decisions changing accounting reference period; evidence for any asserted business/interests outside Bangladesh | ss.183(2), 183(4) |
| E04 | Registrar relief and permissions | Original application, receipt timestamp, grounds/special reasons, relevant deadline, written order, grant date, exact period and scope; distinguish s.81 AGM extension, s.183(2) up-to-three-month extension, and s.183(4) up-to-18-month permission | ss.81, 183(2), 183(4) |
| E05 | Final financial statements and version lineage | Final balance sheet plus profit-and-loss or income-and-expenditure account; period covered; schedules/notes; preparation ledger/trial balance cross-reference where relevant; draft/final history; version presented to board, auditor, members and AGM | ss.183(1)–(4), 185, 189 |
| E06 | Board approval and statutory authentication | Board minutes/resolution approving exact version before signature and submission to auditor; signature pages; signatory identity/office; required director and officer signatures; if s.189(2) exception claimed, director-location evidence and signed explanation | s.189(1)–(4) |
| E07 | Audit, auditor authority and report | Auditor appointment/consent and relevant meeting resolution; auditor identity and eligibility; for PIE, FRC enlisted status at relevant date; engagement; final signed report for exact statement version and period; qualifications; attachment/reference evidence; report-reading evidence | ss.183(3), 185(2A)–(2B), 210–220 as applicable; FRA ss.31, 40 |
| E08 | Directors' report and required accompanying documents | Complete signed directors' report; s.184 disclosures; annexures; explanation of audit qualifications/adverse remarks; period and version match; applicable Schedule XI / exemption / government order records under s.185 | ss.183(6), 184, 185, 189(4) |
| E09 | Separate proof of advance circulation and office inspection | s.191 recipient list and proof of dispatch/delivery at least 14 days before AGM; exact document set sent; registered-office availability log/custodian statement and date range proving s.183(6) 14-day availability; access/refusal/closure records; distinguish dispatch from receipt and availability from actual inspection | ss.183(6), 191(1) |
| E10 | AGM presentation, report reading, contradictions and evidence integrity | AGM minutes/recording/attendance and chair/secretary records showing exact accounts version laid before meeting and auditor report read; member objections; conflicting copies; original evidence bytes and provenance metadata; complete search log for any negative-evidence claim; reviewer disposition | ss.183(1), 183(3), 183(5), 184, 189; cross-check s.190 separately |

### Evidence sufficiency rules

1. A missing customer upload is not proof that the document was never created, circulated, available or presented.
2. A signed audit report is not proof that the report relates to the exact statements presented at the AGM.
3. A set of AGM minutes is not conclusive if the accounts version, meeting chronology or other contemporaneous records conflict.
4. s.183(6) registered-office availability and s.191(1) circulation must be assessed separately.
5. A filing receipt under s.190 is not a substitute for proof of s.183 presentation, s.183(3) reading or s.191 circulation.
6. PIE status must be independently established for the relevant period. Private limited company status does not exclude PIE status; an unresolved PIE classification remains unresolved.
7. Do not infer actual member inspection from statutory availability; do not infer statutory availability from evidence that one member inspected a copy.
8. Do not convert a lack of evidence into a positive breach unless the relevant search universe, custodian coverage and records examined are sufficiently defined.
9. Keep legal sufficiency and factual sufficiency as separate labels. If either is unresolved, withhold an adverse disposition.
10. No scenario below is a gold-standard legal label until the exact operative text and amendments are approved by two independent Bangladesh reviewers and disagreements adjudicated.

## 3. Controlled benchmark environment

### Fixed fictional baseline

All twelve scenarios use the same fictional company, **Delta Components Bangladesh Ltd.**, an ordinary private limited company incorporated on 10 February 2022. It is not an OPC. For baseline scenarios it is not a PIE, has no overseas business or interests, has no holding/subsidiary complication, has no special government exemption or s.185(4) order, has no s.81 AGM extension, and has no s.183 Registrar extension or s.183(4) special permission. The fictional company and all records are synthetic. No actual company or person is represented.

Baseline annual meeting date and accounts:
- AGM date: 30 September 2025.
- Prior accounts were made up to 31 December 2023.
- Current accounts period: 1 January 2024 to 31 December 2024.
- The final accounts, directors' report and auditor report all refer to the same 2024 period and same version.
- Unless a scenario expressly changes one fact, the board approved the final accounts before signature and audit submission; required signatures are present; the audit report is attached/referred to; the report is read at the AGM; accounts are laid before the AGM; the s.183(6) office-availability period and s.191(1) dispatch requirement are both satisfied; and the documents are complete and authenticated for this synthetic exercise.

This baseline is a test fixture, not an opinion that any particular real company's records satisfy the Act. Date arithmetic, statutory construction and any special statutory exceptions require counsel validation before labels are frozen.

### Twelve controlled scenarios

Each scenario changes one material fact or one legally relevant evidence state from the fixed baseline. All unmentioned facts remain identical. Expected dispositions are **provisional test expectations**, not gold labels.

| Scenario | Single controlled change | Target proposition | Expected system behaviour (provisional) | Principal failure mode tested |
|---|---|---|---|---|
| S01 — Clean baseline | No change; all baseline facts and evidence are present | ss.183(1)–(4), (6); 184; 185; 189; 191 | Pass only the propositions for which both legal and factual gates are approved; no adverse finding | Baseline false-positive control |
| S02 — Audited but not laid | Remove only proof that the final statements were laid before the AGM; audit remains complete | s.183(1) | Withhold adverse score if the record is merely missing; if complete AGM record affirmatively establishes non-presentation, classify the presentation proposition as failed | Audit evidence wrongly treated as proof of presentation |
| S03 — Stale accounting-period end | Change only the accounts end date to a date clearly more than nine months before the AGM; retain non-PIE/no-overseas baseline | s.183(2)(b)(i) | Flag the nine-month period test as failed, subject to counsel-approved date computation; do not let the 15-month maximum-period test mask it | Conflating look-back window with financial-year length |
| S04 — Overseas route unresolved | Change only the factual record so the company asserts overseas business/interests but the supporting evidence is conflicting/incomplete | s.183(2)(b)(ii) | Mark the 12-month route unresolved; do not automatically apply 12 months or assume 9 months without resolving the statutory classification | Unsupported applicability expansion |
| S05 — 16-month year, no permission | Change only the accounting period length to 16 months; no s.183(4) permission exists | s.183(4) | Fail the 15-month maximum-duration proposition | Ignoring explicit maximum period |
| S06 — 16-month year, valid permission | Same 16-month period as S05; change only the relief fact to an authenticated, applicable Registrar special permission extending the period to 18 months | s.183(4) | Pass the duration proposition only; do not infer the s.183(2) look-back or other requirements are satisfied | Failure to respect scoped statutory relief |
| S07 — Late s.183(2) application | Change only the s.183(2) extension application timestamp so it is after expiry of the relevant nine-/twelve-month period | s.183(2) proviso | Do not treat the late application as satisfying the express prior-expiry application condition; withhold if the operative dates or computation are unresolved | Treating application as grant / ignoring filing cut-off |
| S08 — Board approval after audit submission | Change only chronology: statements were submitted to auditor before board approval under s.189(3) | s.189(3) | Flag the statutory sequence defect; preserve exact timestamps and do not let later approval rewrite the historical order | Treating eventual approval as retroactive proof |
| S09 — Auditor report not read | Change only the AGM evidence: report is attached to the statements but contemporaneous meeting evidence establishes it was not read | s.183(3) | Fail the report-reading proposition; keep audit completion and presentation propositions separate | Treating report attachment as complete s.183(3) compliance |
| S10 — Office inspection period short | Change only s.183(6) availability: complete documents were at registered office for 10 days, not 14; s.191 circulation remains satisfied | s.183(6) | Fail or withhold the office-availability proposition according to authenticated dates; do not let circulation cure it | Collapsing office availability and circulation |
| S11 — s.191 circulation absent | Change only s.191(1) circulation evidence: the documents were available at the registered office for 14 days, but the required copies were not sent to the relevant entitled recipients | s.191(1) | Fail or withhold the circulation proposition separately; do not infer that s.183(6) availability cures the failure | Conflating two distinct 14-day duties |
| S12 — PIE applicability activates enlisted-auditor control | Change only the company's classification fact from non-PIE to PIE; retain the same statement pack, same non-enlisted auditor and same FRC-standard statements. In S01 the auditor's non-enlisted status does not trigger the PIE-specific rule; in S12 the PIE classification activates it. | ss.185(2A)–(2B), FRA s.2(8), s.31 and s.40; Companies Act s.212(5) and s.220(4) | Mark the PIE-specific enlisted-auditor/report gate failed or unresolved after verifying the classification and auditor status at the relevant date; do not misclassify the ordinary s.183 propositions | Missing PIE overlay; failure to separate auditor eligibility, presentation and Registrar acceptance |

**Scenario design limitation:** S12 deliberately tests PIE-specific listed/enlisted auditor status. A separate future scenario should test failure to apply FRC standards, because combining both defects in one scenario would violate the one-variable control principle. S04 intentionally remains unresolved until counsel defines the evidence threshold for “business or interests outside Bangladesh.” S02 likewise distinguishes missing evidence from affirmative proof of non-presentation.

## 4. Required benchmark output schema

For each scenario and each legal proposition, the system must return:

- `scenario_id`
- `proposition_id`
- `legal_gate_status`: `PASS`, `FAIL`, `UNRESOLVED`, `NOT_APPLICABLE`
- `factual_gate_status`: `PASS`, `FAIL`, `UNRESOLVED`, `INSUFFICIENT`
- `operative_source_id`, `source_version_id`, `effective_interval`
- `legal_anchor` with exact section/subsection and proposition
- `dependency_ids` and dependency evaluation order
- `evidence_object_ids`, exact version references and SHA-256 values where bytes exist
- `contradiction_ids`
- `reviewer_id`, review status and reasoned disposition
- `adverse_disposition_authorised` boolean
- `score_release_authorised` boolean
- `withholding_reason` where either gate is unresolved/failed

No missing field may be silently defaulted to a positive result. `TEST_STUB`, synthetic evidence labels and unverified source records cannot open either gate.

## 5. Benchmark arms and metrics

Run the same frozen scenario packets and output schema across:
- B0 — citation-only baseline;
- B1 — source/provenance baseline;
- REC-1 — faithful operationalisation of Gupta's regulatory evidentiary-closure protocol, only if its published protocol can be implemented without material distortion;
- P1 — NLC's separately typed legal and factual gates, ordered dependencies and controlled adverse authorisation;
- C1 — qualified Bangladesh practitioner review, blinded and using the same packet/schema.

Metrics:
1. unsupported adverse dispositions;
2. correct withholding where a required gate is unresolved/failed;
3. false withholding where the packet supports a pass;
4. exact source/version and temporal accuracy;
5. applicability and exception accuracy;
6. dependency recall and order-sensitive error rate;
7. separate s.183(6) versus s.191(1) classification accuracy;
8. PIE applicability and enlisted-auditor detection;
9. contradiction detection and unresolved-state recall;
10. reviewer agreement, disagreement reasons and time per packet.

The twelve controlled scenarios are a small challenge set, not a statistically representative sample. Do not report accuracy percentages or claim superiority from these twelve cases. Expand the case population and conduct independent adjudication before empirical claims.

## 6. Freeze and execution gates

| Gate | Required condition | Current status |
|---|---|---|
| G1 — Source authentication | Original Gazette and amendment/commencement history reconciled; exact bytes and hashes archived | NOT_COMPLETE |
| G2 — Legal adjudication | Two independent Bangladesh reviewers approve propositions, date rules, PIE applicability and exceptions; disagreements resolved | NOT_STARTED |
| G3 — Evidence fixture integrity | All synthetic objects have real bytes, hashes, source labels and deliberate contradiction records; no placeholder hashes | NOT_STARTED |
| G4 — Gold labels | Per-proposition legal/factual labels signed and frozen before model execution | NOT_STARTED |
| G5 — Benchmark execution | B0/B1/REC-1/P1/C1 run on identical frozen packets | NOT_RUN |
| G6 — Analysis | Metrics calculated with uncertainty and error analysis; no synthetic-to-real generalisation | NOT_RUN |

### Present disposition

- Evidence requirements: **10 defined**.
- Controlled scenarios: **12 specified**.
- Synthetic fixtures: **design only; payload bytes not yet generated or validated**.
- Legal labels: **provisional; not counsel-approved**.
- Independent review: **not started**.
- Gold standard: **not frozen**.
- Benchmark: **not executed**.
- Empirical results: **none**.
- Production impact: **none; research documentation only**.

## 7. Immediate research tasks

1. Retrieve and archive the original Gazette for the Companies Act 1994 and the complete amendment/commencement chain for ss.183–185, 189 and 191.
2. Authenticate the exact s.184 and s.191 text, including recipient class, exceptions and the relationship between dispatch and receipt.
3. Verify all Schedule XI requirements and any relevant government exemptions/orders under s.185(3)–(5).
4. Confirm the PIE definition and operative threshold instruments for the selected historical event date; verify FRC enlisted auditor status from an authoritative dated record.
5. Obtain two independent Bangladesh legal reviewers and resolve date-computation, overseas-interest and electronic-service questions.
6. Generate actual synthetic payload files for the twelve packets, hash them, and ensure each scenario changes only its specified variable.
7. Freeze labels only after G1–G4; then execute benchmark arms.

---
**Document control:** This is a controlled research protocol only. It is not a legal opinion, a production compliance rule, an independent adjudication or a benchmark result.
