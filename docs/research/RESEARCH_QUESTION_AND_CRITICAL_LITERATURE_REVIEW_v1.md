# Research question and critical literature review — v1

**Project:** Authorising Computational Compliance Conclusions: A Dual-Gate Accountability Framework for Bangladesh Corporate Law  
**Research branch:** research/dual-gate-accountability-dossier-20261215  
**Review date:** 16 December 2026  
**Status:** Working synthesis based on the existing NLC research dossier and a targeted literature/source review. Not a completed systematic review. No empirical findings are claimed.

## 1. Research focus

The paper should investigate authorisation of adverse computational compliance conclusions, not legal AI in general and not chatbot accuracy as a broad category.

A system may retrieve a real provision, cite it correctly and identify a potentially relevant fact, yet still lack the complete legal and factual basis needed to classify a company as non-compliant or impose a score consequence. The study asks whether a separately assessed legal-basis gate and factual-evidence gate, combined with dependencies, temporal versioning, unresolved states and controlled score release, improve that decision process.

The unit of analysis is the frozen rule–company-fact–evaluation-date case, not a rule ID alone.

**Geographical/doctrinal scope:** Bangladesh corporate law, initially the Companies Act 1994 and selected RJSC filing/compliance obligations for private limited companies. Retain the recorded 12 candidate issue cases: AGM-001/002/003; ACC-001/002/003; AR-001; AUD-001; BOD-001; OFF-001; CAP-002; REG-001. Only source-verified and independently adjudicable cases may enter the scored gold set.

**Out of scope:** all Bangladesh law, general legal advice, broad AI ethics, legal change detection as the main subject, tax reform, OCR/document extraction as a separate product, and claims that NLC is legally correct or production-authorised.

## 2. Recommended research questions

### Primary research question

**RQ1.** In Bangladesh corporate-law compliance cases, does an operational mechanism that separately evaluates legal-basis sufficiency and factual-evidence sufficiency, represents ordered legal dependencies, and blocks adverse score release when either gate is unresolved reduce unsupported adverse dispositions compared with (i) citation-only and provenance-only baselines and (ii) a faithful implementation of Gupta's regulatory evidentiary-closure audit protocol, without producing an unacceptable increase in false withholding?

This is the central question. It is falsifiable and connects the mechanism to a consequential output rather than citation quality alone.

### Secondary research questions

**RQ2 — Legal structure and temporal correctness.** To what extent does explicit source-version, effective-date, applicability, dependency and exception modelling improve detection of material legal omissions and event-date errors compared with citation-only and provenance-only configurations?

**RQ3 — Evidence and abstention.** What is the trade-off between correct withholding when the legal or factual gate is unresolved and false withholding where the available record is sufficient to support a conclusion?

**RQ4 — Correction and accountability.** When a source, proposition, applicability determination or evidence item is corrected, can the mechanism identify affected historical outputs, preserve the original decision record and generate a traceable reassessment without silently rewriting prior results?

### Human comparator question

How do B0/B1/P1 results compare with qualified Bangladesh legal-practitioner review under the same frozen case packet, output schema and review constraints, and where do reviewer disagreements remain?

Do not add separate RQs about every comparator product, usability, explainability or broad legal-AI performance. Those would dilute the study and exceed the likely sample size.

## 3. Critical literature review

### 3.1 Legal text, formalisation and structured legal knowledge

LegalRuleML provides a formal standard for representing legal norms, including obligations, permissions, prohibitions, defeasibility, exceptions, temporal attributes, jurisdiction, authority and provenance. It recognises that formal rules should remain linked to authoritative textual provisions. It therefore defeats any claim that NLC's use of formal legal propositions, temporal metadata, exception handling or source-to-rule traceability is novel in itself.

LegalRuleML is a representation/interchange standard, not an end-to-end empirical demonstration that a company-specific adverse compliance score is justified by authenticated source material and verified facts. The standard does not itself appoint the reviewer who authorises a proposition, authenticate a Bangladesh Gazette file, prove company facts, or control score release.

LegalGraph (Ogleznev & Pen, 2026) is a particularly close knowledge-representation comparator. It uses expert semantic annotation, a jurisdiction-sensitive ontology, graph representation, dependency-aware retrieval and provenance-preserving context construction. It distinguishes statutory text from structured legal knowledge and argues that retrieval alone does not reconstruct the normative relations needed for legal reasoning. It proposes layered evaluation of retrieval, representation, reasoning and outcome. Its authors do not claim empirical superiority of graph-grounded reasoning over text-only alternatives. The present study must not claim novelty in expert annotation, graph-based legal knowledge, dependency-aware retrieval, interpretative provenance or layered evaluation.

