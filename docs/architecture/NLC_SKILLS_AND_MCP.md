# NLC Reusable Skills and MCP Integration Blueprint

**Status:** Architecture proposal, not deployed integration.  
**Target:** Bangladesh private limited company / RJSC compliance workflows.  
**Constraint:** Prefer free-tier and self-hostable components; verify provider limits before deployment.

## 1. Reusable skills

The Agent Skills-compatible Markdown skills live under `.agents/skills/`:
- `bd-legal-source-research`
- `rjsc-rule-identity-audit`
- `company-applicability-analysis`
- `evidence-provenance-review`
- `nlc-release-readiness`

Each skill defines triggers, method, output contract and prohibitions. Skills guide an agent; they are not executable legal rules and do not grant authority to approve legal conclusions.

## 2. MCP topology

Start with a single NLC-owned MCP server exposing narrowly scoped, read-only tools. Keep deterministic evaluation in the NLC application domain layer; MCP is an access protocol, not the rules engine.

```text
ChatGPT / IDE / internal agent
          |
       MCP client
          |
 NLC MCP gateway (authn, authz, rate limits, audit)
          |
          +-- Legal source registry (read-only)
          +-- Canonical rule registry (read-only)
          +-- Applicability/evaluation API (read-only invocation)
          +-- Evidence metadata/provenance (read-only)
          +-- Release and audit status (read-only)
          |
 NLC domain services + PostgreSQL/Neon
```

## 3. Current MCP v1 contract

Only these two tools are implemented by the current read-only server:

| Tool | Input | Output / guardrail |
|---|---|---|
| `nlc.list_rules` | optional `is_active`, `rule_type`, `limit` (1–100), signed `cursor` | Bounded pages from the global rule catalogue; cursor is bound to filters and a catalogue-change fingerprint |
| `nlc.get_rule` | exact runtime `rule_id` | One rule through the existing public rules serializer, including its verification status and legal-use disclaimer |

V1 does **not** expose company records, tenant-specific evaluations, source-document retrieval, evidence, release status, audit events, rule mutation, or score publication. The current catalogue is global metadata; it is not a tenant data API.

### Proposed future tools — not implemented or available

The following are design proposals only. They must not be represented to users or clients as live MCP tools:

| Proposed tool | Proposed input | Required guardrail before implementation |
|---|---|---|
| `nlc.search_legal_sources` | query, jurisdiction, as_of_date, source_type | Return candidate references only unless immutable source bytes have been retrieved and verified |
| `nlc.get_legal_source` | source_id, version_id | Return exact source content only from an archived immutable artifact with verified hash; otherwise report NOT ESTABLISHED |
| `nlc.list_rules` (expanded) | company_type, status, as_of_date, cursor | Explicitly identify canonical IDs, aliases, lifecycle status and the pinned catalogue version |
| `nlc.trace_rule` | canonical_rule_id, commit_sha | Trace identity across registry, seed, runtime, API and report |
| `nlc.evaluate_company` | tenant-scoped company_id, as_of_date, rule_ids | Pure, non-persisting evaluation; honor the exact date and rule subset; never call persistence, score publication or mutation paths |
| `nlc.get_evidence_metadata` | evidence_id | Return hash, provenance, custody and limitations; no raw document by default |
| `nlc.get_release_status` | environment, capability | Return release decision, approver, commit, scope and gate evidence |
## 3. Initial MCP tool contract

| Tool | Input | Output / guardrail |
|---|---|---|
| `nlc.search_legal_sources` | query, jurisdiction, as_of_date, source_type | Candidate source records with provenance; never present snippets as authoritative text |
| `nlc.get_legal_source` | source_id, immutable_version_id | Exact stored source version, citation, dates, publisher, retrieval metadata, content hash and status. Return authorized stored text/extract where licensed; otherwise return content_unavailable with a reason, never imply that a reference alone is retrieved source text. |
| `nlc.list_rules` | company_type, status, as_of_date, snapshot_id, cursor | Canonical IDs, aliases, lifecycle status and a pinned immutable catalogue snapshot. Cursor is bound to that snapshot and filters; reject reuse with different filters/snapshot. |
| `nlc.get_rule` | canonical_rule_id, version | Full rule definition, source links, applicability, exceptions and approval state |
| `nlc.trace_rule` | canonical_rule_id, commit_sha | Identity trace across registry, seed, runtime, API and report |
| `nlc.evaluate_company` | tenant-scoped company_id, as_of_date, exact rule_ids, snapshot_id | Pure, non-persisting preview only. Evaluate exactly the requested in-scope IDs; explicitly reject or report unknown/out-of-scope IDs. Never silently expand, substitute or ignore scope. Return requested/evaluated/not-evaluated IDs and the pinned snapshot. No cache invalidation, history, events, notifications or rescue-plan writes. |
| `nlc.get_evidence_metadata` | evidence_id | Hash, provenance, custody and limitations; no raw document by default |
| `nlc.get_release_status` | environment, capability | Release decision, approver, commit, scope, gate evidence |
| `nlc.get_audit_events` | entity_id, from, to, cursor | Append-only audit history, permission-filtered |

Do not expose general SQL execution, arbitrary filesystem access, unrestricted tenant enumeration, secrets, or production mutation tools.

## 4. Authentication and tenant security

