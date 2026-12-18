"""Fail-closed structural checks for the 85-rule operative interval register."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REGISTER = ROOT / "docs/legal/85_rule_operating_interval_register_v1.json"


def load_register() -> dict:
    return json.loads(REGISTER.read_text(encoding="utf-8"))


def test_coverage_counts_reconcile_to_register_contents() -> None:
    payload = load_register()
    coverage = payload["coverage"]
    rules = payload["rules"]
    assert coverage["located_primary_record_anchors"] == len(payload["located_primary_record_anchors"]) == 30
    assert coverage["amendment_candidate_entries"] == sum(len(r["amendment_candidates"]) for r in rules) == 73
    assert coverage["rules_with_amendment_candidates"] == sum(bool(r["amendment_candidates"]) for r in rules) == 26
    assert coverage["rules_without_amendment_candidates"] == sum(not r["amendment_candidates"] for r in rules) == 59
    assert coverage["rules_with_provision_candidates"] == 84
    assert coverage["rules_missing_provision_candidates"] == 1
    # Coverage counters are derived from the current evidence register. New
    # issuer anchors or amendment candidates must not make the tests stale.
    assert coverage["located_primary_record_anchors"] == len(payload["located_primary_record_anchors"])
    assert coverage["amendment_candidate_entries"] == sum(len(r["amendment_candidates"]) for r in rules)
    assert coverage["rules_with_amendment_candidates"] == sum(bool(r["amendment_candidates"]) for r in rules)
    assert coverage["rules_without_amendment_candidates"] == sum(not r["amendment_candidates"] for r in rules)
    assert coverage["rules_with_provision_candidates"] == sum(bool(r["candidate_provisions"]) for r in rules)
    assert coverage["rules_missing_provision_candidates"] == sum(not r["candidate_provisions"] for r in rules)
    assert coverage["qualified_legal_reviewed_rules"] == 0


def test_register_contains_exactly_85_unique_rules() -> None:
    payload = load_register()
    rules = payload["rules"]
    ids = [rule["rule_id"] for rule in rules]
    assert payload["canonical_rule_count"] == 85
    assert len(rules) == 85
    assert len(ids) == len(set(ids)) == 85


def test_every_rule_fails_closed_until_interval_review_is_complete() -> None:
    payload = load_register()
    for rule in payload["rules"]:
        interval = rule["operative_interval"]
        assert interval["from"] is None
        assert interval["to_exclusive"] is None
        assert interval["status"] == "UNRESOLVED_RULE_SPECIFIC_INTERVAL"
        assert rule["amendment_completeness"] == "OPEN_NOT_EXHAUSTIVE"
        assert rule["issuer_document_authentication_status"] == "NOT_INDEPENDENTLY_VERIFIED"
        assert rule["legal_effect_status"] == "REQUIRES_QUALIFIED_BANGLADESH_LEGAL_REVIEW"


def test_missing_provision_candidates_are_explicit() -> None:
    payload = load_register()
    missing = [r["rule_id"] for r in payload["rules"] if r["missing_provision_candidate"]]
    assert len(missing) == payload["coverage"]["rules_missing_provision_candidates"]
    assert len(missing) == 1
    assert set(missing) == {"FX-001"}
    for rule in payload["rules"]:
        assert rule["missing_provision_candidate"] is (len(rule["candidate_provisions"]) == 0)


def test_primary_record_anchors_have_issuer_and_gazette_provenance() -> None:
    payload = load_register()
    anchors = {item["source_id"]: item for item in payload["located_primary_record_anchors"]}
    assert set(anchors) == {"BD_DPP_SRO_321_LAW_1994", "BD_ACT_7_2020", "BD_ACT_24_2020", "BD_ACT_16_2015_FINANCIAL_REPORTING", "BD_BSEC_CGC_2018", "BD_BSEC_CGC_AMENDMENT_2023", "BD_BSEC_CGC_AMENDMENT_2024", "BD_BSEC_FEMALE_ID_EXTENSION_2026", "BD_BB_GFET_2018", "BD_BB_FE_CIRCULAR_10_2023", "BD_BB_FEID_CIRCULAR_01_2025", "BD_BB_FEID_CIRCULAR_03_2025", "BD_BB_FEFD2_CIRCULAR_12_2026", "BD_CITY_CORP_MODEL_TAX_SCHEDULE_2016", "BD_PAURASHAVA_MODEL_TAX_SCHEDULE_2014", "BD_CITY_CORP_SRO_200_LAW_2017", "BD_PAURASHAVA_AMENDMENT_ACT_60_2026", "BD_CITY_CORP_AMENDMENT_ACT_61_2026", "BD_VAT_AMENDMENT_ACT_77_2026", "BD_FINANCE_ACT_96_2026", "BD_VAT_AMENDMENT_ORDINANCE_38_2026", "BD_BSEC_FINANCIAL_REPORTING_NOTIFICATION_2018", "BD_BIDA_GUIDELINE_2023_21_MAY_COPY", "BD_BB_FEID_CIRCULAR_LETTER_06_2023", "BD_FINANCE_ACT_26_2012_STAMP_SCHEDULE", "BD_FINANCE_ACT_13_2022_STAMP_SCHEDULE", "BD_VAT_AMENDMENT_ACT_113_2026", "BD_FERA_1947_BB_ISSUER_COPY", "BD_BIDA_PROCEDURE_2023_29_MAY", "BD_BSEC_FEMALE_ID_EXTENSION_2025"}
    required_anchor_ids = {
        "BD_DPP_SRO_321_LAW_1994",
        "BD_ACT_7_2020",
        "BD_ACT_24_2020",
        "BD_ACT_16_2015_FINANCIAL_REPORTING",
        "BD_BSEC_CGC_2018",
        "BD_BB_GFET_2018",
        "BD_VAT_AMENDMENT_ACT_113_2026",
    }
    assert required_anchor_ids <= set(anchors)
    assert len(anchors) == len(payload["located_primary_record_anchors"])
    for anchor in anchors.values():
        assert anchor["issuer"]
        if anchor.get("gazette_index_url"):
            assert anchor["gazette_index_url"].startswith("https://www.dpp.gov.bd/")
            assert anchor["gazette_pdf_url"].startswith("https://www.dpp.gov.bd/")
        else:
            assert anchor["official_issuer_host"] in {"sec.gov.bd", "bb.org.bd", "www.bb.org.bd", "dpp.gov.bd", "www.dpp.gov.bd", "scs.ssd.gov.bd", "nbr.gov.bd", "bdlaws.minlaw.gov.bd"}
            assert anchor["issuer_official_url"].startswith("https://" + anchor["official_issuer_host"] + "/")
        assert anchor["publication_date"]
        assert anchor["document_authentication_status"] != "FULLY_AUTHENTICATED"
        assert anchor["artifact_sha256"] is None


def test_stamp_duty_share_transfer_schedule_history_and_instrument_types() -> None:
    payload = load_register()
    rule = next(r for r in payload["rules"] if r["rule_id"] == "TR-002")
    assert len(rule["candidate_provisions"]) == 4
    events = {e["primary_record_id"]: e for e in rule["amendment_candidates"]}
    old = events["BD_FINANCE_ACT_26_2012_STAMP_SCHEDULE"]
    current = events["BD_FINANCE_ACT_13_2022_STAMP_SCHEDULE"]
    assert old["claimed_effective_from"] == "2012-07-01"
    assert old["claimed_effective_to"] == "2022-07-01"
    assert "Article 62(a)" in old["commencement_or_effect_note"]
    assert current["claimed_effective_from"] == "2022-07-01"
    assert "Article 61(a)" in current["commencement_or_effect_note"]
    assert "Article 5(b)(ii)" in current["commencement_or_effect_note"]
    assert "not automatic invalidity of title" in rule["rule_claim_assessment"]["assessment"]


def test_bida_usd_50000_requirement_is_conditional_and_version_sensitive() -> None:
    payload = load_register()
    rule = next(r for r in payload["rules"] if r["rule_id"] == "INC-006")
    assert len(rule["candidate_provisions"]) == 3
    assert rule["rule_claim_assessment"]["status"] == "CONDITIONAL_ADMINISTRATIVE_APPLICATION_REQUIREMENT; NOT_GENERAL_COMPANY_STATUTORY_MINIMUM"
    assert "not a universal minimum capital rule" in rule["rule_claim_assessment"]["assessment"]
    update = [e for e in rule["amendment_candidates"] if "29-May-2023" in e["instrument_title"]]
    assert len(update) == 1
    assert update[0]["claimed_effective_from"] is None
    assert update[0]["source_claim_status"] == "UPDATED_VERSION_REFERENCE_CONFIRMED_BY_BB; ORIGINAL_BIDA_PDF_NOT_RETRIEVED"
    assert update[0]["nlc_product_scope_status"] == "OUT_OF_SCOPE_RJSC_PRIVATE_LIMITED"


def test_bsec_quarterly_reporting_uses_financial_reporting_condition_4_not_cgc_condition_8() -> None:
    payload = load_register()
    rule = next(r for r in payload["rules"] if r["rule_id"] == "BSEC-001")
    assert rule["candidate_provisions"] == ["BSEC Notification No. BSEC/CMRRCD/2006-158/208/Admin/81 dated 20 June 2018, Conditions 4(1)–(3)"]
    event = rule["amendment_candidates"][0]
    assert event["primary_record_id"] == "BD_BSEC_FINANCIAL_REPORTING_NOTIFICATION_2018"
    assert event["claimed_effective_from"] is None
    assert "45 days" in event["commencement_or_effect_note"]
    assert "one month" in event["commencement_or_effect_note"]
    assert rule["rule_claim_assessment"]["non_binding_policy_watch"]["status"] == "PUBLIC_ANNOUNCEMENT_ONLY_NOT_LEGAL_AMENDMENT"


def test_vat_section_64_chain_rejects_universal_annual_return_claim() -> None:
    payload = load_register()
    rule = next(r for r in payload["rules"] if r["rule_id"] == "VAT-003")
    assert rule["rule_claim_assessment"]["status"] == "NO_UNIVERSAL_ANNUAL_RETURN_OBLIGATION_IDENTIFIED; CURRENT_S64_IS_PERIODIC"
    events = {e["primary_record_id"]: e for e in rule["amendment_candidates"]}
    assert events["BD_FINANCE_ACT_96_2026"]["claimed_effective_from"] == "2026-07-01"
    assert events["BD_FINANCE_ACT_96_2026"]["claimed_effective_to"] == "2026-10-01"
    ordinance = events["BD_VAT_AMENDMENT_ORDINANCE_38_2026"]
    act113 = events["BD_VAT_AMENDMENT_ACT_113_2026"]
    assert ordinance["claimed_effective_from"] == "2026-10-01"
    assert ordinance["superseded_by"] == "BD_VAT_AMENDMENT_ACT_113_2026"
    assert "REPEALED_BY_ACT_113_2026" in ordinance["current_status"]
    assert act113["claimed_effective_from"] == "2026-10-01"
    assert act113["primary_record_id"] == "BD_VAT_AMENDMENT_ACT_113_2026"
    assert "each tax period" in act113["commencement_or_effect_note"]
    assert events["BD_VAT_AMENDMENT_ACT_77_2026"]["rule_effect_status"] == "NO_DIRECT_CHANGE_TO_S64_RETURN_FREQUENCY"


def test_trade_license_claim_does_not_assume_31_march_expiry() -> None:
    payload = load_register()
    by_id = {rule["rule_id"]: rule for rule in payload["rules"]}
    for rule_id in ("TL-001", "TL-002"):
        assert len(by_id[rule_id]["candidate_provisions"]) == 2
    tl2 = by_id["TL-002"]
    assert tl2["rule_claim_assessment"]["status"] == "UNSUPPORTED_AS_UNIVERSAL_DEADLINE"
    city = next(e for e in tl2["amendment_candidates"] if e["primary_record_id"] == "BD_CITY_CORP_MODEL_TAX_SCHEDULE_2016")
    paur = next(e for e in tl2["amendment_candidates"] if e["primary_record_id"] == "BD_PAURASHAVA_MODEL_TAX_SCHEDULE_2014")
    assert "five years" in city["commencement_or_effect_note"]
    assert "30 September" in paur["commencement_or_effect_note"]
    assert "not necessarily the licence expiry date" in paur["compliance_deadline"]


def test_bangladesh_bank_2026_circular_supersedes_account_instructions() -> None:
    payload = load_register()
    rule = next(r for r in payload["rules"] if r["rule_id"] == "INC-005")
    assert len(rule["candidate_provisions"]) == 6
    events = [e for e in rule["amendment_candidates"] if e["primary_record_id"] == "BD_BB_FEFD2_CIRCULAR_12_2026"]
    assert len(events) == 1
    event = events[0]
    assert event["claimed_effective_from"] == "2026-11-12"
    assert "repeals existing GFET-2018 Vol.1" in event["commencement_or_effect_note"]
    assert "Chapter 9 share-issuance reporting" in event["commencement_or_effect_note"]


def test_bsec_code_provisions_and_current_female_director_deadline_are_traced() -> None:
    payload = load_register()
    by_id = {rule["rule_id"]: rule for rule in payload["rules"]}
    assert by_id["BSEC-002"]["candidate_provisions"] == ["Corporate Governance Code 2018 Condition 9(1)–(3)"]
    assert by_id["BSEC-003"]["candidate_provisions"] == ["Corporate Governance Code 2018 Condition 1(2)(a), as amended"]
    assert by_id["BSEC-004"]["candidate_provisions"] == ["Corporate Governance Code 2018 Condition 5(1)(a)"]
    bsec3 = by_id["BSEC-003"]["amendment_candidates"]
    latest = [event for event in bsec3 if event["primary_record_id"] == "BD_BSEC_FEMALE_ID_EXTENSION_2026"]
    assert len(latest) == 1
    assert latest[0]["compliance_deadline"] == "2026-12-31"
    assert "not the existence" in latest[0]["commencement_or_effect_note"]
    assert "Foreign Exchange Regulation Act 1947" in by_id["BSEC-004"]["unresolved_items"][0]


def test_2005_companies_amendment_is_only_an_unresolved_lead() -> None:
    payload = load_register()
    candidates = payload["unresolved_instrument_candidates"]
    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate["publication_date"] is None
    assert candidate["commencement_date"] is None
    assert candidate["primary_gazette_status"] == "NOT_LOCATED"
    assert candidate["status"].startswith("CANDIDATE_INSTRUMENT_IDENTITY_AND_ORIGINAL_GAZETTE_UNVERIFIED")


def test_companies_act_2020_amendments_are_not_conflated() -> None:
    payload = load_register()
    by_id = {r["rule_id"]: r for r in payload["rules"]}
    agm3_events = by_id["AGM-003"]["amendment_candidates"]
    act7 = [e for e in agm3_events if e["primary_record_id"] == "BD_ACT_7_2020"]
    act24 = [e for e in agm3_events if e["primary_record_id"] == "BD_ACT_24_2020"]
    assert act7 and act24
    assert "seal wording" in (act7[0]["commencement_or_effect_note"] or "")
    assert act7[0]["claimed_effective_from"] == "2020-02-25"
    assert act24[0]["claimed_effective_from"] == "2020-11-26"
    assert "85(1)(a)" in act24[0]["amended_provisions"]


def test_financial_reporting_act_2015_is_scoped_to_public_interest_entities() -> None:
    payload = load_register()
    rule = next(r for r in payload["rules"] if r["rule_id"] == "ACC-002")
    events = [
        event for event in rule["amendment_candidates"]
        if event["primary_record_id"] == "BD_ACT_16_2015_FINANCIAL_REPORTING"
    ]
    assert len(events) == 1
    event = events[0]
    assert event["amendment_clause_reference"] == "Financial Reporting Act 2015 s.62(b)"
    assert event["amended_provisions"] == [190]
    assert event["claimed_effective_from"] == "2015-09-09"
    assert "public interest entity" in event["commencement_or_effect_note"]
    assert event["rule_effect_status"] == "REQUIRES_PUBLIC_INTEREST_ENTITY_SCOPE_TEST_AND_COUNSEL_APPROVAL"


def test_all_non_null_candidate_dates_are_iso_calendar_dates() -> None:
    payload = load_register()
    for rule in payload["rules"]:
        for candidate in rule["amendment_candidates"]:
            for key in ("publication_date", "claimed_effective_from", "claimed_effective_to"):
                value = candidate.get(key)
            date_fields = {"publication_date", "claimed_effective_from", "claimed_effective_to"}
            assert date_fields <= candidate.keys()
            for key in date_fields:
                value = candidate[key]
                if value is not None:
                    date.fromisoformat(value)


def test_provision_gap_records_explain_missing_legal_mapping() -> None:
    payload = load_register()
    by_id = {rule["rule_id"]: rule for rule in payload["rules"]}
    expected = {
        "FX-001": "Exact statutory provision",
    }
    for rule_id, required_detail in expected.items():
        rule = by_id[rule_id]
        assert rule["missing_provision_candidate"] is True
        assert any(
            item.startswith("PROVISION GAP REMAINS:") and required_detail in item
            for item in rule["unresolved_items"]
        )


def test_vat_amendment_act_113_is_the_located_current_s64_source() -> None:
    payload = load_register()
    vat = next(rule for rule in payload["rules"] if rule["rule_id"] == "VAT-003")
    assert any(
        item.startswith("CURRENT LAW UPDATE:")
        and "Act No. 113 of 2026" in item
        and "Original-byte SHA-256 is pending acquisition" in item
        for item in vat["unresolved_items"]
    )
    act113 = next(
        item for item in vat["amendment_candidates"]
        if item["primary_record_id"] == "BD_VAT_AMENDMENT_ACT_113_2026"
    )
    assert act113["claimed_effective_from"] == "2026-10-01"
    assert "CURRENT_S64_SOURCE" in act113["rule_effect_status"]
    assert "each tax period" in act113["commencement_or_effect_note"]
    assert "REPEALED" in next(
        item["rule_effect_status"] for item in vat["amendment_candidates"]
        if item["primary_record_id"] == "BD_VAT_AMENDMENT_ORDINANCE_38_2026"
    )
    assert vat["issuer_document_authentication_status"] == "NOT_INDEPENDENTLY_VERIFIED"
    assert vat["legal_effect_status"] == "REQUIRES_QUALIFIED_BANGLADESH_LEGAL_REVIEW"


def test_amendment_history_coverage_counters_match_rule_records() -> None:
    payload = load_register()
    rules = payload["rules"]
    coverage = payload["coverage"]
    assert coverage["located_primary_record_anchors"] == len(payload["located_primary_record_anchors"])
    assert coverage["amendment_candidate_entries"] == sum(len(rule["amendment_candidates"]) for rule in rules)
    assert coverage["rules_with_amendment_candidates"] == sum(bool(rule["amendment_candidates"]) for rule in rules)
    assert coverage["rules_without_amendment_candidates"] == sum(not rule["amendment_candidates"] for rule in rules)


def test_bsec_and_bida_source_identity_and_version_gaps_remain_explicit() -> None:
    payload = load_register()
    by_id = {rule["rule_id"]: rule for rule in payload["rules"]}
    assert by_id["BSEC-001"]["missing_provision_candidate"] is False
    assert any("SOURCE IDENTITY CONFLICT:" in item for item in by_id["BSEC-001"]["unresolved_items"])
    assert by_id["INC-006"]["missing_provision_candidate"] is False
    assert any(item.startswith("SOURCE UPDATE:") and "29-May-2023" in item for item in by_id["INC-006"]["unresolved_items"])
    assert by_id["BSEC-001"]["operative_interval"]["from"] is None
    assert by_id["INC-006"]["operative_interval"]["from"] is None


def test_tr002_share_transfer_stamp_duty_is_instrument_specific() -> None:
    payload = load_register()
    rule = next(r for r in payload["rules"] if r["rule_id"] == "TR-002")
    assert rule["missing_provision_candidate"] is False
    assert any("Article 61(a)" in item for item in rule["candidate_provisions"])
    assert any("Article 5(b)(ii)" in item for item in rule["candidate_provisions"])
    events = {event["primary_record_id"]: event for event in rule["amendment_candidates"]}
    assert events["BD_FINANCE_ACT_26_2012_STAMP_SCHEDULE"]["claimed_effective_from"] == "2012-07-01"
    assert events["BD_FINANCE_ACT_13_2022_STAMP_SCHEDULE"]["claimed_effective_from"] == "2022-07-01"
    assert rule["operative_interval"]["from"] is None
    assert any(item.startswith("SOURCE CORRECTION:") and "Finance Act 2022" in item for item in rule["unresolved_items"])


def test_agm003_records_historical_section85_notice_version_candidate():
    rule = next(r for r in load_register()["rules"] if r["rule_id"] == "AGM-003")
    assert rule["candidate_provisions"] == ["85(1)(a)"]
    amendment = next(
        item for item in rule["amendment_candidates"]
        if item["primary_record_id"] == "BD_ACT_24_2020"
    )
    assert amendment["amendment_clause_reference"].endswith("section 5")
    assert amendment["publication_date"] == "2020-11-26"
    assert amendment["gazette_artifact_url"].endswith("37932_40268.pdf")
    assert rule["operative_interval"]["from"] is None
    assert rule["legal_effect_status"] == "REQUIRES_QUALIFIED_BANGLADESH_LEGAL_REVIEW"


def test_ar001_records_share_capital_and_both_section36_time_requirements():
    rule = next(r for r in load_register()["rules"] if r["rule_id"] == "AR-001")
    assert {"36(1)", "36(3)"}.issubset(rule["candidate_provisions"])
    implementation = rule["engine_implementation_status"]
    assert implementation["applicability"] == "verified_company_having_share_capital"
    assert implementation["trigger"] == "first_or_only_ordinary_general_meeting_in_calendar_year"
    assert "18 months" in implementation["periods"][0]["candidate"]
    assert "21 days" in implementation["periods"][1]["candidate"]


def test_acc001_and_acc002_keep_presentation_and_filing_events_separate():
    rules = {r["rule_id"]: r for r in load_register()["rules"]}
    acc1 = rules["ACC-001"]
    acc2 = rules["ACC-002"]
    assert {"183(1)", "183(3)", "183(6)"}.issubset(acc1["candidate_provisions"])
    assert "s.184" in acc1["engine_implementation_status"]["related_but_distinct"]
    assert {"190(1)", "190(2)"}.issubset(acc2["candidate_provisions"])
    assert "laid before" in acc2["engine_implementation_status"]["first_trigger"]
    assert "last day" in acc2["engine_implementation_status"]["alternative_trigger"]
    assert acc2["operative_interval"]["from"] is None


def test_nlc_source_acquisition_excludes_explicitly_out_of_scope_bida_candidate():
    import runpy

    acquire = runpy.run_path(str(ROOT / "tools/acquire_85_rule_source_artifacts.py"))
    candidates, exclusions = acquire["source_candidates"]({
        "located_primary_record_anchors": [],
        "rules": [{
            "rule_id": "INC-006",
            "primary_instrument": {
                "url": "https://issuer.example/rjsc-gazette.pdf",
                "source_id": "RJSC-SOURCE",
            },
            "amendment_candidates": [{
                "instrument_title": "BIDA work-permit procedure",
                "official_text_url": "https://www.bida.gov.bd/storage/app/media/pdf/Guideline2023.pdf",
                "primary_record_id": "BIDA-WORK-PERMIT",
                "nlc_product_scope_status": "OUT_OF_SCOPE_RJSC_PRIVATE_LIMITED",
                "nlc_product_scope_reason": "BIDA work-permit procedure is outside RJSC private-limited compliance scope.",
            }],
        }],
        "unresolved_instrument_candidates": [],
    })

    assert [item["url"] for item in candidates] == [
        "https://issuer.example/rjsc-gazette.pdf"
    ]
    assert len(exclusions) == 1
    assert exclusions[0]["rule_id"] == "INC-006"
    assert exclusions[0]["scope_status"] == "OUT_OF_SCOPE_RJSC_PRIVATE_LIMITED"
    assert exclusions[0]["url"].startswith("https://www.bida.gov.bd/")


def test_live_inc006_updated_bida_pdf_is_excluded_from_nlc_source_acquisition():
    import runpy

    acquire = runpy.run_path(str(ROOT / "tools/acquire_85_rule_source_artifacts.py"))
    candidates, exclusions = acquire["source_candidates"](load_register())
    excluded_url = "https://www.bida.gov.bd/storage/app/media/pdf/Guideline2023.pdf"

    assert excluded_url not in {item["url"] for item in candidates}
    assert any(
        item["rule_id"] == "INC-006"
        and item["url"] == excluded_url
        and item["scope_status"] == "OUT_OF_SCOPE_RJSC_PRIVATE_LIMITED"
        for item in exclusions
    )
