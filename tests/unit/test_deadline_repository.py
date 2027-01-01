from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from app.rule_engine.deadline_repository import _deadline_definition_has_current_approval


AS_OF = date(2026, 12, 19)
AUTHENTICATED_AT = datetime(2026, 12, 18, 10, 0, tzinfo=timezone.utc)
OWNER_DECIDED_AT = datetime(2026, 12, 19, 0, 0, tzinfo=timezone.utc)
SOURCE_HASH = "a" * 64


def approval_records():
    definition = SimpleNamespace(
        id="definition-1",
        rule_id="AGM-001",
        source_id="source-1",
        mapping_id="mapping-1",
        scope="RJSC_PRIVATE_LTD",
        form="AGM",
        anchor_event="AGM_HELD",
        trigger_fact_key="incorporation_date",
        statutory_section="Companies Act 1994, section 81",
        source_url="https://bdlaws.minlaw.gov.bd/act-788.html",
        adjustment="NONE",
        exclude_trigger_day=True,
        holidays=[],
        counting_convention="CALENDAR_DAYS",
        deadline_direction="AFTER_EVENT",
        enabled=False,  # immutable row is never mutated by owner decisions
    )
    source = SimpleNamespace(
        id="source-1",
        artifact_sha256=SOURCE_HASH,
        artifact_uri="https://example.invalid/companies-act-1994.pdf",
        version_label="Companies Act 1994, as amended",
        effective_from=date(1994, 12, 1),
        effective_to=None,
    )
    mapping = SimpleNamespace(
        id="mapping-1",
        provision_citation="Companies Act 1994, section 81",
    )
    authentication = SimpleNamespace(
        id="authentication-1",
        source_id="source-1",
        artifact_sha256=SOURCE_HASH,
        authentication_status="VERIFIED_PRIMARY_SOURCE",
        authenticated_by="qualified-reviewer-1",
        authenticated_at=AUTHENTICATED_AT,
    )
    metadata = {
        "decision_basis": "AUTHENTICATED_SUPER_ADMIN_PRODUCT_OWNER",
        "reviewer_id": "product-owner-1",
        "product_release_state": "ACTIVE",
        "accepted_rule_id": "AGM-001",
        "trigger_fact_key": "incorporation_date",
        "source_authentication_id": "authentication-1",
        "source_authentication_status": "VERIFIED_PRIMARY_SOURCE",
        "source_authentication_artifact_sha256": SOURCE_HASH,
        "source_authenticated_by": "qualified-reviewer-1",
        "source_authenticated_at": AUTHENTICATED_AT.isoformat(),
        "source_artifact_sha256": SOURCE_HASH,
        "source_artifact_uri": source.artifact_uri,
        "source_version": source.version_label,
        "provision_citation": mapping.provision_citation,
        "effective_from": "1994-12-01",
        "effective_to": None,
    }
    event = SimpleNamespace(
        id="release-event-1",
        event_type="PRODUCT_OWNER_APPROVED",
        decision="APPROVED",
        release_scope="DEADLINE",
        deadline_definition_id="definition-1",
        rule_id="AGM-001",
        source_id="source-1",
        mapping_id="mapping-1",
        actor_id="product-owner-1",
        event_metadata=metadata,
        created_at=OWNER_DECIDED_AT,
        sequence_no=1,
    )
    return definition, source, mapping, event, authentication


def test_deadline_activation_uses_current_persisted_owner_and_source_approval():
    definition, source, mapping, event, authentication = approval_records()

    assert definition.enabled is False
    assert _deadline_definition_has_current_approval(
        definition, source, mapping, event, authentication, as_of=AS_OF
    ) is True



def test_deadline_activation_rejects_missing_or_changed_trigger_fact_binding():
    definition, source, mapping, event, authentication = approval_records()

    definition.trigger_fact_key = None
    assert _deadline_definition_has_current_approval(
        definition, source, mapping, event, authentication, as_of=AS_OF
    ) is False

    definition, source, mapping, event, authentication = approval_records()
    changed = SimpleNamespace(
        **{
            **event.__dict__,
            "event_metadata": {
                **event.event_metadata,
                "trigger_fact_key": "incorporation_date",
            },
        }
    )
    assert _deadline_definition_has_current_approval(
        definition, source, mapping, changed, authentication, as_of=AS_OF
    ) is False



def test_deadline_activation_rejects_noncanonical_fact_key_even_with_matching_approval_metadata():
    definition, source, mapping, event, authentication = approval_records()
    definition.trigger_fact_key = "last_agm_date"
    changed = SimpleNamespace(
        **{
            **event.__dict__,
            "event_metadata": {
                **event.event_metadata,
                "trigger_fact_key": "last_agm_date",
            },
        }
    )
    assert _deadline_definition_has_current_approval(
        definition, source, mapping, changed, authentication, as_of=AS_OF
    ) is False


def test_deadline_revocation_disables_runtime_even_when_definition_row_is_immutable():
    definition, source, mapping, event, authentication = approval_records()
    revoked = SimpleNamespace(
        **{
            **event.__dict__,
            "event_type": "PRODUCT_OWNER_REVOKED",
            "decision": "REVOKED",
            "event_metadata": {
                **event.event_metadata,
                "product_release_state": "REVOKED",
            },
            "sequence_no": 2,
        }
    )
    assert _deadline_definition_has_current_approval(
        definition, source, mapping, revoked, authentication, as_of=AS_OF
    ) is False


def test_source_authentication_revocation_or_replacement_requires_new_owner_approval():
    definition, source, mapping, event, authentication = approval_records()
    revoked = SimpleNamespace(
        **{
            **authentication.__dict__,
            "authentication_status": "REVOKED",
            "sequence_no": 2,
        }
    )
    assert _deadline_definition_has_current_approval(
        definition, source, mapping, event, revoked, as_of=AS_OF
    ) is False

    replacement = SimpleNamespace(
        **{**authentication.__dict__, "id": "authentication-2", "sequence_no": 3}
    )
    assert _deadline_definition_has_current_approval(
        definition, source, mapping, event, replacement, as_of=AS_OF
    ) is False


def test_future_owner_approval_is_not_retroactively_applied_to_prior_dhaka_date():
    definition, source, mapping, event, authentication = approval_records()
    future_event = SimpleNamespace(
        **{
            **event.__dict__,
            "created_at": datetime(2026, 12, 20, 0, 0, tzinfo=timezone.utc),
        }
    )
    assert _deadline_definition_has_current_approval(
        definition,
        source,
        mapping,
        future_event,
        authentication,
        as_of=date(2026, 12, 19),
    ) is False


def test_deadline_owner_decision_does_not_update_append_only_definition_row():
    source = Path("app/api/legal_provenance.py").read_text(encoding="utf-8")
    start = source.index("async def record_product_owner_decision")
    end = source.index("\n\n@router.", start)
    approval_handler = source[start:end]
    assert "deadline_definition.enabled =" not in approval_handler
    assert "PRODUCT_OWNER_APPROVED" in approval_handler
    assert "PRODUCT_OWNER_REVOKED" in approval_handler
