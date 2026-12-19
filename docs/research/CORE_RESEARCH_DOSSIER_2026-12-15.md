# Core Research Dossier — Dual-Gate Accountability for Computational Compliance
**Snapshot date:** 15 December 2026  
**Status:** Research working document; not a validated manuscript, legal opinion, or production-release approval.  
**Repository:** nazmulbijoy9105-coder/nlc_platform  
**Research branch:** research/dual-gate-accountability-dossier-20261215

## 1. Working title and thesis

**Working title:** Authorising Computational Compliance Conclusions: A Dual-Gate Accountability Framework for Bangladesh Corporate Law.

**Central thesis:** A computational system should not authorise an adverse statutory compliance conclusion merely because it can identify a potentially relevant provision and a potentially adverse fact. The conclusion requires two independently supported substantive gates:

1. **Legal-basis sufficiency:** an identified and authenticated legal authority; the correct operative version for the relevant date; established applicability; resolved material dependencies, exceptions and conflicts; and a reasoned, authorised legal disposition.
2. **Factual-evidence sufficiency:** an established factual predicate; evidence fit for that predicate; a traceable issuer and collection/verification method; temporal relevance; and assessment of contradictory or missing evidence.

The system must preserve unresolved states rather than convert uncertainty into compliance, breach, or a score. Institutional authorisation and technical execution remain separate controls over the two substantive gates.

NLC is an implementation/evaluation case study. Its architecture is evidence for what has been built; it is not proof that its legal propositions are correct or that the system is production-authorised.

## 2. Research questions (refined 16 December 2026)

**Primary RQ1:** In Bangladesh corporate-law compliance cases, does an operational mechanism that separately evaluates legal-basis sufficiency and factual-evidence sufficiency, represents ordered legal dependencies, and blocks adverse score release when either gate is unresolved reduce unsupported adverse dispositions compared with (i) citation-only and provenance-only baselines and (ii) a faithful implementation of Gupta's regulatory evidentiary-closure audit protocol, without producing an unacceptable increase in false withholding?

**Secondary RQ2:** To what extent does explicit source-version, effective-date, applicability, dependency and exception modelling improve detection of material legal omissions and event-date errors compared with citation-only and provenance-only configurations?

**Secondary RQ3:** What is the trade-off between correct withholding when the legal or factual gate is unresolved and false withholding where the available record is sufficient to support a conclusion?

**Secondary RQ4:** When a source, proposition, applicability determination or evidence item is corrected, can the mechanism identify affected historical outputs, preserve the original decision record and generate a traceable reassessment without silently rewriting prior results?

**Human comparator question:** How do B0/B1/REC-1/P1 results compare with qualified Bangladesh legal-practitioner review under the same frozen case packet, output schema and review constraints, and where do reviewer disagreements remain?

The previous five-question formulation is superseded. Product comparisons are experimental/comparative methods, not standalone research questions.

## 3. Provisional contribution and literature gap

The contribution must not be framed as the first system to provide traceability, evidence, abstention, human review, dependency-aware retrieval, conclusion-relative evidence sufficiency or legal-rule formalisation. These capabilities are already present in the comparator literature.

**Critical prior-art update (16 December 2026; Gupta full text reviewed):** Gupta (2026), “Regulatory evidentiary closure as a formal framework for citation faithfulness in large language models,” directly formalises conclusion-relative source/evidence coverage, material elements, authority, domain-indexed support, exception/scope/effective-date checks, abstention or qualification, and reviewer signoff/audit recording. The paper also identifies the need for empirical validation and the instability that can arise when reviewers construct different defensible material-element sets. The NLC study must not claim firstness for conclusion-relative sufficiency, material-element coverage, exception checking, temporal scope, abstention or audit records.

