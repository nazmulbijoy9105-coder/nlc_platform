# 85-rule authority / proposition-stack reconciliation (11 December 2026)

**Status:** Reconciliation record only. It is not legal approval, verification or score-release authorization.

## Preserved PR #494 material

The proposition-stack branch retains byte-identical copies of the following PR #494 artifacts (the Git blob SHA is unchanged):

- `docs/legal/85_rule_consolidated_authority_register_v1.json`
- `docs/legal/85_rule_consolidated_authority_register_v1.schema.json`
- `docs/legal/85_rule_source_and_evidence_workpack_v1.json`
- `docs/legal/85_rule_source_hash_register_v1.json`
- `docs/legal/85_rule_legal_release_completion_blockers_v1.json`
- `docs/legal/AGM_AUTHORITY_AND_INTERPRETATION_MATRIX_2026-11-27.md`
- `scripts/validate_85_rule_authority_register.py`
- `tools/acquire_85_rule_source_artifacts.py`
- `tools/apply_85_rule_source_hashes.py`
- the authority-register, AGM court-order, AGM first-event and AGM history fail-closed tests.

The 85-rule source hash register and source/evidence workpack are byte-identical to PR #494. This preserves their original source identifiers, hash rows, retrieval metadata, evidence roles and provenance. The AGM authority matrix, court-order logic, first-event provenance, history guard, 0128 calendar-month migration and AGM tests are also byte-identical.

## Interval-register divergence retained, not silently overwritten

The two branches contain different versions of `85_rule_operating_interval_register_v1.json`:

- PR #494 snapshot: `as_of_date = 2026-11-18`
- proposition-stack working version: `as_of_date = 2026-12-09`

The exact PR #494 file is preserved at:

`docs/legal/archive/85_rule_operating_interval_register_pr494_snapshot_2026-12-11.json`

The working version includes later research, including the Act 113/2026 replacement of VAT Act 2012 section 64 and the repeal/savings treatment of Ordinance 38/2026. It also contains differences that must not be mistaken for legal adjudications. In particular, the following are explicitly retained for rule-owner/legal reconciliation before any rule can be marked verified:

1. The Companies Act commencement SRO has an index date of 10-Nov-1994, while visual review of the original Gazette page records 14-Nov-1994. The effective commencement date is recorded as 1-Dec-1994, but the publication-date discrepancy and original-byte hash gap remain open.
2. AGM-003/004 provision granularity and the Act 24/2020 section 85(1)(a) amendment record differ between snapshots.
3. AGM-005's quorum-related candidate provision and AGM-007's adjourned-meeting notice candidates differ. Section 89 must not be assigned to a quorum proposition merely because it is an AGM-related provision; it concerns minutes.
4. TR-001/TR-006 differ on the inclusion of Companies Act section 38(3A), inserted by the Second Amendment Act 2020. The amendment and its fact/scope impact require proposition-specific treatment.
5. FX-001 remains outside RJSC product scoring scope. Bangladesh Bank circulars are retained as source context but must not become RJSC scoring obligations without a versioned scope authority.
6. VAT-003's current source is Act 113/2026 from 1-Oct-2026; Ordinance 38/2026 remains historical and is not the current operative source.

These differences are not resolved by choosing the newer file, the larger candidate list or a source hash. The two versions are preserved so a qualified Bangladesh legal reviewer and authorised product owner can record an explicit rule-by-rule disposition.

## Release consequence

The 85-rule catalogue remains candidate data. The source hash register's 85/85 row coverage is not equivalent to 85 authenticated instruments, 85 complete amendment chains or 85 resolved operative intervals. The known completion blockers remain open. `LEGAL_SCORE_RELEASED` and score-release authorization remain false; no rule is promoted to legally verified or score-eligible by this reconciliation.

## Proposition migration repair

The 0136 temporal-mapping migration was syntactically malformed in the proposition-stack parent (duplicated downgrade body and a broken quoted constraint expression). The working branch repairs that new, unapplied migration revision while retaining its revision ID and parent. The repair adds the temporal version/event-date columns and fail-closed validation constraint. No migration has been stamped, skipped, reordered or applied to production; the new Neon staging database is still empty.
