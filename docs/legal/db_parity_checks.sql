-- Run against the target database. Pass criteria: first query = 85, all others = 0 rows.
-- Load the manifest first:
--   CREATE TEMP TABLE tmp_rule_manifest(rule_id text, definition_sha256 text, source_sha256 text);

-- 1. exactly 85 active rules
SELECT COUNT(*) AS active_rules FROM legal_rules WHERE status = 'ACTIVE';

-- 2. no duplicate IDs
SELECT rule_id, COUNT(*) FROM legal_rules GROUP BY rule_id HAVING COUNT(*) > 1;

-- 3. every rule has non-null hashes
SELECT rule_id FROM legal_rules WHERE definition_hash IS NULL OR source_hash IS NULL;

-- 4. definition_hash matches seed manifest
SELECT r.rule_id
FROM legal_rules r
JOIN tmp_rule_manifest m ON m.rule_id = r.rule_id
WHERE r.definition_hash <> m.definition_sha256;

-- 5. source_hash matches register
SELECT r.rule_id
FROM legal_rules r
JOIN tmp_rule_manifest m ON m.rule_id = r.rule_id
WHERE r.source_hash <> m.source_sha256;