The primary empirical comparator set must now include **REC-1**, a faithful operationalisation of Gupta's nine-step reviewer protocol if this can be implemented without material alteration. The remaining candidate contribution is narrower: test whether NLC's separately typed legal-basis and factual-evidence gates, ordered prerequisite dependencies, and actual adverse score-release control add measurable value beyond a faithful closure protocol in Bangladesh corporate-law cases. The article expressly covers temporal and authority considerations, so these cannot be claimed as NLC novelties. The ordered-dependency distinction and integrated score-release consequence are hypotheses requiring concrete counterexamples and empirical tests, not established novelty. See `docs/research/PRIOR_ART_STRESS_TEST_GUPTA_LEGALGRAPH_ARCCS_v1.md`.

The targeted critical literature review, refined questions and revised two-track benchmark design are recorded in `docs/research/RESEARCH_QUESTION_AND_CRITICAL_LITERATURE_REVIEW_v1.md`. The full systematic search and independent validation remain incomplete.

## 4. Comparator map

| Comparator | What it contributes | What it does not establish for this study | NLC research distinction to test |
|---|---|---|---|
| **LegalGraph (Ogleznev & Pen, 2026)** | Expert semantic annotation, jurisdiction-sensitive ontology, graph representation, dependency-aware retrieval, source and interpretative provenance; proposes layered retrieval/representation/reasoning/outcome evaluation. | The article expressly does not claim empirical superiority of graph-grounded reasoning over text-only alternatives. It also states that institutional accountability—who may decide, review and answer—cannot be settled by a representation layer. | Study the authorisation of an adverse compliance conclusion after legal and factual sufficiency checks, not merely the representation or retrieval of normative structure. Avoid claiming that dependency-aware representation itself is novel. |
| **ARCCS (Filandrianos et al., EMNLP 2026)** | Agentic, regulation-agnostic requirement extraction and document checking; traceable requirements, evidence quotes, confidence scores and explanations; outcomes include COMPLIANT, NON_COMPLIANT, INSUFFICIENT_INFORMATION and HUMAN_REQUIRED. Reports 98.8% violation-detection accuracy on an EU procurement benchmark and up to 96.67% legal/evidential consistency in its GDPR evaluation. | These reported results are benchmark-specific and are not directly comparable with NLC's Bangladesh company-law setting. A confidence threshold or human-required label is not equivalent, without further evidence, to a legally authorised source-and-evidence gate. | NLC's question concerns persistent, versioned statutory authority, operative intervals, rule applicability, company facts and the release consequences of unresolved legal authority. Treat ARCCS as a close comparator, not a straw man. |
| **DataLex / AustLII** | Rule-based legal reasoning and Rules-as-Code environment; legal advisory, regulatory compliance and decision-support applications; published work addresses transparency, traceability, source links and accountability in Rules as Code. | It is an application platform and approach, not a controlled benchmark of NLC's exact dual-gate authorisation problem. | Compare governance and explanation mechanisms, while acknowledging DataLex's established traceability and public-domain explainability work. |
| **LegalRuleML (OASIS)** | A formal interchange/representation standard for legal norms, including deontic operators, defeasibility, temporal management, jurisdiction, multiple semantic annotations and authorial/provenance tracking. | It is a standard, not a deployed compliance SaaS or an empirical demonstration of fact-evidence authentication and score-release authorisation. | Treat it as a possible representational/interoperability reference, not as a competing product. Map NLC propositions to relevant concepts where useful. |
| **General AI-assisted professional review** | Flexible reasoning and drafting with professional verification; empirical studies document accuracy variability and hallucination risks in legal tasks and tools. | Human review alone does not guarantee a complete source universe, reproducible dependency coverage or a preserved correction trail. | Compare under identical source packs, facts, time limits, reviewer instructions and outcome labels. Measure reviewer disagreement and time, not just final accuracy. |

### Key literature and standards

