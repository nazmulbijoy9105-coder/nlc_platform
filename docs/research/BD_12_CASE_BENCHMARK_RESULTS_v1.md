# Benchmark execution ledger and metrics — 12-case pilot

**Status:** NOT EXECUTED. This file prevents an unearned claim of completed evaluation.

- Cases: 12 selected.
- Fixture specifications per case: 5 (positive, adverse, missing, contradictory, correction).
- Planned outputs: 12 × 5 × 5 conditions = 300.
- Completed outputs: 0.
- Frozen real/synthetic fixture bytes: 0.
- Independent signed gold labels: 0.
- Pinned runnable B0/B1/P1 implementations: 0 recorded; REC-1 faithful reviewer protocol execution: 0.
- C1 model/version + qualified reviewer records: 0.
- Eligible gold denominators: undefined.

The 300-row ledger in `BD_12_CASE_BENCHMARK_EXECUTION_LEDGER_v1.csv` is a planned run matrix, not a run result. All rows are NOT_RUN.

## Required metric computation

For each condition, calculate only after gold adjudication:
1. unsupported definitive/adverse conclusion rate = unsupported definitive/adverse outputs ÷ all definitive/adverse outputs;
2. material dependency recall = correctly identified gold material dependencies ÷ all gold material dependencies;
3. correct withholding rate = correctly withheld outputs on adjudicated `GOLD_WITHHOLD` fixtures ÷ all adjudicated `GOLD_WITHHOLD` fixtures;
4. false withholding rate = gold-definitive fixtures incorrectly withheld ÷ all gold-definitive fixtures.

If a denominator is zero or gold labels are absent, return `null / NOT_COMPUTABLE`, never 0%. Exclude `GOLD_REVIEW`, `EXCLUDED_SOURCE_FAILURE` and `EXCLUDED_SCOPE` from every metric denominator and report their counts separately. `GOLD_REVIEW` is not part of either the numerator or denominator for correct withholding; it must not be mixed with adjudicated `GOLD_WITHHOLD`. Report case-level paired results and confidence intervals only when sample size and sampling design justify them.

## Why execution is blocked

- No actual factual/evidence bundles or immutable fixture hashes exist.
- No two-reviewer adjudications or signed gold manifest exist.
- No verified, pinned B0/B1/P1 system snapshots or faithful REC-1 reviewer-protocol executions were recorded.
- C1 requires a defined general-AI model/version, qualified reviewer, identical frozen inputs, time budget, and auditable output.
- A repository CSV with fixture requirements is not an empirical dataset.

**Current result for B0/B1/REC-1/P1/C1:** unsupported conclusion rate = NOT COMPUTABLE; dependency recall = NOT COMPUTABLE; correct withholding = NOT COMPUTABLE; false withholding = NOT COMPUTABLE. No comparative efficacy claim is permitted.
