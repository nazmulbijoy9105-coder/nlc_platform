"""Rule-owner source verification records for canonical legal authority metadata.

A record is added only after the exact primary source, text hash, provision and
operative-date treatment have been checked. This is not a separate independent-
counsel workflow; it is the auditable legal-rule owner verification record.
"""
from __future__ import annotations

from typing import Any

# Key: canonical rule ID. Values must bind to the exact source URI and SHA-256
# in the source catalogue and record a reviewer/date/rationale. If temporal
# effect is resolved, include the approved operative_interval_status/from/to.
#
# Example:
# "AGM-001": {
#   "status": "VERIFIED",
#   "official_source_uri": "https://...",
#   "source_text_sha256": "<64 lowercase hex>",
#   "verified_by": "reviewer identity",
#   "verified_at": "YYYY-MM-DD",
#   "rationale": "Exact section text and amendment chain checked.",
#   "candidate_provisions": ["Section ..."],
#   "operative_interval_status": "RESOLVED",
#   "operative_interval_from": "YYYY-MM-DD",
#   "operative_interval_to_exclusive": None,
#   "temporal_rationale": "..."
# }
#
# Intentionally empty until verified from authoritative source material.
LEGAL_SOURCE_VERIFICATION_APPROVALS: dict[str, dict[str, Any]] = {}