1. Ogleznev, V. & Pen, S. (2026), “From statutory text to structured legal knowledge: manual annotation and graph-based representation for accountable LLM reasoning,” *Frontiers in Artificial Intelligence* 9:1988863. DOI: https://doi.org/10.3389/frai.2026.1988863
2. Filandrianos, G., Menezes, J. S., Zerva, C. & Gianola, A. (2026), “ARCCS: An Automated Regulatory Compliance Checking System,” *Proceedings of EMNLP 2026: System Demonstrations*, pp. 109–119. DOI: https://doi.org/10.18653/2026.emnlp-demos.10
3. Mowbray, A., Greenleaf, G. & Chung, P. (2019), *AustLII's DataLex Developer's Manual*. SSRN: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3408555
4. “Explainable AI (XAI) in Rules as Code (RaC): The DataLex approach,” *Computer Law & Security Review* 48 (2023), 105771. DOI: https://doi.org/10.1016/j.clsr.2022.105771
5. OASIS, *LegalRuleML Core Specification Version 1.0*, 30 August 2021: https://docs.oasis-open.org/legalruleml/legalruleml-core-spec/v1.0/legalruleml-core-spec-v1.0.html
6. Magesh, V. et al. (2025), “Hallucination-Free? Assessing the Reliability of Leading AI Legal Research Tools,” *Journal of Empirical Legal Studies* 22, 216–242. DOI: https://doi.org/10.1111/jels.12413
7. “The digital transformation of jurisprudence: an evaluation of ChatGPT-4's applicability to solve cases in business law,” *Artificial Intelligence and Law* (2024). DOI: https://doi.org/10.1007/s10506-024-09406-w

## 5. Empirical design

### 5.1 Unit of analysis

The unit is a **frozen rule–company-fact–evaluation-date case**, not a rule ID alone. Each case must specify the legal question, entity type, triggering event, relevant date, factual assumptions, evidence bundle, source cut-off and expected decision state.

### 5.2 Conditions

- **B0 — Citation baseline:** rule evaluation with a statutory citation/source link, without a complete provenance or dependency gate.
- **B1 — Provenance baseline:** source identity, version/provenance metadata and traceable evidence references, but without the full bounded-dependency and dual-gate authorisation contract.
- **REC-1 — Regulatory evidentiary closure comparator:** a faithful reviewer-facing operationalisation of Gupta's nine-step protocol, if implementable without material alteration. Record all deviations. If not feasible, use a protocol-level comparison and do not claim a direct execution.
- **P1 — Proposed mechanism:** bounded source coverage, ordered dependency and temporal assessment, separately typed legal-basis and factual-evidence sufficiency, contradiction handling, unresolved states and controlled adverse authorisation/score release.
- **C1 — General AI-assisted professional review:** a general-purpose AI system used by a qualified Bangladesh legal reviewer under the same frozen materials, instructions and time budget.

B0/B1/P1 should be implemented as controlled ablations on the same NLC case inputs where technically possible. REC-1 is a separate reviewer-facing implementation of Gupta's nine-step closure protocol; it must not be collapsed into B1. If it cannot be implemented faithfully, use protocol-level comparison only and mark direct execution NOT_RUN. C1 is a separately administered general AI-assisted professional-review comparator. ARCCS may be described and, if a fair adapter is feasible, evaluated as an additional external system; do not imply it has already been run on the Bangladesh cases.

### 5.3 Gold-standard construction

- Freeze the legal question, source universe, source cut-off, case facts and expected output labels before system execution.
- Have qualified Bangladesh legal reviewers independently adjudicate source authority, operative interval, applicability, material dependencies, exceptions and legal interpretation.
- Have evidence reviewers assess factual predicate, evidence type, issuer, authenticity/verification, freshness, contradiction and sufficiency.
- Retain independent reviewer disagreement and reasons. Do not silently collapse disagreement into one label.
- Keep technical correctness, legal correctness and institutional authorisation as separate dimensions.
- Exclude a case from the scored gold-standard set if the source package cannot be authenticated or the legal issue cannot be adjudicated. Record it as unresolved rather than inventing a gold answer.

### 5.4 Outcomes and metrics

**Primary outcome**
- Unsupported definitive/adverse conclusion rate: definitive or adverse outputs lacking one or both required substantive gates.

