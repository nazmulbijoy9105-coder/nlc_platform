# Persisted legal-approval runtime contract

**Status:** implementation contract; no rule is approved by this document.
**Current release state:** legal release `false`; scoring release `false`;
customer-facing score publication remains disabled.

## Purpose

The runtime must not treat a process-local allowlist, a product-owner decision,
a canonical identity match, or an `approval_state` label by itself as legal
verification. `ComplianceService` loads the persisted registry through the
signed application session and passes only fully validated rule IDs to the
deterministic engine.

If a table is hidden by RLS, a query fails, an event hash is invalid, an
effective interval is absent, or any evidence field is incomplete, the loader
returns no authorization for that rule. It never grants write access to
`nlc_app_role`.

## Required database state

For one engine rule ID, all of the following must hold:

1. `legal_rule_identities`: jurisdiction `BD`, identity status `ACTIVE`, and
   exact obligation key `BD:NLC_ENGINE_REGISTRY_V2:<RULE_ID>`.
2. `legal_rule_aliases`: namespace `NLC_ENGINE_REGISTRY_V2`, historical rule
   ID exactly `<RULE_ID>`, resolution status `RESOLVED`, and a half-open
   effective interval containing the evaluation date.
3. `legal_rule_revisions`: exactly one candidate for that rule, approval state
   `APPROVED`, effective interval containing the evaluation date, and a valid
   canonical-JSON SHA-256 definition hash.
4. The revision's `provision_reference` must equal the provision independently
   reviewed by Bangladesh counsel and the exact provision on the source mapping.
5. `evaluator_artifact_hash` must equal the SHA-256 of the deployed
   `app/rule_engine/engine.py`. A changed evaluator therefore invalidates the
   old approval until reviewed against the new artifact.
6. The legal source must have an artifact SHA-256, artifact URI, exact rule
   mapping, `RULE_BASIS` mapping kind, provision citation and rationale.
   The source and revision effective intervals must match for this single-source
   contract.
7. The global `legal_rule_release_events` hash chain must verify from its first
   event through the latest event. A product-owner approval must match the
   revision's rule ID, source ID, mapping ID, actor ID and source digest. It must
   also be the latest product-owner event for that rule; a later revocation or
   replacement event invalidates the older approval.

## Required `approval_evidence` structure

`legal_rule_revisions.approval_evidence` must be a JSON object with the
following contract. Values shown as examples are schema examples only, not
actual NLC approvals or reviewer identities.

```json
{
  "approval_policy": "qualified_bd_legal_practitioner_plus_product_owner_disposition",
  "qualified_legal_review": {
    "decision": "VALIDATED",
    "jurisdiction": "BD",
    "rule_id": "AGM-001",
    "reviewer_id": "UUID of the actual reviewer account",
    "reviewer_name": "REQUIRED — actual reviewer name",
    "reviewer_qualification": "REQUIRED — verified Bangladesh legal qualification",
    "enrolment_number": "REQUIRED — independently checked enrolment",
    "reviewer_credential_record_id": "UUID from the trusted credential registry",
    "reviewer_credential_sha256": "64 lowercase hexadecimal characters",
    "reviewed_at": "YYYY-MM-DD",
    "exact_proposition": "REQUIRED — reviewed legal proposition",
    "exact_provision": "REQUIRED — exact source provision",
    "applicability_analysis": "REQUIRED",
    "exceptions_analysis": "REQUIRED",
    "remedy_analysis": "REQUIRED",
    "source_artifact_bytes_independently_checked": true,
    "source_artifact_sha256": "64 lowercase hexadecimal characters"
  },
  "source_evidence": {
    "source_id": "UUID",
    "mapping_id": "UUID",
    "artifact_sha256": "64 lowercase hexadecimal characters",
    "artifact_bytes_independently_checked": true,
    "complete_source_set": true,
    "source_set": [
      {
        "source_id": "UUID",
        "mapping_id": "UUID",
        "artifact_sha256": "64 lowercase hexadecimal characters",
        "provision_citation": "Exact provision citation"
      }
    ]
  },
  "product_owner_disposition": {
    "decision": "APPROVED",
    "actor_id": "UUID of authenticated product owner",
    "event_hash": "64 lowercase hexadecimal characters"
  }
}
```

The product-owner event is a separate decision and does not certify legal
correctness. Its event metadata must explicitly preserve
`legal_verification_status_unchanged=true` and
`source_artifact_bytes_independently_checked=false`; the qualified legal review
must independently attest to the checked source bytes.

## Credential trust root and current status

Migration `0133_qualified_legal_reviewer_registry` creates the protected,
append-only `legal_qualified_reviewer_credentials` registry. It is empty on
fresh installation. A name, qualification string, enrolment number, or boolean
supplied in `approval_evidence` is not proof of professional status.

The runtime reads only the latest active credential version for the reviewer,
and requires the record to match the review's reviewer ID, enrolment number,
credential SHA-256 and record ID. The record must have an evidence URI, a
verifier distinct from the reviewer, an active verifier account with
SUPER_ADMIN role, a verification timestamp preceding the review, and a
credential validity interval covering both the legal review date and the
evaluation date. The app role has no direct table access; it can execute only the signed,
exact-record security-definer credential validator. The validator returns only a boolean and returns true only when the caller
context is valid and all identity, status, independent-verifier, digest and
validity-window checks pass. It does not expose credential or enrolment data. The audit role
has neither table access nor function execution. The migration owner is the
only writer.

No reviewer credential records are seeded or created by this migration.
Therefore the registry currently authorizes no legal reviewer and the runtime
continues to authorize no new rules. Credential records must be inserted only
after independent credential checking and a separately recorded two-person
disposition. Do not populate legal approval rows or mark any rule legally
released merely because the registry schema now exists.

## Current one-source limitation

The existing product-owner event endpoint binds one source and one mapping.
The runtime therefore accepts only a complete source set containing exactly
one source/mapping pair. Rules requiring multiple statutes, amendments,
commencement instruments, regulations or other primary authorities remain
unauthorized until the event contract is extended so the owner event hash
covers the complete source set. A reviewer cannot bypass this limitation by
putting additional citations in free text.

## Separation of release gates

Per-rule statutory-finding authorization is not scoring release. Even if a
rule later satisfies this persisted contract:

- `legal_release_authorized` remains false until the full product/legal release
  gate is independently satisfied.
- `scoring_release_authorized` remains false until the separate scoring gate
  is satisfied.
- `LEGAL_SCORE_RELEASED` remains false until its release controls are
  independently approved.
- UNKNOWN, DISPUTED and REQUIRES_LAWYER_JUDGMENT findings remain excluded from
  adverse scoring.
- Out-of-scope obligations remain excluded from RJSC findings, scoring, rescue
  and release.

No database rows or reviewer approvals are created by this implementation.
The current empty/incomplete approval register therefore continues to authorize
no new rules.
