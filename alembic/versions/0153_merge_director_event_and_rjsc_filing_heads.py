"""Merge director-event provenance and immutable RJSC filing migration heads.

Revision ID: 0153_merge_director_event_and_rjsc_filing_heads
Revises: 0149_director_event_date_provenance, 0152_immutable_rjsc_filing_verification

Both migration branches are additive and retain separate data ownership.
This merge joins their histories without changing schema or legal release state.
"""
revision = "0153_merge_director_event_and_rjsc_filing_heads"
down_revision = (
    "0149_director_event_date_provenance",
    "0152_immutable_rjsc_filing_verification",
)
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    raise RuntimeError(
        "0153 is forward-only: preserve director and RJSC filing evidence provenance."
    )
