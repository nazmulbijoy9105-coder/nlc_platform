"""Structured legal authority and information-only input contracts for NLC's 85 rules.

This module does not turn candidate citations into verified law, does not infer
legal effective dates, and never treats an absent attachment as non-compliance.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal
from typing import Any, Literal

from canonical_architecture.applicability_model import APPLICABILITY_REGISTRY
from canonical_architecture.evidence_model import EVIDENCE_REGISTRY
from canonical_architecture.statutory_rules import STATUTORY_RULE_REGISTRY
from canonical_architecture.legal_source_catalogue import source_records_for_law

EXPECTED_RULE_COUNT = 85
METADATA_SCHEMA_VERSION = "1.1.0"
METADATA_SPECIFICATION = "docs/legal/85_RULE_INFORMATION_INPUT_METADATA_SPEC.md"

SourceStatus = Literal["UNVERIFIED_CANDIDATE", "VERIFIED_PRIMARY_SOURCE", "CONFLICTED", "MISSING"]
InputKind = Literal["FACT", "PROVENANCE_REFERENCE", "EVIDENCE_STATUS"]
InputValueType = Literal["BOOLEAN", "DATE", "INTEGER", "DECIMAL", "STRING", "ENUM"]
EVIDENCE_STATUS_VALUES = ("PRESENT_REPORTED", "NOT_HELD_REPORTED", "UNKNOWN", "NOT_APPLICABLE")
_PROVENANCE_FIELDS = ("source_type", "source_reference", "source_date", "reported_by", "reported_at", "verification_status", "verified_by", "verified_at")


@dataclass(frozen=True)
class LegalSourceRevision:
    source_id: str
    instrument_title: str
    official_uri: str
    instrument_number: str | None
    enactment_date: date | None
    commencement_date: date | None
    source_notes: str


@dataclass(frozen=True)
class LegalSourceMetadata:
    jurisdiction: str
    instrument_title: str
    candidate_citation: str
    issuing_authority: str | None
    official_source_uri: str | None = None
    supplementary_source_uris: tuple[str, ...] = ()
    source_record_ids: tuple[str, ...] = ()
    source_revisions: tuple[LegalSourceRevision, ...] = ()
    source_capture_status: str = "OFFICIAL_SOURCE_NOT_LOCATED"
    enactment_date: date | None = None
    official_gazette_reference: str | None = None
    publication_date: date | None = None
    commencement_date: date | None = None
    effective_from: date | None = None
    effective_to: date | None = None
    source_text_sha256: str | None = None
    source_status: SourceStatus = "UNVERIFIED_CANDIDATE"
    source_notes: str = "Candidate citation only; primary source and temporal effect not authenticated."


@dataclass(frozen=True)
class InformationInput:
    key: str
    label: str
    kind: InputKind
    value_type: InputValueType
    required_for_assessment: bool
    collection_prompt: str
    validation_contract: str
    allowed_values: tuple[str, ...] = ()
    conditional_required_if: str | None = None
    temporal_basis: str = "ASSESSMENT_DATE_UNLESS_RULE_EVENT_DATE_IS_CAPTURED"
    provenance_required: bool = False
    provenance_fields: tuple[str, ...] = ()
    source_mapping_status: str = "RULE_SPECIFIC_MAPPING_PENDING_SOURCE_VALIDATION"
    file_upload_required: bool = False


@dataclass(frozen=True)
class RuleLegalMetadata:
    schema_version: str
    rule_id: str
    legal_domain: str
    legal_requirement: str
    legal_source: LegalSourceMetadata
    applicability_company_classes: tuple[str, ...]
    applicability_conditions: tuple[str, ...]
    exception_conditions: tuple[str, ...]
    applicability_mapping_status: str
    information_inputs: tuple[InformationInput, ...]
    legacy_evidence_categories: tuple[str, ...]
    legacy_generic_evidence_status: str
    information_contract_status: str
    evaluator_mapping_status: str
    legal_validation_status: str
    scoring_release_eligible: bool
    file_upload_required: bool = False


# Rule-specific fact contracts fill the 44 gaps in the existing 41-entry
# applicability registry. These are information to collect, not legal conclusions.
# Data types are deliberately conservative; exact legal semantics remain separately gated.
RULE_SPECIFIC_FACTS: dict[str, tuple[tuple[str, str, str], ...]] = {
    "INC-005": (("has_foreign_shareholder", "Foreign shareholder exists", "BOOLEAN"), ("subscription_or_allotment_date", "Subscription or allotment date", "DATE"), ("remittance_amount", "Remittance amount", "DECIMAL"), ("remittance_currency", "Remittance currency", "STRING"), ("ad_bank_reference", "AD bank reference", "STRING"), ("permitted_fc_account_status", "Permitted foreign-currency account status", "STRING"), ("applicable_bb_circular_reference", "Applicable Bangladesh Bank circular reference", "STRING")),
    "INC-006": (("has_foreign_shareholder", "Foreign shareholder exists", "BOOLEAN"), ("bida_registered", "BIDA registration status", "BOOLEAN"), ("applicant_category", "Applicant category", "STRING"), ("initial_establishment_remittance_usd", "Initial establishment remittance in USD", "DECIMAL"), ("remittance_date", "Remittance date", "DATE"), ("bida_guideline_version", "BIDA guideline version/reference", "STRING")),
    "AUD-001": (("incorporation_date", "Incorporation/registration date", "DATE"), ("first_auditor_board_appointment_date", "First auditor Board appointment date", "DATE"), ("first_auditor_identity", "First auditor identity", "STRING")),
    "AUD-002": (("agm_date", "AGM date", "DATE"), ("financial_year_end", "Financial year end", "DATE"), ("accounts_prepared_date", "Accounts preparation date", "DATE"), ("accounts_laid_before_agm", "Accounts laid before AGM", "BOOLEAN")),
    "AUD-003": (("agm_date", "AGM date", "DATE"), ("audit_completion_date", "Audit completion date", "DATE"), ("auditor_appointment_status", "Auditor appointment status", "STRING"), ("accounts_laid_before_agm", "Accounts laid before AGM", "BOOLEAN")),
    "AUD-004": (("agm_date", "AGM date", "DATE"), ("retiring_auditor_status", "Retiring auditor status", "STRING"), ("auditor_reappointment_date", "Auditor reappointment date", "DATE"), ("replacement_auditor_identity", "Replacement auditor identity", "STRING")),
    "AR-001": (("agm_date", "AGM date", "DATE"), ("annual_return_filed_date", "Annual return filing date", "DATE"), ("registrar_extension_status", "Registrar extension status", "STRING"), ("registrar_extension_date", "Registrar extension date", "DATE")),
    "AR-002": (("outstanding_annual_return_years", "Outstanding annual-return years", "STRING"), ("outstanding_annual_returns_count", "Outstanding annual returns count", "INTEGER"), ("rjsc_notice_status", "RJSC notice status", "STRING")),
    "AR-003": (("outstanding_annual_return_years", "Outstanding annual-return years", "STRING"), ("outstanding_annual_returns_count", "Outstanding annual returns count", "INTEGER"), ("rjsc_section_346_notice_status", "Section 346 notice status", "STRING")),
    "AR-004": (("annual_return_filed_date", "Annual return filing date", "DATE"), ("audited_accounts_attachment_status", "Audited accounts attachment status", "STRING"), ("directors_list_attachment_status", "Directors list attachment status", "STRING"), ("members_list_attachment_status", "Members list attachment status", "STRING"), ("secretary_certificate_status", "Secretary certificate status", "STRING")),
    "SH-001": (("allotment_date", "Share allotment date", "DATE"), ("return_of_allotment_filed_date", "Return of allotment filing date", "DATE"), ("registrar_extension_status", "Registrar extension status", "STRING")),
    "SH-002": (("share_allotment_date", "Share allotment date", "DATE"), ("transfer_registration_date", "Share transfer registration date", "DATE"), ("share_certificate_issue_date", "Share certificate issue date", "DATE"), ("share_certificate_holder_count", "Share certificate holder count", "INTEGER")),
    "SH-003": (("capital_increase_date", "Capital increase date", "DATE"), ("form_iv_filed_date", "Form IV filing date", "DATE"), ("authorised_capital_before", "Authorised capital before change", "DECIMAL"), ("authorised_capital_after", "Authorised capital after change", "DECIMAL")),
    "TR-002": (("transfer_instrument_execution_date", "Transfer instrument execution date", "DATE"), ("instrument_category", "Instrument category", "STRING"), ("stamp_duty_amount", "Stamp duty amount", "DECIMAL"), ("stamp_duty_paid_date", "Stamp duty payment date", "DATE"), ("stamp_exemption_or_adjudication", "Stamp exemption/adjudication status", "STRING")),
    "TR-003": (("articles_version_at_transfer", "Articles version at transfer", "STRING"), ("transfer_class", "Share/debenture transfer class", "STRING"), ("articles_restriction_status", "Articles restriction status", "STRING"), ("company_refusal_status", "Company refusal status", "STRING")),
    "TR-004": (("transfer_instrument_lodged_date", "Transfer instrument lodged date", "DATE"), ("refusal_decision_date", "Refusal decision date", "DATE"), ("transferor_notice_sent_date", "Transferor notice sent date", "DATE"), ("transferee_notice_sent_date", "Transferee notice sent date", "DATE")),
    "TR-005": (("articles_version_at_transfer", "Articles version at transfer", "STRING"), ("transfer_restriction_identified", "Transfer restriction identified", "BOOLEAN"), ("transfer_registration_date", "Transfer registration date", "DATE"), ("restriction_approval_status", "Required approval status", "STRING")),
    "TR-006": (("transfer_event_count", "Transfer event count", "INTEGER"), ("transfer_record_review_flags", "Transfer record review flags", "STRING"), ("articles_version_at_transfer", "Articles version at transfer", "STRING")),
    "CAP-004": (("special_resolution_date", "Special resolution date", "DATE"), ("resolution_copy_filed_date", "Special resolution copy filing date", "DATE"), ("rjsc_filing_reference", "RJSC filing reference", "STRING")),
    "TAX-001": (("taxpayer_legal_name", "Taxpayer legal name", "STRING"), ("tin", "Taxpayer identification number", "STRING"), ("taxpayer_category", "Taxpayer category", "STRING"), ("income_year_end", "Income year end", "DATE"), ("return_filing_due_date", "Return filing due date", "DATE"), ("income_tax_return_filed_date", "Income-tax return filing date", "DATE")),
    "TAX-002": (("taxable_turnover_rolling_12_months_bdt", "Rolling 12-month taxable turnover in BDT", "DECIMAL"), ("taxpayer_activity_category", "Taxpayer activity category", "STRING"), ("mandatory_registration_category", "Mandatory-registration category", "STRING"), ("vat_registration_status", "VAT registration status", "STRING"), ("vat_registration_application_date", "VAT registration application date", "DATE")),
    "ESC-003": (("nlc_risk_score", "NLC risk score", "DECIMAL"), ("nlc_risk_band", "NLC risk band", "STRING"), ("open_high_risk_rule_count", "Open high-risk rule count", "INTEGER"), ("rescue_workflow_status", "Rescue workflow status", "STRING"), ("policy_version", "NLC risk policy version", "STRING")),
    "AUD-005": (("retiring_auditor_status", "Retiring auditor status", "STRING"), ("auditor_reappointment_status", "Auditor reappointment status", "STRING"), ("statutory_exception_status", "Statutory exception status", "STRING"), ("agm_date", "AGM date", "DATE")),
    "BNK-001": (("winding_up_petition_court", "Petition court", "STRING"), ("winding_up_case_number", "Winding-up case number", "STRING"), ("petition_filed_date", "Petition filing date", "DATE"), ("petition_service_date", "Petition service date", "DATE"), ("petition_status", "Petition status", "STRING"), ("appeal_or_stay_status", "Appeal/stay status", "STRING")),
    "BNK-002": (("liquidation_route", "Liquidation route", "STRING"), ("liquidator_identity", "Liquidator identity", "STRING"), ("liquidator_appointment_date", "Liquidator appointment date", "DATE"), ("appointment_authority", "Appointment authority", "STRING"), ("liquidator_current_status", "Liquidator current status", "STRING")),
    "BNK-003": (("winding_up_order_court", "Winding-up order court", "STRING"), ("winding_up_case_number", "Winding-up case number", "STRING"), ("winding_up_order_date", "Winding-up order date", "DATE"), ("appeal_or_stay_status", "Appeal/stay status", "STRING"), ("liquidation_current_status", "Liquidation current status", "STRING")),
    "BSEC-001": (("issuer_listing_status", "Issuer listing status", "STRING"), ("issuer_class", "Issuer class", "STRING"), ("reporting_period_end", "Reporting period end", "DATE"), ("bsec_instrument_reference", "Applicable BSEC instrument reference", "STRING"), ("report_due_date", "Reporting due date", "DATE"), ("report_filed_date", "Report filing date", "DATE")),
    "BSEC-002": (("issuer_listing_status", "Issuer listing status", "STRING"), ("annual_report_date", "Annual report date", "DATE"), ("governance_compliance_certificate_status", "Governance compliance certificate status", "STRING"), ("certifier_professional_category", "Certifier professional category", "STRING"), ("certifier_independent_of_auditor", "Certifier independent of statutory auditor", "BOOLEAN"), ("agm_appointment_date", "AGM appointment date", "DATE")),
    "BSEC-003": (("issuer_listing_status", "Issuer listing status", "STRING"), ("board_size", "Board size", "INTEGER"), ("independent_director_count", "Independent director count", "INTEGER"), ("female_independent_director_count", "Female independent director count", "INTEGER"), ("director_appointment_dates", "Director appointment dates", "STRING"), ("bsec_extension_reference", "BSEC extension reference", "STRING"), ("bsec_extension_end_date", "BSEC extension end date", "DATE")),
    "BSEC-004": (("issuer_listing_status", "Issuer listing status", "STRING"), ("audit_committee_member_count", "Audit committee member count", "INTEGER"), ("audit_committee_independent_member_count", "Independent audit committee member count", "INTEGER"), ("audit_committee_financial_literacy_status", "Financial literacy status", "STRING"), ("audit_committee_meeting_count", "Audit committee meeting count", "INTEGER"), ("audit_committee_quorum_status", "Audit committee quorum status", "STRING")),
    "DIR-005": (("director_identity", "Director identity", "STRING"), ("contract_or_arrangement_identity", "Contract or arrangement identity", "STRING"), ("director_interest_type", "Director interest type", "STRING"), ("interest_disclosure_date", "Interest disclosure date", "DATE"), ("disclosure_to_board_status", "Disclosure to Board status", "STRING")),
    "DIR-006": (("contract_category", "Contract category", "STRING"), ("articles_version", "Applicable Articles version", "STRING"), ("specific_register_duty_reference", "Specific register duty reference", "STRING"), ("register_entry_status", "Register entry status", "STRING")),
    "ESC-004": (("voluntary_winding_up_resolution_date", "Voluntary winding-up resolution date", "DATE"), ("solvency_declaration_status", "Solvency declaration status", "STRING"), ("liquidator_appointment_date", "Liquidator appointment date", "DATE"), ("creditor_process_status", "Creditor process status", "STRING"), ("winding_up_current_status", "Winding-up current status", "STRING")),
    "ESC-005": (("inspector_appointment_authority", "Inspector appointment authority", "STRING"), ("inspector_appointment_date", "Inspector appointment date", "DATE"), ("investigation_scope", "Investigation scope", "STRING"), ("related_entity_investigation_status", "Related-entity investigation status", "STRING"), ("investigation_current_status", "Investigation current status", "STRING")),
    "FX-001": (("foreign_exchange_transaction_type", "Foreign-exchange transaction type", "STRING"), ("transaction_amount", "Transaction amount", "DECIMAL"), ("transaction_currency", "Transaction currency", "STRING"), ("transaction_date", "Transaction date", "DATE"), ("authorised_dealer_reference", "Authorised dealer reference", "STRING"), ("permission_or_reporting_status", "Permission/reporting status", "STRING")),
    "LBR-001": (("establishment_category", "Establishment category", "STRING"), ("rule_354_scope_status", "Labour Rule 354 scope status", "STRING"), ("government_direction_status", "Government direction status", "STRING"), ("dife_licence_status", "DIFE licence status", "STRING"), ("operative_direction_reference", "Operative direction reference", "STRING")),
    "LBR-002": (("verified_licence_issue_date", "Verified licence issue date", "DATE"), ("verified_licence_expiry_date", "Verified licence expiry date", "DATE"), ("contractor_status", "Contractor status", "STRING"), ("licence_renewal_application_date", "Licence renewal application date", "DATE")),
    "LBR-003": (("labour_court_name", "Labour Court name", "STRING"), ("labour_case_number", "Labour Court case number", "STRING"), ("order_date", "Labour Court order date", "DATE"), ("order_service_date", "Order service date", "DATE"), ("appeal_revision_status", "Appeal/revision status", "STRING"), ("stay_status", "Stay status", "STRING")),
    "TAX-003": (("income_year_end", "Income year end", "DATE"), ("taxpayer_category", "Taxpayer category", "STRING"), ("return_filing_due_date", "Return filing due date", "DATE"), ("return_filed_date", "Return filed date", "DATE"), ("holiday_roll_forward_status", "Holiday roll-forward status", "STRING"), ("extension_status", "Extension status", "STRING")),
    "TAX-004": (("income_year_end", "Income year end", "DATE"), ("taxpayer_category", "Taxpayer category", "STRING"), ("taxable_income_bdt", "Taxable income in BDT", "DECIMAL"), ("tax_payable_bdt", "Tax payable in BDT", "DECIMAL"), ("withholding_tax_bdt", "Withholding tax in BDT", "DECIMAL"), ("instalment_schedule", "Instalment schedule", "STRING"), ("instalments_paid_bdt", "Instalments paid in BDT", "DECIMAL")),
    "TL-001": (("business_activity_category", "Business activity category", "STRING"), ("trade_licence_jurisdiction", "Trade licence jurisdiction", "STRING"), ("trade_licence_authority", "Trade licence authority", "STRING"), ("trade_licence_required_status", "Trade licence required status", "STRING"), ("trade_licence_issue_date", "Trade licence issue date", "DATE"), ("trade_licence_reference", "Trade licence reference", "STRING")),
    "TL-002": (("trade_licence_issue_date", "Trade licence issue date", "DATE"), ("trade_licence_expiry_date", "Trade licence expiry date", "DATE"), ("trade_licence_renewal_date", "Trade licence renewal date", "DATE"), ("trade_licence_authority", "Trade licence authority", "STRING")),
    "VAT-002": (("taxpayer_category", "Taxpayer category", "STRING"), ("vat_tax_period_start", "VAT tax period start", "DATE"), ("vat_tax_period_end", "VAT tax period end", "DATE"), ("vat_return_due_date", "VAT return due date", "DATE"), ("vat_return_filed_date", "VAT return filed date", "DATE"), ("holiday_or_extension_status", "Holiday/extension status", "STRING")),
    "VAT-003": (("taxpayer_category", "Taxpayer category", "STRING"), ("annual_return_applicability_basis", "Annual return applicability basis", "STRING"), ("operative_act_rule_sro_reference", "Operative Act/Rule/SRO reference", "STRING"), ("annual_return_due_date", "Annual return due date", "DATE"), ("annual_return_filed_date", "Annual return filed date", "DATE")),
}


def _unique(values: list[str] | tuple[str, ...]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(v.strip() for v in values if isinstance(v, str) and v.strip()))


def _infer_type(key: str) -> InputValueType:
    k = key.lower()
    if k.endswith("_date") or k.endswith("_at") or "date_" in k or k in {"last_agm_date"}:
        return "DATE"
    if any(t in k for t in ("_count", "_number", "_days", "_months", "_years", "member_count", "quorum_required", "board_size")):
        return "INTEGER"
    if any(t in k for t in ("_amount", "_bdt", "_usd", "turnover", "capital", "taxable_income", "tax_payable", "withholding")):
        return "DECIMAL"
    if k.startswith(("is_", "has_")) or k.endswith(("_verified", "_filed", "_held", "_obtained", "_approved", "_registered", "_active", "_paid", "_resolved", "_sent", "_served", "_required")):
        return "BOOLEAN"
    return "STRING"


def _fact_input(key: str, label: str, data_type: InputValueType, rule_id: str, source_status: str) -> InformationInput:
    return InformationInput(
        key=key,
        label=label,
        kind="FACT",
        value_type=data_type,
        required_for_assessment=True,
        collection_prompt=f"Enter {label.lower()} for {rule_id}. Supply the value and relevant event date where applicable; no file upload is required.",
        validation_contract=f"Require a {data_type.lower()} value; reject invalid type, ambiguous dates and contradictory values. Missing values remain UNKNOWN.",
        temporal_basis="EVENT_DATE_WHEN_RELEVANT; OTHERWISE_ASSESSMENT_DATE",
        provenance_required=True,
        provenance_fields=_PROVENANCE_FIELDS,
        source_mapping_status=source_status,
    )


def _evidence_inputs(rule_id: str, categories: tuple[str, ...]) -> list[InformationInput]:
    inputs: list[InformationInput] = []
    for category in categories:
        slug = category.lower()
        base = slug
        inputs.append(InformationInput(
            key=f"{base}_status",
            label=f"{category.replace('_', ' ').title()} status",
            kind="EVIDENCE_STATUS",
            value_type="ENUM",
            required_for_assessment=True,
            collection_prompt=f"Select the information status for {category.replace('_', ' ').lower()} in {rule_id}; enter reference details separately. Do not upload a document.",
            validation_contract="Choose a declared status only. PRESENT_REPORTED or NOT_HELD_REPORTED is an assertion, not independently authenticated proof and not by itself a compliance conclusion.",
            allowed_values=EVIDENCE_STATUS_VALUES,
            provenance_required=True,
            provenance_fields=_PROVENANCE_FIELDS,
            source_mapping_status="STRUCTURED_INFORMATION_REPLACEMENT_FOR_LEGACY_EVIDENCE_CATEGORY",
        ))
        inputs.extend((
            InformationInput(
                key=f"{base}_reference", label=f"{category.replace('_', ' ').title()} reference",
                kind="PROVENANCE_REFERENCE", value_type="STRING", required_for_assessment=False,
                collection_prompt="Enter the filing, register, order, certificate or record reference; no attachment is requested.",
                validation_contract="When the status is PRESENT_REPORTED or NOT_HELD_REPORTED, provide a traceable non-empty reference or an explicit reason why no reference exists.",
                conditional_required_if=f"{base}_status in PRESENT_REPORTED,NOT_HELD_REPORTED",
                provenance_required=False, source_mapping_status="CONDITIONAL_PROVENANCE_FIELD",
            ),
            InformationInput(
                key=f"{base}_date", label=f"{category.replace('_', ' ').title()} event date",
                kind="FACT", value_type="DATE", required_for_assessment=False,
                collection_prompt="Enter the relevant issue, filing, event or verification date.",
                validation_contract="ISO-8601 calendar date; use UNKNOWN rather than inventing a date.",
                conditional_required_if=f"{base}_status in PRESENT_REPORTED,NOT_HELD_REPORTED",
                provenance_required=False, source_mapping_status="CONDITIONAL_PROVENANCE_FIELD",
            ),
            InformationInput(
                key=f"{base}_issuer", label=f"{category.replace('_', ' ').title()} issuing authority",
                kind="FACT", value_type="STRING", required_for_assessment=False,
                collection_prompt="Enter the issuing authority, registry, court, bank or record custodian.",
                validation_contract="Non-empty authority identifier when the status is reported.",
                conditional_required_if=f"{base}_status in PRESENT_REPORTED,NOT_HELD_REPORTED",
                provenance_required=False, source_mapping_status="CONDITIONAL_PROVENANCE_FIELD",
            ),
        ))
    return inputs


def _instrument_title(law: str) -> str:
    known = (
        "Companies Act 1994", "Income Tax Act 2023",
        "Value Added Tax and Supplementary Duty Act 2012",
        "Bangladesh Labour Act 2006", "Bangladesh Labour Rules 2015",
        "Stamp Act 1899", "Foreign Exchange Regulation Act 1947",
        "BSEC Corporate Governance Code 2018",
        "Local Government (City Corporation) Act 2009",
        "Local Government (Paurashava) Act 2009",
        "BIDA Guidelines",
    )
    return next((name for name in known if name.lower() in law.lower()), law.strip() or "UNRESOLVED LEGAL INSTRUMENT")


def build_legal_rule_metadata_registry() -> dict[str, RuleLegalMetadata]:
    result: dict[str, RuleLegalMetadata] = {}
    for rule_id, rule in STATUTORY_RULE_REGISTRY.items():
        applicability = APPLICABILITY_REGISTRY.get(rule_id)
        evidence_mapping = EVIDENCE_REGISTRY.get(rule_id)
        conditions = _unique(list(applicability.conditions)) if applicability else ()
        exceptions = _unique(list(applicability.exceptions)) if applicability else ()
        company_classes = _unique(list(applicability.applies_to)) if applicability else ()

        inputs: list[InformationInput] = []
        seen: set[str] = set()
        for key in _unique(list(conditions) + list(exceptions)):
            if key not in seen:
                inputs.append(_fact_input(key, key.replace("_", " ").capitalize(), _infer_type(key), rule_id, "EXISTING_APPLICABILITY_DECLARATION_PENDING_LEGAL_VALIDATION"))
                seen.add(key)

        for key, label, data_type in RULE_SPECIFIC_FACTS.get(rule_id, ()):
            if key not in seen:
                inputs.append(_fact_input(key, label, data_type, rule_id, "RULE_SPECIFIC_INFORMATION_MAPPING_PENDING_PRIMARY_SOURCE_VALIDATION"))
                seen.add(key)

        primary_categories = _unique(list(evidence_mapping.primary_evidence)) if evidence_mapping else ()
        # Use only specific categories. Generic DOCUMENTARY_EVIDENCE is not a
        # user input and is never turned into a fake fact field.
        legacy_categories = _unique(list(rule.evidence_required) + list(primary_categories))
        specific_categories = tuple(
            category for category in primary_categories
            if category != "DOCUMENTARY_EVIDENCE" and category not in {"UNKNOWN", "UNRESOLVED"}
        )
        for item in _evidence_inputs(rule_id, specific_categories):
            if item.key not in seen:
                inputs.append(item)
                seen.add(item.key)

        for category in _unique(list(rule.evidence_required)):
            if category == "DOCUMENTARY_EVIDENCE" or category in seen or category in primary_categories:
                continue
            for item in _evidence_inputs(rule_id, (category,)):
                if item.key not in seen:
                    inputs.append(item)
                    seen.add(item.key)

        law = str(rule.law).strip()
        provision = str(rule.provision).strip()
        source_records = source_records_for_law(law)
        source_revisions = tuple(
            LegalSourceRevision(
                source_id=record.source_id,
                instrument_title=record.instrument_title,
                official_uri=record.official_uri,
                instrument_number=record.instrument_number,
                enactment_date=date.fromisoformat(record.enactment_date) if record.enactment_date else None,
                commencement_date=date.fromisoformat(record.commencement_date) if record.commencement_date else None,
                source_notes=record.source_notes,
            )
            for record in source_records
        )
        source = LegalSourceMetadata(
            jurisdiction="Bangladesh",
            instrument_title=_instrument_title(law),
            candidate_citation=provision or law,
            issuing_authority=(
                source_records[0].issuing_authority if source_records
                else str(rule.authority).strip() or None
            ),
            official_source_uri=source_records[0].official_uri if source_records else None,
            supplementary_source_uris=tuple(record.official_uri for record in source_records[1:]),
            source_record_ids=tuple(record.source_id for record in source_records),
            source_revisions=source_revisions,
            source_capture_status=(
                "OFFICIAL_PRIMARY_SOURCE_LOCATED_NOT_PROVISION_VERIFIED"
                if source_records else "OFFICIAL_SOURCE_NOT_LOCATED"
            ),
            enactment_date=(
                date.fromisoformat(source_records[0].enactment_date)
                if source_records and source_records[0].enactment_date else None
            ),
            commencement_date=(
                date.fromisoformat(source_records[0].commencement_date)
                if source_records and source_records[0].commencement_date else None
            ),
            source_status="UNVERIFIED_CANDIDATE",
            source_notes=(
                source_records[0].source_notes if source_records
                else "No official primary source URI has yet been captured for this candidate instrument."
            ),
        )
        missing_generic_evidence = any(x == "DOCUMENTARY_EVIDENCE" for x in rule.evidence_required)
        information_status = (
            "STRUCTURED_FIELDS_DEFINED_PENDING_RULE_SEMANTIC_VALIDATION"
            if inputs else "MISSING_INFORMATION_INPUT_CONTRACT"
        )
        result[rule_id] = RuleLegalMetadata(
            schema_version=METADATA_SCHEMA_VERSION,
            rule_id=rule_id,
            legal_domain=str(rule.legal_domain),
            legal_requirement=str(rule.requirement),
            legal_source=source,
            applicability_company_classes=company_classes,
            applicability_conditions=conditions,
            exception_conditions=exceptions,
            applicability_mapping_status=(
                "DECLARED_POLICY_PENDING_LEGAL_VALIDATION" if applicability
                else "RULE_SPECIFIC_SCOPE_INPUTS_DECLARED_PENDING_LEGAL_VALIDATION"
            ),
            information_inputs=tuple(inputs),
            legacy_evidence_categories=legacy_categories,
            legacy_generic_evidence_status=(
                "GENERIC_DOCUMENTARY_EVIDENCE_RETAINED_AS_LEGACY_ONLY_NOT_A_USER_INPUT"
                if missing_generic_evidence else "NO_GENERIC_DOCUMENTARY_EVIDENCE_CATEGORY"
            ),
            information_contract_status=information_status,
            evaluator_mapping_status=(
                "APPLICABILITY_AND_EVIDENCE_DECLARATIONS_PRESENT_EVALUATOR_PARITY_UNVERIFIED"
                if applicability is not None and evidence_mapping is not None
                else "MAPPING_GAP_REQUIRES_EVALUATOR_RECONCILIATION"
            ),
            legal_validation_status="UNVERIFIED_CANDIDATE_REQUIRES_PRIMARY_SOURCE_AND_TEMPORAL_VALIDATION",
            scoring_release_eligible=False,
            file_upload_required=False,
        )

    if len(result) != EXPECTED_RULE_COUNT or set(result) != set(STATUTORY_RULE_REGISTRY):
        raise RuntimeError(f"Expected exactly {EXPECTED_RULE_COUNT} canonical rule metadata records; found {len(result)}")
    if set(RULE_SPECIFIC_FACTS) - set(result):
        raise RuntimeError(f"Rule input mapping contains unknown IDs: {sorted(set(RULE_SPECIFIC_FACTS) - set(result))}")
    return result


LEGAL_RULE_METADATA_REGISTRY = build_legal_rule_metadata_registry()


def _valid_value(item: InformationInput, value: Any) -> bool:
    if item.value_type == "BOOLEAN":
        return isinstance(value, bool)
    if item.value_type == "INTEGER":
        return isinstance(value, int) and not isinstance(value, bool)
    if item.value_type == "DECIMAL":
        if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
            return False
        return Decimal(str(value)).is_finite()
    if item.value_type == "DATE":
        if not isinstance(value, str):
            return False
        try:
            date.fromisoformat(value)
            return True
        except ValueError:
            return False
    if item.value_type == "ENUM":
        return isinstance(value, str) and value in item.allowed_values
    return isinstance(value, str) and bool(value.strip())


def validate_information_submission(rule_id: str, supplied: dict[str, Any]) -> dict[str, Any]:
    """Validate structured information only; attachments are neither read nor required.

    This validates field presence and primitive types. It deliberately does not
    conclude statutory compliance; rule-specific legal evaluation remains separate.
    """
    metadata = LEGAL_RULE_METADATA_REGISTRY[rule_id]
    errors: list[dict[str, str]] = []
    missing: list[str] = []
    missing_provenance: list[str] = []
    unverified_provenance: list[str] = []
    provenance_map = supplied.get("_provenance", {})
    if not isinstance(provenance_map, dict):
        provenance_map = {}
        errors.append({"field": "_provenance", "error": "Expected an object keyed by information field"})
    for item in metadata.information_inputs:
        value = supplied.get(item.key)
        condition_met = False
        if item.conditional_required_if:
            # Evidence provenance fields are conditional on a reported evidence status.
            status_key = item.conditional_required_if.split(" in ", 1)[0]
            allowed = item.conditional_required_if.split(" in ", 1)[1].split(",")
            condition_met = supplied.get(status_key) in allowed
        required = item.required_for_assessment or condition_met
        if value is None or value == "":
            if required:
                missing.append(item.key)
            continue
        if not _valid_value(item, value):
            errors.append({"field": item.key, "error": f"Expected {item.value_type}"})
            continue
        if item.provenance_required:
            provenance = provenance_map.get(item.key, {})
            if not isinstance(provenance, dict):
                provenance = {}
            for provenance_key in ("source_type", "source_reference", "source_date", "reported_by", "reported_at", "verification_status"):
                provenance_value = provenance.get(provenance_key)
                if not isinstance(provenance_value, str) or not provenance_value.strip():
                    missing_provenance.append(f"{item.key}.{provenance_key}")
            verification_status = provenance.get("verification_status")
            if verification_status == "VERIFIED":
                for provenance_key in ("verified_by", "verified_at"):
                    provenance_value = provenance.get(provenance_key)
                    if not isinstance(provenance_value, str) or not provenance_value.strip():
                        missing_provenance.append(f"{item.key}.{provenance_key}")
            elif verification_status == "UNVERIFIED":
                unverified_provenance.append(item.key)
            elif verification_status:
                errors.append({"field": f"{item.key}.verification_status", "error": "Expected VERIFIED or UNVERIFIED"})
    if missing or missing_provenance or unverified_provenance or errors:
        status = "NOT_EVALUATED"
    else:
        status = "INPUTS_PRESENT_PENDING_RULE_VALIDATION"
    return {
        "rule_id": rule_id,
        "status": status,
        "missing_required_inputs": missing,
        "missing_provenance_fields": missing_provenance,
        "unverified_provenance_fields": unverified_provenance,
        "validation_errors": errors,
        "file_upload_required": False,
        "scoring_release_eligible": False,
    }


def serialize_rule_metadata(rule_id: str) -> dict[str, Any]:
    return asdict(LEGAL_RULE_METADATA_REGISTRY[rule_id])