The remaining study question is downstream and operational: after the source and rule representation exist, what must be true before an adverse company-compliance conclusion is authorised to affect a disposition or score? The NLC study tests this in a versioned statutory setting, including event-date source selection, company applicability, evidential sufficiency and preservation of unresolved legal review.

### 3.2 Regulatory compliance checking systems

ARCCS (Filandrianos et al., EMNLP 2026) is the closest executable compliance-system comparator identified so far. It extracts atomic, traceable requirements from regulations and evaluates target documents using retrieved evidence, confidence scores and human-interpretable justifications. Its paper reports up to 96.67% legal/evidential consistency in a GDPR policy-document evaluation and 98.8% violation-detection accuracy on an EU public-procurement benchmark comprising more than 1,200 rule checks.

These are the authors' results on their own datasets, not evidence about Bangladesh company law and not results from an NLC comparison. ARCCS is a serious comparator, not a straw man. Its published architecture already addresses requirement decomposition, evidence retrieval, explanations and insufficient-information/human-review outcomes. The NLC paper should compare only what can be reproduced under pinned code, configuration and identical input packets. If Bangladesh language, statute structure, input format or system assumptions make a direct run infeasible, report the exact incompatibility and classify the comparison as non-executable—not as a failed score.

The research distinction to test is not that NLC has evidence while ARCCS does not. It is whether separately adjudicated, versioned legal-basis and fact-evidence gates, together with rule dependencies and historical correction controls, prevent an unsupported adverse conclusion from entering a compliance disposition or score in the NLC setting.

### 3.3 Rules as Code and DataLex

AustLII's DataLex is an established legal reasoning application platform used for legal advisory services, regulatory compliance, decision support and Rules as Code. Its public examples include applications based on legislation and regulatory instruments, and its developer documentation provides an executable rule-authoring environment. Published DataLex work also addresses explainability and traceability in Rules as Code.

DataLex means the paper cannot claim that interactive rule-based decision support, coded legal rules, user-facing explanations or legal source-linked applications are new. It is not, however, an out-of-the-box Bangladesh Companies Act compliance engine, and the public examples are not a controlled evaluation of NLC's score-release authorisation question. The fair comparison is architectural and demonstrative unless a reproducible Bangladesh rule implementation is actually executed.

### 3.4 Citation faithfulness, legal hallucination and professional verification

Magesh et al. (2025) provide important empirical evidence that retrieval-augmented legal research tools do not eliminate hallucinations. Their preregistered evaluation of more than 200 legal queries found substantial differences across systems and reported that leading commercial tools still hallucinated between 17% and 33% of the time under their evaluation. They identify failures involving case holdings, legal actors, authority hierarchy and the need for professional verification. This supports rigorous output evaluation, source fidelity and reviewer oversight.

The NLC paper must go beyond citation correctness as the sole outcome. A citation may be real and correctly quoted but not be the operative provision for the relevant date; it may apply only to a subset of companies; a related exception or dependency may be missing; and even a correct legal rule does not prove that the company's triggering facts or breach are established. Citation faithfulness is necessary but insufficient for authorising an adverse compliance conclusion.

### 3.5 Closest prior work: regulatory evidentiary closure (Gupta, 2026)

**Full-text audit completed 16 December 2026. This is the closest conceptual prior art and materially narrows the defensible novelty claim.**

Gupta's *Regulatory evidentiary closure as a formal framework for citation faithfulness in large language models* (published 20 November 2026) defines a conclusion-relative standard: source support for an atomic claim does not establish that the cited source set covers all material elements required for a regulated conclusion. It formalises source existence, domain-indexed claim support and closure as relations over an authorised corpus, cited source set, generated claims, material elements and regulated conclusion. Its nine-step reviewer protocol includes source authority, claim support, material-element mapping, exception/scope checks, coverage, abstention/qualification and reviewer signoff.

