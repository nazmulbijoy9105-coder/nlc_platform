# B0 / B1 / P1 empirical protocol — preregistration required

## Status

NOT_READY_FOR_DATA_COLLECTION

B0, B1 and P1 are retained as the required condition labels. Their operational definitions were not available when this protocol was prepared. Do not infer or silently assign meanings to these labels. The study owner must define each condition before data collection.

## Required preregistration record

Before the first scored run, publish a versioned protocol containing:

| Field | Required content |
|---|---|
| Condition | Exact label: B0, B1 or P1 |
| Operational definition | System, human involvement, information available and permitted actions |
| Contrast | Which design feature differs from the other conditions |
| Hypothesis | Directional or non-directional, stated before results |
| Unit of analysis | Case, rule-case decision or company-period; choose and justify |
| Population and sampling | Target population, sampling frame, inclusion/exclusion and sample-size rationale |
| Inputs | Frozen facts, source package, scenario set and dataset hash |
| System identity | Commit SHA, rule-catalogue version, evaluator version and model/prompt version if applicable |
| Outcomes | Primary endpoint, secondary endpoints and operational definitions |
| Failure handling | Missing, invalid, conflicting, abstained, reviewed and withheld outputs |
| Review | Independent reviewer qualifications, blinding, rubric and disagreement process |
| Analysis | Statistical tests, effect sizes, confidence intervals and multiplicity treatment |

Identify confirmatory and exploratory contrasts in advance. Any later change must be versioned, timestamped and labelled as a deviation; preserve the original protocol.

## Data collection and auditability

- Freeze and hash the scenario dataset before execution.
- Store one immutable record per run with condition, case ID, system SHA, rule/source package version, inputs hash, output hash, timestamps and execution status.
- Preserve correct abstentions, review referrals, score withholding and errors as outcomes. Do not discard them as inconvenient observations.
- Prevent data leakage between condition development and evaluation.
- Exclude personal and confidential company information unless a lawful, documented basis and approved safeguards exist.
- Retain a reproducible analysis script and machine-readable result table.

## Statistical analysis

Select the analysis only after the unit of analysis, endpoint scale, pairing, sampling design and hypotheses are fixed.

Report denominators and missingness for every condition; point estimates; uncertainty intervals; effect sizes; and exact statistical tests. For paired binary outcomes, assess a paired method such as McNemar's test when assumptions fit. For continuous paired outcomes, choose a paired parametric or non-parametric method based on the prespecified design and diagnostics. For clustered cases, account for clustering rather than treating dependent observations as independent. Correct multiple confirmatory comparisons under the preregistered policy.

Report practical as well as statistical significance. Include calibration or error analysis only where the endpoint and ground truth support it. Do not claim causality from an observational or uncontrolled comparison.

## Independent review and paper readiness

The reviewer must be independent of implementation and primary analysis. Record role, expertise, conflicts, materials reviewed, date, findings and disposition. Independence cannot be established solely by using a different account or name.

The paper is ready only when all three conditions have completed runs, dataset and system versions are pinned, independent review is recorded, analysis is reproducible, deviations are disclosed and limitations are written. Until then, status remains IN_PROGRESS or BLOCKED, not COMPLETE.

## Results template

| Condition | N eligible | N completed | N reviewed | N abstained/withheld | Primary endpoint | Effect / CI | Missingness |
|---|---:|---:|---:|---:|---|---|---|
| B0 | — | — | — | — | Not collected | — | — |
| B1 | — | — | — | — | Not collected | — | — |
| P1 | — | — | — | — | Not collected | — | — |

Dashes mean no evidence has been collected. They are not zero values.
