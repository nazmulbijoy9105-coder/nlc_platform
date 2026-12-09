"""Official Bangladesh legal-source catalogue.

These records identify primary-source publication locations. Finding an official
source URL does not itself verify a rule's exact provision, amendment history,
transitional effect or legal interpretation. Rule-level legal status stays
UNVERIFIED until those checks are completed.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PrimarySourceRecord:
    source_id: str
    instrument_title: str
    official_uri: str
    issuing_authority: str
    instrument_number: str | None = None
    enactment_date: str | None = None
    commencement_date: str | None = None
    source_notes: str = "Official source located; provision-level and temporal validation pending."


PRIMARY_SOURCE_CATALOGUE: dict[str, PrimarySourceRecord] = {
    "COMPANIES_ACT_1994": PrimarySourceRecord(
        "COMPANIES_ACT_1994", "Companies Act 1994 (Act XVIII of 1994)",
        "https://bdlaws.minlaw.gov.bd/act-788.html", "Ministry of Law, Justice and Parliamentary Affairs",
        "Act XVIII of 1994", "1994-09-12", "1994-12-01",
        "Official Bangla Act text; commencement date stated in section 1 footnote/SRO 321-Law/1994.",
    ),
    "INCOME_TAX_ACT_2023": PrimarySourceRecord(
        "INCOME_TAX_ACT_2023", "Income Tax Act 2023 (Act XII of 2023)",
        "https://bdlaws.minlaw.gov.bd/act-1429.html", "National Board of Revenue / Ministry of Law",
        "Act XII of 2023", "2023-06-22", "2023-06-22",
        "Official Bangla Act text; section 1 states immediate commencement. Official authentic English text is also published in the Bangladesh Gazette.",
    ),
    "INCOME_TAX_AUTHENTIC_ENGLISH_2025": PrimarySourceRecord(
        "INCOME_TAX_AUTHENTIC_ENGLISH_2025", "Income Tax Act 2023 — Authentic English Text",
        "https://bdlaws.minlaw.gov.bd/upload/act/2026-01-18-15-24-07-123.-Income-tax-Act%2C-2023.pdf",
        "National Board of Revenue", "S.R.O. 404-Law/2025", "2025-10-08", None,
        "Official Gazette authentic English text; source is not a substitute for later amendments.",
    ),
    "INCOME_TAX_FINANCE_YEAR_ACT_2026_89": PrimarySourceRecord(
        "INCOME_TAX_FINANCE_YEAR_ACT_2026_89", "Finance (2025-2026 Fiscal Year) Act 2026 (Act 89 of 2026)",
        "https://bdlaws.minlaw.gov.bd/act-1718.html", "Government of Bangladesh",
        "Act 89 of 2026", "2026-04-10", None,
        "Official amendment source; exact section-level changes and applicable dates must be mapped to each Income Tax rule.",
    ),
    "VAT_ACT_2012": PrimarySourceRecord(
        "VAT_ACT_2012", "Value Added Tax and Supplementary Duty Act 2012 (Act 47 of 2012)",
        "https://bdlaws.minlaw.gov.bd/act-1106.html", "National Board of Revenue / Ministry of Law",
        "Act 47 of 2012", None, None,
        "Official consolidated Act page; amendment footnotes show later amendments including sections 2 and 64.",
    ),
    "VAT_AMENDMENT_ACT_2026_77": PrimarySourceRecord(
        "VAT_AMENDMENT_ACT_2026_77", "Value Added Tax and Supplementary Duty (Amendment) Act 2026",
        "https://bdlaws.minlaw.gov.bd/act-1706.html", "Government of Bangladesh",
        "Act 77 of 2026", "2026-04-10", "2025-01-09",
        "Official Act; amended section 2 turnover thresholds are stated to take effect from 9 January 2025.",
    ),
    "FINANCE_YEAR_ACT_2026_89_VAT": PrimarySourceRecord(
        "FINANCE_YEAR_ACT_2026_89_VAT", "Finance (2025-2026 Fiscal Year) Act 2026 — VAT amendments",
        "https://bdlaws.minlaw.gov.bd/act-1718.html", "Government of Bangladesh",
        "Act 89 of 2026", "2026-04-10", None,
        "Official source for VAT amendments; map the exact amended section and commencement before use.",
    ),
    "FINANCE_ACT_2026_96_VAT": PrimarySourceRecord(
        "FINANCE_ACT_2026_96_VAT", "Finance Act 2026 — VAT amendments",
        "https://bdlaws.minlaw.gov.bd/act-1725.html", "Government of Bangladesh",
        "Act 96 of 2026", "2026-06-30", "2026-07-01",
        "Official Act; VAT changes include section 64-related amendments effective 1 July 2026 before the later Act 113 amendment.",
    ),
    "VAT_AMENDMENT_ACT_2026_113": PrimarySourceRecord(
        "VAT_AMENDMENT_ACT_2026_113", "Value Added Tax and Supplementary Duty (Amendment) Act 2026",
        "https://bdlaws.minlaw.gov.bd/upload/act/2026-11-26-10-27-01-Act-No.-113-of-2026.pdf",
        "Government of Bangladesh", "Act 113 of 2026", "2026-11-22", "2026-10-01",
        "Official Gazette; replaces VAT Act 2012 section 64 with effect from 1 October 2026. The superseded 2026 Ordinance 38 is not treated as the current instrument.",
    ),
    "LABOUR_ACT_2006": PrimarySourceRecord(
        "LABOUR_ACT_2006", "Bangladesh Labour Act 2006 (Act 42 of 2006)",
        "https://bdlaws.minlaw.gov.bd/act-952.html", "Ministry of Labour and Employment",
        "Act 42 of 2006", "2006-10-11", None,
        "Official Act text; individual section commencement and subsequent amendment history still require rule-level review.",
    ),
    "LABOUR_AMENDMENT_ACT_2026_43": PrimarySourceRecord(
        "LABOUR_AMENDMENT_ACT_2026_43", "Bangladesh Labour (Amendment) Act 2026",
        "https://bdlaws.minlaw.gov.bd/act-1672.html", "Government of Bangladesh",
        "Act 43 of 2026", "2026-04-10", None,
        "Official amendment source; relevant amendments must be reconciled with Labour Rules 2015 and transitional provisions.",
    ),
    "STAMP_ACT_1899": PrimarySourceRecord(
        "STAMP_ACT_1899", "Stamp Act 1899 (Act II of 1899)",
        "https://bdlaws.minlaw.gov.bd/act-77.html", "Government of Bangladesh",
        "Act II of 1899", "1899-01-27", "1899-07-01",
        "Official Act text; current Schedule I rates and amendments must be resolved for each instrument type.",
    ),
    "FOREIGN_EXCHANGE_REGULATION_ACT_1947": PrimarySourceRecord(
        "FOREIGN_EXCHANGE_REGULATION_ACT_1947", "Foreign Exchange Regulation Act 1947 (Act VII of 1947)",
        "https://bdlaws.minlaw.gov.bd/act-218.html", "Bangladesh Bank / Government of Bangladesh",
        "Act VII of 1947", "1947-03-11", None,
        "Official Act text; applicable Bangladesh Bank directions, GFET and circulars must be captured separately.",
    ),
    "CITY_CORPORATION_ACT_2009": PrimarySourceRecord(
        "CITY_CORPORATION_ACT_2009", "Local Government (City Corporation) Act 2009 (Act 60 of 2009)",
        "https://bdlaws.minlaw.gov.bd/act-1026.html", "Local Government Division",
        "Act 60 of 2009", "2009-10-15", None,
        "Official Act text; municipal licence powers and current local rules require provision-level validation.",
    ),
    "CITY_CORPORATION_AMENDMENT_ACT_2026_61": PrimarySourceRecord(
        "CITY_CORPORATION_AMENDMENT_ACT_2026_61", "Local Government (City Corporation) (Amendment) Act 2026",
        "https://bdlaws.minlaw.gov.bd/act-1690.html", "Government of Bangladesh",
        "Act 61 of 2026", "2026-04-10", None,
        "Official amendment source; check any effect on trade-licence requirements and transitional provisions.",
    ),
    "PAURASHAVA_ACT_2009": PrimarySourceRecord(
        "PAURASHAVA_ACT_2009", "Local Government (Paurashava) Act 2009 (Act 58 of 2009)",
        "https://bdlaws.minlaw.gov.bd/act-1024.html", "Local Government Division",
        "Act 58 of 2009", "2009-10-06", None,
        "Official Act text; municipal licence powers and current local rules require provision-level validation.",
    ),
    "PAURASHAVA_AMENDMENT_ACT_2026_60": PrimarySourceRecord(
        "PAURASHAVA_AMENDMENT_ACT_2026_60", "Local Government (Paurashava) (Amendment) Act 2026",
        "https://bdlaws.minlaw.gov.bd/act-1689.html", "Government of Bangladesh",
        "Act 60 of 2026", "2026-04-10", None,
        "Official amendment source; check any effect on trade-licence requirements and transitional provisions.",
    ),
    "GFET_2018_VOLUME_1": PrimarySourceRecord(
        "GFET_2018_VOLUME_1", "Guidelines for Foreign Exchange Transactions 2018, Volume 1",
        "https://www.bb.org.bd/feidportal/guidelines/fullguide_v1.pdf", "Bangladesh Bank, Foreign Exchange Policy Department",
        "FE Circular No. 08 of 2018", "2018-03-04", None,
        "Official Bangladesh Bank GFET 2018 Volume 1; instructions are stated as at 30 November 2017 and must be read with later circulars.",
    ),
    "BANGLADESH_BANK_FDI_PORTAL": PrimarySourceRecord(
        "BANGLADESH_BANK_FDI_PORTAL", "Bangladesh Bank Foreign Investment and Financing Portal",
        "https://www.bb.org.bd/feidportal/fdi.php", "Bangladesh Bank, Foreign Exchange Investment Department",
        None, None, None,
        "Official regulator portal summarising FE Circular No. 10 of 21 June 2023 and FEID Circular No. 1 of 27 January 2025; retrieve and map each underlying circular before rule validation.",
    ),
    "BSEC_CGC_2018": PrimarySourceRecord(
        "BSEC_CGC_2018", "BSEC Corporate Governance Code 2018",
        "https://www.sec.gov.bd/slaws/Corporate_Governance_Code_10.06.2018.pdf",
        "Bangladesh Securities and Exchange Commission", "Notification BSEC/CMRRCD/2006-158/207/Admin/80",
        "2018-06-03", "2018-06-10",
        "Official BSEC Gazette notification; listed-issuer scope and subsequent amendments must be evaluated.",
    ),
    "BSEC_CGC_AMENDMENT_2024": PrimarySourceRecord(
        "BSEC_CGC_AMENDMENT_2024", "BSEC Corporate Governance Code amendment — female independent director",
        "https://sec.gov.bd/storage/laws/Notification_17.04.2024.pdf",
        "Bangladesh Securities and Exchange Commission",
        "Notification BSEC/CMRRCD/2009-193/76/PRD/151", "2024-04-04", "2024-04-29",
        "Official Gazette amendment; exact applicable deadline and any later extension require verification.",
    ),
}


def source_records_for_law(law: str) -> tuple[PrimarySourceRecord, ...]:
    text = law.lower()
    selected: list[str] = []
    if "companies act 1994" in text:
        selected.append("COMPANIES_ACT_1994")
    if "income tax act 2023" in text:
        selected.extend(("INCOME_TAX_ACT_2023", "INCOME_TAX_AUTHENTIC_ENGLISH_2025", "INCOME_TAX_FINANCE_YEAR_ACT_2026_89"))
    if "value added tax" in text or "vat" in text:
        selected.extend(("VAT_ACT_2012", "VAT_AMENDMENT_ACT_2026_77", "FINANCE_YEAR_ACT_2026_89_VAT", "FINANCE_ACT_2026_96_VAT", "VAT_AMENDMENT_ACT_2026_113"))
    if "bangladesh labour act 2006" in text or "labour rules 2015" in text:
        selected.extend(("LABOUR_ACT_2006", "LABOUR_AMENDMENT_ACT_2026_43"))
    if "stamp act 1899" in text:
        selected.append("STAMP_ACT_1899")
    if "foreign exchange regulation act 1947" in text:
        selected.append("FOREIGN_EXCHANGE_REGULATION_ACT_1947")
    if "gfet" in text or "fe circular" in text or "feid circular" in text:
        selected.extend(("GFET_2018_VOLUME_1", "BANGLADESH_BANK_FDI_PORTAL"))
    if "city corporation" in text:
        selected.extend(("CITY_CORPORATION_ACT_2009", "CITY_CORPORATION_AMENDMENT_ACT_2026_61"))
    if "paurashava" in text or "municipality" in text:
        selected.extend(("PAURASHAVA_ACT_2009", "PAURASHAVA_AMENDMENT_ACT_2026_60"))
    if "bsec" in text or "corporate governance code" in text:
        selected.extend(("BSEC_CGC_2018", "BSEC_CGC_AMENDMENT_2024"))
    return tuple(PRIMARY_SOURCE_CATALOGUE[key] for key in dict.fromkeys(selected))