**Secondary outcomes**
- Material dependency recall.
- Omitted-material-dependency rate.
- Exact legal-anchor and operative-version accuracy.
- Applicability and exception recall.
- Evidence sufficiency precision/recall.
- Contradiction detection rate.
- Correct withholding rate.
- False-withholding rate.
- Unresolved-conflict detection rate.
- Correction-impact recall, with historical output preservation.
- Reviewer disagreement/adjudication rate.
- Reviewer time and review burden.

Report numerators, denominators, case-level errors and confidence intervals where sample size permits. Do not treat unit-test success, hash coverage or PR merge as legal correctness.

### 5.5 Falsifiability

The thesis is weakened if P1 does not reduce unsupported definitive/adverse outputs or omitted material dependencies compared with B0/B1; if the reduction is achieved only by excessive false withholding; if independent reviewers cannot reproduce the gate dispositions; or if a material omitted dependency passes the purported completeness gate. A passing software test suite is not proof of legal completeness.

## 6. Current NLC repository evidence (15 December 2026 snapshot)

### 6.1 Source/evidence reconciliation

The open PR #518 branch contains a dated reconciliation document and updated registers. The current recorded figures are:

- 85/85 canonical rule rows.
- 78/85 candidate exact-provision mappings; seven are unresolved/non-mappable: FX-001, INC-005, INC-006, TL-001, TL-002, TR-002 and VAT-003.
- 79 raw non-empty candidate-provision arrays; VAT-003 is not counted as an exact mapping because the recorded annual-return proposition conflicts with the tax-period structure attributed to VAT Act section 64.
- 85/85 rule-to-source SHA-256 mappings across 11 captured primary-source byte artifacts.
- 49/50 unique recorded source URLs captured; one related BIDA-hosted mirror URL failed SSL acquisition. The DPP Gazette copy for INC-006 was separately captured.
- 0/85 independently authenticated issuers; 0/85 qualified legal approvals; 0/85 final rule-specific operative intervals; 85/85 amendment histories remain OPEN_NOT_EXHAUSTIVE.
- 0/85 complete fact-to-evidence mappings in the workpack; 292 fact records have candidate evidence contracts.
- All 85 legal-review states are REVIEW_REQUIRED; all 85 product decisions are NOT_REVIEWED; no rule is score eligible.
- In the consolidated authority register, canonical_rule_uuid and source_namespace are null and alias resolution is UNRESOLVED for all 85 rows. This is a separate identity-resolution gap; a source hash does not resolve rule identity.

**Interpretation:** the 85/85 hash result is byte-integrity coverage only. It does not authenticate the issuer, prove Gazette authenticity or legal effect, establish amendment completeness, determine the operative interval, prove applicability, or approve a proposition.

### 6.2 Relevant code and migration evidence

- Migrations 0134–0136 introduce versioned qualified legal propositions, temporal provision-selection audit and proposition temporal mapping.
- The proposition model separates authority, applicability, conditions, dependencies, temporal qualification, exceptions, interpretive uncertainty, supporting evidence, contradictory evidence and adjudication.
- The repository documentation states that event-date mappings remain NOT_ADJUDICATED for all 85 rules and that the runtime mechanism does not itself complete the underlying legal chains.
- Open PR #518 adds migration 0145 to serialize runtime evaluation against proposition revisions using transaction-scoped advisory locks and a database compatibility trigger. It also updates the runtime loader so a later unapproved revision blocks fallback to an older approved revision.
- PR #518's source-hash handling expressly separates byte integrity from legal authentication.

These are implementation facts on a pull-request branch, not proof of deployment or production integration.

### 6.3 Pull-request review snapshot

