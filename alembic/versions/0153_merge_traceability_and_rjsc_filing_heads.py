"""Merge the legal-traceability hardening and RJSC filing branches.

Revision ID: 0153_merge_traceability_and_rjsc_filing_heads
Revises: 0151_legal_traceability_hardening, 0152_immutable_rjsc_filing_verification

Both revisions are additive and own separate tables: the traceability
hardening migration constrains the legal provision/amendment evidence
tables, while the RJSC filing chain constrains register and filing
verification provenance. This merge revision joins their histories into a
single head; it performs no schema mutation and does not alter legal
approval or scoring state.
"""

revision = "0153_merge_traceability_and_rjsc_filing_heads"
down_revision = (
    "0151_legal_traceability_hardening",
    "0152_immutable_rjsc_filing_verification",
)
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