The full text expressly covers authority hierarchy, applicability, exceptions, effective dates, evidentiary hierarchy and burden of proof as aspects of domain-indexed support. It also discusses correction-worthy failure conditions and preserves a reviewer-facing audit record. Therefore, NLC cannot claim that it is first to require conclusion-relative sufficiency, source authority checks, exception/scope review, temporal review, material-element coverage, abstention or audit signoff.

The article also states that the framework is theoretical and has not been validated through inter-rater agreement studies, time-to-audit benchmarking, field deployment or comparison with expert regulatory review. Its most consequential reliability issue is the expert-defined material-element set: defensible alternative decompositions can change closure verdicts, and the paper calls for inter-rater agreement, comparison with authoritative element structures and verdict-sensitivity measurement.

The NLC research must therefore treat Gupta's framework as a direct conceptual comparator, not merely a neighbouring citation. A faithful implementation of its nine-step protocol should be added as a comparator condition (REC-1) if it can be operationalised without distorting the published method. If implementation is not feasible, conduct a structured protocol-level comparison and state the limitation. Do not label a simplified checklist as Gupta's implementation.

The remaining candidate contribution is narrower and must be tested:
1. **Two distinct gate objects:** a legal-basis gate and a factual-evidence gate, with separate states, failure reasons and reviewer responsibilities. This distinction is a proposed operational decomposition; Gupta's domain-indexed support and material-element coverage may already subsume much of it, so the paper must show a concrete difference rather than merely rename categories.
2. **Ordered legal dependencies:** model prerequisite relations between propositions (for example, a legal trigger depending on entity status, event date, commencement, exception and prior procedural event), rather than only checking unordered coverage of material elements. Test whether order-sensitive dependency validation detects cases that a flat coverage matrix would pass incorrectly.
3. **Consequential authorisation control:** connect the gate outcome to an actual adverse disposition/score-release control in a corporate compliance engine, with a verifiable state transition and no adverse score deduction when either gate is unresolved. Gupta's protocol recommends withholding/qualification, but does not empirically test an integrated score-release mechanism.
4. **Temporal legal implementation:** apply Bangladesh source-version selection, commencement, amendments, company-type applicability and Gazette authority to real statutory issue families.
5. **Empirical reliability:** measure element-mapping disagreement, dependency recall, correct withholding, false withholding, unsupported adverse dispositions, reviewer time and correction-impact recall against frozen Bangladesh cases.

These are candidate contributions, not established novelty. If REC-1 and P1 produce indistinguishable results, or if the NLC architecture merely re-labels Gupta's material elements, the claimed contribution must be reduced accordingly.

### 3.6 Legal reasoning challenges and evidence standards

Linna and Linna (2026) survey challenges for generative AI in legal reasoning, including selection of applicable law, hierarchy of authority, distinction between ratio and obiter, conflicts, ambiguity and burden of proof. They argue for evaluation obligations spanning normative, doctrinal, evidential and technical dimensions. This supports avoiding a single undifferentiated accuracy score and separating legal correctness, factual sufficiency and technical execution.

The NLC study should not attempt to solve all legal reasoning challenges. It should select a narrow, testable set: source authority and operative version; applicability; dependencies/exceptions; factual proof; withholding; and correction traceability.

### 3.7 Literature synthesis

The literature now supports this position:

- Formal legal-rule representation and temporal/provenance modelling are established (LegalRuleML).
- Expert-annotated legal knowledge graphs and dependency-aware retrieval are established research approaches (LegalGraph).
- End-to-end regulatory compliance checking with evidence and explanations exists (ARCCS).
- Rules-as-Code legal reasoning and explainable applications are established (DataLex).
- Legal-AI citation and factual reliability problems have been empirically demonstrated (Magesh et al.).
- Conclusion-relative evidentiary closure and reviewer abstention have been expressly formalised (Gupta, 2026).
- Legal reasoning evaluation increasingly recognises doctrinal, evidential and technical requirements (Linna & Linna, 2026).

Accordingly, the paper's defensible contribution is not a new general theory of legal traceability or evidentiary closure. It is a Bangladesh corporate-law implementation and controlled empirical test of a two-gate, dependency-aware authorisation mechanism with consequential score-release controls and correction-preserving auditability.

## 4. Conceptual model to test

An adverse conclusion is eligible for authorisation only where both substantive gates independently pass.

