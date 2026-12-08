---
name: bd-legal-source-research
description: Research Bangladesh company law, rules, regulations, gazettes, RJSC guidance and amendments. Use when establishing legal authority, commencement, amendment history, citations or source provenance for corporate compliance.
---

# Bangladesh legal source research

## Objective
Produce a source-grounded legal research record for Bangladesh corporate and RJSC compliance. Research is not a legal opinion and does not approve production rules.

## Required method
1. Identify the legal question, company type, relevant date, jurisdiction and decision context.
2. Search primary sources first: Bangladesh Gazette, enacted Acts, ordinances, statutory rules, official ministry/RJSC publications and authoritative court decisions.
3. Record exact instrument title, number, section/rule/article, publisher, jurisdiction, publication date, commencement/effective date, amendment/repeal status, source URL or repository locator, retrieval/access timestamps, and a stable source_version_id.
4. Preserve the relied-on source bytes or a lawfully stored canonical extract as an immutable artifact and calculate its SHA-256 hash. Link the artifact, hash and provenance to the source_version_id; never overwrite a prior version. If the source is available only as a URL/reference, or the artifact cannot lawfully be preserved or verified, mark the source content NOT ESTABLISHED and do not describe it as retrieved or authenticated.
3. Create an immutable source-version record: exact instrument title/number and pinpoint, publisher, jurisdiction, source URL/repository locator, retrieval and access timestamps, publication and commencement/effective dates, amendment/repeal status, content hash, and a stored copy or licensed canonical extract where permitted. Record a stable source_version_id and supersedes_version_id; corrections create a new version rather than overwriting prior provenance.
4. Distinguish enacted law from bills, draft rules, circulars, administrative guidance, commentary and secondary sources.
5. Check amendment chains and transitional provisions. Do not assume the latest consolidated text is complete.
6. Quote only the minimum necessary text; preserve exact wording for operative provisions in controlled source storage.
7. Identify conflicts, missing commencement evidence, unavailable gazettes, ambiguity and unresolved interpretive questions explicitly.
8. Provide a traceable proposition-to-source mapping and confidence limits.

## Output contract
Return:
- Question and as-of date
- Primary authorities, each with pinpoint citation, immutable source_version_id, publisher, jurisdiction, retrieval/access timestamps, artifact availability, SHA-256 hash and provenance
- Exact source text/extract only where the archived artifact is available and verified; otherwise an explicit NOT ESTABLISHED status
- Primary authorities, each with pinpoint citation, immutable source_version_id, publisher, jurisdiction, retrieval/access timestamps, content hash and availability status
- Exact source text/extract if lawfully stored, or explicit content_unavailable reason if not
- Amendment/commencement timeline
- Legal proposition supported by each authority
- Secondary corroboration, separately labelled
- Conflicts, gaps and unresolved issues
- Researcher recommendation for independent Bangladesh counsel review

## Prohibitions
- Never invent a statute, section, rule, date, gazette number or URL.
- Never treat search snippets, AI summaries, URLs or unverified references as retrieved primary-source content.
- Never claim exact-version retrieval or authenticity without an archived artifact and verified hash.
- Never overwrite prior source bytes, hashes or provenance; create a new immutable version and supersession link.
- Never treat search snippets, AI summaries or unofficial reproductions as primary law.
- Never treat a URL, citation or catalogue reference as proof that source text was retrieved; distinguish metadata-only records from verified content.
- Never overwrite source bytes, hashes, retrieval metadata or prior source versions; create a new immutable version and supersession link.
- Never infer legal correctness from a passing software test.
- Never mark a rule legally verified or release-approved.
- If primary evidence is unavailable, report NOT ESTABLISHED rather than filling the gap.
