# Product-controlled scoring release — 10 November 2026 (operational status updated 3 December 2026)

## Release configuration

- `LEGAL_SCORE_RELEASED` is read from the deployment environment. Values `true`, `1`, `yes`, and `on` request scoring; all other values, including an unset variable, disable score-bearing output. The code and `.env.example` default to `false`. The historical 20 November 2026 setting was `true`; the last operator-reported check on 3 December 2026 recorded the Render environment as `false` and deployment `dep-dc86bfqjnfac73dv760g` on SHA `c9d0a50e5246d2c77ffd79d26cd06eb191bfaff7`. This is a dated operational record, not a fresh live probe; deployment identity and readiness must be reverified before release. The repository `render.yaml` blueprint declares `/api/v1/health/ready`; DEP-002 records a prior live-service observation with an empty `healthCheckPath`. The current Render setting remains unverified and must be re-read together with the deployed SHA before release.
- `PRODUCT_SCORING_RULE_IDS`: the 85-rule product catalogue, available for deterministic evaluation and evidence review. Membership does not itself establish legal verification or customer-score eligibility.
- `SCORE_DEDUCTION_RULE_IDS`: the configured product deduction catalogue; a rule may contribute only when the global release predicate passes, its rule ID is source-verified, and evidence, applicability, confirmed-violation and state gates pass.
- `AR-001` and `SH-002` remain configured in the product rule catalogue; they are not customer-score eligible while the global legal verification gate is closed.
- `ESC-003` remains active as NLC's internal escalation/surcharge mechanism and may apply its configured product-policy deduction; it is not represented as a statutory provision.
- The owner-attested product decision is recorded separately in `docs/product/product_rule_approval_register.yaml`; `docs/legal/legal_approval_register.yaml` remains `REVIEW_REQUIRED` for all 85 rules. Each legal rule requires a qualified Bangladesh legal practitioner (internal or external) review and a separate authorised product-owner disposition; independent external-counsel review is optional.
- `VERIFIED_RULE_IDS = frozenset()` remains the rule-specific primary-source verification, qualified Bangladesh legal-practitioner review and authorised product-owner legal-disposition inventory. The runtime release predicate requires every RJSC-scoped product rule to be in this set. Independent external-counsel sign-off is optional, not a separate prerequisite. The product release switch never populates or edits this set.
- `AUTHORIZED_BLACK_OVERRIDE_RULE_IDS = {"INC-003"}` is a product-owner policy allowlist, separate from legal citation verification. INC-003 only forces the BLACK override when its finding is active, applicable, a confirmed violation and supported by the required director-count evidence. A BLACK severity label alone cannot force a zero score.

## Runtime paths updated

The product scoring allowlist is used consistently by the engine, persisted score reconciliation, company score/dashboard responses, PDF score reconciliation, rule-linked notifications and rescue generation/validation. The product allowlist is included in the deterministic score hash so configuration changes alter the audit fingerprint. The source-verification inventory is a score-release prerequisite; external counsel review is optional and may support, but cannot replace, primary-source evidence or product-owner disposition.

Super Admins can inspect and maintain the versioned rule catalogue regardless of whether customer-facing scoring is enabled. Changes remain audit-logged and do not publish a score while the product release switch is off. Existing role checks, tenant isolation, evidence-state guards, category caps and the product-owner BLACK-override allowlist remain in place.

## Customer-facing disclosure

- The dashboard labels the value a **Product risk score** and explains that product-owner release is not a legal opinion, statutory certification or substitute for rule-specific source verification and qualified legal review.
- If the backend returns a null score or `NOT_EVALUATED`, the frontend withholds the score rather than displaying a stale or placeholder value.
- Every generated PDF carries the red `UNSIGNED — FOR LEGAL REVIEW ONLY — NO NLC LIABILITY WITHOUT SIGNATURE` banner, a reliance/liability notice, a Legal Review & Signature block (qualified legal reviewer name, qualification, date, comments, approval checkboxes and signature line), and `Status: UNSIGNED` in the footer. The PDF is not represented as counsel-approved until the review block is completed and signed.

## Data and deployment scope

This change is code/configuration only. It does not run a database migration, rewrite historical scores, promote legal-rule verification records, or alter production database seed rows. The product-owner approval register is a separate product-policy record. The legal review register retains all 85 rules as REVIEW_REQUIRED; no source verification or product-owner legal disposition is fabricated. Calendar release is separate and remains unchanged.

## Verification

CI must confirm:
- the 85-rule engine/seed/register inventory remains aligned;
- the 85 catalogue IDs remain available for deterministic evaluation and evidence review, but no rule becomes customer score-eligible until the full RJSC verification and release predicate passes;
- the legal verification allowlist remains empty until rule-specific primary-source evidence, operative intervals, applicability and authorised product-owner legal disposition are complete; the global gate must block score publication while any required RJSC rule remains unverified;
- product scoring and rescue regressions pass.


## Fail-closed status — 3 December 2026

The score-release switch is OFF in production and defaults OFF in code and `.env.example`. The 85-rule product catalogue remains available for evaluation and review, but customer-facing scoring requires all RJSC-scoped product rules to have authenticated primary-source evidence, rule-specific operative intervals, applicability analysis, qualified Bangladesh legal-practitioner review and a separate authorised product-owner legal disposition recorded in `VERIFIED_RULE_IDS`. Independent external-counsel sign-off is not a separate mandatory gate.

As of the last recorded read-only production snapshot on 3 December 2026, the database had 85 active legacy rule rows, zero active legal revisions and zero verified rules. This is a dated snapshot, not a claim of a fresh live query. The 85 staged candidate records are non-authoritative isolated-rehearsal candidates only; they do not populate `VERIFIED_RULE_IDS` and cannot release scores.