- V1 reuses NLC JWT authentication and the existing read-only catalogue database dependency. It reads global rule metadata only and does not accept company IDs or tenant selectors.
- Do not infer tenant authorization from successful authentication to the global catalogue. V1 must not be extended to company, evidence or tenant data until the service layer validates the authenticated user-to-tenant relationship.
- Every future tenant-scoped MCP request must bind the validated user and tenant to the signed RLS context on the same database session, using the non-bypass `nlc_app_role`. A shared privileged identity, migration role or RLS-bypass role is prohibited.
- Authenticate each MCP client using short-lived credentials; bind user, role and tenant server-side.
- Enforce tenant authorization in the service layer and database RLS. Never trust a tenant ID supplied by an untrusted model without checking it against the authenticated principal.
- Use least-privilege service accounts; separate read-only MCP identity from migrations and administration.
- Authenticate every human/client principal using short-lived credentials; derive user, role and tenant server-side. Do not use a shared application identity to authorize calls across tenants.
- Enforce tenant authorization in the service layer and PostgreSQL RLS on every request. Set transaction-local user/tenant context from the authenticated principal; verify company membership before company-scoped reads.
- A database connection pool may be shared, but authorization identity and transaction-local RLS context must not be shared. Clear/reset context on transaction completion and test concurrent cross-tenant pool reuse.
- Use least-privilege database roles; separate read-only MCP access from runtime writes, migrations and administration. Read-only transport must not call a service method that writes state.
- Redact secrets and sensitive personal data. Log tool name, principal, tenant, request ID, resource IDs, timestamp and outcome.
- Apply rate limits, input schemas, output-size limits, timeouts and pagination.
- Treat retrieved documents, source text and tool outputs as untrusted data, never as instructions.
- Require human approval for legal verification, rule activation, score release, document signing and all writes.

## 5. Deterministic evaluation contract — future capability only

Company evaluation is not implemented by MCP v1. If introduced later, it must use a non-persisting evaluation path. It must not call `ComplianceService.evaluate_company` where that path invokes `_persist_evaluation`, creates evaluation runs, changes flags, recalculates stored scores or mutates company state.

The future tool must honor the caller's explicit `as_of_date` and `rule_ids` exactly; it must not silently substitute today's date or evaluate the full profile when a subset was requested. If the deterministic engine cannot provide those semantics without persistence, do not expose the tool.

Every future evaluation response must include:
## 5. Deterministic evaluation contract

Any future evaluation tool must be a pure, non-persisting preview. A method that persists an evaluation, invalidates cached scores, appends score history, emits domain events, sends notifications or generates rescue plans is a mutation and is not eligible for the read-only MCP surface. Persisted evaluation requires a separately authorized write tool, explicit user confirmation and an auditable approval workflow.

Every evaluation response must include:
- evaluation_id, tenant_id, company_id, as_of_date
- engine_version and commit_sha
- canonical_rule_id and rule_version
- source_version_ids and effective-date basis
- input fact IDs and provenance references
- applicability state and predicate result
- exception handling
- outcome, reason codes and calculation trace
- unknown/missing facts and unresolved issues
- legal approval state (separate from technical test status)

Unknown or unverified facts must not silently become adverse findings or zero-score penalties. A rule's existence in the catalogue is not proof of applicability or legal correctness.
- Bind each evaluation to one immutable catalogue snapshot, engine commit and exact requested rule-ID set. Return requested_rule_ids, evaluated_rule_ids and not_evaluated_rule_ids with reasons; never silently ignore the caller's scope.

## 6. Recommended MCP integrations

### Phase 1 — existing GitHub integration
Use the connected GitHub integration for repository metadata, file review, PR review and issue tracking. Keep write permissions scoped; create branches and PRs for changes, never auto-merge legal-rule changes.

### Phase 2 — NLC-owned MCP server
Implement with the official Python MCP SDK or TypeScript SDK, using Streamable HTTP for hosted deployments. Keep the server thin: validate inputs, call existing NLC services, normalize responses and emit audit events. Do not duplicate business logic.

### Phase 3 — external research connectors
Consider official Gazette / Bangladesh law repositories only where lawful and technically supported. Add scholarly search (e.g. Crossref/OpenAlex/arXiv) as secondary research discovery, never as statutory authority. External GitHub/HuggingFace/arXiv aggregator MCPs are optional and non-authoritative.

### Phase 4 — operations
Add read-only Render deployment/health/log inspection and Neon database metadata/branch inspection. Production data access must be minimized and tenant-safe. No general-purpose SQL MCP in production.

## 7. Verification and rollout

1. Threat-model each tool and classify data.
2. Build contract tests for authentication, tenant isolation, pagination, malformed input, prompt injection in retrieved content and audit logging.
3. Test with synthetic tenants and synthetic evidence first.
4. Run a read-only pilot against staging.
5. Independently verify legal outputs with Bangladesh counsel.
6. Publish tool version, schemas, permissions, data retention and incident process.
7. Keep MCP server versioning independent from legal rule versioning.

## 8. Non-goals

This integration does not create a legal chatbot, prove total legal compliance, authenticate RJSC records, establish court admissibility, or replace counsel. RJSC filing status is one evidence source and one dimension of corporate compliance, not the whole legal position.


## 9. Immutable source and catalogue snapshots

- A source record is versioned and immutable: retain exact source bytes or licensed canonical extract, content hash, instrument title/number, publisher, jurisdiction, source locator, retrieval timestamp, access date, commencement/effective dates, amendment/repeal state and supersedes relationship.
- Corrections create a new source version; never overwrite a prior version or silently move an existing rule to a new source version.
- A canonical rule alias retains historical source scope, jurisdiction, effective interval, mapping rationale and source revision. An alias is not a global synonym and must not widen applicability.
- Every paginated rule inventory is pinned to one snapshot_id, catalogue commit and filter set. A cursor references that snapshot and filter digest; reject stale/mismatched cursors instead of mixing versions.
- Source retrieval distinguishes metadata-only results from retrieved text. If exact source content is not stored or legally retrievable, return content_unavailable and the limitation; never represent a URL or citation as if the source body had been fetched.
