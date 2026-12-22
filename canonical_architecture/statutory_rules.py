"""
NLC Layer 2: Statutory Rule Registry - WHAT Bangladesh law requires.
Every provision is RECONCILE (unverified) until checked against the legal
source. Do not treat any section number here as frozen.
NLC - Legal Compliance & Rescue Platform
Layer 2: Statutory Rule Registry
Populated with canonical legal data from seed corpus.
"""
import re
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, Mapping, Optional, Tuple


class RuleState(str, Enum):
    COMPLIANT = "COMPLIANT"
    NON_COMPLIANT = "NON_COMPLIANT"
    VERIFIED_ABSENT = "VERIFIED_ABSENT"  # confirmed absence via verified external source
    UNKNOWN = "UNKNOWN"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    DISPUTED = "DISPUTED"
    REQUIRES_LAWYER_JUDGMENT = "REQUIRES_LAWYER_JUDGMENT"
    CONDITIONAL = "CONDITIONAL"      # defined; no evaluator emits it yet
    CONTRADICTORY = "CONTRADICTORY"


class ProvisionStatus(str, Enum):
    RECONCILE = "RECONCILE"
    VERIFIED = "VERIFIED"


class Severity(str, Enum):
    BLACK = "BLACK"
    NOT_EVALUATED = "NOT_EVALUATED"   # legacy override band; override scoring NOT implemented here
    RED = "RED"
    YELLOW = "YELLOW"


_BASE_STATES = (RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT)
_COMMON_INVARIANTS = ("R-001", "R-002", "R-003", "R-005", "R-007", "R-008",
                      "R-009", "R-010", "R-012", "R-014", "R-018", "R-019")


@dataclass(frozen=True)
class StatutoryRule:
    rule_id: str
    legal_domain: str
    law: str
    requirement: str
    provision: str
    provision_status: ProvisionStatus
    authority: str
    evidence_required: Tuple[str, ...]
    severity: Severity
    score_impact: int
    applies_if: Optional[str] = None      # one required Boolean fact (legacy-compatible)
    exceptions: Tuple[str, ...] = ()      # company facts that, if True, make it NOT_APPLICABLE
    applies_if_all: Tuple[str, ...] = ()  # all named Boolean facts must be True
    applies_if_lt: Tuple[Tuple[str, float], ...] = ()  # numeric facts must be below thresholds
    applicability_unresolved: bool = False  # descriptive scope not yet executable
    applicability_notes: str = ""

    @property
    def evaluation_states(self) -> Tuple[RuleState, ...]:
        if (self.applies_if or self.applies_if_all or self.applies_if_lt
                or self.applicability_unresolved or self.exceptions):
            return _BASE_STATES + (RuleState.NOT_APPLICABLE,)
        return _BASE_STATES

    @property
    def invariants(self) -> Tuple[str, ...]:
        extra = ("R-004",) if self.exceptions else ()
        return tuple(sorted(set(_COMMON_INVARIANTS + extra)))


_RULES = (
    StatutoryRule(
        "INC-001", "Corporate", "Section 23, Companies Act 1994 (Bangladesh)",
        "MoA/AoA registration is governed by section 23. Non-production in NLC records is not proof of non-registration or invalidity; verify the RJSC registration record, certified copies, incorporation date and amendments.", "UNVERIFIED CANDIDATE — Section 23, Companies Act 1994 (Bangladesh)",
        ProvisionStatus.RECONCILE, "RJSC", ("MOA_FILED", "AOA_FILED"),
        Severity.NOT_EVALUATED, 0),
    StatutoryRule(
        "AR-001", "Corporate", "Section 36 (Schedule X), Companies Act 1994 (Bangladesh)",
        "Section 36 establishes the 18-month first-list and annual-list cadence and Schedule X content. The 21-day filing period is RJSC procedure, not text in s.36. Every violation record must identify deadline_basis=RJSC_PROCEDURE; do not attribute the 21-day period to the Act.", "UNVERIFIED CANDIDATE — Section 36 (Schedule X), Companies Act 1994 (Bangladesh)",
        ProvisionStatus.RECONCILE, "RJSC",
        ("MEMBER_SHARE_DATA", "AGM_INFORMATION", "FILING_EVIDENCE"),
        Severity.NOT_EVALUATED, 0, exceptions=("DORMANT_STRIKE_OFF",)),
    StatutoryRule(
        "TAX-001", "Tax", "Income Tax Act 2023, sections 166, 261 and 264; company-specific duty and evidence require verification",
        "Review prompt only: verify legal entity and taxpayer identity, return-filing duty under section 166, registration under section 261 and any proof-of-return requirement under section 264. A profile boolean is not authenticated evidence of a breach.",
        "UNVERIFIED CANDIDATE — Income Tax Act 2023, sections 166, 261 and 264; company-specific duty and evidence require verification",
        ProvisionStatus.RECONCILE, "NBR", ("TIN_CERTIFICATE",),
        Severity.NOT_EVALUATED, 0),
    StatutoryRule(
        "LBR-001", "Labour",
        "Bangladesh Labour Act 2006, section 326(1)(b), as amended by Act No. 43 of 2026; Bangladesh Labour Rules 2015, rules 354-355",
        "Review prompt only: verify the actual establishment category, Rule 354 scope, any operative Government direction, authentic DIFE licence status and the unresolved renewal-term interaction between amended section 326 and rule 355. Manufacturing status alone is not the licensing predicate.",
        "UNVERIFIED CANDIDATE — establishment/factory licence applicability and status require source evidence and counsel review",
        ProvisionStatus.RECONCILE, "LABOUR_DEPT",
        ("ESTABLISHMENT_CATEGORY", "GOVERNMENT_DIRECTION", "DIFE_LICENCE_COPY"),
        Severity.NOT_EVALUATED, 0,
        applies_if="LABOUR_LICENSE_SCOPE_VERIFIED",
        exceptions=("VERIFIED_NON_APPLICABLE_ESTABLISHMENT_CATEGORY", "VERIFIED_NO_APPLICABLE_DIRECTION")),
    StatutoryRule(
        "TL-001", "Local Authority", "Local Government (City Corporation) Act 2009 / Local Government (Paurashava) Act 2009",
        "Trade License not obtained from City Corporation/Municipality.", "UNVERIFIED CANDIDATE — Local Government (City Corporation) Act 2009 / Local Government (Paurashava) Act 2009",
        ProvisionStatus.RECONCILE, "CITY_CORPORATION", ("TRADE_LICENSE",),
        Severity.NOT_EVALUATED, 0),
    StatutoryRule(
        "DIR-005", "Corporate", "Companies Act 1994, Section 130(1) director-interest disclosure; event-specific applicability review required",
        "Review prompt only: Section 130 concerns disclosure of a director's interest in a company contract or arrangement; it does not by itself establish this generic register obligation. Verify the actual duty, Articles and documentary evidence.",
        "UNVERIFIED CANDIDATE — Companies Act 1994, Section 130(1) director-interest disclosure; event-specific applicability review required", ProvisionStatus.RECONCILE, "INTERNAL",
        ("REGISTER_DIR_005",), Severity.NOT_EVALUATED, 0),
    StatutoryRule(
        "DIR-006", "Corporate", "Companies Act 1994, Sections 130(1) and 130(3); separate register only for covered contracts/arrangements",
        "Review prompt only: no universal register-of-contracts duty has been established for this generic rule. Verify the exact statutory provision, company Articles, contract category and evidence.",
        "UNVERIFIED CANDIDATE — Companies Act 1994, Sections 130(1) and 130(3); separate register only for covered contracts/arrangements", ProvisionStatus.RECONCILE, "INTERNAL",
        ("REGISTER_DIR_006",), Severity.NOT_EVALUATED, 0),
)

STATUTORY_RULE_REGISTRY: Dict[str, StatutoryRule] = {r.rule_id: r for r in _RULES}
if len(STATUTORY_RULE_REGISTRY) != len(_RULES):
    raise RuntimeError("duplicate rule_id in statutory rule registry")


def evaluate_applicability(rule: StatutoryRule, facts: Mapping[str, Any]) -> Optional[RuleState]:
    """Return UNKNOWN/NOT_APPLICABLE when scope cannot be established; None means applicable.

    Applicability is declarative: free-text expressions are never evaluated.
    For conjunctions, a known-false predicate establishes NOT_APPLICABLE even if
    another predicate is missing; otherwise any missing/invalid required fact is UNKNOWN.
    """
    if rule.applicability_unresolved:
        return RuleState.UNKNOWN

    missing_exceptions = []
    for exception in rule.exceptions:
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", exception):
            return RuleState.UNKNOWN
        candidate_keys: Tuple[str, ...] = (exception, exception.lower())
        if exception == "DORMANT_STRIKE_OFF":
            candidate_keys += ("is_dormant",)
        present_key = next((key for key in candidate_keys if key in facts), None)
        if present_key is None or not isinstance(facts[present_key], bool):
            missing_exceptions.append(exception)
        elif facts[present_key] is True:
            return RuleState.NOT_APPLICABLE

    missing = list(missing_exceptions)
    false_conditions = []
    required = ((rule.applies_if,) if rule.applies_if else ()) + rule.applies_if_all
    for fact_key in required:
        value = facts.get(fact_key)
        if not isinstance(value, bool):
            missing.append(fact_key)
        elif value is False:
            false_conditions.append(fact_key)

    for fact_key, threshold in rule.applies_if_lt:
        value = facts.get(fact_key)
        if value is None or isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
            missing.append(fact_key)
            continue
        numeric_value = Decimal(str(value))
        numeric_threshold = Decimal(str(threshold))
        if not numeric_value.is_finite():
            missing.append(fact_key)
        elif numeric_value >= numeric_threshold:
            false_conditions.append(f"{fact_key} < {threshold:g}")

    if false_conditions:
        return RuleState.NOT_APPLICABLE
    if missing:
        return RuleState.UNKNOWN
    return None


def get_rule(rule_id: str) -> Optional[StatutoryRule]:
    """Retrieve a statutory rule by its ID."""
    return STATUTORY_RULE_REGISTRY.get(rule_id)