- **#518 — open:** consolidated source/Neon staging and fail-closed runtime changes. The PR is not merged. Workflow runs queried for commit 5ea0b25d2c8f273a9e487f498fa41ae1a9944f29 returned the status ACTION_REQUIRED; do not describe those checks as passing. The blocker register also says earlier tests failed and the newer head needs exact-SHA CI rerun.
- **#517 — merged:** consolidated replacement for overlapping #515/#516 source-capture work. It explicitly states that no production migration, deployment or legal/scoring release was performed.
- **#515 — still open:** appears to be a stale overlapping source-capture PR after #517's consolidation. Do not merge it independently without reconciling its diff against #517/#518.
- **#492 — open:** bounded dependency completeness research/contract work. The branch document contains a research specification and M27.2.1 reference-contract implementation section, but its opening status still says “not yet implemented or independently validated.” The PR summary describes implementation; reconcile this documentation-status inconsistency. At commit 7f20dfe094d8effbaedc5560a3d03b4254af659f, CI and dependency-license-policy checks failed; other listed checks succeeded.
- **#487 — open:** scope-bound dependency completeness reference contract. Its own description correctly states that digest/reviewer verification booleans are trust-boundary outputs; the module does not retrieve artifacts, recompute hashes, authenticate credentials, prove legal completeness, persist data or integrate live scoring.
- **#490 — open:** per-rule 85-rule legal-mapping closure ledger. Its stated purpose is to report blockers, not to approve legal mappings or enable scoring.
- Other open PRs include #512, #513, #500, #506, #501 and several older release/CI branches. Their presence is not evidence of merge or deployment. Review dependencies and exact branch heads before merging overlapping work.

## 7. Critical limitations and integrity controls

1. Do not describe 85/85 captured hashes as 85/85 authenticated legal sources.
2. Do not describe 78/85 candidate mappings as confirmed legal mappings.
3. Do not infer legal approval from a test pass, a migration, a PR merge, a source URL or a hash.
4. Do not claim the dual-gate contract is wired into production unless runtime/API/scoring paths and deployment evidence prove it.
5. Do not claim empirical superiority until the frozen B0/B1/REC-1/P1/C1 cases have been run and independently adjudicated.
6. Preserve unresolved legal interpretation, dissent, missing sources and unavailable evidence.
7. Keep research artifacts separate from production scoring, migration and deployment authorisation.

## 8. 30-day research execution sequence

**Days 1–5 — Freeze the research protocol**
- Reconcile open PRs and select a stable research snapshot.
- Freeze definitions for B0/B1/REC-1/P1/C1, output labels, metrics and exclusions.
- Build the source-universe register and case-selection criteria.

**Days 6–12 — Build the verified Bangladesh case pack**
- Select a small, doctrinally varied pilot from the 85-rule catalogue only where primary sources and operative versions can be verified.
- Complete source, amendment, commencement, applicability, dependency and evidence records.
- Obtain independent legal review; keep unresolved cases out of the definitive gold-standard set.

**Days 13–18 — Adjudicate and freeze cases**
- Create rule–fact–date case records.
- Independently label legal sufficiency, factual sufficiency, conflicts and expected output status.
- Record reviewer disagreement and adjudication.

**Days 19–24 — Execute the comparison**
- Run B0/B1/REC-1/P1 on identical frozen cases; REC-1 must faithfully implement the nine-step closure protocol or be clearly labelled protocol-only.
- Run C1 with a controlled reviewer protocol.
- Capture all outputs, system versions, prompts, source snapshots, logs and deviations.

**Days 25–30 — Analyse and draft**
- Calculate the pre-registered metrics.
- Inspect all false definitive outputs and false withholdings.
- Draft methods, results and limitations from actual observations only.
- Prepare a submission-ready manuscript; publication acceptance is outside the 30-day control window.

## 9. Immediate research gates

The research is not ready to claim an empirical result until all of these are satisfied:

- **Source gate:** an authenticated, versioned primary-source package for each scored case.
- **Identity gate:** stable rule/proposition identity and explicit source-to-proposition mapping.
- **Legal gate:** adjudicated operative interval, applicability, material dependencies, exceptions and conflicts.
- **Evidence gate:** verified fact-to-evidence protocol and contradiction handling.
- **Benchmark gate:** frozen cases and independent gold-standard review.
- **Execution gate:** reproducible B0/B1/REC-1/P1/C1 runs and preserved raw outputs.
- **Analysis gate:** pre-specified metrics, denominators and case-level error review.

