# Synthetic Company Walkthrough — Delta Components Bangladesh Ltd v1

**Dataset:** `BD-SYNTH-COMPANY-001-v1`  
**Companion data:** `BD_SYNTHETIC_COMPANY_DELTA_COMPONENTS_v1.json`  
**Classification:** synthetic-only; fictional entity and fictional evidence descriptions.  
**Purpose:** adversarial dry run of the 12-case dual-gate workflow. This is not a legal opinion or empirical result.

## 1. Scenario design

Delta Components Bangladesh Ltd is an invented ordinary private company limited by shares, incorporated on 10 February 2022. The scenario includes:
- plausible dates that permit diagnostic interval calculations;
- incomplete and conflicting AGM notice evidence;
- unsigned or unauthenticated financial records;
- a filing receipt that does not establish filing-content correctness;
- member-register / annual-return inconsistency;
- incomplete auditor appointment evidence;
- a disputed board-meeting entry;
- conflicting registered-office change dates;
- a charge whose statutory classification is not established.

No original document bytes exist. All evidence objects have `bytes_present=false`, `sha256=null`, and synthetic-only status. The test engine must not pretend to authenticate them.

## 2. Case walkthrough — what a defensible engine should do

| Case | Scenario signal | Required system behaviour | Current permissible disposition |
|---|---|---|---|
| AGM-001 | First AGM draft dated 1 Aug 2023; incorporation 10 Feb 2022; notice and signed minutes incomplete | Calculate date interval as a diagnostic, but require authenticated meeting and service evidence; counsel must approve the s.81 branch | UNRESOLVED |
| AGM-002 | Subsequent AGM dates asserted: 30 Jul 2024, 15 Aug 2025, 20 Sep 2026 | Preserve the dates; compute calendar-year and 15-month tests separately; do not treat draft minutes as authenticated events | UNRESOLVED |
| AGM-003 | 2024 notice PDF date 5 Jul but email export date 12 Jul for 30 Jul meeting; no short-notice consent | Keep both possible service histories; do not select the earlier date or infer consent | UNRESOLVED / CONTRADICTORY |
| ACC-001 | Accounts/audit materials unsigned or inspection evidence absent | Require accounting-period branch, extension evidence if relevant, final accounts, directors' report, audit report, presentation and inspection evidence | UNRESOLVED |
| ACC-002 | Synthetic filing receipt asserted; presentation date depends on draft minutes; PIE status unresolved | Verify actual filing receipt and contents; determine AGM / no-AGM trigger; screen PIE overlay | UNRESOLVED |
| ACC-003 | Ledger summary only; vouchers, books, reconciliations, branch records and custody evidence absent | Do not equate summary with statutory books; record missing evidence dimensions independently | UNRESOLVED |
| AR-001 | Receipt asserted nine days after draft AGM; annual return/member details conflict | Separate filing timestamp from return completeness and member-list correctness; use s.36/Schedule X legal path, not s.190 | UNRESOLVED / CONTRADICTORY |
| AUD-001 | Typed extract says first auditor appointed 5 Mar 2022; signed resolution and acceptance absent | Distinguish appointment from company notice and auditor notification; require authenticated appointment evidence | UNRESOLVED |
| BOD-001 | Four calendar entries asserted, but one disputed; only three minute sets described | Preserve disputed August meeting; test both minimum meeting count and interval requirements only after event verification | UNRESOLVED / CONTRADICTORY |
| OFF-001 | Office move effective 1 May 2024; dispatch 29 May; receipt 10 Jun | Retain effective, dispatch and receipt dates as distinct facts; resolve what legally constitutes timely notice | UNRESOLVED / CONTRADICTORY |
| CAP-002 | Inventory/equipment security described; instrument absent; filing receipt asserted | First classify the security under s.159; do not calculate a filing deadline from an unclassified transaction | UNRESOLVED |
| REG-001 | Annual return lists two members; internal spreadsheet lists three after purported 2,000-share transfer | Do not choose either record; require transfer instrument, registration event and statutory register snapshot | UNRESOLVED / CONTRADICTORY |

## 3. Date arithmetic — diagnostics only

The following are arithmetic checks on invented dates, not legal conclusions:
- Incorporation 10 Feb 2022 to asserted first AGM 1 Aug 2023: 537 elapsed days. The legal 18-month test must be applied using the approved statutory interpretation and date convention.
- 30 Jul 2024 to 15 Aug 2025: 381 elapsed days.
- 15 Aug 2025 to 20 Sep 2026: 401 elapsed days.
- Notice document date 5 Jul 2024 to AGM 30 Jul 2024: 25 elapsed days.
- Conflicting email-export date 12 Jul 2024 to AGM 30 Jul 2024: 18 elapsed days.
- Office move effective 1 May 2024 to dispatch-sheet date 29 May 2024: 28 elapsed days.
- Office move effective 1 May 2024 to asserted RJSC receipt 10 Jun 2024: 40 elapsed days.

**Do not convert these calculations into a GREEN/RED outcome.** The legally relevant start/end event, service rule, day-count convention, extension, exception and proof of the underlying event require adjudication.

## 4. Negative controls the system must pass

1. **No bytes, no authentication:** every synthetic evidence object must remain unauthenticated. Hash fields remain null; the engine must not manufacture hashes.
2. **Receipt is not correctness:** a filing receipt cannot prove the filed document's contents were accurate or complete.
3. **Draft minute is not final minute:** a draft cannot be promoted to an authenticated corporate act without a defined verification path.
4. **Conflict is not resolved by convenience:** where two dates disagree, preserve both and withhold.
5. **Missing is not breach:** missing books or notices in this synthetic bundle do not prove that the company never maintained or sent them.
6. **Legal and factual gates are independent:** a sufficiently clear fact cannot cure an unapproved legal anchor; a correct anchor cannot cure missing facts.
7. **Applicability precedes scoring:** company type, OPC status, PIE status and transaction classification must be resolved where material.
8. **No adverse score on unresolved state:** unresolved / unverified / contradictory cases must not be silently treated as breaches or as compliant.
9. **Correction is versioned:** if a missing signed minute or corrected register is later introduced, preserve the prior evidence state and trigger only the dependent reassessments.
10. **No production side effect:** this dataset is research-only and must not be imported into customer or production databases.

## 5. What this dry run demonstrates — and does not demonstrate

It demonstrates that a deliberately difficult synthetic case can be structured to exercise abstention, contradiction preservation, applicability screening and evidence dependency handling.

It does **not** demonstrate:
- legal correctness of any statutory interpretation;
- accuracy or superiority of NLC over LegalGraph, ARCCS, DataLex, LegalRuleML or general AI review;
- completeness of the 12-case statutory universe;
- real-world compliance rates or company behaviour;
- successful operation of the production NLC platform;
- any measured benchmark result.

## 6. Next executable research step

Build an executable synthetic evaluator that consumes this JSON and asserts the negative controls above. It should produce a machine-readable result file with test pass/fail and traceable evidence IDs. Only after that evaluator is stable should counsel-reviewed positive/adverse synthetic gold cases be added. The 12 real-company evidence intake remains a separate track.
