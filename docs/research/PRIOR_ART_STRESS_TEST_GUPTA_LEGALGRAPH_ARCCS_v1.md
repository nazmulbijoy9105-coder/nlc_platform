# Prior-art stress test: Gupta, LegalGraph and ARCCS

**Date:** 16 December 2026  
**Status:** Full-text/primary publication review for research positioning. This is a literature comparison, not an empirical system benchmark.

## 1. Purpose

This note stress-tests the NLC dual-gate accountability proposal against the three closest identified works. It is intended to prevent overclaiming and to determine what the Bangladesh empirical study must actually test.

## 2. Comparative analysis

| Dimension | Gupta (2026) regulatory evidentiary closure | LegalGraph (2026) | ARCCS (2026) | NLC proposed study |
|---|---|---|---|---|
| Authoritative source existence | Explicitly required against authorised corpus | Source-linked representation and provenance | Traceable regulatory requirements | Must authenticate exact Bangladesh source and operative version |
| Claim/source support | Explicit domain-indexed support | Expert-annotated legal semantic structures | Requirement/evidence evaluation | Legal proposition approval and factual evidence evaluation |
| Conclusion-level material coverage | Core formal concept | Not the central contribution | Atomic requirement checking and evidence | Separate legal/factual gate objects and dependency graph |
| Exceptions and scope | Explicit protocol step | Normative relations represented | Requirement interpretation | Company-specific applicability and exceptions |
| Temporal versioning | Effective-date checks expressly included | Version/effective interval metadata | Regulatory text processing; exact Bangladesh event-date application not shown | Event-date source selection and commencement/amendment chain |
| Ordered prerequisite dependencies | Coverage set over material elements; no formal dependency-order evaluation identified in reviewed text | Dependency-aware graph retrieval; representation depends on expert-asserted edges | Requirement decomposition; ordered statutory prerequisites not established by abstract alone | Explicit prerequisite graph and fail-closed dependency evaluation |
| Factual evidence as a separate gate | Material elements and domain-indexed evidence support; not necessarily a separately typed gate | Source/provenance representation; not a two-gate compliance authorisation test | Retrieved evidence supports compliance assessment | Separate legal basis and company-fact sufficiency with independent state |
| Abstention / qualification | Explicit | Human validation and interpretative transparency | Human-review/insufficient-information outcomes in system design | No adverse disposition or score deduction if either gate fails/unresolved |
| Consequential score release | Not an integrated compliance-score release experiment | Not a score-release study | Compliance-checking/reporting system, not NLC score-release study | NLC's actual adverse status/score release path is an experimental object |
| Independent adjudication / inter-rater reliability | Not yet empirically validated; author identifies this need | Expert annotation corpus; reviewed paper does not establish comparative inter-rater benchmark for NLC task | Published evaluations on its own datasets; not Bangladesh gold-standard legal adjudication | Must use independent Bangladesh legal reviewers, record disagreements and freeze labels |
| Historical correction impact | Audit record; a dedicated correction-propagation benchmark not established in reviewed text | Provenance enables traceability; correction-propagation benchmark not established in reviewed text | Not established as the target outcome in paper | Test source/evidence correction and affected historical output identification |

## 3. Critical interpretation

### 3.1 Gupta is the closest conceptual comparator

Gupta already formalises conclusion-relative evidentiary closure. Its nine-step protocol covers conclusion identification, claim decomposition, source existence/authority, claim support, material-element mapping, exception/scope checks, element coverage, abstention/qualification and audit recording/signoff. The article expressly includes temporal scope and authority hierarchy within its domain-indexed standard. It also warns that material-element mapping is interpretive and that alternative defensible mappings can change a verdict.

Consequently, the following are **not** defensible as standalone NLC novelty claims:
- citation support is not enough for a regulated conclusion;
- conclusion-level coverage of material elements;
- checking exceptions and scope;
- abstaining when evidence is incomplete;
- recording an auditable reviewer decision;
- legal authority and temporal applicability as relevant considerations.

The article itself is theoretical and calls for inter-rater, time-to-audit, field and expert-comparison validation. This creates a legitimate empirical validation opportunity, but merely running Gupta's checklist against NLC does not establish conceptual novelty.

### 3.2 LegalGraph is the closest representational comparator

LegalGraph (Ogleznev & Pen, 2026) reports a legal knowledge graph built from expert semantic annotation, a jurisdiction-sensitive ontology, graph representation, dependency-aware retrieval and provenance-preserving context construction. It expressly distinguishes statutory text from structured legal knowledge and proposes layered evaluation of retrieval, representation, reasoning and outcomes. It does not claim demonstrated superiority of graph-grounded reasoning over text-based alternatives.