Until then, the defensible output is a research protocol and implementation audit—not a claim that the proposed framework has been empirically validated.

## 10. Primary repository records

- PR #518: https://github.com/nazmulbijoy9105-coder/nlc_platform/pull/518
- PR #517: https://github.com/nazmulbijoy9105-coder/nlc_platform/pull/517
- PR #515: https://github.com/nazmulbijoy9105-coder/nlc_platform/pull/515
- PR #492: https://github.com/nazmulbijoy9105-coder/nlc_platform/pull/492
- PR #487: https://github.com/nazmulbijoy9105-coder/nlc_platform/pull/487
- PR #490: https://github.com/nazmulbijoy9105-coder/nlc_platform/pull/490
- Versioned proposition design: https://github.com/nazmulbijoy9105-coder/nlc_platform/blob/main/docs/VERSIONED_QUALIFIED_LEGAL_PROPOSITIONS.md
- 15 December reconciliation: https://github.com/nazmulbijoy9105-coder/nlc_platform/blob/fix/consolidated-source-neon-staging-20261214/docs/legal/85_rule_evidence_reconciliation_2026-12-15.md
- Release blockers: https://github.com/nazmulbijoy9105-coder/nlc_platform/blob/fix/consolidated-source-neon-staging-20261214/docs/legal/85_rule_legal_release_completion_blockers_v1.json

---
**Document control:** This dossier records a research snapshot. Re-fetch repository branches, PR heads, workflow runs and source registers before relying on it in a manuscript or making a release decision.


## 11. First Bangladesh empirical pilot artifacts (15 December 2026)

The first 12-case pilot has been assembled as candidate research material, not as a legally approved benchmark:

- `docs/research/BD_12_CASE_SOURCE_MATRIX_v1.csv` — 12 rule rows, candidate anchors, source IDs and hashes, required facts, candidate evidence roles, source status, operative-interval status and mapping risks.
- `docs/research/BD_12_CASE_PILOT_CASEBOOK_v1.md` — selection rationale, case-specific legal/evidential questions, source-verification priorities and known mapping risks.
- `docs/research/BD_12_CASE_BENCHMARK_PROTOCOL_v1.md` — B0/B1/REC-1/P1/C1 comparison, gold-standard adjudication, labels, metrics, correction-impact experiment and stopping rules.

The 12 cases are AGM-001, AGM-002, AGM-003, ACC-001, ACC-002, ACC-003, AR-001, AUD-001, BOD-001, OFF-001, CAP-002 and REG-001.

**Important source-integrity finding:** all 12 rule rows map to the same captured Companies Act consolidated-text artifact and SHA-256. This is byte-integrity evidence for one shared artifact, not 12 independently authenticated section extracts. The source hash register marks the artifact BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED. All 12 rule-specific operative intervals remain unresolved and none is approved for scoring.

The casebook deliberately flags potential overbreadth or mapping defects: s.183 presentation versus s.190 filing; s.36/Schedule X annual return versus accounts filing; s.159 category-limited charge registration; s.34 register-of-members scope; s.181 composite accounting-book duties; s.96 dual meeting-frequency wording; s.77 subsection precision; and s.85's 26-Nov-2020 amendment boundary.

The official RJSC FAQ supports the 21-day Schedule X filing description and 30-day accounts filing description, while the official BDLaws text supports the distinct statutory propositions for ss.181, 183, 190 and 159. These materials are source starting points; they do not substitute for the full amendment/commencement audit and counsel adjudication.



## 12. Primary-source, adjudication, evidence and benchmark execution pack (15 Dec 2026)

The expanded v2 research workpaper is `docs/research/BD_12_CASE_PRIMARY_SOURCE_ADJUDICATION_EVIDENCE_PACK_v2.md`. It contains the source-authentication register, 12 independent legal adjudication sheets, case-specific evidence requirements, reviewer protocol and execution gates. Companion files:

