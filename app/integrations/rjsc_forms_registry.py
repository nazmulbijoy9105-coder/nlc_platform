"""
NLC — RJSC Statutory Forms Registry
Maps internal rules to procedural RJSC form references; this catalogue is not authenticated legal authority.
"""
from dataclasses import dataclass


@dataclass
class RJSCForm:
    form_code: str
    form_name: str
    purpose: str
    related_rules: list[str]
    download_url: str = ""  # Populated dynamically or manually verified

# Candidate procedural mappings only. A reference period is not a due date or legal approval.
RJSC_FORMS_REGISTRY: dict[str, RJSCForm] = {
    "FORM_XII": RJSCForm(
        form_code="FORM_XII",
        form_name="Notice of Change in Directors",
        purpose="Notify appointment/resignation/removal of directors.",
        related_rules=["DIR-001", "DIR-002", "DIR-003"],
        download_url="https://app.roc.gov.bd/Guidlines/Download/Form-XII.doc"
    ),
    "SCHEDULE_X": RJSCForm(
        form_code="SCHEDULE_X",
        form_name="Annual Return (Schedule X)",
        purpose="Candidate reference: annual return under Section 36; the 21-day period requires authenticated source and a verified AGM trigger before scheduling.",
        related_rules=["AR-001", "AR-002"],
        download_url="https://app.roc.gov.bd/Guidlines/Download/Form-X.pdf"
    ),
    "FORM_VI": RJSCForm(
        form_code="FORM_VI",
        form_name="Notice of Change of Registered Office",
        purpose="Candidate procedural reference for notifying a change of registered office address; verify the operative filing period and trigger before scheduling.",
        related_rules=["OFF-001"],
        download_url="https://app.roc.gov.bd/Guidlines/Download/Form-VI.doc"
    ),
    "FORM_IX": RJSCForm(
        form_code="FORM_IX",
        form_name="Consent of Director to Act",
        purpose="Form IX procedural cross-reference to Section 92 only; operative statutory duty and filing period unresolved. Do not calculate a deadline or determine breach pending authenticated source reconciliation.",
        related_rules=["DIR-007"],
        download_url=""
    ),
    "FORM_23B": RJSCForm(
        form_code="FORM_23B",
        form_name="Auditor Notice of Appointment",
        purpose="Candidate reference to the auditor notice duty under Section 210(2); verify the duty-holder, receipt trigger and operative period before scheduling.",
        related_rules=[],
        download_url=""
    ),
    "FORM_VIII": RJSCForm(
        form_code="FORM_VIII",
        form_name="Special or Extraordinary Resolution",
        purpose="Candidate reference for filing a special or extraordinary resolution under Section 88(1); verify the operative period and resolution date before scheduling.",
        related_rules=["CAP-004", "STR-001", "STR-002", "STR-003"],
        download_url=""
    ),
    "FORM_XV": RJSCForm(
        form_code="FORM_XV",
        form_name="Return of Allotment",
        purpose="Candidate reference for a return of allotment under Section 151; verify the operative period and verified allotment trigger before scheduling.",
        related_rules=["SH-001"],
        download_url=""
    ),
    "FORM_XVIII": RJSCForm(
        form_code="FORM_XVIII",
        form_name="Particulars of a Charge",
        purpose="Candidate reference for charge registration under Section 159; verify registrability, creation date and operative period before scheduling.",
        related_rules=["CAP-002"],
        download_url=""
    ),
    "FORM_XIX": RJSCForm(
        form_code="FORM_XIX",
        form_name="Particulars of Modification of Mortgage or Charge",
        purpose="Candidate reference for charge modification under Section 167(3); verify the operative period and modification event before scheduling.",
        related_rules=["CHG-002"],
        download_url=""
    ),
    "FORM_XXVIII": RJSCForm(
        form_code="FORM_XXVIII",
        form_name="Memorandum of Satisfaction of Mortgage or Charge",
        purpose="Candidate reference for charge satisfaction under Section 172; verify the operative period, satisfaction date and current RJSC procedure before scheduling.",
        related_rules=["CHG-001"],
        download_url=""
    )
}

def get_form_for_rule(rule_id: str) -> RJSCForm | None:
    """Find the official RJSC form required to resolve a specific compliance flag."""
    for form in RJSC_FORMS_REGISTRY.values():
        if rule_id in form.related_rules:
            return form
    return None
