"""Allow INVALID_EVALUATOR_METADATA as a persisted fail-closed binding status."""
from alembic import op

revision = "0131_finding_binding_invalid_evaluator_status"
down_revision = "0130_inc001_quarantine_parity_view"
branch_labels = None
depends_on = None

RESOLUTION_STATUS_CHECK = (
    "resolution_status IN ("
    "'RESOLVED','AMBIGUOUS','RETIRED','UNRESOLVED',"
    "'INVALID_LOOKUP_KEY','INVALID_EFFECTIVE_DATE','INVALID_ALIAS_INTERVAL','INVALID_ALIAS_METADATA',"
    "'ALIAS_OUT_OF_DATE','IDENTITY_MISSING','IDENTITY_QUARANTINED',"
    "'INVALID_REVISION_INTERVAL','NO_EFFECTIVE_REVISION','AMBIGUOUS_REVISION',"
    "'INVALID_REVISION_HASH','INVALID_REVISION_METADATA','INVALID_EVALUATOR_METADATA',"
    "'JURISDICTION_MISMATCH','REGISTRY_UNAVAILABLE')"
)


def upgrade() -> None:
    op.drop_constraint(
        "ck_finding_binding_resolution_status",
        "compliance_finding_bindings",
        type_="check",
        schema="public",
    )
    op.execute(
        "ALTER TABLE public.compliance_finding_bindings "
        "ADD CONSTRAINT ck_finding_binding_resolution_status "
        f"CHECK ({RESOLUTION_STATUS_CHECK}) NOT VALID"
    )
    # Validate in a separate transaction. PostgreSQL uses a
    # ShareUpdateExclusive lock for VALIDATE CONSTRAINT instead of holding an
    # AccessExclusive lock while scanning the historical binding table.
    with op.get_context().autocommit_block():
        op.execute(
            "ALTER TABLE public.compliance_finding_bindings "
            "VALIDATE CONSTRAINT ck_finding_binding_resolution_status"
        )


def downgrade() -> None:
    raise RuntimeError("0131 is forward-only: INVALID_EVALUATOR_METADATA is a valid fail-closed binding state.")