- `docs/research/BD_12_CASE_EVIDENCE_BUNDLE_SPEC_v1.csv` — 12 case-specific factual evidence specifications and five fixture types per case; specifications only, no real evidence bytes.
- `docs/research/BD_12_CASE_BENCHMARK_EXECUTION_LEDGER_v1.csv` — 300 planned condition/fixture rows (12 cases × 5 fixture types × B0/B1/REC-1/P1/C1), all NOT_RUN.
- `docs/research/BD_12_CASE_BENCHMARK_RESULTS_v1.md` — metric definitions and explicit NOT_COMPUTABLE result until signed gold labels and outputs exist.

**Integrity update:** official BDLaws and DPP records located for the Companies Act and selected amendment instruments. This is not complete Gazette-level authentication for all 12 provisions. The shared captured source hash is not 12 independent authentications. The v2 pack corrects and separates Act 7 of 2020 from Act 24 of 2020: Act 24 s.5(a) substitutes 21 days for 14 days in s.85(1)(a); Act 7 separately changes other s.85 clauses. No substantive gold decisions are frozen; all 12 remain GOLD_REVIEW pending independent legal/factual adjudication. Benchmark is NOT EXECUTED; all four headline metrics are NOT COMPUTABLE, not zero.


## 13. Existing-repository primary-source and factual-fixture audit (15 Dec 2026)

The main-branch audit is recorded in `docs/research/BD_12_CASE_REPOSITORY_PRIMARY_SOURCE_AUDIT_2026-12-15.md`. The version ledger is `docs/research/BD_12_CASE_SOURCE_VERSION_LEDGER_v1.csv`. The 60-case synthetic fixture set is `docs/research/BD_12_CASE_SYNTHETIC_FACTUAL_FIXTURES_v1.json`.

Key findings: the main repo contains the Act 24/2020 Gazette PDF and a captured consolidated Companies Act HTML file; Act 7/2020 metadata exists but its PDF is absent; SRO 321-Law/1994 and Financial Reporting Act 2015 Gazette PDFs are URL-located but absent from the capture tree. The Companies Act HTML SHA in `capture/companies_act_1994/SHA256SUMS.txt` differs from the 14-Dec source-hash register for the same URL/byte size and requires exact-byte reconciliation. No real company evidence for the 12 cases was found. The new 60 fixtures are expressly synthetic test data, not empirical observations or gold labels.

The 12 rule-specific operative intervals remain unresolved. Amendment candidates are recorded for AGM-003 (Acts 7 and 24 of 2020, with distinct clause effects) and ACC-002 (Financial Reporting Act 2015 s.62(b), PIE-only s.190(1A)); the other selected rule rows have no candidate amendments in the current interval register, which is not proof of no amendments.


**Source acquisition run found:** GitHub Actions run #485 (`49598119235`) on mainline source branch completed successfully on 15-Dec-2026. Its 22,237,250-byte artifact `85-rule-source-capture-49b671d9cd64059e5e7e754cd963129d2dc94fff` has digest `sha256:83f4ea182a89848b51cc3a3042e6b49c14a10704d720691aa156d8b2ff90d7eb` and expires 15-Mar-2027. The workflow's success gate requires 0 failed URLs, 0 missing source URLs and 85/85 primary-source hashes. This is a captured Actions artifact, not yet an unpacked/committed per-instrument source archive; export its manifest and reconcile per-file hashes before case-level source authentication. [Open run and download artifact](https://github.com/nazmulbijoy9105-coder/nlc_platform/actions/runs/49598119235).


## 14. Targeted amendment search and material corrections (15 Dec 2026)

The source acquisition artifact has now been downloaded, unpacked and checked: 51/51 registered source files match the manifest's byte counts and SHA-256 values. This remains byte-integrity verification, not issuer authentication or legal completeness.

New research records:
- `docs/research/BD_12_CASE_GAZETTE_CAPTURE_RECONCILIATION_2026-12-15.md`
- `docs/research/BD_12_CASE_AMENDMENT_CANDIDATE_MATRIX_v1.csv`
- `docs/research/BD_12_CASE_AMENDMENT_SEARCH_LOG_AND_CORRECTIONS_2026-12-15.md`