NLC cannot claim firstness for expert legal annotation, graph-based legal representation, dependency-aware retrieval, interpretative provenance or layered evaluation. The potential difference is a downstream compliance authorisation experiment in which the dependency graph controls a consequential adverse disposition, with separate company-fact evidence states and Bangladesh-specific source temporalisation.

### 3.3 ARCCS is the closest executable compliance-system comparator

ARCCS (Filandrianos et al., 2026) is an open-source end-to-end regulatory compliance checking system. It decomposes regulatory text into atomic traceable requirements and assesses target documents using retrieved evidence, confidence and human-interpretable justifications. The paper reports results on a GDPR policy-document evaluation and an EU public-procurement benchmark. Those figures are the authors' own results and must never be represented as NLC's or as directly comparable Bangladesh results.

A direct comparison is only fair if the same frozen Bangladesh case packets, rule versions, factual evidence and output schema can be supplied, with software version and configuration pinned. If this is not feasible, document incompatibility and perform a structured feature/method comparison. Do not call a non-executable comparison a failed ARCCS result.

## 4. Falsifiable NLC contribution hypotheses

The empirical study should test, rather than assume, the following hypotheses:

**H1 — Unsupported adverse disposition:** P1 produces fewer unsupported adverse dispositions than B0 and B1 on the frozen Bangladesh case set.

**H2 — Increment over conclusion-level closure:** P1 detects a subset of order-dependent prerequisite failures that a faithful REC-1 material-element coverage implementation misses. If no such cases are independently validated, reject this hypothesis.

**H3 — Separate fact gate:** P1 distinguishes legally valid obligation propositions from unproven company-specific breach facts more reliably than the baselines, without converting absence of public evidence into proof of non-compliance.

**H4 — Abstention trade-off:** P1 improves correct withholding without unacceptable false withholding. Both must be reported; a system that withholds everything is not successful.

**H5 — Correction traceability:** P1 identifies all affected historical outputs after controlled source/evidence correction while preserving the original decision version and reason record.

## 5. Essential experimental design change

Add a comparator condition:

- **REC-1:** a faithful operationalisation of Gupta's nine-step protocol, adjudicated and documented by reviewers. Do not simplify it to a generic checklist and call that Gupta's method.
- **P1:** NLC's separately typed legal and factual gates, ordered dependency evaluation, and controlled adverse score-release workflow.
- **B0/B1:** retain citation-only and provenance/source-version baselines.
- **C1:** qualified Bangladesh lawyer review on identical frozen packets and schema, blinded to system outputs.

If REC-1 cannot be automated faithfully, it can still be a manual reviewer protocol arm, but reviewer effort and implementation deviations must be documented. If REC-1 and P1 operationally collapse into the same checks, the claimed distinction is not supported.

## 6. Threats to validity

1. **Gold-standard circularity:** NLC authors must not define all legal labels alone and then use those labels to prove NLC correct. Use independent reviewers, documented disagreement and frozen labels.
2. **Element-set instability:** measure inter-rater agreement and verdict sensitivity under alternative defensible material-element decompositions.
3. **Public-record incompleteness:** a public judgment does not prove an unproduced company record. Label unknown/not in public packet separately from factually false.
4. **Synthetic-data overreach:** synthetic fixtures test controlled system behaviour, not real-world prevalence or company conduct. Report Track A separately.
5. **Comparator unfairness:** do not compare ARCCS or other products on a different task, corpus or evidence regime and then rank accuracy.
6. **Temporal leakage:** freeze source versions and event dates before system execution; do not let a system access later amendments when answering a historical case unless the test specifically concerns correction.
7. **Reviewer contamination:** freeze reference labels before showing any reviewer or system outputs to other arms.
8. **Small sample uncertainty:** with 12 issue families, report case-level results and uncertainty; do not overgeneralise population performance.

## 7. Research decision

The paper should proceed as a **Bangladesh-focused empirical validation and comparative implementation study**, not as a claim to invent evidentiary closure. The strongest publishable result would be evidence showing whether ordered dependencies, distinct legal/factual gate states and consequential score-release controls add measurable value beyond the closest existing closure and compliance-checking approaches.

If the experiment does not show incremental value, publish the negative or null result honestly and narrow the contribution to the Bangladesh adjudication dataset, operational lessons and limits of the mechanism.
