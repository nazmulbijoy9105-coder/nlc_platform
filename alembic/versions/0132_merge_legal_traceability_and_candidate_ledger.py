"""Join the independent legal traceability and candidate-ledger migration branches.

Revision ID: 0132_merge_legal_traceability_and_candidate_ledger
Revises: 0129_legal_rule_traceability, 0131_finding_binding_invalid_evaluator_status

This is a graph-only merge. It changes no schema, legal identity, revision,
effective date, evaluator, verification state, or score-release setting.
"""
revision = "0132_merge_legal_traceability_and_candidate_ledger"
down_revision = (
    "0129_legal_rule_traceability",
    "0131_finding_binding_invalid_evaluator_status",
)
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    raise RuntimeError(
        "0132 is a forward-only migration graph merge; do not split applied history."
    )
