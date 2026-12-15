# NLC Computational Legal Accountability Research Core

**Prepared:** 15 December 2026  
**Purpose:** Single working dossier for the Bangladesh computational legal-accountability manuscript, statutory-source work, NLC implementation mapping, comparative literature, and empirical evaluation.  
**Repository:** `nazmulbijoy9105-coder/nlc_platform`  
**Research branch:** `research/nlc-accountability-core-20261215`  
**Research baseline:** `fix/consolidated-source-neon-staging-20261214` at commit `6768d57544ec091f6697e8cb8163921cbfd27f0f` (PR #518 head at inspection).  
**Status:** Research working paper; not a legal opinion, statutory validation, production approval, or empirical result.

---

## 1. Executive research position

The research should investigate whether a computational corporate-compliance system can make a consequential compliance conclusion only after it establishes:

1. **Legal-basis sufficiency:** the operative legal proposition, source authority, temporal validity, entity applicability, conditions, dependencies and exceptions are sufficiently established.
2. **Factual-evidence sufficiency:** the company-specific facts and evidence support the relevant obligation and alleged breach, including contradictory or exculpatory material.
3. **Governance authorisation:** the applicable qualified legal review, product disposition and score-release controls have been satisfied.

The research must not claim that NLC is the first system to use legal provenance, dependency representation, evidence retrieval, abstention or human review. LegalGraph, ARCCS, DataLex and LegalRuleML already make broad novelty claims in those areas unsafe.

**Candidate contribution to test:** an operational accountability and authorisation lifecycle for Bangladesh corporate compliance that separates (a) source and proposition qualification, (b) temporal and entity-specific applicability, (c) factual evidence sufficiency, (d) authorised finding disposition, (e) score release, and (f) correction impact and historical reassessment.

This is a hypothesis and design contribution to be tested, not an established superiority claim.

## 2. Research identity and scope

### Working title

**Authorising Computational Compliance Conclusions: A Dual-Gate Accountability Framework for Bangladesh Corporate Law**

Alternative title if the paper's final evidence is more architecture-focused:

**Statutory Traceability and Legal Accountability in Computational Corporate Compliance: An Empirical Study of Bangladesh**

### Jurisdiction and product boundary

- Primary jurisdiction: Bangladesh.
- Primary legal domain: Companies Act 1994 and company-law instruments relevant to RJSC filings and corporate governance.
- Core product population: ordinary Bangladesh private companies limited by shares.
- Conditional populations: listed companies, foreign companies, regulated-sector entities, companies with foreign investment, labour/factory-regulated establishments, VAT/tax registrations and transaction-specific obligations. These must not be treated as universally applicable to every private company.
- Implementation environment: NLC RJSC compliance platform.
- NLC is the case implementation and evaluation environment; the paper's research contribution must remain independently intelligible and not become a product advertisement.

### Exclusions

- Do not turn the paper into a general legal-change monitoring paper.
- Do not treat all 85 catalogue entries as legally verified or universally applicable.
- Do not claim production deployment or successful live scoring from code or PR descriptions alone.
- Do not claim an empirical comparison with lawyer-assisted AI unless the comparator is actually run under a documented protocol.
- Do not treat legal correctness as equivalent to software determinism, source citation, hash integrity, or reproducibility.

## 3. Research questions

**RQ1 — Legal dependency and representation:** How can company-law obligations, conditions, exceptions, temporal validity, company-specific applicability and legal dependencies be represented for computational compliance assessment?

**RQ2 — Accountability conditions:** What legal-basis and factual-evidence conditions should be satisfied before a computational system may classify and approve a corporate-compliance violation?

**RQ3 — Comparative architecture:** Compared with citation-based and provenance-based baselines, does a dependency-aware, dual-gate architecture improve legal-anchor accuracy, dependency completeness, evidence sufficiency, appropriate withholding and audit reconstruction?

**RQ4 — Professional comparator:** How does the architecture compare with a general-purpose AI assistant used by an experienced Bangladesh company-law practitioner, particularly in uncertain, incomplete, contradictory and temporally sensitive cases?

**RQ5 — Correction and reassessment:** When a source, proposition, event-date mapping or evidence record is corrected, can the system identify affected historical conclusions without silently rewriting the original decision record?

## 4. Hypotheses and claims discipline

Proposed hypotheses:

- **H1:** The proposed architecture reduces unsupported violation approvals compared with a citation-based baseline.
- **H2:** It improves identification of material legal dependencies, exceptions, entity applicability and temporal-version issues compared with citation-only and provenance-only baselines.
- **H3:** It reduces definitive conclusions made without sufficient company-specific evidence.
- **H4:** It improves independent reconstruction of the legal and evidential basis of a conclusion.
- **H5:** It improves identification of historical outputs affected by a corrected source or proposition.

H1–H5 remain hypotheses until tested. Report negative, mixed and null results. Do not frame a failure to outperform lawyer-assisted AI as a failed study; it may identify the limits of automation and the domains where professional judgment remains decisive.

## 5. Formal accountability model

Let:
- (r) = legal obligation/rule;
- (c) = company or regulated entity;
- (t) = legally relevant event date;
- (E) = company-specific evidence set;
- (A_r) = legal proposition is qualified and authorised for the stated scope;
- (T_{r,c,t}) = operative legal version is resolved for the relevant date;
- (P_{r,c}) = company/entity applicability is established;
- (F_{r,c,t,E}) = required factual predicates and evidence are sufficient;
- (H_{r,c}) = required qualified human/legal disposition is recorded;
- (R_r) = rule-specific score-release authorisation;
- (G) = global score-release authorisation.

Eligibility for an authorised statutory finding:

[
D_{r,c,t,E}=A_r\land T_{r,c,t}\land P_{r,c}\land F_{r,c,t,E}
]

Where the applicable governance model requires human sign-off:

[
V_{r,c,t,E}=D_{r,c,t,E}\land H_{r,c}
]

Score release is a separate decision:

[
S_{r,c,t,E}=V_{r,c,t,E}\land R_r\land G
]

Do not hard-code the proposition that every individual case requires a fresh lawyer signature if the actual product governance policy does not require it. Distinguish reviewer approval of the legal proposition from company-specific case review, product-owner disposition and release authorisation.

### Minimum state semantics

At minimum, preserve separate outcomes for:
- compliant / obligation satisfied;
- supported violation;
- not applicable;
- insufficient evidence;
- unknown or unverified fact;
- contradictory evidence;
- unresolved legal anchor;
- unresolved temporal version;
- judgment required;
- withheld;
- approved but not score-released.

Missing customer-uploaded material is not proof that a statutory act did not occur. Registry unavailability is not proof of non-filing. A source hash is not legal authentication. A software test is not a legal opinion.

## 6. Current NLC repository baseline

### 6.1 Baseline and running pull requests

The latest consolidated branch inspected was PR #518:

- PR: https://github.com/nazmulbijoy9105-coder/nlc_platform/pull/518
- Branch: `fix/consolidated-source-neon-staging-20261214`
- Head at inspection: `6768d57544ec091f6697e8cb8163921cbfd27f0f`
- Base: `main`
- State at inspection: open and mergeable; not merged.
- PR describes persisted, non-revoked legal approval checks; fail-closed statutory findings and rescue actions; no fallback to candidate approvals when persisted approvals are empty; score withholding; revision locking; source-byte hash integrity separated from legal authentication; and regression tests.

Other relevant open PRs observed:
- PR #513 — RJSC returns lifecycle / source-linked deadline registry: https://github.com/nazmulbijoy9105-coder/nlc_platform/pull/513
- PR #512 — 85-rule authority register / persisted approval gating: https://github.com/nazmulbijoy9105-coder/nlc_platform/pull/512
- PR #515 — source-capture inventory correction: https://github.com/nazmulbijoy9105-coder/nlc_platform/pull/515
- PR #487 — M27.1 scope-bound dependency completeness reference contract: https://github.com/nazmulbijoy9105-coder/nlc_platform/pull/487
- PR #456 — read-only NLC MCP server: https://github.com/nazmulbijoy9105-coder/nlc_platform/pull/456

PR #486 was merged as a pure reference contract, but its own description says it is not wired into live scoring, API responses, migrations or production release controls. PR #487 likewise describes a reference contract; its verification booleans are trusted-ingestion outputs and the module itself does not retrieve artifacts, recompute hashes, authenticate credentials or prove legal inventory completeness.

**Do not assume separately open PRs are merged into PR #518.** Verify ancestry and exact branch contents before describing combined behaviour.

### 6.2 PR #518 CI snapshot

At the first status inspection, several checks were still running. A subsequent exact-head check/log inspection updated that picture:

Completed successfully:
- Security closure structure;
- API contract smoke;
- Dependency license policy;
- SBOM;
- Secret scan;
- Worker health;
- Tenant isolation (PostgreSQL RLS);
- Alembic single head;
- CodeQL SAST.

Failed:
- Legal engine assurance (run 49534340086). The failing job chain includes `legal-rule-catalogue-parity` and `legal-engine-p0`.
- The concrete failing test is `tests/unit/test_85_rule_authority_register.py::test_source_snapshot_discrepancy_prevents_legal_completeness`. It expected `source_reconciliation.discrepancy_status == "UNRESOLVED"`, but the current authority register now records `RECONCILED_COUNTING_BASIS_LEGAL_MAPPING_OPEN`.
- The register's reconciliation says the counting discrepancy is resolved as a counting-basis issue (78/85 exact candidate mappings; VAT-003 excluded as non-mappable), while legal mapping remains open. The test expectation appears stale relative to the updated register semantics. This is a likely test/contract mismatch, not proof that legal mapping is complete.
- The dependent `legal-engine-p0` job failed because the catalogue result was failure; scope, provenance and publication sub-results succeeded.

Still running at the latest check:
- General CI (run 49534340389).

The exact CI snapshot is time-sensitive. Do not claim PR #518 is green, merge-ready in the sense of passing all required checks, or production-released until the failing test/contract is reconciled and all required checks pass on the final head.

### 6.3 Architecture and implementation evidence

Important backend locations on the research baseline:

- `canonical_architecture/legal_proposition.py` — qualified proposition, authority reference, temporal qualification, dependencies, uncertainty, evidence links, adjudication and application assessment.
- `app/services/legal_proposition_runtime.py` — persisted proposition loading and reviewer/source verification flags.
- `app/rule_engine/engine.py` — statutory evaluation, temporal selection and statutory finding authorisation.
- `app/services/compliance_service.py` — compliance evaluation persistence and scoring controls.
- `app/services/rescue_service.py` and `app/api/rescue.py` — rescue decisions and update controls.
- `alembic/versions/0133_information_only_fact_provenance.py` through `0139_runtime_legal_proposition_loader.py` — provenance, qualified proposition, temporal mapping/audit, reviewer registry, RLS/validation and runtime loader migration sequence (confirm exact filenames and head on the active branch before citing a migration as applied).
- `docs/VERSIONED_QUALIFIED_LEGAL_PROPOSITIONS.md`;
- `docs/LEGAL_BASIS_MATRIX.md`;
- `docs/legal/85_RULE_SOURCE_VALIDATION_REGISTER_2026-11-27.md`;
- `docs/legal/85_RULE_RECONCILIATION_NOTES_2026-12-11.md`;
- `docs/legal/85_rule_source_and_evidence_workpack_v1.json`;
- `docs/legal/85_rule_consolidated_authority_register_v1.json`;
- `docs/legal/85_rule_operating_interval_register_v1.json`;
- `docs/legal/85_rule_source_hash_register_v1.json`;
- `docs/legal/85_rule_legal_release_completion_blockers_v1.json`;
- `docs/legal/COMPANIES_ACT_SCHEDULES_RULES_RJSC_SERVICES_MASTER_MATRIX_2026-11-13.md`;
- `docs/legal/85_RULE_COUNSEL_VALIDATION_DOCKET.md`;
- `.agents/skills/bd-legal-source-research/SKILL.md`.

### 6.4 Critical distinction: architecture vs populated legal data

The repository has substantial structures for qualified propositions, source lineage, reviewer qualification, temporal selection, company facts, evidence links, and release gates. That is evidence of an implemented design/schema/code path, not proof that the legal data are complete or that all controls are operational in production.

The current workpack coverage snapshot records:

| Measure | Current recorded value | Correct interpretation |
|---|---:|---|
| Canonical rule identities | 85 | Inventory count, not legal completeness |
| Companies Act rule entries | 66 | Candidate source family count |
| Evidence-model mappings | 43/85 | Mapped subset, not full evidential completeness |
| Applicability mappings | 41/85 | Mapped subset |
| Candidate facts | 246 | Candidate input inventory |
| Rules with fact inventory | 85/85 | Fact candidates exist |
| Rules with candidate evidence roles | 85/85 | Candidate role presence only |
| Rule-specific evidence-role mappings | 43 | Not 85 complete evidence contracts |
| Fact records with candidate evidence contract | 292 | Candidate contracts, not verified issuer evidence |
| Independently verified issuers | 0 | Issuer authentication remains open |
| Complete fact-to-evidence mappings | 0 | No complete mapping established |
| Candidate exact-provision rule mappings | 78/85 | Candidate mapping only |
| Rules without candidate exact provision | 7 | FX-001, INC-005, INC-006, TL-001, TL-002, TR-002, VAT-003 |
| Approved rules | 0 | No rule is legally approved |
| Resolved rule-specific operative intervals | 0 | Temporal legal population not complete |

### 6.5 Source-hash reconciliation as at 15 December 2026

The consolidated authority register reconciles earlier count discrepancies:

- 85 canonical rule identities.
- 79 rule rows have non-empty raw candidate provision arrays.
- VAT-003 is not counted as an exact rule mapping because the candidate section 64 concerns tax-period returns and conflicts with the catalogue's annual-return proposition.
- The workpack's exact candidate mapping count is therefore 78/85.
- Seven rules remain unmapped or non-mappable under the current workpack.
- The old blocker-register claim of 84/85 exact provision mappings is not reproducible and must not be repeated as the exact-mapping count.
- The current source-hash register maps 84/85 rules to captured primary-source bytes, with 10 unique primary-source byte artifacts; INC-006 is the sole rule without current primary-source bytes.
- The Companies Act 1994 HTML was recaptured on 14 December 2026; its hash is `6a15465aa07f84bea0097f5bf1a3c894e51cb9543293f36fced25c8e63745c89`.
- The 2026-12-11 source acquisition run captured 48 of 54 recorded candidate source URLs; post-capture reconciliation mapped FX-001 and TR-002, producing the current 84/85 rule-to-source hash mapping.
- The 21-May BIDA PDF in the capture artifact is not the BIDA Procedure 2023 required for INC-006; do not substitute it.
- Source hashes establish byte integrity only. They do not authenticate the issuing authority, prove that the document is an original Gazette, establish legal effect, complete the amendment chain, or approve a legal proposition.
- The source-validation Markdown register has an older top-level statement reporting zero captured hashes. For current byte-hash coverage, use the 14 December source hash register and 15 December consolidated authority register; retain the older validation register for its row-level candidate review status and reconcile its stale summary separately.

The consolidated authority register reports:
- legal authentication: NOT ESTABLISHED;
- independently authenticated issuers: 0;
- approved rules: 0;
- resolved rule-specific operative intervals: 0;
- non-exhaustive amendment histories: 85;
- legal release authorisation: false;
- scoring release authorisation: false.

### 6.6 Important legal-data conflicts to preserve

Do not silently resolve these by selecting the newest file or the largest candidate count:

1. **Companies Act commencement SRO 321-Law/1994:** BDLaws/DPP index date is recorded as 10 November 1994, while the original Gazette page visually shows 14 November 1994. Commencement is recorded as 1 December 1994. Preserve the publication-date discrepancy and verify the original Gazette bytes and legal effect.
2. **AGM-003/004:** exact provision granularity and Act 24/2020 section 85(1)(a) amendment treatment require rule-specific reconciliation.
3. **AGM-005:** catalogue statutory basis says section 89, while the candidate provision is section 85(2)(b). Section 89 concerns minutes, not quorum. Do not approve this rule until the proposition and source are reconciled.
4. **AGM-007:** adjourned-meeting notice candidates remain unresolved.
5. **TR-001/TR-006:** section 38(3A), inserted by the Second Amendment Act 2020, requires proposition-specific scope and fact mapping.
6. **FX-001:** out of scope for ordinary RJSC product scoring unless a valid scope authority and transaction trigger are established. Source capture alone does not turn it into an RJSC scoring obligation.
7. **INC-006:** exact BIDA Procedure 2023 source/version and current amendment chain remain unresolved; the captured 2018 Economic Zones guideline is not a substitute.
8. **VAT-003:** section 64 candidate does not match the annual-return proposition. Act 113/2026 is recorded as superseding Ordinance 38/2026 from 1 October 2026, but this does not cure the rule/proposition mismatch.
9. **Schedule I / Articles:** company-specific registered Articles can displace or qualify model regulations. Do not apply one universal AGM quorum or governance rule without the relevant Articles and company facts.
10. **Companies Rules 2009:** the master matrix reports that a complete authoritative consolidated text and amendment chain were not located in the reviewed source set. Rules-level completeness remains open.

## 6.7 M27.1 / M27.2 bounded-dependency research track

PR #492 is a separate open research branch: https://github.com/nazmulbijoy9105-coder/nlc_platform/pull/492  
Branch: `research/m27-2-bounded-dependency-completeness`  
Inspected head: `7f20dfe094d8effbaedc5560a3d03b4254af659f`

Specification: https://github.com/nazmulbijoy9105-coder/nlc_platform/blob/research/m27-2-bounded-dependency-completeness/docs/research/M27_2_BOUNDED_DEPENDENCY_COMPLETENESS.md  
Reference code: https://github.com/nazmulbijoy9105-coder/nlc_platform/blob/research/m27-2-bounded-dependency-completeness/app/rule_engine/accountability.py

This research track is directly relevant but is not part of PR #518 by assumption and is not production-integrated.

### M27.1: dependency inventory integrity

M27.1 binds a dependency inventory to a scope, artifact reference/digest and reviewer attestation; reconciles declared and extracted IDs; and rejects duplicate IDs, invalid dates and unverified trust-boundary assertions.

**Limitation:** exact reconciliation of a declared list does not prove that the list contains every legally material dependency. An empty or incomplete inventory can be perfectly reconciled.

### M27.2: bounded dependency completeness

M27.2 separates six propositions:
1. Artifact integrity.
2. Extraction integrity.
3. Inventory reconciliation.
4. Scope coverage.
5. Reviewed legal-completeness judgement.
6. Legal correctness of each proposition and its application.

Only the first three are principally addressed by M27.1. M27.2 requires a versioned scope, documented source universe and search protocol, source inclusion/exclusion reasons, amendment/commencement/repeal/transitional checks, unresolved-source treatment, and an authorised reviewer attestation bound to the exact scope, corpus and dependency-manifest digests.

Proposed statuses: NOT_ASSESSED, INCOMPLETE, INDETERMINATE, BOUNDED_COMPLETE_PENDING_REVIEW and BOUNDED_COMPLETE_REVIEWED. Only the final status may satisfy the dependency-completeness gate, and only for the reviewed scope and period. An empty dependency list requires documented coverage and a reasoned zero-material-dependency conclusion.

The specification defines 20 adversarial cases, including omitted amendments, unavailable sources, unjustified exclusions, unresolved commencement, conditional dependencies, scope changes, stale review periods, mismatched digests, invalid reviewer authority, undisclosed conflicts, reviewer disagreement, source conflicts and correction-impact tracking.

### Reference implementation status

The PR #492 branch contains `app/rule_engine/accountability.py` with bounded-scope, source-coverage, candidate-disposition, inventory and review-provenance structures. The module describes itself as a pure reference/shadow contract; it is not wired into production scoring and does not itself retrieve source artifacts, recompute hashes, authenticate professional credentials, prove source-universe coverage, persist immutable events or integrate with live APIs.

The M27.2 specification's opening status says "not yet implemented", while a later section describes the M27.2.1 reference-contract implementation. Treat this as a documentation status inconsistency. Code exists on the PR branch, but legal validation, trusted ingestion, persistence, production integration and empirical benchmark execution remain unestablished.

### PR #492 exact-head CI snapshot

At head `7f20dfe094d8effbaedc5560a3d03b4254af659f`:
- Legal engine assurance, tenant isolation, security closure, CodeQL, secret scan, Alembic single-head, worker health and API contract smoke passed.
- General CI failed on `tests/unit/test_canonical_integrity.py::test_counsel_docket_covers_all_85_rules_and_matches_unverified_candidates`, due to an expected LBR-001 candidate-text mismatch with the counsel docket.
- Dependency-license policy failed for `certifi==2026.11.20` (MPL-2.0) and `pyphen==0.19.0` (GPL/LGPL/MPL alternatives).

Therefore PR #492 was not green at the inspected head. These are not legal-validation failures, but they block a claim that the branch passed all required CI.

### M27.2 empirical metrics

The specification proposes material-dependency recall, omitted-material-dependency rate, unsupported definitive-output rate, correct withholding, false withholding, unresolved-conflict detection, correction-impact recall, and reviewer disagreement/adjudication rate.

**Research implication:** bounded completeness is a candidate separate gate between inventory reconciliation and legal-basis approval. It must be tested against frozen, independently adjudicated cases; a passing unit test cannot prove legal completeness.

---

## 7. Bangladesh legal-source acquisition plan

### 7.1 Source hierarchy

Use the following order and label every source type:

1. Original Bangladesh Gazette / authentic promulgated Bangla Act, Ordinance, SRO, Rule, notification and amendment.
2. Official Bangladesh Laws database consolidated text as a research navigation and cross-check source; confirm the Gazette and amendment chain for operative effect.
3. Official RJSC forms, filing instructions, certified extracts, filing acknowledgements and official registry records.
4. Official ministry, regulator, court and Registrar orders, circulars and decisions within their legal authority.
5. Authenticated company records: registered Memorandum/Articles, amendments, registers, resolutions, notices, minutes, attendance records, financial statements and transaction instruments.
6. Judicial decisions, especially authoritative appellate decisions, with court, case number, date, proposition and treatment.
7. Secondary literature, professional manuals and commentary, clearly labelled as secondary research only.

### 7.2 Repository-identified primary-source entry points

- Bangladesh Laws — Companies Act 1994: https://bdlaws.minlaw.gov.bd/act-print-788.html
- Bangladesh Government Press Gazette search: https://gazettes.dpp.gov.bd/
- DPP Companies Act commencement SRO 321-Law/1994 artifact: https://www.dpp.gov.bd/upload_file/gazettes/321-Law-1994.pdf
- Companies (Amendment) Act 2020, Act No. 7: https://bdlaws.minlaw.gov.bd/act-print-1308.html
- Companies (Second Amendment) Act 2020, Act No. 24: https://bdlaws.minlaw.gov.bd/act-print-1353.html
- RJSC official forms: https://roc.gov.bd/pages/forms/6922d9b8933eb65569dffa1c
- RJSC eBRS downloads: https://ebrs.rjsc.gov.bd/public/downloads
- RJSC eBRS FAQ: https://ebrs.rjsc.gov.bd/public/faqs
- RJSC fee information: https://app.roc.gov.bd/psp/rjsc_fees

Operational warning: the repository master matrix noted an eBRS testing notice on its 13 November 2026 audit date. Recheck current operational status before using it as evidence of an active filing channel. An RJSC FAQ or form is not a substitute for the enabling statutory provision.

### 7.3 Initial statutory source anchors for the first case set

- Companies Act 1994, section 81 — AGM timing: https://bdlaws.minlaw.gov.bd/act-788/act-part-print-355.html
- Companies Act 1994, section 85 — meeting notice and voting rules: https://bdlaws.minlaw.gov.bd/act-788/section-32909.html
- Companies Act 1994, section 89 — minutes: https://bdlaws.minlaw.gov.bd/act-print-788.html
- Companies Act 1994, section 183 — annual balance sheet presented at AGM: https://bdlaws.minlaw.gov.bd/act-788/section-33572.html
- Companies Act 1994, section 185 — balance-sheet and P&L form/content: https://bdlaws.minlaw.gov.bd/act-print-788/section-print-33574.html
- Companies Act 1994, section 190 — filing financial statements with Registrar: https://bdlaws.minlaw.gov.bd/act-788/section-33579.html
- RJSC official forms/downloads: https://ebrs.roc.gov.bd/public/downloads

Specific source observations to test:
- Section 183 links presentation of financial statements to an AGM under section 81.
- Section 190(1) contains two timing triggers: 30 days from presentation at the AGM, or, where no AGM occurred in the year, 30 days from the latest date by which the AGM ought to have occurred.
- Section 85(1)(a) text currently displayed on BDLaws states 21 days' written notice and includes shorter-notice consent conditions. Section 85(1)(b) includes accidental omission/non-receipt language. Both must be represented as conditions/exceptions, not ignored.
- Section 89 concerns minutes. It must not be misused as the quorum provision.
- Section 81 includes an interval rule between AGMs and an application to Court route. A valid Court order and its terms must be represented.
- Section 190 must not be used as the statutory anchor for annual-return filing intervals. The NLC legal work has previously identified section 36 and Schedule X as the annual-return anchor candidate; verify the exact Schedule X text and any relevant rules/procedure before approval.

### 7.3.1 Existing captured-source artifact

The repository's 11 December source-acquisition workflow produced a GitHub Actions artifact:
- Workflow run: https://github.com/nazmulbijoy9105-coder/nlc_platform/actions/runs/48777592727
- Artifact ID: `16519203795`
- Artifact name: `85-rule-source-capture-869218b8e4ed2e68214e97028236f01d58c9b6ed`
- Recorded size: 21,586,094 bytes.
- Artifact archive endpoint: https://api.github.com/repos/nazmulbijoy9105-coder/nlc_platform/actions/artifacts/16519203795/zip

The source hash register reports 54 unique candidate source URLs, 48 captured URLs and 6 failed/rejected URLs in that acquisition run. It records 48 captured artifact hashes recomputed and verified. Later post-capture reconciliation maps 84/85 rule identities to primary-source bytes; INC-006 remains missing.

This is a source-material acquisition artifact, not a legal approval package. Check artifact expiry and access permissions before relying on it. Preserve the downloaded ZIP and manifest unchanged, extract working copies separately, and verify each digest against the manifest. The original artifact is not a tracked source file in this research branch.

### 7.4 Required source-capture fields

For every source artifact:
- source_version_id and supersedes_version_id;
- exact instrument title, number, issuer and jurisdiction;
- original Gazette/official URL and locator;
- source type: Act, Ordinance, SRO, Rule, circular, court order, form, guidance;
- original language and any translation status;
- retrieved/accessed timestamp;
- original bytes, file size, content type and SHA-256;
- artifact storage path and capture-run ID;
- original-vs-consolidated-vs-copy status;
- authentication status and method;
- publication date, commencement date, effective-from and effective-to;
- savings, transitional, repeal, substitution and corrigenda references;
- exact provisions and pinpoint locations;
- unresolved source conflicts and reviewer disposition.

A digest verifies byte integrity after capture, not legal authenticity or effect.

## 8. Initial 12-rule research matrix: candidate selection, not legal approval

The initial subset should be drawn from the existing catalogue, but the experiment must not treat catalogue labels as established law.

| Rule ID | Candidate issue | Candidate legal anchor | Key research dependency | Initial priority |
|---|---|---|---|---|
| AGM-001 | First AGM timing | s.81(1) | Incorporation date, first AGM history, extension/Court order | High |
| AGM-002 | Subsequent AGM timing | s.81(1) | Prior AGM date, calendar year, 15-month interval, relief | High |
| AGM-003 | AGM notice period | s.85(1)(a) | Notice/service date, AGM date, short-notice consent, accidental omission | High |
| AGM-005 | AGM quorum | Candidate s.85(2)(b); catalogue says s.89 | Company type, member count, attendance, registered Articles | Hold pending identity reconciliation |
| AGM-007 | Adjourned meeting notice | Unresolved | Adjournment facts, original notice, Articles, exact statutory clause | Hold pending legal mapping |
| AR-001 | Annual return | s.36 / Schedule X candidate | AGM date, return contents, filing acknowledgement, deadline basis | High |
| AR-004 | Incomplete annual return | s.36 / Schedule X candidate | Filed return content and Schedule X particulars | Medium |
| ACC-001 | Financial statements not presented | s.183 | AGM held, financial statements and audit report, minutes | High |
| ACC-002 | Financial statements not filed | s.190(1) | AGM or latest required AGM date, filing evidence, statutory trigger | High |
| AUD-001 | First auditor appointment | s.210(6) candidate | Incorporation date, Board resolution, written consent | Medium |
| CAP-002 | Charge registration | s.159(1) candidate | Charge creation, registrability, instrument, Form XVIII and Court extension | Medium |
| OFF-001 | Registered office change | s.77 candidate | Change event, effective date, Form VI and registry acknowledgement | Medium |

**Do not put AGM-005 into a positive experimental set until the s.89 / s.85(2)(b) identity conflict is resolved.** A deliberately unresolved case can still be used as a negative/adversarial case to test whether NLC withholds approval.

**Do not put VAT-003 or FX-001 into the ordinary private-company core population.** VAT-003 has an annual-return proposition/section mismatch; FX-001 is marked out of scope for RJSC scoring unless a distinct trigger and authority are established.

### First five case candidates

For the first pilot, prioritise:
1. AGM-001;
2. AGM-003;
3. AR-001;
4. ACC-001;
5. ACC-002.

These provide different dependency structures: incorporation-to-AGM timing, notice and exception handling, annual-return procedure, AGM-to-accounts presentation, and AGM-to-Registrar filing. All five remain subject to source and legal review.

## 9. Evidence contract: mandatory design for each selected rule

Each rule must have a rule-specific manifest. Do not reuse a generic document checklist for all rules.

For each fact, record:
- fact_key and semantic definition;
- company/entity and relevant date;
- whether it is direct, derived or inferred;
- admissible evidence type;
- expected issuer/custodian;
- identity binding and verification method;
- source reference and retrieval date;
- evidence polarity: supports / contradicts / context;
- status: verified / unverified / disputed / unavailable / not produced;
- freshness and temporal relevance;
- chain-of-custody or certified-extract status;
- contrary evidence and legal exceptions;
- reviewer and adjudication record.

### Example: AGM-003 notice case

Candidate fact set:
- company identity and type;
- relevant AGM type;
- scheduled AGM date;
- date and method of notice dispatch/service;
- notice contents and agenda;
- Articles effective on the relevant date;
- members entitled to attend/vote;
- written shorter-notice consent where applicable;
- evidence of accidental omission/non-receipt if relied on;
- any Court/Registrar order or other legally relevant relief.

Candidate evidence:
- signed notice and proof of dispatch/service;
- member register at the relevant date;
- registered Articles and amendments;
- written consents;
- minute book and attendance records;
- relevant registry or postal records.

The precise statutory interpretation and admissibility/weight of each item require qualified Bangladesh legal review.

### Example: ACC-002 financial statement filing

Candidate fact set:
- company identity/type;
- whether AGM was held;
- actual AGM date;
- if no AGM, latest date on which AGM ought to have been held;
- date financial statements were presented;
- date filing was made;
- exact financial statements and annexures required;
- filing receipt/acknowledgement or certified RJSC record;
- any relevant Court order or other relief.

The deadline must be derived from the correct branch of section 190(1). Missing customer upload must not be treated as verified absence of a filing.

## 10. Comparative literature and systems

The comparisons are not equivalent competitors. Use an architectural literature table and a separate empirical baseline table.

### 10.1 LegalGraph

**Source:** Ogleznev and Pen, “From Statutory Text to Structured Legal Knowledge: Manual Annotation and Graph-Based Representation for Accountable LLM Reasoning,” Frontiers in Artificial Intelligence, 1 December 2026.  
https://www.frontiersin.org/journals/artificial-intelligence/articles/10.3389/frai.2026.1988863/full

What it addresses:
- expert semantic annotation;
- jurisdiction-sensitive annotation ontology;
- graph-based representation;
- dependency-aware retrieval;
- source and interpretative provenance;
- evaluation of retrieval, representation, reasoning and outcome quality.

Novelty consequence: NLC must not claim general invention of dependency-aware legal representation, provenance, expert annotation, or structured legal knowledge. The candidate distinction is the operational governance of consequential company-compliance findings and score release, if comparative evidence supports it.

### 10.2 ARCCS

**Source:** Filandrianos, Menezes, Zerva and Gianola, “ARCCS: An Automated Regulatory Compliance Checking System,” EMNLP 2026 System Demonstrations, pages 109–119.  
https://aclanthology.org/2026.emnlp-demos.10/  
Paper/preprint: https://arxiv.org/abs/2610.01345  
Project/code: https://github.com/geofila/ARCCS

What it addresses:
- regulation-to-atomic-requirement extraction;
- evidence retrieval against target documents;
- requirement-level compliance decisions;
- confidence and human-interpretable justifications;
- explicit Compliant, Non-Compliant, Insufficient Information and Human Required outcomes;
- GDPR policy and EU public procurement evaluation.

The paper reports up to 96.67% consistency in its GDPR evaluation and 98.8% violation-detection accuracy on a benchmark of more than 1,200 EU procurement rule checks. These are ARCCS-specific results and cannot be compared directly with NLC results from a different jurisdiction, dataset or task.

Novelty consequence: do not claim that NLC is first to retrieve evidence, abstain, defer to humans or generate auditable compliance reports. Test whether NLC's versioned authority, company-event temporal selection, company-specific legal applicability and separate release governance add value in the Bangladesh company-law task.

### 10.3 DataLex / Rules as Code

Sources:
- AustLII DataLex Developer's Manual: https://papers.ssrn.com/sol3/Delivery.cfm/SSRN_ID3437617_code722134.pdf?abstractid=3408555&mirid=1&type=2
- Mowbray, Greenleaf and Chung, “Law as Code: Introducing AustLII's DataLex AI”: https://austlii.community/foswiki/pub/DataLex/WebHome/datalex-intro.pdf
- AustLII DataLex: https://www.austlii.edu.au/

What it addresses:
- symbolic legal-rule representation;
- English-like knowledge representation;
- propositional and selected predicate-style reasoning;
- executable rule-based legal advisory and compliance applications.

Novelty consequence: do not claim NLC invented deterministic or symbolic legal reasoning. Compare the explicit source/version/evidence/reviewer/release lifecycle and Bangladesh-specific legal dependencies, not simply the use of rules or code.

### 10.4 LegalRuleML

Source: OASIS LegalRuleML Core Specification Version 1.0, approved 30 August 2021.  
https://www.oasis-open.org/standard/legalruleml-core-specification-version-1-0-oasis-standard/

What it provides:
- formal markup for legal norms, guidelines, policies and reasoning;
- a standard for representing legal normative rules and their characteristics.

Novelty consequence: LegalRuleML is a standard, not a complete end-to-end compliance product. Compare representational coverage, interoperability and mapping. Do not claim NLC is novel merely because it stores legal rules in a structured schema.

### 10.5 General AI + experienced lawyer

This is an empirical professional comparator, not a named software system.

Protocol must define:
- same case materials and source bundle;
- same company facts and evidence;
- model identity/version and prompt/tool conditions;
- lawyer qualification and relevant practice experience;
- time allowed and access to legal sources;
- whether the lawyer can correct the AI and request more evidence;
- output format and decision categories;
- reviewer blinding and independent reference assessment;
- cost and time measurements.

Do not simulate or invent a lawyer result. If no qualified practitioners participate, label this comparator as proposed/future work and do not claim it was tested.

### 10.6 Additional literature to search

Search and include only after reading and verifying full papers:
- Legal RAG and legal knowledge graphs;
- Rules as Code / Law as Code;
- computational law and formal legal reasoning;
- legal NLP evidence retrieval and abstention;
- explainability, contestability and auditability in high-stakes decision systems;
- regulatory compliance checking in finance, construction and procurement;
- temporal databases, provenance and event sourcing;
- human-AI decision support and selective prediction/defer-to-expert systems.

## 11. Empirical design

### 11.1 Experimental conditions

- **B0 — Citation baseline:** a conventional rule evaluation with statutory citation but without the full proposed dependency/evidence accountability controls.
- **B1 — Provenance baseline:** source/provenance links and traceability, but without the full proposed dual-gate lifecycle.
- **P1 — Proposed architecture:** versioned legal propositions, temporal and entity applicability, dependency completeness, evidence sufficiency, uncertainty preservation, finding governance, release controls and correction-impact tracking.
- **C1 — General AI + experienced lawyer:** professional workflow as specified in Section 10.5.

B0, B1 and P1 are system/architecture conditions. C1 is a human-assisted workflow. Do not present them as identical software products.

### 11.2 Pilot size and sampling

Proposed initial pilot: 30 cases, subject to availability of sufficiently documented and legally adjudicated cases.

- 10 relatively straightforward statutory obligations;
- 10 cases involving temporal, company-type, Articles or other dependencies;
- 10 cases involving missing, contradictory, disputed or insufficient evidence, exceptions or unresolved interpretation.

Use matched cases across systems. The reference assessment should be independent of the tested systems. A 30-case pilot is exploratory and supports failure analysis; it does not establish universal superiority or strong statistical generalisation.

### 11.3 Metrics

1. Legal-anchor accuracy.
2. Provision/subsection accuracy.
3. Temporal-version accuracy.
4. Company/entity applicability accuracy.
5. Dependency recall and precision.
6. Evidence sufficiency accuracy.
7. Unsupported violation approval rate.
8. False-withholding rate.
9. Appropriate abstention / human-deferral rate.
10. Contradictory-evidence handling.
11. Audit reconstruction completeness.
12. Correction-impact recall and precision.
13. Time to decision and professional review time.
14. Cost per assessed case.

Define numerators, denominators, adjudication rules and missing-data treatment before running the pilot. Report confidence intervals where meaningful. Avoid using a single composite accuracy score to conceal unsafe false approvals.

### 11.4 Ground truth and adjudication

- Use at least two qualified Bangladesh company-law reviewers where feasible.
- Resolve disagreements through a documented adjudication procedure.
- Reviewers must see the underlying source bundle and relevant event-date facts.
- Record whether a matter is settled law, interpretation-dependent, fact-dependent or unresolved.
- Preserve dissenting interpretations where they are legally plausible.
- Blind reviewers to system identity where practicable.
- Record conflicts of interest and reviewer qualifications.
- The reference assessment must not be generated by NLC itself.

### 11.5 Correction experiment

Create controlled correction scenarios:
- a primary source artifact is replaced/corrected;
- an amendment effective date is corrected;
- a company event date is corrected;
- a required evidence record is found to be invalid;
- an exception or Court order is added;
- a proposition is narrowed or withdrawn.

Measure whether the system identifies all affected outputs, preserves historical snapshots, records the correction reason and creates a new assessment rather than rewriting the old one.

## 12. Repository-to-research traceability matrix

| Research requirement | Repository evidence | Research status / next action |
|---|---|---|
| Canonical rule inventory | 85-rule workpack and authority register | Reconcile candidate IDs and scope |
| Source provenance | source hash register, legal_sources schema | 84/85 byte mappings; authenticate issuers and instruments |
| Legal proposition | versioned proposition model and migrations | Populate and adjudicate selected rules |
| Temporal selection | temporal qualification, version mapping and selector | All rule-specific operative intervals currently unresolved |
| Applicability | applicability model and workpack | 41/85 mappings; complete selected-case company logic |
| Evidence | fact provenance, evidence links and workpack | 43/85 rule-specific mappings; zero complete fact-to-evidence mappings |
| Dependency completeness | M27.1 contract / PR #487 | Reference contract; verify persistence and runtime wiring |
| Reviewer qualification | reviewer registry and runtime loader | Verify real reviewer records and production use |
| Finding authorisation | rule engine and persisted proposition runtime | Test exact current PR head; do not infer from code presence |
| Score release | compliance service and release gates | PR #518 CI pending at inspection; confirm exact-head status |
| Rescue governance | rescue service/API and PR #518 | Verify with tests and exact branch review |
| Correction impact | reference contract and lineage/audit structures | End-to-end historical reassessment not yet demonstrated |
| Comparative evaluation | tests and proposed protocol | No comparative outcome established |

## 13. Immediate work programme

### Phase 1 — repository baseline and PR reconciliation
1. Recheck PR #518 exact head and all required CI checks.
2. Compare PR #518 with separately open PRs #512, #513, #515 and #487; identify overlapping changes and non-merged code.
3. Reconcile current source workpack, authority register, interval register, hash register and blocker register by blob SHA and as-of date.
4. Freeze a research snapshot with branch, commit, file hashes and retrieval date.
5. Keep the 85-rule catalogue separate from the 12-rule research subset.

### Phase 2 — Bangladesh legal-source matrix
1. Start with AGM-001, AGM-003, AR-001, ACC-001 and ACC-002.
2. Obtain official Bangla Act text and original Gazette/amendment artifacts.
3. Verify SRO 321-Law/1994 and preserve the publication-date discrepancy.
4. Verify Act 24/2020 section 5 amendment to section 85(1)(a) and its Gazette.
5. Verify section 36 and Schedule X for annual returns.
6. Verify sections 81, 183 and 190 dependency and event-date logic.
7. Retrieve the actual company's registered Articles for any Articles-dependent case.
8. Record exceptions, relief, Court orders and contrary evidence.
9. Have each selected proposition reviewed and signed by a qualified Bangladesh legal practitioner; record separate product-owner disposition.

### Phase 3 — evidence manifests and implementation audit
1. Create rule-specific fact/evidence manifests.
2. Verify source issuer and custodian classes.
3. Distinguish direct, derived and inferred facts.
4. Test empty evidence-role arrays and other vacuous completeness cases.
5. Test contradictory evidence, missing facts and unavailable registry records.
6. Verify temporal selection and finding authorisation end-to-end.
7. Verify score-release gates and historical correction propagation.
8. Record code/test/CI/production status separately.

### Phase 4 — comparative pilot
1. Freeze 30-case corpus and reference decisions.
2. Define B0, B1 and P1 configurations.
3. Recruit qualified C1 practitioners if possible.
4. Run matched assessments and blind adjudication.
5. Report all metrics and limitations, including adverse outcomes.

### Phase 5 — manuscript
1. Finalise literature gap only after full-text review.
2. Write doctrinal method and statutory matrix.
3. Describe architecture as implemented, partially implemented or proposed with evidence for each label.
4. Report actual empirical results only.
5. Explain failures, scope limitations and professional oversight.
6. Select a credible journal/conference after confirming scope, review model, fees and publication timelines.

## 14. Required research matrix schema

The working machine-readable matrix should ultimately have linked records with these fields:

**Source record:** source_version_id, instrument_id, title, issuer, source_type, jurisdiction, original_uri, artifact_path, SHA-256, byte_size, content_type, capture_time, authentication_status, language, Gazette reference.

**Provision record:** provision_id, instrument_id, section/subsection/schedule/paragraph, exact_text_reference, legal proposition, duty_holder, action, trigger, conditions, exceptions, legal consequence, interpretation_status.

**Temporal record:** publication_date, commencement_date, effective_from, effective_to_exclusive, amendment_id, repeal/substitution, savings, transitional treatment, corrigendum, event_date_basis, knowledge_date.

**Applicability record:** company_type, listed_status, sector, transaction_type, registration/threshold facts, Articles version, trigger, exclusion, applicability decision, rationale.

**Evidence record:** fact_key, fact definition, direct/derived/inferred, evidence_role, evidence_type, issuer_class, custodian, identity binding, verification method, evidence URI, hash, source date, polarity, status, contrary evidence, reviewer.

**Adjudication record:** reviewer identity, qualification reference, verified-by, decision date, scope, written decision reference, unresolved issues, product-owner disposition, rule release status.

**Evaluation record:** case_id, system condition, input snapshot hash, output, legal correctness, evidence sufficiency, dependency completeness, temporal accuracy, abstention, false approval, false withholding, audit reconstruction, correction impact, reviewer adjudication.

## 15. Source and document register

### Repository files — priority order

1. [Consolidated 85-rule authority register JSON](../legal/85_rule_consolidated_authority_register_v1.json)
2. [85-rule source/evidence workpack JSON](../legal/85_rule_source_and_evidence_workpack_v1.json)
3. [85-rule operating interval register JSON](../legal/85_rule_operating_interval_register_v1.json)
4. [85-rule source hash register JSON](../legal/85_rule_source_hash_register_v1.json)
5. [85-rule release completion blockers JSON](../legal/85_rule_legal_release_completion_blockers_v1.json)
6. [85-rule source validation register](../legal/85_RULE_SOURCE_VALIDATION_REGISTER_2026-11-27.md)
7. [85-rule reconciliation notes](../legal/85_RULE_RECONCILIATION_NOTES_2026-12-11.md)
8. [Companies Act, schedules, rules and RJSC master matrix](../legal/COMPANIES_ACT_SCHEDULES_RULES_RJSC_SERVICES_MASTER_MATRIX_2026-11-13.md)
9. [ILRMF legal basis matrix](../LEGAL_BASIS_MATRIX.md)
10. [Versioned qualified legal propositions](../VERSIONED_QUALIFIED_LEGAL_PROPOSITIONS.md)
11. [Counsel validation docket](../legal/85_RULE_COUNSEL_VALIDATION_DOCKET.md)
12. [Bangladesh legal-source research skill](../../.agents/skills/bd-legal-source-research/SKILL.md)

### External scholarly and standards sources

- LegalGraph — https://www.frontiersin.org/journals/artificial-intelligence/articles/10.3389/frai.2026.1988863/full
- ARCCS / ACL Anthology — https://aclanthology.org/2026.emnlp-demos.10/
- ARCCS preprint — https://arxiv.org/abs/2610.01345
- ARCCS source repository — https://github.com/geofila/ARCCS
- DataLex Developer's Manual — https://papers.ssrn.com/sol3/Delivery.cfm/SSRN_ID3437617_code722134.pdf?abstractid=3408555&mirid=1&type=2
- DataLex introduction — https://austlii.community/foswiki/pub/DataLex/WebHome/datalex-intro.pdf
- LegalRuleML OASIS Standard — https://www.oasis-open.org/standard/legalruleml-core-specification-version-1-0-oasis-standard/

## 16. Publication integrity rules

- Every factual claim about NLC implementation must cite a file, commit, test or CI run.
- Every legal proposition must cite an authenticated primary authority and qualified review record.
- Every empirical finding must be traceable to the frozen case corpus and evaluation output.
- Every comparator claim must be supported by its primary paper, specification or source repository.
- Clearly label architecture proposals, code present but unwired, test-covered behaviour, CI-verified behaviour and production-observed behaviour.
- No invented reviewer names, legal signatures, sources, Gazette dates, test results, case counts or performance numbers.
- Preserve unresolved legal interpretations and negative findings.
- Do not claim that hash capture equals source authentication.
- Do not claim that a passing test proves statutory correctness.
- Do not claim superiority over experienced lawyer-assisted AI without a controlled comparative study.
- Do not publish confidential company/customer evidence; use anonymisation, permissions and a defensible research ethics/data-governance protocol.

## 17. Current conclusion and next gate

The repository supports a serious research programme: the proposition model, source and evidence workpacks, temporal structures, reviewer registry, persisted approval loader and release controls provide a concrete implementation to investigate.

But the present legal-data state is not sufficient to claim an 85-rule validated legal corpus:
- 0 independently authenticated issuers;
- 0 complete fact-to-evidence mappings;
- 0 approved rules;
- 0 resolved rule-specific operative intervals;
- 84/85 rule-to-source SHA-256 mappings in the current 2026-12-14 source-hash register (10 unique primary-source artifacts; INC-006 missing), not legal approvals. The older 2026-12-11 archive-local hash-application report records 82/85 for that earlier snapshot (FX-001, INC-006 and TR-002 missing);
- 78/85 candidate exact-provision mappings, not confirmed legal anchors.

**Next gate:** the first five working source/evidence dossiers have now been created at [NLC Five-Rule Source and Evidence Dossiers](NLC_FIVE_RULE_SOURCE_EVIDENCE_DOSSIERS_2026-12-15.md). They are not independently counsel-reviewed. Before freezing the 30-case comparative pilot, resolve the high-priority gaps recorded there: AGM-003 historical 14/21-day versioning; AR-001 section 36 first/only-general-meeting trigger and first 18-month list; ACC-002 section 190 no-AGM alternative trigger; and affirmative evidence requirements for negative facts.


## 18. Source archive unpacked and five-rule dossier results — 2026-12-15

The GitHub Actions source-capture artifact (ID `16519203795`, workflow run [48777592727](https://github.com/nazmulbijoy9105-coder/nlc_platform/actions/runs/48777592727)) was downloaded and unpacked. The ZIP was 21,586,094 bytes and contained 52 entries (34,713,825 uncompressed bytes). SHA-256 was recomputed for the selected source files and matched the acquisition manifest.

The five-rule working dossiers are in [NLC_FIVE_RULE_SOURCE_EVIDENCE_DOSSIERS_2026-12-15.md](NLC_FIVE_RULE_SOURCE_EVIDENCE_DOSSIERS_2026-12-15.md). Key findings:

- AGM-003: Act 24/2020 changed section 85(1)(a) from 14 to 21 days effective 26-Nov-2020. The inspected engine uses a static 21-day constant; historical event evaluation needs temporal version selection.
- AR-001: section 36 applies to share-capital companies; it requires a first annual list within 18 months of incorporation and then at least annually. Section 36(3) refers to 21 days after the first general meeting of the year or the only general meeting, not invariably the last AGM date. The inspected engine uses `last_agm_date + 21 days`.
- ACC-002: section 190(1) has an alternative deadline trigger when no AGM is held. The seed expression based on `days_since_agm > 30` is incomplete for that branch; the runtime engine currently withholds a final conclusion pending authenticated RJSC evidence.
- ACC-001 and ACC-002 must remain separate: presentation at AGM under s.183 versus filing with Registrar under s.190. Section 183(3) adds audit/report requirements; section 190(1A) adds a separate PIE/FRC condition.
- The five selected rules remain unresolved and score-ineligible. Hash matches establish file integrity only.

**Coverage reconciliation:** the 11-Dec archive-local `hash_application_report.json` reports 82/85 for that snapshot. The latest dedicated 14-Dec `85_rule_source_hash_register_v1.json` reports 84/85 rule-to-source SHA-256 mappings across 10 unique primary-source artifacts, with INC-006 missing; it also records a refreshed Companies Act capture (SHA-256 `6a15465aa07f84bea0097f5bf1a3c894e51cb9543293f36fced25c8e63745c89`). Separately, the 15-Dec authority register reconciles the exact candidate-provision count to 78/85; the prior 84/85 provision-mapping claim is not reproducible. Keep the source-hash and exact-provision metrics distinct.

---
**Document control:** This file is a consolidated research index and working protocol. It does not replace the linked source artifacts, statutory texts, reviewer decisions, test reports or original captured files. Reconcile it against the active repository branch before each research release.