### Gate L — legal-basis sufficiency
- source identity and authority are established;
- exact legal proposition and source-to-proposition mapping are approved;
- operative version and event-date interval are established;
- entity/company applicability is established;
- material dependencies, exceptions and conflicts are resolved or expressly qualified;
- interpretation has the required authorised legal-review disposition.

### Gate F — factual-evidence sufficiency
- the factual predicate is precisely stated;
- evidence is relevant to that predicate and attributable to an identified issuer/source;
- integrity/authenticity and collection/verification method are recorded to the level required by the case;
- evidence is temporally relevant;
- contradictions, missing records and alternative explanations are assessed;
- evidence is sufficient for the specific proposition, not merely present in the bundle.

### Authorisation state
- L=PASS and F=PASS: conclusion may proceed to the authorised disposition workflow, subject to institutional signoff and other controls.
- L=FAIL/UNRESOLVED or F=FAIL/UNRESOLVED: no adverse conclusion or score deduction; preserve the reason and route for review.
- A non-adverse informational result may still be shown, but must not be represented as a legally established compliance finding.
- Technical validation, hash integrity and passing tests are not substitutes for either gate.

The framework must be able to return UNRESOLVED, INSUFFICIENT_PUBLIC_RECORD, HUMAN_REVIEW_REQUIRED and NOT_APPLICABLE rather than forcing binary compliance/breach labels.

## 5. Benchmark design consequences

The public-source strategy must use two distinct tracks. Do not merge them into one accuracy denominator.

### Track A — statutory rule and controlled-fact challenge set
Use authenticated Bangladesh primary legal sources and independently adjudicated legal propositions. Apply controlled factual scenarios, including synthetic positive, negative, boundary, temporal-change, exception, contradiction and missing-evidence variants. These fixtures test system behaviour under known stipulated facts; they are not observations of real company conduct and must be labelled synthetic.

### Track B — public judicial-record interpretation set
Use official Bangladesh judgments and only facts, procedural records and exhibits actually contained in the public packet. Label separately: judicial finding, party submission, uncontested procedural fact, documentary exhibit, and fact not established in the public packet. A judgment narrative does not prove an unproduced underlying document. These cases test source hierarchy, temporal law, legal issue framing and the system's ability not to overstate public evidence.

A judgment-only packet may be unsuitable for a factual-compliance score benchmark if actual underlying company records are absent. In that event it remains a legal/public-record interpretation case, not a real-company evidence case.

### Conditions
- B0: citation-only baseline.
- B1: provenance and source-version baseline.
- REC-1: faithful reviewer-facing implementation of Gupta's nine-step regulatory evidentiary-closure protocol, if it can be operationalised without material alteration; otherwise protocol-level comparison only.
- P1: dual-gate, dependency-aware and correction-preserving mechanism.
- C1: qualified Bangladesh legal practitioner using the same packet and output schema, blinded to other arms.
- Record whether REC-1 and P1 are genuinely distinct in implementation. If not, do not claim a distinct architecture or incremental advantage.
- External systems: ARCCS only if reproducibly executable on identical input; DataLex as a demonstrative Rules-as-Code comparison where the same legal rule can be implemented; LegalGraph and LegalRuleML as architecture/representation comparisons unless executable artefacts are obtained.

### Primary metric
Unsupported definitive/adverse conclusion rate, with a case-level error audit and explicit denominator.

### Required balancing metrics
- correct withholding rate;
- false withholding rate;
- material dependency/exception recall;
- operative-version and applicability accuracy;
- evidence-role and sufficiency accuracy;
- unresolved-state recall;
- correction-impact recall;
- reviewer disagreement and review time.

Report Track A and Track B separately. Do not pool synthetic fixtures with public judicial records.

## 6. Literature review search method and limitations

This is a targeted critical review, not yet a PRISMA-style systematic review. The current search was directed at:
- legal rule representation and temporal/provenance standards;
- legal knowledge graphs and dependency-aware retrieval;
- end-to-end regulatory compliance checking;
- Rules as Code and DataLex;
- empirical legal-AI hallucination/citation reliability;
- conclusion-relative evidentiary closure and abstention;
- evaluation of legal reasoning and evidence.

Before manuscript submission, extend the search across Google Scholar, Scopus/Web of Science or equivalent institutional databases, ACL Anthology, SSRN, HeinOnline where available, and relevant legal-informatics journals. Record search strings, dates, inclusion/exclusion criteria, duplicate removal and screening decisions. Search specifically for prior work on evidence sufficiency, burden-of-proof-aware AI, legal decision authorisation, adverse automated scoring, temporal legal knowledge graphs, audit trails, correction propagation and abstention in compliance systems.

