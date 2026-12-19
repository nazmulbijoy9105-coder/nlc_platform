# NLC 85-rule source-evidence reconciliation

**Reconciliation date:** 2026-12-15  
**Status:** BLOCKED — this document reconciles register arithmetic; it does not authenticate an instrument or approve a legal proposition.

## Separate coverage dimensions

| Dimension | Current result | Meaning |
|---|---:|---|
| Canonical rule rows | 85/85 | Every register contains the canonical rule IDs. |
| Candidate exact-provision mappings | 78/85 | Seven rules remain unmapped or non-mappable. |
| Raw non-empty provision candidate arrays | 79/85 | One populated candidate is not counted as an exact mapping. |
| Rule-to-source byte hashes | 84/85 | INC-006 has no current primary-source byte capture. |
| Unique primary-source byte artifacts | 10 | Shared source artifacts can support multiple rule rows. |
| Independently authenticated issuers | 0/85 | Byte capture and a source URL do not authenticate an issuer or instrument. |
| Qualified legal approvals | 0/85 | No rule has a completed legal disposition. |
| Final rule-specific operative intervals | 0/85 | Provisional dates are not final legal intervals. |
| Exhaustive amendment histories | 0/85 | All 85 histories remain OPEN_NOT_EXHAUSTIVE. |

## Provision mapping reconciliation

The current workpack reports 78/85 candidate exact-provision mappings and lists seven unresolved/non-mappable rules:

- FX-001
- INC-005
- INC-006
- TL-001
- TL-002
- TR-002
- VAT-003

The authority register contains 79 non-empty raw candidate-provision arrays. VAT-003 accounts for the difference: section 64 is recorded as a candidate, but the workpack identifies a conflict between the annual-return rule label and section 64's tax-period return structure. A populated candidate field is not an exact rule mapping.

The older blocker snapshot's 84/85 claim is not reproducible from the current per-rule workpack. It is not accepted as the exact-mapping count. No candidate is promoted to a confirmed provision by this reconciliation.

## Source-byte integrity reconciliation

The current source-hash register maps 84/85 rule rows to 10 unique primary-source byte artifacts. INC-006 remains unarchived. The older blocker snapshot's 85/85 and 11-artifact statement is not supported by the current hash register.

The 84 captured rows are explicitly marked BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED. This proves neither the identity/competence of the issuer nor Gazette authenticity, promulgation, legal effect, current validity, or amendment completeness.

The missing INC-006 source must be the correct BIDA Procedure 2023 primary instrument. The previously captured 2018 Economic Zones visa/work-permit guideline is not a substitute.

## Amendment and operative-period position

The operating-interval register records 76 candidate amendment entries across 29 rules, with 56 rules having no identified amendment candidate. Candidate entries are not exhaustive negative-search evidence. All 85 rule histories remain OPEN_NOT_EXHAUSTIVE, and 0/85 final rule-specific operative intervals are resolved.

A complete history must record relevant amendments, substitutions, repeals, corrigenda, commencement, retrospective effect, savings, transitional provisions and supersession, with primary-source search coverage and a disposition for each event and relevant negative search.

## Executable reconciliation

Run:

```bash
python scripts/reconcile_85_rule_evidence_registers.py
pytest -q tests/unit/test_85_rule_evidence_reconciliation.py
```

The reconciliation test checks exact rule-ID parity, the 78/85 versus raw-candidate distinction, the 84/85 hash mapping, the unresolved INC-006 source, the 0/85 authentication and interval states, the 85 open amendment histories, and closed release flags. It fails when the source registers drift from these recorded facts; it does not turn the evidence into legal approval.

## Release controls

The following remain closed:

- LEGAL_RELEASE_AUTHORIZED=false
- SCORING_RELEASE_AUTHORIZED=false
- LEGAL_SCORE_RELEASED=false

No score, adverse statutory conclusion, risk classification, or rescue action may be released from a candidate mapping or byte hash alone.
