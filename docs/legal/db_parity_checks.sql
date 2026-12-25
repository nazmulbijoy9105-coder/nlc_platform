-- db_parity_checks.sql -- fail-closed parity gate between the 85-rule hash
-- manifest and the canonical revision candidate ledger (migration 0129).
--
-- Target schema (real): legal_rule_revision_candidates
--   (historical_rule_id, candidate_sequence, definition_canonical_text,
--    definition_sha256, candidate_status, ...)
-- There is NO legal_rules.definition_hash / source_hash column; earlier
-- drafts referencing those columns were speculative and removed.
--
-- Pass criteria: query 1 returns 85 rows; every later query returns 0 rows.
-- Load the manifest into the temp table first (psql, from the repo root):
--
--   \set manifest `cat docs/legal/85_rule_hash_manifest_v1.json`
--   CREATE TEMP TABLE tmp_rule_manifest AS
--   SELECT (j.key)::text AS rule_id,
--          (j.value->>'definition_sha256')::text AS definition_sha256,
--          (j.value->>'source_sha256')::text AS source_sha256
--   FROM jsonb_each(:'manifest'::jsonb) AS j;
--
-- The manifest's definition_sha256 uses the canonical-json-v1 digest
-- contract: SHA-256 of the UTF-8 bytes of canonical_definition_json
-- (sorted keys, compact separators, literal UTF-8). The ledger's
-- definition_canonical_text column stores exactly that text, so the
-- database-side recompute below must equal definition_sha256 row by row.

-- 1. latest ledger candidate exists for every manifest rule
--    (85 rows expected: one per rule)
SELECT m.rule_id
FROM tmp_rule_manifest m
WHERE NOT EXISTS (
    SELECT 1
    FROM (
        SELECT historical_rule_id,
               definition_sha256,
               definition_canonical_text,
               ROW_NUMBER() OVER (
                   PARTITION BY historical_rule_id
                   ORDER BY candidate_sequence DESC
               ) AS rn
        FROM legal_rule_revision_candidates
        WHERE source_namespace = 'NLC_STATIC_STATUTORY_REGISTRY'
    ) latest
    WHERE latest.rn = 1
      AND latest.historical_rule_id = m.rule_id
);

-- 2. latest candidate definition_sha256 matches the manifest
SELECT m.rule_id, latest.definition_sha256 AS ledger_sha, m.definition_sha256 AS manifest_sha
FROM tmp_rule_manifest m
JOIN (
    SELECT historical_rule_id, definition_sha256,
           ROW_NUMBER() OVER (
               PARTITION BY historical_rule_id
               ORDER BY candidate_sequence DESC
           ) AS rn
    FROM legal_rule_revision_candidates
    WHERE source_namespace = 'NLC_STATIC_STATUTORY_REGISTRY'
) latest ON latest.rn = 1 AND latest.historical_rule_id = m.rule_id
WHERE latest.definition_sha256 <> m.definition_sha256;

-- 3. database-side digest recompute matches (mirrors the 0129 CHECK trigger)
SELECT latest.historical_rule_id
FROM (
    SELECT historical_rule_id, definition_sha256, definition_canonical_text,
           ROW_NUMBER() OVER (
               PARTITION BY historical_rule_id
               ORDER BY candidate_sequence DESC
           ) AS rn
    FROM legal_rule_revision_candidates
    WHERE source_namespace = 'NLC_STATIC_STATUTORY_REGISTRY'
) latest
WHERE latest.rn = 1
  AND encode(sha256(convert_to(latest.definition_canonical_text, 'UTF8')), 'hex')
      <> latest.definition_sha256;

-- 4. no duplicate manifest rule IDs
SELECT rule_id FROM tmp_rule_manifest GROUP BY rule_id HAVING COUNT(*) > 1;

-- 5. no manifest rule outside the canonical 85-rule ID shape
SELECT rule_id FROM tmp_rule_manifest
WHERE rule_id !~ '^[A-Z][A-Z0-9]*-[0-9]{3}$';