_LEGACY_RULE_DICTS: Dict[str, Dict[str, Any]] = {
    "INC-001": {
        "rule_id": "INC-001",
        "legal_domain": "Corporate",
        "law": "Section 23, Companies Act 1994 (Bangladesh)",
        "requirement": "MoA/AoA registration is governed by section 23. Non-production in NLC records is not proof of non-registration or invalidity; verify the RJSC registration record, certified copies, incorporation date and amendments.",
        "provision": "UNVERIFIED CANDIDATE — Section 23, Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    
    "INC-003": {
        "rule_id": "INC-003",
        "legal_domain": "Corporate",
        "law": "Sections 90(1) and 90(2), Companies Act 1994 (Bangladesh)",
        "requirement": "Minimum directors: three for a public company and a private subsidiary of a public company under Section 90(1); two for other private companies under Section 90(2). Require verified director count and verified company classification.",
        "provision": "UNVERIFIED CANDIDATE — Sections 90(1) and 90(2), Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "INC-004": {
        "rule_id": "INC-004",
        "legal_domain": "Corporate",
        "law": "Section 56, Companies Act 1994 (Bangladesh) — applicability and consequences require lawyer review",
        "requirement": "DISPUTED. Do not cite s.150, which concerns commencement of business. A paid-up/authorised-capital mismatch is an allotment or authorised-capital issue requiring separate analysis under ss.53 and 56. Keep UNKNOWN and non-scoring pending legal reconciliation.",
        "provision": "UNVERIFIED CANDIDATE — Section 56, Companies Act 1994 (Bangladesh) — applicability and consequences require lawyer review",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "INC-005": {
        "rule_id": "INC-005",
        "legal_domain": "Corporate",
        "law": "GFET-2018 Vol.1, Chapter 9, paragraph 2(A); FE Circular No.10 (21 June 2023); FEID Circular No.01 (27 January 2025) and subsequent applicable circulars",
        "requirement": "No AD-bank encashment-certificate record is present. This is an internal evidence-review signal only; it does not prove a breach. Verify the applicable GFET paragraph, current Bangladesh Bank circulars, foreign-currency-account retention rules and zone-specific exceptions. CONDITIONAL: foreign-shareholder cases only.",
        "provision": "UNVERIFIED CANDIDATE — GFET-2018 Vol.1, Chapter 9, paragraph 2(A); FE Circular No.10 (21 June 2023); FEID Circular No.01 (27 January 2025) and subsequent applicable circulars",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "has_foreign_shareholder",
        "exceptions": [],
        "evidence_required": [
            "INC-005:SUBSCRIPTION_OR_ALLOTMENT_RECORD",
            "INC-005:AD_BANK_ENCASHMENT_CERTIFICATE_OR_PERMITTED_FC_ACCOUNT_EVIDENCE",
            "INC-005:REMITTANCE_IDENTITY_AND_BANK_PROVENANCE",
            "INC-005:CURRENT_BANGLADESH_BANK_CIRCULAR_VERSION",
        ],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "INC-006": {
        "rule_id": "INC-006",
        "legal_domain": "Corporate",
        "law": "BIDA Guidelines for permission to establish foreign commercial offices and issue work permits in Bangladesh (2023); exact operative clause/version and current amendments require verification",
        "requirement": "OUT_OF_SCOPE. The 2023 BIDA Procedure is an administrative guideline, not a rule or regulation. Invest Bangladesh Act 2026 repeal and savings provisions create an unresolved continuity question. The BIDA URL capture failed; do not substitute another source or infer an operative obligation.",
        "provision": "UNVERIFIED CANDIDATE — BIDA Guidelines for permission to establish foreign commercial offices and issue work permits in Bangladesh (2023); exact operative clause/version and current amendments require verification",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "applicability_all": ["has_foreign_shareholder", "bida_registered"],
        "applicability_lt": {"remittance_amount_usd": 50000},
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "AUD-001": {
        "rule_id": "AUD-001",
        "legal_domain": "Corporate",
        "law": "Section 210(6), Companies Act 1994 (Bangladesh)",
        "requirement": "Company-attributable duty under s.210(6): the Board must appoint the first auditor within one calendar month from the date of registration. Use registration date as the sole anchor and calendar-month arithmetic. Do not assess the auditor's separate s.210(2) duty to notify the Registrar within 30 days after receiving appointment information as a company breach.",
        "provision": "UNVERIFIED CANDIDATE — Section 210(6), Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "AUD-002": {
        "rule_id": "AUD-002",
        "legal_domain": "Corporate",
        "law": "Section 183, Companies Act 1994 (Bangladesh)",
        "requirement": "Audit/accounts not ready for presentation at the AGM. Section 183 governs the balance sheet and profit-and-loss or income-and-expenditure account to be laid before the AGM. Do not describe this fact alone as automatically invalidating every resolution.",
        "provision": "UNVERIFIED CANDIDATE — Section 183, Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "AUD-003": {
        "rule_id": "AUD-003",
        "legal_domain": "Corporate",
        "law": "Sections 183 and 210, Companies Act 1994 (Bangladesh)",
        "requirement": "AGM recorded without completed audit. This requires review of the actual accounts, auditor appointment and applicable exceptions. It is not automatically a statutory BLACK classification or a finding of fraud.",
        "provision": "UNVERIFIED CANDIDATE — Sections 183 and 210, Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "AUD-004": {
        "rule_id": "AUD-004",
        "legal_domain": "Corporate",
        "law": "Section 210(3), Companies Act 1994 (Bangladesh)",
        "requirement": "Auditor reappointment or appointment at the AGM must be assessed under Section 210(3), using verified AGM minutes and appointment records.",
        "provision": "UNVERIFIED CANDIDATE — Section 210(3), Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "AGM-001": {
        "rule_id": "AGM-001",
        "legal_domain": "Corporate",
        "law": "Section 81(1), Companies Act 1994 (Bangladesh)",
        "requirement": "First AGM within 18 calendar months after registration. Also assess the separate calendar-year limb, the first-AGM proviso, any Registrar extension, and any court-ordered AGM under s.81(2). The court-ordered date restarts the subsequent 15-month interval. Do not collapse these into one 15-month test.",
        "provision": "UNVERIFIED CANDIDATE — Section 81(1), Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "AGM-002": {
        "rule_id": "AGM-002",
        "legal_domain": "Corporate",
        "law": "Section 81(1), Companies Act 1994 (Bangladesh)",
        "requirement": "Model two independent recurring duties: hold an AGM in each calendar year and keep the interval between AGMs at no more than 15 months. Apply the first-AGM proviso, any verified Registrar extension (90 days / 31 December as applicable), and court-ordered AGM under s.81(2), whose date restarts the 15-month clock.",
        "provision": "UNVERIFIED CANDIDATE — Section 81(1), Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "AGM-003": {
        "rule_id": "AGM-003",
        "legal_domain": "Corporate",
        "law": "Section 85(1)(a), Companies Act 1994 (Bangladesh)",
        "requirement": "21 days' notice is subject to shorter-notice consent by all members entitled to attend and vote. Record 'clear days' as the selected counting convention, not statutory wording. Accidental omission of notice does not invalidate the meeting under the s.85(1)(খ) proviso.",
        "provision": "UNVERIFIED CANDIDATE — Section 85(1)(a), Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "AGM-004": {
        "rule_id": "AGM-004",
        "legal_domain": "Corporate",
        "law": "Section 85(1)(a), Companies Act 1994 (Bangladesh)",
        "requirement": "Review the 21-day notice period, shorter-notice consent by all members entitled to attend and vote, and accidental omission. Record 'clear days' as a counting convention, not statutory wording. An accidental omission does not invalidate the meeting under the s.85(1)(খ) proviso.",
        "provision": "UNVERIFIED CANDIDATE — Section 85(1)(a), Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "AGM-005": {
        "rule_id": "AGM-005",
        "legal_domain": "Corporate",
        "law": "Section 85(1)(গ), Companies Act 1994 (Bangladesh), read with the Articles",
        "requirement": "AGM held but the applicable quorum was not met. Under the default in Section 85(2)(b), a private company with not more than seven members requires one member present; a private company with more than seven members requires two; other companies require five members personally present. The Articles may provide otherwise and must be checked before a final determination.",
        "provision": "UNVERIFIED CANDIDATE — Section 85(1)(গ), Companies Act 1994 (Bangladesh), read with the Articles",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "AGM-006": {
        "rule_id": "AGM-006",
        "legal_domain": "Corporate",
        "law": "Section 89(1), Companies Act 1994 (Bangladesh)",
        "requirement": "Review prompt only. Section 89(1) concerns minutes; s.89(5)'s 14-day member-copy and 7-day response duties are company-to-member duties, not Registrar filing obligations. Keep this rule non-filing and non-scoring.",
        "provision": "UNVERIFIED CANDIDATE — Section 89(1), Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "AR-001": {
        "rule_id": "AR-001",
        "legal_domain": "Corporate",
        "law": "Section 36 (Schedule X), Companies Act 1994 (Bangladesh)",
        "requirement": "Schedule X (Annual Return) not filed within 21 days of AGM. Section 36 requires the annual summary of share capital and list of members/directors within 21 days. Every officer in default is personally liable to fine for each day of continuing default.",
        "provision": "UNVERIFIED CANDIDATE — Section 36 (Schedule X), Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "AR-002": {
        "rule_id": "AR-002",
        "legal_domain": "Corporate",
        "law": "Section 36 and Schedule X (annual-return duty); Section 346 governs a separate Registrar strike-off procedure.",
        "requirement": "Two or more reported outstanding annual returns are an internal review signal only. Backlog alone does not establish Registrar strike-off, dissolution, director liability or mandatory rescue.",
        "provision": "UNVERIFIED CANDIDATE — Section 36 and Schedule X (annual-return duty); Section 346 governs a separate Registrar strike-off procedure.",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "AR-003": {
        "rule_id": "AR-003",
        "legal_domain": "Corporate",
        "law": "Section 36 and Schedule X (annual-return duty); Section 346 requires separate Registrar grounds and statutory notice steps.",
        "requirement": "Three or more reported outstanding annual returns remain an internal review signal only. A backlog does not prove that RJSC has commenced Section 346 proceedings, that the company is dissolved, or that directors have incurred a separate penalty.",
        "provision": "UNVERIFIED CANDIDATE — Section 36 and Schedule X (annual-return duty); Section 346 requires separate Registrar grounds and statutory notice steps.",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "AR-004": {
        "rule_id": "AR-004",
        "legal_domain": "Corporate",
        "law": "Section 36, Schedule X, Companies Act 1994 (Bangladesh)",
        "requirement": "Annual Return filed but missing required attachments: audited financial statements, directors list, members list, or secretary's certificate. Incomplete filing does not satisfy Section 36; company remains in default.",
        "provision": "UNVERIFIED CANDIDATE — Section 36, Schedule X, Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "DIR-001": {
        "rule_id": "DIR-001",
        "legal_domain": "Corporate",
        "law": "Section 115(2), Companies Act 1994 (Bangladesh)",
        "requirement": "Director appointment particulars not filed via Form XII within 14 days under Section 115. Filing default must be distinguished from whether the appointment itself is valid.",
        "provision": "UNVERIFIED CANDIDATE — Section 115(2), Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["appointment_or_change_board_resolution", "effective_appointment_date", "director_particulars_and_identity", "Form_XII_submitted_copy", "RJSC_filing_ack_or_certified_extract", "filing_timestamp_and_deadline_calculation", "company_director_register_entry"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "DIR-002": {
        "rule_id": "DIR-002",
        "legal_domain": "Corporate",
        "law": "Section 115(2), Companies Act 1994 (Bangladesh)",
        "requirement": "Director cessation particulars not filed via Form XII within 14 days under Section 115. Filing default must be distinguished from the effective date and legal consequences of resignation, removal or death.",
        "provision": "UNVERIFIED CANDIDATE — Section 115(2), Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["resignation_or_removal_or_death_primary_record", "effective_cessation_date", "board_or_member_resolution_if_applicable", "director_register_before_and_after", "Form_XII_copy", "RJSC_filing_ack_or_certified_extract", "filing_timestamp"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "DIR-003": {
        "rule_id": "DIR-003",
        "legal_domain": "Corporate",
        "law": "Section 115(2), Companies Act 1994 (Bangladesh); 365-day threshold is NLC policy only",
        "requirement": "A delay exceeding 365 days is an NLC internal escalation threshold only. The underlying Form XII particulars filing duty is under section 115(2) (14 days); do not infer a separate continuing offence, daily penalty, personal liability or invalid board resolutions without a distinct provision and case-specific evidence.",
        "provision": "UNVERIFIED CANDIDATE — Section 115(2), Companies Act 1994 (Bangladesh); 365-day threshold is NLC policy only",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["underlying_appointment_or_change_event", "verified_14_day_deadline", "RJSC_filing_status_and_receipt", "as_of_date", "policy_version_and_policy_owner_approval"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "DIR-004": {
        "rule_id": "DIR-004",
        "legal_domain": "Corporate",
        "law": "Section 115, Companies Act 1994 (Bangladesh)",
        "requirement": "Late or missing Form XII cessation particulars require case-specific review of statutory filing default, actual cessation date and third-party reliance. Non-filing alone does not automatically establish continuing director liability.",
        "provision": "UNVERIFIED CANDIDATE — Section 115, Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["cessation_instrument_or_death_record", "effective_cessation_date", "Articles_and_appointment_terms", "board_or_member_minutes", "director_register", "Form_XII_and_RJSC_filing_record", "third_party_transaction_and_reliance_evidence", "counsel_opinion"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "SH-001": {
        "rule_id": "SH-001",
        "legal_domain": "Corporate",
        "law": "Section 151, Companies Act 1994 (Bangladesh)",
        "requirement": "Section 151 requires a company having share capital to file the return of allotment and prescribed supporting documents within 60 days after allotment, subject to any Registrar extension granted under the section.",
        "provision": "UNVERIFIED CANDIDATE — Section 151, Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["allotment_resolution_and_date", "allottee_identity_and_address", "share_class_number_and_nominal_value", "paid_and_unpaid_amounts", "Form_XV_return_and_attachments", "RJSC_receipt_and_filing_date"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "SH-002": {
        "rule_id": "SH-002",
        "legal_domain": "Corporate",
        "law": "Section 158(1), Companies Act 1994 (Bangladesh)",
        "requirement": "Section 158(1) requires certificates to be prepared and kept ready for delivery within 90 days after allotment or registration of transfer, unless the share issue terms provide otherwise. This evaluator is a non-scoring review prompt; a missing certificate_issued field does not itself establish breach of the readiness duty.",
        "requirement": "Section 158(1) requires delivery of share certificates within 90 days after allotment or registration of transfer, unless the conditions of issue provide otherwise. Model that proviso as an exception. This is a company-to-member duty, not an RJSC filing duty; keep non-filing and non-scoring.",
        "provision": "UNVERIFIED CANDIDATE — Section 158(1), Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["allotment_event_and_date", "registered_transfer_event_and_registration_date", "share_class_and_certificate_number", "certificate_creation_and_ready_for_delivery_date", "delivery_or_tender_evidence", "share_issue_terms"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "SH-003": {
        "rule_id": "SH-003",
        "legal_domain": "Corporate",
        "law": "Section 56, Companies Act 1994 (Bangladesh)",
        "requirement": "RJSC guidance identifies Form IV notice of increase of share capital under Section 56 as due within 15 days; confirm the exact statutory trigger, company scope and current form before assessing a default.",
        "provision": "UNVERIFIED CANDIDATE — Section 56, Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["registered_share_capital_before_and_after", "Articles_authority", "resolution_and_certified_minutes", "effective_increase_date", "Form_IV_or_prescribed_notice", "RJSC_receipt_and_filing_date"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "TR-001": {
        "rule_id": "TR-001",
        "legal_domain": "Corporate",
        "law": "Section 38(3), Companies Act 1994 (Bangladesh)",
        "requirement": "Section 38(3) requires a proper transfer instrument duly stamped and executed by transferor and transferee, together with the relevant share/debenture certificate, subject to the statutory lost-instrument/indemnity exception. A missing upload is not proof of absence or automatic invalidity.",
        "provision": "UNVERIFIED CANDIDATE — Section 38(3), Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "TR-002": {
        "rule_id": "TR-002",
        "legal_domain": "Corporate",
        "law": "Stamp Act 1899, current Schedule I and applicable amendments",
        "requirement": "OUT_OF_SCOPE for NLC's RJSC assessment. Historical Stamp Act Article 62(a) was renumbered as Article 61(a) by the Finance Act 2022; the stated 1.5% rate requires interval-specific source verification. If displayed for historical context, show both intervals split at 1 July 2022. Never score or release this rule.",
        "provision": "UNVERIFIED CANDIDATE — Stamp Act 1899, current Schedule I and applicable amendments",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "TR-003": {
        "rule_id": "TR-003",
        "legal_domain": "Corporate",
        "law": "Section 38(7), Companies Act 1994 (Bangladesh), and the company’s Articles",
        "requirement": "Section 38(7) preserves the company's power under its Articles to refuse registration. Board approval is not a universal statutory requirement; verify the operative Articles, transfer class, notices, refusal and remedies. Do not declare the transfer void or title absent automatically.",
        "provision": "UNVERIFIED CANDIDATE — Section 38(7), Companies Act 1994 (Bangladesh), and the company’s Articles",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "TR-004": {
        "rule_id": "TR-004",
        "legal_domain": "Corporate",
        "law": "Section 38(4), Companies Act 1994 (Bangladesh)",
        "requirement": "Section 38(4) concerns notice of refusal: where the company refuses registration, it must notify both transferor and transferee within 30 days after the instrument is lodged. This rule does not create a universal two-month register-update deadline; verify the actual refusal and dispatch evidence.",
        "provision": "UNVERIFIED CANDIDATE — Section 38(4), Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "TR-005": {
        "rule_id": "TR-005",
        "legal_domain": "Corporate",
        "law": "Section 38(7), Companies Act 1994 (Bangladesh), and the company’s Articles",
        "requirement": "Reported registration despite an Articles restriction requires case-specific review under section 38(7), the Articles, notices, registration record and remedies. The section preserves a power to refuse registration; it does not automatically make every restricted transfer void ab initio.",
        "provision": "UNVERIFIED CANDIDATE — Section 38(7), Companies Act 1994 (Bangladesh), and the company’s Articles",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "TR-006": {
        "rule_id": "TR-006",
        "legal_domain": "Corporate",
        "law": "Sections 34 and 38, Companies Act 1994 (Bangladesh), and applicable Articles",
        "requirement": "Two or more transfer-record review signals require document and Articles reconciliation. The composite is an internal review prompt, not a statutory breach, invalidity or title finding.",
        "provision": "UNVERIFIED CANDIDATE — Sections 34 and 38, Companies Act 1994 (Bangladesh), and applicable Articles",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "REG-001": {
        "rule_id": "REG-001",
        "legal_domain": "Corporate",
        "law": "Companies Act 1994 (Bangladesh) and applicable Articles; individual register duties require their own statutory mapping",
        "requirement": "Non-core statutory register inventory is incomplete. The Form XII return/notification to RJSC under Section 115(2) is evaluated separately by DIR-001; that filing status does not establish maintenance of the internal directors' register required by Section 115(1), nor does this aggregate inventory prove an individual statutory default.",
        "provision": "UNVERIFIED CANDIDATE — Companies Act 1994 (Bangladesh) and applicable Articles; individual register duties require their own statutory mapping",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["register_inventory_by_register_type", "separate_register_inspection_or_certified_copy", "company_type_and_scope", "register_location_and_custodian", "period_covered_and_last_update"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "REG-002": {
        "rule_id": "REG-002",
        "legal_domain": "Corporate",
        "law": "Sections 34, 89, 174, Companies Act 1994 (Bangladesh)",
        "requirement": "Core internal records missing: register of members (Section 34), general and Board meeting minutes (Section 89), and register of charges (Section 174). Director particulars/Form XII are a separate RJSC filing obligation evaluated by DIR-001 under Section 115; they are not inferred from the internal register inventory.",
        "provision": "UNVERIFIED CANDIDATE — Sections 34, 89, 174, Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["members_register_with_required_particulars", "AGM_and_board_minute_books", "register_of_charges_with_property_amount_and_chargeholder", "company_custodian_and_location", "inspection_or_certified_copy"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "REG-003": {
        "rule_id": "REG-003",
        "legal_domain": "Corporate",
        "law": "Unresolved location proposition; Companies Act 1994 (Bangladesh)",
        "requirement": "A verified profile location differs from the registered office. The cited Section 34(2) is a penalty provision, not a location authority. Do not infer a breach; confirm the operative location requirement, any alternative-location notice and the Articles from current primary sources.",
        "provision": "UNVERIFIED CANDIDATE — UNRESOLVED: Section 34(2) is not relied on as location authority; primary-source/counsel review required",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["actual_register_location", "registered_office_certified_RJSC_record", "company_Articles", "any_special_resolution_or_notice_authorising_other_location", "custodian_confirmation_and_inspection_record"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "OFF-001": {
        "rule_id": "OFF-001",
        "legal_domain": "Corporate",
        "law": "Section 77, Companies Act 1994 (Bangladesh)",
        "requirement": "Section 77(1) sets the outside limit for having a registered office; Section 77(2) governs the 28-day notice to the Registrar after a change. Cite s.77(2) for the filing deadline.",
        "provision": "UNVERIFIED CANDIDATE — Section 77, Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["incorporation_date", "business_commencement_date", "actual_office_change_decision_and_effective_date", "board_or_member_authority", "Form_VI_or_prescribed_notice", "RJSC_receipt_and_recorded_address", "service_and_occupancy_evidence"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "CAP-001": {
        "rule_id": "CAP-001",
        "legal_domain": "Corporate",
        "law": "Sections 53, 54 and 56, Companies Act 1994 (Bangladesh)",
        "requirement": "Keep this rule narrow: s.54(1) concerns consolidation, division or conversion of share capital. Do not use it as a general capital-alteration authority. Broader alteration requires separate analysis under ss.53 and 88(1), with the applicable Articles and procedure verified.",
        "provision": "UNVERIFIED CANDIDATE — Sections 53, 54 and 56, Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["alteration_type", "registered_and_authorised_capital_before_after", "Articles_power_and_text", "resolution_type_and_certified_minutes", "effective_date", "prescribed_notice_and_RJSC_receipt"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "CAP-002": {
        "rule_id": "CAP-002",
        "legal_domain": "Corporate",
        "law": "Section 159(1), Companies Act 1994 (Bangladesh)",
        "requirement": "Section 159(1) requires registration within 21 days. For a charge created outside Bangladesh, apply the proviso: 21 days runs from the date the instrument would have been received if sent by post with due diligence. Describe the consequence accurately as voidness against a liquidator and creditor, not an automatic fine. Missing evidence remains UNKNOWN.",
        "provision": "UNVERIFIED CANDIDATE — Section 159(1), Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["executed_charge_instrument", "security_property_and_charge_category", "creation_or_acquisition_completion_date", "Form_XVIII_or_prescribed_particulars", "RJSC_receipt_and_filing_date", "court_extension_or_correction_order", "interested_person_filing_record_if_applicable"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "CAP-003": {
        "rule_id": "CAP-003",
        "legal_domain": "Corporate",
        "law": "Sections 59-60, Companies Act 1994 (Bangladesh)",
        "requirement": "A pending capital-reduction workflow without verified court-confirmation evidence requires lawyer review. A pending workflow alone does not prove an unlawful completed reduction.",
        "provision": "UNVERIFIED CANDIDATE — Sections 59-60, Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["special_resolution_and_minutes", "court_petition_and_order", "creditor_list_and_objections", "Registrar_report_or_notice", "registered_order_and_effective_date", "post_confirmation_capital_statement"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "CAP-004": {
        "rule_id": "CAP-004",
        "legal_domain": "Corporate",
        "law": "Section 88(1), Companies Act 1994 (Bangladesh) — 15 days",
        "requirement": "Copy of a special or extraordinary resolution must be filed with RJSC within 15 days under Section 88(1). This filing duty does not by itself determine whether every underlying transaction is valid or complete.",
        "provision": "UNVERIFIED CANDIDATE — Section 88(1), Companies Act 1994 (Bangladesh) — 15 days",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["certified_special_or_extraordinary_resolution", "resolution_passed_date", "Form_VIII_or_prescribed_copy", "RJSC_receipt_and_filing_date", "court_or_regulator_order_if_separately_required"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "TAX-001": {
        "rule_id": "TAX-001",
        "legal_domain": "Tax",
        "law": "Income Tax Act 2023, sections 166, 261 and 264; company-specific duty and evidence require verification",
        "requirement": "Review prompt only: verify legal entity and taxpayer identity, return-filing duty under section 166, registration under section 261 and any proof-of-return requirement under section 264. A profile boolean is not authenticated evidence of a breach.",
        "provision": "UNVERIFIED CANDIDATE — Income Tax Act 2023, sections 166, 261 and 264; company-specific duty and evidence require verification",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "TAX-002": {
        "rule_id": "TAX-002",
        "legal_domain": "Tax",
        "law": "Value Added Tax and Supplementary Duty Act 2012, sections 2(48), 2(57), 4 and 10, as amended by Act No. 77 of 2026 and Finance Act No. 96 of 2026; exact current section and taxpayer-specific instruments require counsel verification",
        "requirement": "Review prompt only. Verify rolling 12-month taxable turnover, mandatory-registration categories and taxpayer activity. Above BDT 30 lakh up to BDT 50 lakh may require turnover-tax enlistment; above BDT 50 lakh may require VAT registration. Verify the 30-day application period and effective date before any breach finding.",
        "provision": "UNVERIFIED CANDIDATE — Value Added Tax and Supplementary Duty Act 2012, sections 2(48), 2(57), 4 and 10, as amended by Act No. 77 of 2026 and Finance Act No. 96 of 2026; exact current section and taxpayer-specific instruments require counsel verification",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "CONDITIONAL — taxpayer activity, statutory exclusions and mandatory-registration categories",
        "exceptions": ["Exempt supplies", "Sale of capital assets", "Other statutory exclusions", "Mandatory registration categories under section 4(2) require separate analysis"],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "ESC-001": {
        "rule_id": "ESC-001",
        "legal_domain": "Corporate",
        "law": "Section 346, Companies Act 1994 (Bangladesh); Registrar process and case-specific evidence required",
        "requirement": "Review prompt only: multi-year backlog is an internal escalation indicator, not proof that RJSC commenced strike-off. Verify statutory grounds, Registrar notice, service, procedural stage, appeal, restoration and current company status.",
        "provision": "UNVERIFIED CANDIDATE — Section 346, Companies Act 1994 (Bangladesh); Registrar process and case-specific evidence required",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["Registrar_first_inquiry_letter_and_service", "30_day_response_window_and_company_reply", "second_registered_letter_and_service", "second_30_day_warning_period", "Gazette_notice_and_publication_date", "current_RJSC_register_status", "appeal_or_restoration_petition_and_order"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "ESC-002": {
        "rule_id": "ESC-002",
        "legal_domain": "Corporate",
        "law": "Section 346, Companies Act 1994 (Bangladesh); Registrar process and case-specific evidence required",
        "requirement": "Review prompt only: verify the statutory grounds, Registrar notice, service, procedural stage, appeal, restoration and current register status. A filing backlog or unverified list indicator is not proof that strike-off is imminent or has occurred.",
        "provision": "UNVERIFIED CANDIDATE — Section 346, Companies Act 1994 (Bangladesh); Registrar process and case-specific evidence required",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["Registrar_first_inquiry_letter_and_service", "company_reply_or_no_reply_record", "second_registered_letter_and_service", "Gazette_notice_and_publication_date", "current_RJSC_certified_status", "appeal_or_restoration_record"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "ESC-003": {
        "rule_id": "ESC-003",
        "legal_domain": "Corporate",
        "law": "NLC internal risk policy; not a statutory risk band under the Companies Act 1994.",
        "requirement": "Internal BLACK escalation and rescue workflow. A BLACK classification, score threshold and rescue deadline are NLC policy decisions, not statutory consequences. Policy-owner approval is required.",
        "provision": "UNVERIFIED CANDIDATE — NLC internal risk policy; not a statutory risk band under the Companies Act 1994.",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["policy_version", "policy_owner_approval", "input_score_provenance", "override_audit_record"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "AGM-007": {
        "rule_id": "AGM-007",
        "legal_domain": "Corporate",
        "law": "Companies Act 1994, Section 85 and the company Articles; exact adjournment provision requires counsel verification",
        "requirement": "Review prompt only: verify the applicable Articles, meeting resolution, adjournment terms, notice method and exact statutory consequence before classifying a breach.",
        "provision": "UNVERIFIED CANDIDATE — Companies Act 1994, Section 85 and the company Articles; exact adjournment provision requires counsel verification",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "AUD-005": {
        "rule_id": "AUD-005",
        "legal_domain": "Corporate",
        "law": "Section 210(3), Companies Act 1994 (Bangladesh)",
        "requirement": "No verified record establishes whether the retiring auditor was reappointed or a statutory exception applied. Evidence-status only; no 120-day deadline.",
        "provision": "UNVERIFIED CANDIDATE — Section 210(3), Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "BNK-001": {
        "rule_id": "BNK-001",
        "legal_domain": "Corporate",
        "law": "Companies Act 1994 (Bangladesh), Part V, including sections 241–244; exact petition provision requires case review",
        "requirement": "Reported company winding-up petition. Verify the Companies Act petition, grounds, court, case number, service, current status, withdrawal/dismissal/stay and authenticated court record. Do not conflate corporate winding-up with personal bankruptcy.",
        "provision": "UNVERIFIED CANDIDATE — Companies Act 1994 (Bangladesh), Part V, including sections 241–244; exact petition provision requires case review",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "BNK-002": {
        "rule_id": "BNK-002",
        "legal_domain": "Corporate",
        "law": "Companies Act 1994 (Bangladesh), Part V; section 255 applies to court-appointed Official Liquidators; route-specific provision requires review",
        "requirement": "Reported liquidator appointment. Verify whether the appointment arises from a court winding-up order, voluntary winding-up or another statutory route; obtain the appointment instrument and confirm the appointee’s authority and current status.",
        "provision": "UNVERIFIED CANDIDATE — Companies Act 1994 (Bangladesh), Part V; section 255 applies to court-appointed Official Liquidators; route-specific provision requires review",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "BNK-003": {
        "rule_id": "BNK-003",
        "legal_domain": "Corporate",
        "law": "Companies Act 1994 (Bangladesh), Part V, including sections 241–246; exact order provision requires case review",
        "requirement": "Reported court winding-up order. Verify the authenticated order, operative date, court jurisdiction, appeal/stay, correction, suspension or discharge, and current liquidation status.",
        "provision": "UNVERIFIED CANDIDATE — Companies Act 1994 (Bangladesh), Part V, including sections 241–246; exact order provision requires case review",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "BSEC-001": {
        "rule_id": "BSEC-001",
        "legal_domain": "Corporate",
        "law": "Applicable BSEC financial-reporting instrument; exact notification, issuer class, reporting period and due date require verification",
        "requirement": "Review prompt only: verify the exact BSEC financial-reporting instrument, listed issuer class, reporting period and due date; this is not Corporate Governance Code Condition 8.",
        "provision": "UNVERIFIED CANDIDATE — Applicable BSEC financial-reporting instrument; exact notification, issuer class, reporting period and due date require verification",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "BSEC-002": {
        "rule_id": "BSEC-002",
        "legal_domain": "Corporate",
        "law": "BSEC Corporate Governance Code 2018, as amended by applicable 2023 and 2024 notifications; exact condition-specific applicability and evidence require verification",
        "requirement": "Review prompt only: Condition 9 requires annual corporate-governance compliance certification by a practicing professional accountant or secretary other than the statutory auditor, with disclosure in the annual report. Verify listed-issuer scope, certifier eligibility, AGM appointment and evidence.",
        "provision": "UNVERIFIED CANDIDATE — BSEC Corporate Governance Code 2018, as amended by applicable 2023 and 2024 notifications; exact condition-specific applicability and evidence require verification",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "BSEC-003": {
        "rule_id": "BSEC-003",
        "legal_domain": "Corporate",
        "law": "BSEC Corporate Governance Code 2018, as amended by applicable 2023 and 2024 notifications; exact condition-specific applicability and evidence require verification",
        "requirement": "Review prompt only: verify Condition 1 board size, independent-director ratio, eligibility and appointment process. The 2024 amendment adds at least one female independent director; BSEC's 26 July 2026 register lists a further extension, reported to 31 December 2026. Verify the original notice and any later direction before applying a deadline.",
        "provision": "UNVERIFIED CANDIDATE — BSEC Corporate Governance Code 2018, as amended by applicable 2023 and 2024 notifications; exact condition-specific applicability and evidence require verification",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "BSEC-004": {
        "rule_id": "BSEC-004",
        "legal_domain": "Corporate",
        "law": "BSEC Corporate Governance Code 2018, as amended by applicable 2023 and 2024 notifications; exact condition-specific applicability and evidence require verification",
        "requirement": "Review prompt only: verify Condition 5 audit committee composition, independent director, financial literacy, quorum, meetings, duties and listed-issuer scope. Do not infer non-compliance from a single profile boolean.",
        "provision": "UNVERIFIED CANDIDATE — BSEC Corporate Governance Code 2018, as amended by applicable 2023 and 2024 notifications; exact condition-specific applicability and evidence require verification",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "CHG-001": {
        "rule_id": "CHG-001",
        "legal_domain": "Corporate",
        "law": "Section 172(1), read with Section 159, Companies Act 1994 (Bangladesh)",
        "requirement": "Review-only. Confirm s.159 registrability, satisfaction and its date, then assess the 21-day s.172(1) company filing duty from satisfaction. Section 172(2)'s 14-day show-cause notice is a Registrar procedure, not a company deadline. Missing evidence remains UNKNOWN.",
        "provision": "UNVERIFIED CANDIDATE — Section 172(1), read with Section 159, Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "CONDITIONAL — only charges whose registration is required by section 159",
        "exceptions": ["Charges not registrable under section 159"],
        "evidence_required": ["original_charge_and_s159_category", "satisfaction_or_discharge_instrument", "satisfaction_effective_date", "Form_XXVIII_or_prescribed_notice", "RJSC_receipt_and_filing_date", "court_extension_or_correction_order"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "DEF-001": {
        "rule_id": "DEF-001",
        "legal_domain": "Corporate",
        "law": "Section 94(1)(d), Companies Act 1994 (Bangladesh)",
        "requirement": "Director disqualification requires a specified Section 94 or Articles ground, director identity, authoritative evidence, effective date and continuing status. Unpaid-call ground remains DISPUTED: official Bengali text says 180 days, while English/case materials say six months. Do not automatically classify until a Bangladesh company-law reviewer resolves the discrepancy. Section 94 does not prescribe a universal five-year ban. This finding is not an automatic BLACK override and remains outside production scoring pending independent legal approval.",
        "provision": "UNVERIFIED CANDIDATE — Section 94(1)(d), Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "DEF-002": {
        "rule_id": "DEF-002",
        "legal_domain": "Corporate",
        "law": "Case-specific enabling provision required; not a universal section",
        "requirement": "DISPUTED. The former s.397 citation is rejected as a subject-matter mismatch. No single statutory anchor is assigned; identify and verify the case-specific notice and its enabling provision before any rule evaluation.",
        "provision": "UNVERIFIED CANDIDATE — Case-specific enabling provision required; not a universal section",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "DIR-005": {
        "rule_id": "DIR-005",
        "legal_domain": "Corporate",
        "law": "Companies Act 1994, Section 130(1) director-interest disclosure; event-specific applicability review required",
        "requirement": "Review prompt only: Section 130 concerns disclosure of a director's interest in a company contract or arrangement; it does not by itself establish this generic register obligation. Verify the actual duty, Articles and documentary evidence.",
        "provision": "UNVERIFIED CANDIDATE — Companies Act 1994, Section 130(1) director-interest disclosure; event-specific applicability review required",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "CONDITIONAL_S130_1_COVERED_TRANSACTION",
        "exceptions": [],
        "evidence_required": ["executed_contract_or_arrangement", "director_interest_and_nature", "interest_acquisition_date", "relevant_board_meeting_minutes_or_general_notice", "separate_s130_3_register_entry", "registered_office_inspection_record"],
        "applicability": "s130_1_covered_transaction",
        "exceptions": [],
        "evidence_required": ["executed_contract_or_arrangement", "director_interest_and_nature", "interest_acquisition_date", "relevant_board_minutes_or_general_notice", "separate_register_entry", "registered_office_inspection_record"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "DIR-006": {
        "rule_id": "DIR-006",
        "legal_domain": "Corporate",
        "law": "Companies Act 1994, Sections 130(1) and 130(3); separate register only for covered contracts/arrangements",
        "requirement": "Review prompt only: no universal register-of-contracts duty has been established for this generic rule. Verify the exact statutory provision, company Articles, contract category and evidence.",
        "provision": "UNVERIFIED CANDIDATE — Companies Act 1994, Sections 130(1) and 130(3); separate register only for covered contracts/arrangements",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "CONDITIONAL_S130_1_COVERED_TRANSACTION",
        "exceptions": [],
        "evidence_required": ["s130_1_covered_contract_or_arrangement", "director_interest_disclosure", "board_minutes_or_general_notice", "separate_s130_3_register", "registered_office_and_member_inspection_evidence"],
        "applicability": "s130_1_covered_transaction",
        "exceptions": [],
        "evidence_required": ["covered_contract_or_arrangement", "director_interest_disclosure", "board_minutes_or_general_notice", "separate_register_entry", "registered_office_and_inspection_evidence"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "ESC-004": {
        "rule_id": "ESC-004",
        "legal_domain": "Corporate",
        "law": "Section 286 and following provisions, Companies Act 1994 (Bangladesh)",
        "requirement": "Reported voluntary winding-up resolution. Verify the statutory ground, resolution, applicable solvency declaration, liquidator appointment, creditor process and current status under Part V; no automatic BLACK classification.",
        "provision": "UNVERIFIED CANDIDATE — Section 286 and following provisions, Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["winding_up_resolution", "solvency_declaration_if_applicable", "creditor_meeting_and_resolution_if_applicable", "liquidator_appointment_and_consent", "Gazette_and_newspaper_notice", "RJSC_filings_and_current_status"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "ESC-005": {
        "rule_id": "ESC-005",
        "legal_domain": "Corporate",
        "law": "Sections 195 and 197; section 199 where related entities are included, Companies Act 1994 (Bangladesh)",
        "requirement": "Reported company investigation. Verify the Government inspector appointment under section 195 or 197, the scope of any section 199 related-entity investigation, authenticated order, parties and current status. An inquiry is not itself a finding of liability.",
        "provision": "UNVERIFIED CANDIDATE — Sections 195 and 197; section 199 where related entities are included, Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["authenticated_inspector_appointment_or_order", "issuing_authority_and_statutory_power", "scope_and_subject_entities", "service_or_notice", "current_status_and_court_orders"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "FX-001": {
        "rule_id": "FX-001",
        "legal_domain": "Corporate",
        "law": "Foreign Exchange Regulation Act 1947 (Bangladesh)",
        "requirement": "Foreign exchange violation detected under FE Regulation Act 1947.",
        "provision": "UNVERIFIED CANDIDATE — Foreign Exchange Regulation Act 1947 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "LBR-001": {
        "rule_id": "LBR-001",
        "legal_domain": "Labour",
        "law": "Bangladesh Labour Act 2006, section 326(1)(b), as amended by Act No. 43 of 2026; Bangladesh Labour Rules 2015, rules 354-355",
        "requirement": "Review the actual establishment category, Rule 354 scope, operative Government direction, DIFE licence status and evidence. Manufacturing status alone is not the licensing predicate.",
        "provision": "UNVERIFIED CANDIDATE — establishment/factory licence applicability and status require source evidence and counsel review",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "LABOUR_LICENSE_SCOPE_VERIFIED",
        "exceptions": ["VERIFIED_NON_APPLICABLE_ESTABLISHMENT_CATEGORY", "VERIFIED_NO_APPLICABLE_DIRECTION"],
        "evidence_required": ["ESTABLISHMENT_CATEGORY", "GOVERNMENT_DIRECTION", "DIFE_LICENCE_COPY"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "LBR-002": {
        "rule_id": "LBR-002",
        "legal_domain": "Labour",
        "law": "Bangladesh Labour Act 2006, section 326(1)(b), as amended by Act No. 43 of 2026; Bangladesh Labour Rules 2015, rules 354-355",
        "requirement": "Use the expiry date printed on a verified licence. Do not calculate a renewal term from issue date until counsel reconciles amended section 326(1)(b), rule 355(2), contractor status and transitional treatment.",
        "provision": "UNVERIFIED CANDIDATE — licence validity and renewal require current licence evidence and counsel review",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "VERIFIED_LICENCE_REQUIRED_AND_STATUS",
        "exceptions": ["VERIFIED_NO_LICENCE_REQUIREMENT", "VERIFIED_LICENCE_NOT_YET_DUE"],
        "evidence_required": ["DIFE_LICENCE_COPY_WITH_PRINTED_EXPIRY", "RENEWAL_APPLICATION_OR_DECISION", "CONTRACTOR_STATUS"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "LBR-003": {
        "rule_id": "LBR-003",
        "legal_domain": "Labour",
        "law": "Bangladesh Labour Act 2006 and the specific Labour Court order; enabling provision and operative status require case-specific verification",
        "requirement": "Review prompt only: verify certified order, parties, company identity, service, operative directions, appeal/revision and stay before finding non-compliance.",
        "provision": "UNVERIFIED CANDIDATE — Bangladesh Labour Act 2006 and the specific Labour Court order; enabling provision and operative status require case-specific verification",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "STR-001": {
        "rule_id": "STR-001",
        "legal_domain": "Corporate",
        "law": "Sections 11 and 88(1), Companies Act 1994 (Bangladesh)",
        "requirement": "Name change under Section 11; copy of special resolution to RJSC within 15 days under Section 88(1). Further name-change certificate/registration steps must be separately verified.",
        "provision": "UNVERIFIED CANDIDATE — Sections 11 and 88(1), Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["special_resolution_and_passed_date", "RJSC_name_clearance_or_approval_if_required", "Form_VIII_copy_and_receipt", "Registrar_name_change_certificate", "updated_certificate_of_incorporation_and_RJSC_extract"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "STR-002": {
        "rule_id": "STR-002",
        "legal_domain": "Corporate",
        "law": "Sections 12, 15-16 and 88(1), Companies Act 1994 (Bangladesh)",
        "requirement": "MoA object-clause alteration: Sections 12 and 15-16 may require court confirmation/registration; copy of special resolution is filed under Section 88(1) within 15 days. Do not treat the 15-day copy filing as completion of court confirmation.",
        "provision": "UNVERIFIED CANDIDATE — Sections 12, 15-16 and 88(1), Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["special_resolution_and_passed_date", "court_petition_and_order", "creditor_or_member_proceedings_if_applicable", "Form_VIII_and_RJSC_receipt", "registered_MoA_and_effective_date"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "STR-003": {
        "rule_id": "STR-003",
        "legal_domain": "Corporate",
        "law": "Sections 20 and 88(1), Companies Act 1994 (Bangladesh)",
        "requirement": "AoA alteration under Section 20; special-resolution copy filed within 15 days under Section 88(1). Verify any further registration step.",
        "provision": "UNVERIFIED CANDIDATE — Sections 20 and 88(1), Companies Act 1994 (Bangladesh)",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["special_resolution_and_passed_date", "certified_altered_Articles", "Form_VIII_and_RJSC_receipt", "registered_Articles_or_RJSC_extract", "court_or_regulator_order_if_required"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "TAX-003": {
        "rule_id": "TAX-003",
        "legal_domain": "Tax",
        "law": "Income Tax Act 2023, Sections 170(2) and 171, as amended by Finance Act 2026 (Act No. 96 of 2026); taxpayer-specific and holiday verification required",
        "requirement": "For non-individual taxpayers, verify the s.170(2) deadline: 15th day of ninth month after income-year end, but not earlier than the following 15 September; check holiday roll-forward, extensions and taxpayer classification.",
        "provision": "UNVERIFIED CANDIDATE — Income Tax Act 2023, Sections 170(2) and 171, as amended by Finance Act 2026 (Act No. 96 of 2026); taxpayer-specific and holiday verification required",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "TAX-004": {
        "rule_id": "TAX-004",
        "legal_domain": "Tax",
        "law": "Income Tax Act 2023, sections 154-157, as amended by Finance Act 2026 (Act 96/2026), sections 87-88; NOT_EVALUATED pending taxpayer-specific verification",
        "requirement": "Review prompt only: s.154(1) threshold is BDT 10 lakh after Finance Act 2026 s.87; s.156 retains a separate BDT 6 lakh new-assessee threshold in the current Act text. Verify s.155 A-B computation, source deductions, four instalments, s.155(5) estimates, exclusions, holiday adjustment and payment evidence.",
        "provision": "UNVERIFIED CANDIDATE — Income Tax Act 2023, sections 154-157, as amended by Finance Act 2026 (Act 96/2026), sections 87-88; NOT_EVALUATED pending taxpayer-specific verification",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "TL-001": {
        "rule_id": "TL-001",
        "legal_domain": "Corporate",
        "law": "Local Government (City Corporation) Act 2009 / Local Government (Paurashava) Act 2009",
        "requirement": "Trade License not obtained from City Corporation/Municipality.",
        "provision": "UNVERIFIED CANDIDATE — Local Government (City Corporation) Act 2009 / Local Government (Paurashava) Act 2009",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "TL-002": {
        "rule_id": "TL-002",
        "legal_domain": "Corporate",
        "law": "Local Government (City Corporation) Act 2009 / Local Government (Paurashava) Act 2009",
        "requirement": "Trade License expired. Must renew by 31 March annually.",
        "provision": "UNVERIFIED CANDIDATE — Local Government (City Corporation) Act 2009 / Local Government (Paurashava) Act 2009",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "VAT-002": {
        "rule_id": "VAT-002",
        "legal_domain": "Tax",
        "law": "Value Added Tax and Supplementary Duty Act 2012, section 64 as amended by Finance Act 2026 and VAT Amendment Ordinance 2026, with applicable VAT Rules/SROs",
        "requirement": "Review prompt only: verify the applicable section 64 version, tax period, taxpayer class, due date, holiday rule, extension and filing evidence.",
        "provision": "UNVERIFIED CANDIDATE — Value Added Tax and Supplementary Duty Act 2012, section 64 as amended by Finance Act 2026 and VAT Amendment Ordinance 2026, with applicable VAT Rules/SROs",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },
    "VAT-003": {
        "rule_id": "VAT-003",
        "legal_domain": "Tax",
        "law": "Value Added Tax Act 2012 (Bangladesh); specific annual-return obligation and due date require current-law verification",
        "requirement": "Review prompt only: no universal annual return obligation is assumed; identify the taxpayer-specific operative Act/Rule/SRO before assessing a filing default.",
        "provision": "UNVERIFIED CANDIDATE — Value Added Tax Act 2012 (Bangladesh); specific annual-return obligation and due date require current-law verification",
        "provision_status": ProvisionStatus.RECONCILE,
        "applicability": "ALL_ACTIVE_COMPANIES",
        "exceptions": [],
        "evidence_required": ["DOCUMENTARY_EVIDENCE"],
        "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT],
        "severity": "NOT_EVALUATED",
        "score_impact": 0,
        "invariants": ["R-007", "R-008", "R-014", "R-019"]
    },

    "BOD-001": {"rule_id": "BOD-001", "legal_domain": "Corporate", "law": "Section 96, Companies Act 1994 (Bangladesh)", "requirement": "Section 96 requires at least one Board meeting every three months and at least four meetings per year. Review prompt only until the complete, verified meeting history and relevant annual period are available.", "provision": "UNVERIFIED CANDIDATE — Section 96, Companies Act 1994 (Bangladesh)", "provision_status": ProvisionStatus.RECONCILE, "applicability": "CONDITIONAL_S96_EXCLUDING_OPC_WITH_S392_CH_APPLICABILITY", "exceptions": [], "evidence_required": ["company_type_and_OPC_status", "board_meeting_dates_for_full_relevant_year", "board_minutes_and_attendance", "meeting_notice_and_service_records", "Articles_and_any_valid_relaxation_or_order"], "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT], "severity": "NOT_EVALUATED", "score_impact": 0, "invariants": ["R-007", "R-008", "R-014", "R-019"]},
    "BOD-002": {"rule_id": "BOD-002", "legal_domain": "Corporate", "law": "Section 95, Companies Act 1994 (Bangladesh)", "requirement": "Review prompt only: verify notice to each director then in Bangladesh, service, address, dispatch/receipt evidence and any applicable Articles before a breach finding.", "provision": "UNVERIFIED CANDIDATE — Section 95, Companies Act 1994 (Bangladesh)", "provision_status": ProvisionStatus.RECONCILE, "applicability": "ALL_ACTIVE_COMPANIES", "exceptions": [], "evidence_required": ["director_roster_on_notice_date", "director_location_in_or_out_of_Bangladesh", "Bangladesh_service_address", "written_notice_copy", "dispatch_and_delivery_evidence", "meeting_date"], "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT], "severity": "NOT_EVALUATED", "score_impact": 0, "invariants": ["R-007", "R-008", "R-014", "R-019"]},
    "BOD-003": {"rule_id": "BOD-003", "legal_domain": "Corporate", "law": "Section 89, Companies Act 1994 (Bangladesh)", "requirement": "Review prompt only: verify minute book, subsequent approval/signature, custody and inspection records; missing upload alone does not establish non-creation.", "provision": "UNVERIFIED CANDIDATE — Section 89, Companies Act 1994 (Bangladesh)", "provision_status": ProvisionStatus.RECONCILE, "applicability": "ALL_ACTIVE_COMPANIES", "exceptions": [], "evidence_required": ["minute_book_or_certified_copy", "meeting_date_and_type", "minutes_entry", "chair_signature_or_subsequent_chair_signature", "custody_and_inspection_record"], "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT], "severity": "NOT_EVALUATED", "score_impact": 0, "invariants": ["R-007", "R-008", "R-014", "R-019"]},
    "ACC-001": {"rule_id": "ACC-001", "legal_domain": "Corporate", "law": "Section 183, Companies Act 1994 (Bangladesh)", "requirement": "AGM held but balance sheet and P&L not presented. Section 183.", "provision": "UNVERIFIED CANDIDATE — Section 183, Companies Act 1994 (Bangladesh)", "provision_status": ProvisionStatus.RECONCILE, "applicability": "ALL_ACTIVE_COMPANIES", "exceptions": [], "evidence_required": ["DOCUMENTARY_EVIDENCE"], "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT], "severity": "NOT_EVALUATED", "score_impact": 0, "invariants": ["R-007", "R-008", "R-014", "R-019"]},
    "ACC-002": {"rule_id": "ACC-002", "legal_domain": "Corporate", "law": "Section 190, Companies Act 1994 (Bangladesh)", "requirement": "Balance sheet not filed within 30 days of AGM. Section 190.", "provision": "UNVERIFIED CANDIDATE — Section 190, Companies Act 1994 (Bangladesh)", "provision_status": ProvisionStatus.RECONCILE, "applicability": "ALL_ACTIVE_COMPANIES", "exceptions": [], "evidence_required": ["DOCUMENTARY_EVIDENCE"], "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT], "severity": "NOT_EVALUATED", "score_impact": 0, "invariants": ["R-007", "R-008", "R-014", "R-019"]},
    "ACC-003": {"rule_id": "ACC-003", "legal_domain": "Corporate", "law": "Section 181, Companies Act 1994 (Bangladesh)", "requirement": "Proper books of account not maintained. Section 181.", "provision": "UNVERIFIED CANDIDATE — Section 181, Companies Act 1994 (Bangladesh)", "provision_status": ProvisionStatus.RECONCILE, "applicability": "ALL_ACTIVE_COMPANIES", "exceptions": [], "evidence_required": ["DOCUMENTARY_EVIDENCE"], "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT], "severity": "NOT_EVALUATED", "score_impact": 0, "invariants": ["R-007", "R-008", "R-014", "R-019"]},
    "DIR-007": {"rule_id": "DIR-007", "legal_domain": "Corporate", "law": "Section 93(2), Companies Act 1994 (Bangladesh); section 92/Form IX mapping requires review", "requirement": "Written consent to act as director must be filed with the Registrar within 30 days after appointment under section 93(2). Distinguish pre-appointment consent under section 92 and reconcile the current RJSC Form IX instructions before assessment.", "provision": "UNVERIFIED CANDIDATE — Section 93(2), Companies Act 1994 (Bangladesh); section 92/Form IX mapping requires review", "provision_status": ProvisionStatus.RECONCILE, "applicability": "ALL_ACTIVE_COMPANIES", "exceptions": [], "evidence_required": ["signed_written_consent_to_act", "appointment_resolution_or_member_decision", "appointment_effective_date", "Form_IX_submitted_copy", "RJSC_receipt_and_filing_date", "applicable_form_version"], "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT], "severity": "NOT_EVALUATED", "score_impact": 0, "invariants": ["R-007", "R-008", "R-014", "R-019"]},
    "DIR-008": {"rule_id": "DIR-008", "legal_domain": "Corporate", "law": "Section 104, Companies Act 1994 (Bangladesh)", "requirement": "Review prompt only: verify the exact office held, statutory exclusions, company relationship and whether general-meeting consent was obtained. A profile boolean alone cannot establish breach.", "provision": "UNVERIFIED CANDIDATE — Section 104, Companies Act 1994 (Bangladesh)", "provision_status": ProvisionStatus.RECONCILE, "applicability": "ALL_ACTIVE_COMPANIES", "exceptions": [], "evidence_required": ["office_or_position_instrument", "director_and_related_entity_identity", "remuneration_or_benefit_terms", "general_meeting_notice_and_minutes", "consent_resolution", "statutory_exception_analysis"], "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT], "severity": "NOT_EVALUATED", "score_impact": 0, "invariants": ["R-007", "R-008", "R-014", "R-019"]},
    "DIR-010": {"rule_id": "DIR-010", "legal_domain": "Corporate", "law": "Section 110, Companies Act 1994 (Bangladesh)", "requirement": "Review prompt only: verify current appointment instrument, term, reappointment, approval and continuity before assessing the five-year-at-a-time limit.", "provision": "UNVERIFIED CANDIDATE — Section 110, Companies Act 1994 (Bangladesh)", "provision_status": ProvisionStatus.RECONCILE, "applicability": "ALL_ACTIVE_COMPANIES", "exceptions": [], "evidence_required": ["managing_director_appointment_instrument", "term_start_and_end_dates", "reappointment_or_renewal_resolution", "required_member_or_regulator_approval", "company_classification_and_applicability"], "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT], "severity": "NOT_EVALUATED", "score_impact": 0, "invariants": ["R-007", "R-008", "R-014", "R-019"]},
    "MEM-001": {"rule_id": "MEM-001", "legal_domain": "Corporate", "law": "Section 222, Companies Act 1994 (Bangladesh)", "requirement": "Section 222 applies only where membership falls below two for a private company or seven for another company and the company carries on business with the reduced membership for more than six months. Personal liability is limited to a member who remained during that period and knew of the shortfall; a headcount alone cannot establish breach or identify a liable member.", "provision": "UNVERIFIED CANDIDATE — Section 222, Companies Act 1994 (Bangladesh)", "provision_status": ProvisionStatus.RECONCILE, "applicability": "CONDITIONAL — private company <2; other company <7; more than six months carrying on business; member-specific knowledge", "exceptions": [], "evidence_required": ["MEMBERSHIP_REGISTER", "BUSINESS_ACTIVITY_PROOF", "MEMBER_SPECIFIC_KNOWLEDGE_EVIDENCE"], "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT], "severity": "NOT_EVALUATED", "score_impact": 0, "invariants": ["R-007", "R-008", "R-014", "R-019"]},
    "BOD-001": {"rule_id": "BOD-001", "legal_domain": "Corporate", "law": "Section 96, Companies Act 1994 (Bangladesh)", "requirement": "Section 96 requires at least one Board meeting every three months and at least four meetings per year. Review prompt only until the complete, verified meeting history and relevant annual period are available.", "provision": "UNVERIFIED CANDIDATE — Section 96, Companies Act 1994 (Bangladesh)", "provision_status": ProvisionStatus.RECONCILE, "applicability": "ALL_ACTIVE_COMPANIES", "exceptions": [], "evidence_required": ["DOCUMENTARY_EVIDENCE"], "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT], "severity": "NOT_EVALUATED", "score_impact": 0, "invariants": ["R-007", "R-008", "R-014", "R-019"]},
    "BOD-002": {"rule_id": "BOD-002", "legal_domain": "Corporate", "law": "Section 95, Companies Act 1994 (Bangladesh)", "requirement": "Review prompt only: verify notice to each director then in Bangladesh, service, address, dispatch/receipt evidence and any applicable Articles before a breach finding.", "provision": "UNVERIFIED CANDIDATE — Section 95, Companies Act 1994 (Bangladesh)", "provision_status": ProvisionStatus.RECONCILE, "applicability": "ALL_ACTIVE_COMPANIES", "exceptions": [], "evidence_required": ["DOCUMENTARY_EVIDENCE"], "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT], "severity": "NOT_EVALUATED", "score_impact": 0, "invariants": ["R-007", "R-008", "R-014", "R-019"]},
    "BOD-003": {"rule_id": "BOD-003", "legal_domain": "Corporate", "law": "Section 89, Companies Act 1994 (Bangladesh)", "requirement": "Review prompt only: verify minute book, subsequent approval/signature, custody and inspection records; missing upload alone does not establish non-creation.", "provision": "UNVERIFIED CANDIDATE — Section 89, Companies Act 1994 (Bangladesh)", "provision_status": ProvisionStatus.RECONCILE, "applicability": "ALL_ACTIVE_COMPANIES", "exceptions": [], "evidence_required": ["DOCUMENTARY_EVIDENCE"], "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT], "severity": "NOT_EVALUATED", "score_impact": 0, "invariants": ["R-007", "R-008", "R-014", "R-019"]},
    "ACC-001": {"rule_id": "ACC-001", "legal_domain": "Corporate", "law": "Section 183, Companies Act 1994 (Bangladesh)", "requirement": "Section 183 concerns the annual balance sheet laid before the AGM; it is not the Registrar filing provision. Keep ACC-001 as the AGM presentation duty.", "provision": "UNVERIFIED CANDIDATE — Section 183, Companies Act 1994 (Bangladesh)", "provision_status": ProvisionStatus.RECONCILE, "applicability": "ALL_ACTIVE_COMPANIES", "exceptions": [], "evidence_required": ["DOCUMENTARY_EVIDENCE"], "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT], "severity": "NOT_EVALUATED", "score_impact": 0, "invariants": ["R-007", "R-008", "R-014", "R-019"]},
    "ACC-002": {"rule_id": "ACC-002", "legal_domain": "Corporate", "law": "Section 190, Companies Act 1994 (Bangladesh)", "requirement": "File three copies with the Registrar within 30 days after the AGM, or within 30 days after the latest date on which the AGM ought to have been held where no AGM was held. A private company's balance sheet and profit-and-loss account are filed separately. Section 190(1A) applies only to public interest entities; do not generalise it to ordinary private companies.", "provision": "UNVERIFIED CANDIDATE — Section 190, Companies Act 1994 (Bangladesh)", "provision_status": ProvisionStatus.RECONCILE, "applicability": "ALL_ACTIVE_COMPANIES", "exceptions": [], "evidence_required": ["DOCUMENTARY_EVIDENCE"], "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT], "severity": "NOT_EVALUATED", "score_impact": 0, "invariants": ["R-007", "R-008", "R-014", "R-019"]},
    "ACC-003": {"rule_id": "ACC-003", "legal_domain": "Corporate", "law": "Section 181, Companies Act 1994 (Bangladesh)", "requirement": "Proper books of account not maintained. Section 181.", "provision": "UNVERIFIED CANDIDATE — Section 181, Companies Act 1994 (Bangladesh)", "provision_status": ProvisionStatus.RECONCILE, "applicability": "ALL_ACTIVE_COMPANIES", "exceptions": [], "evidence_required": ["DOCUMENTARY_EVIDENCE"], "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT], "severity": "NOT_EVALUATED", "score_impact": 0, "invariants": ["R-007", "R-008", "R-014", "R-019"]},
    "DIR-007": {"rule_id": "DIR-007", "legal_domain": "Corporate", "law": "Section 92(1)(ক), Companies Act 1994 (Bangladesh)", "requirement": "Written consent to act as director must be filed before registration under s.92(1)(ক). Section 92(1)(খ) qualification-share requirements apply only where the Articles require qualification shares. Any 30-day Form IX timing is RJSC procedure, not the statutory consent deadline; label it RJSC_PROCEDURE if separately retained.", "provision": "UNVERIFIED CANDIDATE — Section 92(1)(ক), Companies Act 1994 (Bangladesh)", "provision_status": ProvisionStatus.RECONCILE, "applicability": "ALL_ACTIVE_COMPANIES", "exceptions": [], "evidence_required": ["DOCUMENTARY_EVIDENCE"], "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT], "severity": "NOT_EVALUATED", "score_impact": 0, "invariants": ["R-007", "R-008", "R-014", "R-019"]},
    "DIR-008": {"rule_id": "DIR-008", "legal_domain": "Corporate", "law": "Section 104, Companies Act 1994 (Bangladesh)", "requirement": "Review prompt only: verify the exact office held, statutory exclusions, company relationship and whether general-meeting consent was obtained. A profile boolean alone cannot establish breach.", "provision": "UNVERIFIED CANDIDATE — Section 104, Companies Act 1994 (Bangladesh)", "provision_status": ProvisionStatus.RECONCILE, "applicability": "ALL_ACTIVE_COMPANIES", "exceptions": [], "evidence_required": ["DOCUMENTARY_EVIDENCE"], "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT], "severity": "NOT_EVALUATED", "score_impact": 0, "invariants": ["R-007", "R-008", "R-014", "R-019"]},
    "DIR-010": {"rule_id": "DIR-010", "legal_domain": "Corporate", "law": "Section 110, Companies Act 1994 (Bangladesh)", "requirement": "Review prompt only: verify current appointment instrument, term, reappointment, approval and continuity before assessing the five-year-at-a-time limit.", "provision": "UNVERIFIED CANDIDATE — Section 110, Companies Act 1994 (Bangladesh)", "provision_status": ProvisionStatus.RECONCILE, "applicability": "ALL_ACTIVE_COMPANIES", "exceptions": [], "evidence_required": ["DOCUMENTARY_EVIDENCE"], "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT], "severity": "NOT_EVALUATED", "score_impact": 0, "invariants": ["R-007", "R-008", "R-014", "R-019"]},
    "MEM-001": {"rule_id": "MEM-001", "legal_domain": "Corporate", "law": "Section 222, Companies Act 1994 (Bangladesh)", "requirement": "For a private company, the minimum is two members. Verify the continuous shortfall, carrying on business for more than six months, and member-specific knowledge before identifying personal liability; a headcount alone is insufficient.", "provision": "UNVERIFIED CANDIDATE — Section 222, Companies Act 1994 (Bangladesh)", "provision_status": ProvisionStatus.RECONCILE, "applicability": "CONDITIONAL — private company <2; other company <7; more than six months carrying on business; member-specific knowledge", "exceptions": [], "evidence_required": ["MEMBERSHIP_REGISTER", "BUSINESS_ACTIVITY_PROOF", "MEMBER_SPECIFIC_KNOWLEDGE_EVIDENCE"], "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT], "severity": "NOT_EVALUATED", "score_impact": 0, "invariants": ["R-007", "R-008", "R-014", "R-019"]},
    "INC-007": {"rule_id": "INC-007", "legal_domain": "Corporate", "law": "Section 150(1) and (6), Companies Act 1994 (Bangladesh)", "requirement": "Section 150 commencement declaration is not universal: subsection (6) excludes private companies and companies that do not issue a prospectus inviting public subscription. Review only where public-company status, prospectus issue and every section 150 condition are independently verified.", "provision": "UNVERIFIED CANDIDATE — Section 150(1) and (6), Companies Act 1994 (Bangladesh)", "provision_status": ProvisionStatus.RECONCILE, "applicability": "ALL_ACTIVE_COMPANIES", "exceptions": [], "evidence_required": ["DOCUMENTARY_EVIDENCE"], "evaluation_states": [RuleState.UNKNOWN, RuleState.REQUIRES_LAWYER_JUDGMENT], "severity": "NOT_EVALUATED", "score_impact": 0, "invariants": ["R-007", "R-008", "R-014", "R-019"]},

}

_LEGACY_AUTHORITY = {"Corporate": "RJSC", "Tax": "NBR", "Labour": "LABOUR_DEPT"}  # UNVERIFIED default
_LEGACY_AUTHORITY_OVERRIDE: Dict[str, str] = {}   # rule_id -> authority; fill after review
_LEGACY_KEYS = frozenset({"rule_id", "legal_domain", "law", "requirement", "provision",
    "provision_status", "applicability", "applicability_all", "applicability_lt",
    "exceptions", "evidence_required",
    "evaluation_states", "severity", "score_impact", "invariants"})


def _legacy_rule(key: str, d: Dict[str, Any]) -> StatutoryRule:
    extra = set(d) - _LEGACY_KEYS
    if extra:
        raise RuntimeError(f"{key}: unknown legacy keys {sorted(extra)}")
    if d["rule_id"] != key:
        raise RuntimeError(f"{key}: rule_id mismatch {d['rule_id']}")
    applicability = d["applicability"]
    if not isinstance(applicability, str) or not applicability.strip():
        raise RuntimeError(f"{key}: applicability must be a non-empty string")
    exceptions = d["exceptions"]
    if not isinstance(exceptions, (list, tuple)) or any(
        not isinstance(item, str) or not item.strip() for item in exceptions
    ):
        raise RuntimeError(f"{key}: exceptions must be non-empty strings")
    evidence_required = d["evidence_required"]
    if not isinstance(evidence_required, (list, tuple)) or not evidence_required or any(
        not isinstance(item, str) or not item.strip() for item in evidence_required
    ):
        raise RuntimeError(
            f"{key}: evidence_required must contain unique, non-empty strings"
        )
    # Admit both placeholder DOCUMENTARY_EVIDENCE stubs and fully specified
    # multi-item evidence lists (INC-005, INC-006, CAP-003). The previous
    # DOCUMENTARY_EVIDENCE-only gate silently dropped those three rules and
    # left STATUTORY_RULE_REGISTRY at 82 while the engine exposes 85.
    auth = _LEGACY_AUTHORITY_OVERRIDE.get(key) or _LEGACY_AUTHORITY[d["legal_domain"]]
    # Only a simple identifier is an executable legacy Boolean fact. Descriptive
    # applicability text remains visible but fail-closed until a typed contract exists.
    applies_if = None
    applicability_unresolved = False
    applicability_notes = ""
    if applicability != "ALL_ACTIVE_COMPANIES":
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", applicability):
            applies_if = applicability
        else:
            applicability_unresolved = True
            applicability_notes = applicability

    applies_if_all = d.get("applicability_all", ())
    if not isinstance(applies_if_all, (list, tuple)) or any(
        not isinstance(item, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", item)
        for item in applies_if_all
    ):
        raise RuntimeError(f"{key}: applicability_all must contain fact identifiers")
    applies_if_lt_raw = d.get("applicability_lt", {})
    if not isinstance(applies_if_lt_raw, dict) or any(
        not isinstance(fact, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", fact)
        or isinstance(limit, bool) or not isinstance(limit, (int, float))
        for fact, limit in applies_if_lt_raw.items()
    ):
        raise RuntimeError(f"{key}: applicability_lt must map fact identifiers to numeric limits")

    return StatutoryRule(
        key, d["legal_domain"], d["law"], d["requirement"], d["provision"],
        d["provision_status"], auth, tuple(evidence_required),
        Severity(d["severity"]), d["score_impact"],
        applies_if=applies_if,
        exceptions=tuple(exceptions),
        applies_if_all=tuple(applies_if_all),
        applies_if_lt=tuple(sorted(applies_if_lt_raw.items())),
        applicability_unresolved=applicability_unresolved,
        applicability_notes=applicability_notes,
    )


for _k, _d in _LEGACY_RULE_DICTS.items():
    if _k in {"DIR-005", "DIR-006"}:
        # These two typed entries predate the corrected conditional s.130
        # contract. Keep the complete legacy-derived record so the runtime
        # applicability and evidence requirements cannot be shadowed by stale
        # typed defaults. Both remain RECONCILE / review-only.
        # These legacy entries carry the current conditional Section 130 evidence
        # contract. Do not let the older typed definitions shadow that contract.
        STATUTORY_RULE_REGISTRY[_k] = _legacy_rule(_k, _d)
    elif _k not in STATUTORY_RULE_REGISTRY:
        STATUTORY_RULE_REGISTRY[_k] = _legacy_rule(_k, _d)

# Exact runtime parity is an import-time invariant; permissive >=80 tests are unsafe.
_EXPECTED_RULE_IDS = frozenset(_LEGACY_RULE_DICTS) | frozenset(rule.rule_id for rule in _RULES)
if len(_EXPECTED_RULE_IDS) != 85 or set(STATUTORY_RULE_REGISTRY) != _EXPECTED_RULE_IDS:
    missing = sorted(_EXPECTED_RULE_IDS - set(STATUTORY_RULE_REGISTRY))
    unexpected = sorted(set(STATUTORY_RULE_REGISTRY) - _EXPECTED_RULE_IDS)
    raise RuntimeError(
        f"canonical statutory registry parity failure: expected=85 actual={len(STATUTORY_RULE_REGISTRY)} "
        f"missing={missing} unexpected={unexpected}"
    )

def as_dict(rule: StatutoryRule) -> dict:
    """Thin adapter for tests/callers that still expect dict-style access.
    Never mutates the frozen StatutoryRule.
    """
    return {
        "rule_id": rule.rule_id,
        "legal_domain": rule.legal_domain,
        "law": rule.law,
        "requirement": rule.requirement,
        "provision": rule.provision,
        "provision_status": rule.provision_status,
        "authority": rule.authority,
        "evidence_required": rule.evidence_required,
        "severity": rule.severity,
        "score_impact": rule.score_impact,
        "applies_if": rule.applies_if,
        "applies_if_all": rule.applies_if_all,
        "applies_if_lt": rule.applies_if_lt,
        "applicability_unresolved": rule.applicability_unresolved,
        "applicability_notes": rule.applicability_notes,
        "exceptions": rule.exceptions,
        "evaluation_states": rule.evaluation_states,
        "invariants": rule.invariants,
    }

