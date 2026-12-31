"""Merge the independent rescue-lineage and RJSC filing-provenance branches.

Revision ID: 0150_merge_rescue_and_rjsc_filing_heads
Revises: 0150_rescue_evaluation_lineage, 0150_rjsc_filing_verification_provenance

Both revisions are additive and own separate tables. This merge revision
joins their histories before the shared 0151+ chain; it performs no schema
mutation and does not alter legal approval or scoring state.
"""

revision = "0150_merge_rescue_and_rjsc_filing_heads"
down_revision = (
    "0150_rescue_evaluation_lineage",
    "0150_rjsc_filing_verification_provenance",
)
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
