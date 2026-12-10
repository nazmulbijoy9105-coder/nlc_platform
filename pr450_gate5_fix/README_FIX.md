# PR #450 — Gate-5 / D1 Fix Bundle

**One-zip fix for the blocking release-gate defect identified in the Release-Gate Verification report.**

## What this zip contains

```
pr450_gate5_fix/
├── README_FIX.md                          ← this file
└── app/compliance/evaluation_integrity.py ← fixed Gate-5 integrity checker
```

## D1 — the only code defect that blocks Gate 5

**Symptom**  
`test_not_released_snapshot_rejects_invented_or_invalid_score_data`  
passes on `origin/main` but fails on the PR branch / resolved merge (`af06a16e`).  
The test expects `UNRELEASED_SCORE_BREAKDOWN_INVALID` when a `NOT_RELEASED` snapshot contains invented or invalid score data; the PR branch was only emitting `SCORE_HASH_MISMATCH` (or nothing after re-hash).

**Root cause**  
The PR relaxed the NOT_RELEASED shape check to support schema-v2 and versioned metadata fields.  
In doing so it became possible for certain mutations the test still exercises (e.g. `snapshot_schema_version=2`, extra keys such as `raw_total` / `category_deductions`, non-int schema, non-null `score`, wrong `risk_band`, etc.) to pass the shape gate.

**Fix applied**  
- Schema version for a current NOT_RELEASED envelope **must be exactly `int(1)`**.  
- Key set must be exactly the legacy v1 set **or** the versioned set (legacy + engine/rjsc/scoring_spec/ilrmf).  
- Any extra key, wrong type, schema ≠ 1, non-null score, wrong risk_band, missing/invalid reason, or mismatched version metadata → `UNRELEASED_SCORE_BREAKDOWN_INVALID`.  
- Versioned metadata is still validated when present (engine_version, RJSC_SCOPE_VERSION, SCORING_SPEC_VERSION, current ILRMF_VERSION).  
- All other integrity checks (rule outcomes, hash chain, etc.) are unchanged.

## How to apply

```bash
# From the repo root, on the PR branch or the resolved merge commit
cp path/to/pr450_gate5_fix/app/compliance/evaluation_integrity.py \
   app/compliance/evaluation_integrity.py

# Re-run the integrity suite
pytest tests/unit/test_evaluation_integrity.py -q
```

Expected: the previously-failing parametrized test now passes and reports `UNRELEASED_SCORE_BREAKDOWN_INVALID` for every invented-data mutation.

## Remaining Gate steps (not code — operator actions)

These cannot be shipped as source; they require infrastructure:

| ID | Action | Owner |
|----|--------|-------|
| D1 | Apply this file + confirm `test_evaluation_integrity` green | You |
| D2 | Run full integration suite with `DATABASE_URL_TEST_MIGRATION` on isolated Neon | Operator |
| D3 | Run `rehearse_exact_sha_migration_pr450.py` on disposable Neon child at exact candidate commit; retain evidence JSON | Operator |
| D4 | Create the merge commit locally via `resolve_pr450_merge.sh` | You |

**Only after D1 is fixed and Gates 3 + 4 report PASS** set `LEGAL_SCORE_RELEASED=true` in the deployment environment.

Until then score publication stays closed by default.

## Verification report reference

- Gate 1 — PASS  
- Gate 2 — PASS (46 unit tests)  
- Gate 3 — PARTIAL (coverage present, needs Postgres execution)  
- Gate 4 — DELIVERED (script ready, not executed)  
- Gate 5 — CONDITIONAL → becomes PASS once this fix lands and the test is green
