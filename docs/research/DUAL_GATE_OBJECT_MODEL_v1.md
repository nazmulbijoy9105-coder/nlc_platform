# Versioned legal proposition and evidence-object model — v1

**Classification:** research-only technical contract.  
**Status:** schema, structural validator and synthetic unit tests committed; CI run is queued/unconfirmed.  
**No legal proposition or evidence object in this document is approved for NLC production use.**

## 1. Purpose

The dual-gate model needs two different versioned objects. A legal proposition describes the authority and legal reasoning that may support a duty. An evidence object describes a byte-bearing item that may support a factual predicate. Neither object alone authorises a compliance conclusion.

## 2. Legal proposition object

Each proposition version must preserve:

- Stable proposition identity and monotonically increasing version.
- Jurisdiction, instrument identity and exact provision reference.
- Source identity, URI, captured SHA-256 where bytes are available, and issuer-authentication state.
- Operative start/end dates and the method/status by which the interval was verified.
- Entity/activity applicability and its stated scope basis.
- Explicit dependency proposition IDs and whether the dependency set is resolved.
- Exception assessment, including present/absent/unresolved.
- Conflict assessment and links to unresolved or resolved conflicts.
- Reviewer role, disposition and durable decision reference.

A source hash proves byte identity relative to the hashed bytes. It does not prove that the issuer is authentic, that the instrument is legally effective, or that the proposition is correct.

## 3. Evidence object

Each evidence object version must preserve:

- Stable evidence identity, version and the factual predicate it is offered to support.
- Media type, byte length and SHA-256 of the actual captured bytes.
- Issuer/origin, source URI and acquisition method.
- Acquisition timestamp and custody events.
- Authentication state, temporal relevance, contradiction state and reviewer sufficiency disposition.

The validator can recompute byte length and SHA-256 only when the actual payload is supplied to it. A filename, receipt description, extracted text, or hash copied from a manifest is not a substitute for the bytes. A cryptographic hash does not establish issuer authenticity or factual truth.

## 4. Gate-state rule

The structural validator returns readiness states, not legal findings:

- Legal proposition is eligible for separate case evaluation only if source issuer authentication is VERIFIED, source bytes have a valid hash, the operative interval is verified, applicability is resolved, dependencies are resolved, exceptions are assessed, conflicts are resolved/no-known-conflict, and reviewer disposition is APPROVED.
- Evidence object is eligible for separate case evaluation only if authentication is VERIFIED, temporal relevance is RELEVANT, contradictions are assessed as none identified or resolved, and a reviewer marks the evidence SUFFICIENT.

Even those readiness states are not a final adverse conclusion. The case-level dual-gate contract must still connect the proposition to the relevant predicate, connect the evidence to that same predicate, and apply the authorised decision protocol.

## 5. Fail-closed invariants

1. Missing source bytes or source hash cannot be silently promoted to verified source authenticity.
2. A test stub, test reviewer status or `test://` URI cannot open a legal or factual gate.
3. An evidence hash must be recomputed against actual bytes before integrity is accepted.
4. Missing custody events, unresolved temporal relevance, or unresolved contradictions block factual sufficiency.
5. Unresolved dependencies, exceptions, applicability or conflicts block legal readiness.
6. Case links must resolve to declared proposition and evidence IDs.
7. Corrections create new object versions; prior assessments and their source references remain immutable.
8. A corrected source or evidence object must trigger identification of affected case links and a new assessment version; it must not overwrite the historical result.

## 6. Synthetic fixture boundary

`DUAL_GATE_OBJECT_TEST_FIXTURES_v1.json` contains only synthetic test objects. Its legal source uses a null hash and `TEST_STUB`; its evidence object contains explicit synthetic test bytes whose hash is recomputed by the validator. Neither can be represented as an authenticated Gazette, a real company record, or a counsel-approved legal proposition.

The test suite checks structure, reference integrity, byte/hash consistency, and fail-closed behavior. It does not decide Bangladesh company law or prove that the evidence would be sufficient in a real case.

## 7. Files

- Schema: `.github/schemas/dual-gate-object-contract-v1.schema.json`
- Validator: `research_tools/gate_object_validator.py`
- Unit tests: `research_tools/test_gate_object_validator.py`
- Synthetic fixture: `docs/research/DUAL_GATE_OBJECT_TEST_FIXTURES_v1.json`
- CI: `.github/workflows/research-synthetic-check.yml`

## 8. Open research questions

- What source-authentication protocol is adequate for Gazette scans, official portal extracts, certified copies and consolidated HTML?
- How should source coverage completeness be bounded and independently reviewed?
- What evidence classes require issuer verification, certified copies, digital signatures, registry confirmation or corroboration?
- What rules govern temporal relevance, stale evidence and conflicting records?
- Who may approve legal propositions and factual sufficiency, and how is that authority documented?
- How should dependency changes propagate through historical assessments without rewriting them?

These require legal, evidentiary and institutional design decisions. The current code intentionally does not invent answers.
