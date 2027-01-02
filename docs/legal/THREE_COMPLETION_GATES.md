# NLC legal-AI completion gates

This contract separates three completion claims. A pass in one gate never implies a pass in either of the others. Every decision is tied to an immutable commit, catalogue version, evidence manifest and reviewer record.

## Gate D — doctrinal source package

Complete only when every in-scope rule has an authoritative, inspectable source package and an adjudicated legal interpretation.

For every canonical rule, retain:
- Original source artifact or stable official-source URI, retrieval date and SHA-256 of retained bytes.
- Exact instrument title, provision and text locator.
- Legal proposition derived from that provision, with traceable proposition-to-rule mapping.
- Commencement, amendment, repeal, transition and saving treatment, with effective dates only where the source establishes them.
- Explicit temporal disposition where a date is not applicable or cannot be established. Unknown dates remain unresolved; they are never inferred.
- RJSC scope decision (IN_SCOPE, OUT_OF_SCOPE, CONDITIONAL or UNRESOLVED), rationale and authority for the boundary.
- Exceptions, exemptions, company classes, triggering facts and required structured fact contract.
- Reviewer, review date, decision and evidence reference.

A source candidate, citation string, registry entry or generated summary is not an authoritative source package. An unresolved source, proposition, temporal treatment or scope decision means the rule is not doctrinally complete. Out-of-scope obligations remain recorded but cannot affect the RJSC score.

## Gate M — integrated mechanism

Complete only when the adjudicated doctrinal package is implemented end to end and the acceptance suite demonstrates correct outcomes.

Preserve the trace:

FACT → RULE → REASON → PREDICT → AUDIT → OVERRIDE

For each in-scope rule, bind canonical identity and effective-dated revision; source/provision and proposition; applicability, exceptions and scope; typed structured facts, provenance, freshness and conflict handling; deterministic evaluator/dependency version and deadline calculation; finding, explanation, evidence requirements and audit event; and human-review, override and withheld-score outcomes.

Acceptance includes positive, negative, boundary-date, amendment/transition, exception, missing-fact, stale-fact, contradictory-fact, ambiguous-provenance, tenant-isolation and out-of-scope-injection scenarios. The same fact-chain tip selection and ambiguity policy applies in compliance and rescue. A verified operative court-order hold must not be erased by an unverified successor.

Unknown or conflicting facts, unresolved authority, unavailable dependencies, unadjudicated scope and unverified revisions produce REVIEW_REQUIRED, NOT_EVALUATED or score withholding as appropriate. They must never be coerced into a pass. A passing test suite demonstrates the implementation contract; it does not prove that the underlying legal proposition is correct.

## Gate E — empirical paper

Complete only when the experiment is pre-registered, run on a frozen dataset, independently reviewed, analysed and reported.

The paper includes explicit pre-registered definitions of B0, B1 and P1; hypotheses, unit of analysis, inclusion/exclusion rules, sampling frame, dataset/scenario version and cryptographic manifest; frozen system/model/prompt/rule-engine versions and reproducible run log; outcome definitions, missing-data handling, endpoints, statistical tests, effect sizes, confidence intervals and multiplicity policy; results for every condition including failures and withheld cases; independent reviewer role, method, disagreements and resolution; limitations, threats to validity, generalisability, conflicts and reproducibility instructions.

No empirical result, independent review or statistical conclusion may be fabricated from unit tests, synthetic examples, a migration rehearsal or a successful deployment.

## Release interpretation

| Gate | What a pass establishes | What it does not establish |
|---|---|---|
| D | Source-backed legal interpretation and scope package | Correct software behaviour or empirical benefit |
| M | Tested integrated mechanism for the adjudicated package | Correctness of unverified doctrine or empirical efficacy |
| E | Reproducible, reviewed empirical findings within stated limits | Universal legal correctness or production authorisation |

The programme is complete only when D, M and E are independently marked COMPLETE with evidence. Until then, report each gate separately. Legal score publication remains fail-closed unless its separate release controls are met.

Independent counsel approval is not introduced as a blanket programme gate. Source-specific legal adjudication and authorised disposition remain mandatory.