The first amendment pass inspected the full Act 7/2020 and Act 24/2020 Gazette PDFs and the FRA 2015 Gazette. Act 7/2020 s.8 removes seal wording in Companies Act s.85(2)(ch); it is not the 21-day AGM notice amendment. Act 24/2020 s.5(a) substitutes 21 for 14 days in s.85(1)(a), effective immediately on 26-Nov-2020, and s.5(b)-(c) adds further notice/business requirements. FRA 2015 s.62(b) inserts s.190(1A) for public-interest entities.

**Material correction to ACC-001:** the s.183 case cannot be modelled as presentation at AGM alone. The case pack must include the accounting-period rules in s.183(2) (first/subsequent AGM; nine months or twelve months for companies with business/interests outside Bangladesh; Registrar extension up to three months on timely application), audit/report requirements, and the 14-day pre-AGM inspection requirement in s.183(6).

**Material correction to AR-001:** s.36 includes the first annual list within 18 months after incorporation, annual recurrence thereafter, member/share-transfer snapshot fields, and the 21-day completion/filing duty after the first or only AGM. The 21-day rule must not be misattributed to s.190.

**Material applicability issue:** Act 24/2020 created an OPC regime. New s.392চ provides an OPC-specific directors' meeting rule (at least one in each half-year), and s.392ট applies ss.159–175 to OPCs with necessary adaptations. The pilot must explicitly exclude OPCs or adjudicate them on a separate legal path; do not silently apply ordinary-company s.96 or s.159 logic to an OPC.

The current source review identifies direct amendment candidates for AGM-003 (Acts 7 and 24 of 2020) and ACC-002 (FRA 2015). For the other pilot provisions, no direct amendment was identified in those three instruments, but that is not an exhaustive negative amendment-history finding. The full date-bounded DPP Gazette search, original Companies Act promulgation Gazette capture, historical Schedule X verification and independent counsel review remain outstanding.

**Gate status remains:** source-byte capture PASS for the 51 registered URLs; 12-case legal-source completeness NOT PASSED; legal gold labels NOT FROZEN; real factual corpus NOT ACQUIRED; B0/B1/REC-1/P1/C1 NOT EXECUTED.


## 15. Casebook errata and evidence-bundle v2 (15 Dec 2026)

The pilot casebook now includes a dated errata section correcting s.81 first/subsequent AGM branches, s.85 Act 7 versus Act 24 amendment attribution, the full s.183 accounting-period/audit/14-day inspection dependencies, the s.36 first-list and annual-return requirements, PIE qualification under s.190(1A), and the OPC scope boundary.

New companion evidence schema:
- `docs/research/BD_12_CASE_EVIDENCE_BUNDLE_SPEC_v2.csv`

This v2 specification replaces the earlier narrower evidence list for research planning. It requires company-type proof and event-date inputs, expands ACC-001 to include accounting period, overseas business/interests, Registrar extension, audit/report and 14-day inspection evidence, expands AR-001 to include the first 18-month list and member/share-transfer snapshot, separates company and auditor notification duties under s.210, and explicitly excludes OPCs from the ordinary private-company pilot unless separately adjudicated.

**Evidence acquisition status is unchanged:** all 12 bundles are still NOT_ACQUIRED as real company records; synthetic fixtures remain synthetic only. The schema is an intake specification, not populated evidence.


## 16. Adjudication workpack v2.1 update

The 12-sheet adjudication/evidence workpack now has a dated v2.1 addendum incorporating the verified Actions artifact, inspected Act 7/2020 and Act 24/2020 Gazette texts, FRA 2015 PIE overlay, corrected s.81/s.183/s.36 requirements, OPC exclusion, and expanded v2 evidence intake schema:

- `docs/research/BD_12_CASE_PRIMARY_SOURCE_ADJUDICATION_EVIDENCE_PACK_v2.md`

The 12 sheets remain draft counsel-review workpapers. No independent legal reviewer signatures, factual authenticity determinations, frozen gold labels or benchmark runs exist.