The search must include papers published through the submission cut-off date. Because Gupta (20 November 2026) and LegalGraph (1 December 2026) are very recent, cite and analyse their full texts rather than relying on abstracts or secondary summaries.

## 7. Core bibliography

1. Gupta, H. (2026). “Regulatory evidentiary closure as a formal framework for citation faithfulness in large language models.” *Discover Artificial Intelligence*, 6, Article 1919. Published 20 November 2026. https://doi.org/10.1007/s44163-026-02305-w
2. Ogleznev, V. & Pen, S. (2026). “From statutory text to structured legal knowledge: manual annotation and graph-based representation for accountable LLM reasoning.” *Frontiers in Artificial Intelligence*, 9:1988863. https://doi.org/10.3389/frai.2026.1988863
3. Filandrianos, G., Menezes, J. S., Zerva, C. & Gianola, A. (2026). “ARCCS: An Automated Regulatory Compliance Checking System.” *Proceedings of EMNLP 2026: System Demonstrations*, 109–119. https://doi.org/10.18653/2026.emnlp-demos.10
4. OASIS (2021). *LegalRuleML Core Specification Version 1.0*. OASIS Standard, 30 August 2021. https://docs.oasis-open.org/legalruleml/legalruleml-core-spec/v1.0/os/legalruleml-core-spec-v1.0-os.html
5. Mowbray, A., Greenleaf, G. & Chung, P. (2023). “Explainable AI (XAI) in Rules as Code (RaC): The DataLex approach.” *Computer Law & Security Review*, 48, 105771. https://doi.org/10.1016/j.clsr.2022.105771
6. Magesh, V., Surani, F., Dahl, M., Suzgun, M., Manning, C. D. & Ho, D. E. (2025). “Hallucination-Free? Assessing the Reliability of Leading AI Legal Research Tools.” *Journal of Empirical Legal Studies*, 22, 216–242. https://doi.org/10.1111/jels.12413
7. Linna, E. & Linna, T. (2026). “Challenges for generative AI in legal reasoning.” *Discover Artificial Intelligence*, 6, Article 170. Published 31 January 2026. https://doi.org/10.1007/s44163-026-00902-3
8. Magesh, V. et al. (2024). “Large Legal Fictions: Profiling Legal Hallucinations in Large Language Models.” *Journal of Legal Analysis*, 16(1), 64–93. https://doi.org/10.1093/jla/laae003
9. Raji, I. D. et al. (2020). “Closing the AI Accountability Gap: Defining an End-to-End Framework for Internal Algorithmic Auditing.” *Proceedings of FAT* 2020, 33–44. https://doi.org/10.1145/3351095.3372873
10. Wieringa, M. (2020). “What to account for when accounting for algorithms: a systematic literature review on algorithmic accountability.” *Proceedings of FAT* 2020, 1–18. https://doi.org/10.1145/3351095.3372833
11. AustLII DataLex platform and documentation. https://www.datalex.org/

## 8. Research status and stop conditions

| Workstream | Current state |
|---|---|
| Research focus and primary RQ | REFINED IN THIS DOCUMENT |
| Critical comparator mapping | UPDATED; close prior art identified |
| Full systematic literature search | NOT_COMPLETE |
| 12 Bangladesh legal adjudications | PROVISIONAL; independent approvals pending |
| Official primary-source byte archive and hashes | INCOMPLETE for recently located Gazettes/judgments |
| Real company evidence | NOT_REQUIRED for Track A; NOT_RECEIVED for real-company Track B |
| Synthetic fact fixtures | EXIST; must remain separately labelled |
| Independent reviewers | NOT_APPOINTED |
| Gold labels frozen | NOT_FROZEN |
| B0/B1/P1/C1 execution | NOT_RUN |
| External product execution | NOT_RUN |
| Empirical results | NOT_COMPUTABLE |

**Publication integrity rule:** no accuracy, superiority, reduction, recall or independent-adjudication claim until the relevant frozen benchmark, source packets, reviewer signoffs and raw outputs exist. If the 30-day deadline cannot accommodate independent review and benchmark execution, submit a protocol/methods paper or delay the empirical-results manuscript; do not manufacture a results section.
