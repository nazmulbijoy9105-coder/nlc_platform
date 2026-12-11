"""Rule-owner-reviewed evidence-role to fact-input mapping approvals.

Populate only through a reviewed source-control change. Semantic token matches
are suggestions, never approvals. An approval records the exact fact keys,
reviewer, date and rationale. No separate independent-counsel workflow is
encoded here; this is the auditable product/legal-rule owner disposition.
"""
from __future__ import annotations

from typing import Any

# Key: (canonical_rule_id, evidence_type)
# Value schema:
# {
#   "status": "APPROVED",
#   "fact_keys": ["canonical_fact_key"],
#   "approved_by": "reviewer identity",
#   "approved_at": "YYYY-MM-DD",
#   "rationale": "why these structured facts are sufficient for this evidence role"
# }
#
# Intentionally empty until each mapping has been reviewed. Never populate this
# registry from heuristic candidates or user-submitted information.
EVIDENCE_ROLE_MAPPING_APPROVALS: dict[tuple[str, str], dict[str, Any]] = {}
