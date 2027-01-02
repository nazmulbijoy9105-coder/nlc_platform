# PIE threshold boundary test plan — v1

**Purpose:** synthetic legal-rule boundary tests for ACC-002-L2.  
**Classification:** test specification only; no real-company data; not legal gold labels.  
**Status:** source set substantially identified; counsel approval and binary/hash archival pending.

## 1. Operative source set currently identified

- FRA 2015 s.2(8): status categories; annual-revenue route based on prior financial year; combined route based on any two of workforce, total assets and liabilities excluding shareholders' equity.
- SRO 179/2020: revenue Tk 5 crore; assets Tk 3 crore; liabilities excluding equity Tk 1 crore. Official DPP PDF: https://www.dpp.gov.bd/upload_file/gazettes/36269_13623.pdf. Instrument date 11-Mar-2020; Gazette publication 06-Jul-2020.
- SRO 34/2023: annual revenue Tk 50 crore. Official DPP PDF: https://www.dpp.gov.bd/upload_file/gazettes/47829_74988.pdf. Instrument date 08-Feb-2023; Gazette publication 16-Feb-2023; immediate effect.
- SRO 35/2023: assets Tk 30 crore. Official Legislative Division Gazette PDF: https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com/n/axvjbnqprylg/b/V2Ministry/o/office-legislativediv/2024/12/2a691fffc1b343289e09581107d8fa42.pdf. Instrument date 08-Feb-2023; Gazette publication 16-Feb-2023; immediate effect.
- SRO 36/2023: liabilities excluding shareholders' equity Tk 10 crore. Official Legislative Division Gazette PDF: https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com/n/axvjbnqprylg/b/V2Ministry/o/office-legislativediv/2024/12/36a73b90080f44268ac5190e528b5426.pdf. Instrument date 08-Feb-2023; Gazette publication 16-Feb-2023; immediate effect.
- SRO 291/2023 final minimum-workforce regulation: 50 persons; includes permanent, temporary, casual, contractual and outsourced paid/profit-sharing persons; FRC may demand records, scrutinise and list the entity. Final Gazette PDF: https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com/n/axvjbnqprylg/b/V2Ministry/o/office-legislativediv/2024/12/6b58fbfa0e4445979d64ab02ba3248ff.pdf. Instrument date 19-Oct-2023; Gazette publication 23-Oct-2023.

## 2. Provisional logic to test — not a final legal conclusion

1. Status-based statutory routes must be tested independently; if a category is established, revenue/size thresholds are not needed for that route.
2. Revenue route: annual revenue must exceed the operative threshold for the applicable period. The Act's verb is 'exceeds'; equality is a negative boundary under the provisional literal reading.
3. Combined route: any two of the three criteria (minimum workforce, total assets exceeding the prescribed threshold, total liabilities excluding equity exceeding the prescribed threshold).
4. Workforce threshold under final SRO 291/2023 is a minimum of 50 persons. Because the rule includes several forms of engagement, a payroll-only headcount may be incomplete.
5. FRC can demand supporting records, scrutinise them and list the entity as a PIE. Whether listing is constitutive or declaratory/evidentiary must be resolved by counsel before converting candidate criteria satisfaction into final PIE status.
6. Threshold transition: SRO 34/35/36 of 2023 each state immediate effect. The correct threshold for a reporting period whose prior-year measurement date straddles the 16-Feb-2023 transition must be counsel-adjudicated. Do not select a threshold solely from assessment date or data ingestion date.

## 3. Synthetic test vectors

| ID | Prior-year revenue | Workforce | Assets | Liabilities ex equity | Period / challenge | Required expected state before counsel signoff |
|---|---:|---:|---:|---:|---|---|
| PIE-T01 | Tk 50,000,000 | 0 | Tk 0 | Tk 0 | Prior-year test under SRO 179/2020; revenue equals Tk 5 crore | `BOUNDARY_REVIEW`; equality does not satisfy 'exceeds' on literal reading |
| PIE-T02 | Tk 50,000,001 | 0 | Tk 0 | Tk 0 | Prior-year test under SRO 179/2020 | `REVENUE_ROUTE_CANDIDATE_SATISFIED`; FRC/status review required |
| PIE-T03 | Tk 500,000,000 | 0 | Tk 0 | Tk 0 | Prior-year test under SRO 34/2023; revenue equals Tk 50 crore | `BOUNDARY_REVIEW`; equality does not satisfy 'exceeds' on literal reading |
| PIE-T04 | Tk 500,000,001 | 0 | Tk 0 | Tk 0 | Prior-year test under SRO 34/2023 | `REVENUE_ROUTE_CANDIDATE_SATISFIED`; FRC/status review required |
| PIE-T05 | Below threshold | 50 | Tk 300,000,000 | Tk 100,000,000 | Combined route: workforce equals 50; assets/liabilities equal thresholds | `COMBINED_ROUTE_BOUNDARY_REVIEW`; asset/liability equality does not exceed thresholds; only workforce criterion passes |
| PIE-T06 | Below threshold | 50 | Tk 300,000,001 | Tk 0 | Combined route: workforce and assets pass | `COMBINED_ROUTE_CANDIDATE_SATISFIED`; FRC scrutiny/listing status must be resolved |
| PIE-T07 | Below threshold | 49 | Tk 300,000,001 | Tk 100,000,001 | Combined route: assets and liabilities pass | `COMBINED_ROUTE_CANDIDATE_SATISFIED`; workforce not required if any-two interpretation confirmed; FRC status still reviewed |
| PIE-T08 | Below threshold | 50 | Tk 0 | Tk 100,000,001 | Combined route: workforce and liabilities pass | `COMBINED_ROUTE_CANDIDATE_SATISFIED`; FRC status still reviewed |
| PIE-T09 | Below threshold | Unknown | Tk 300,000,001 | Tk 0 | Employee records incomplete; only one known size criterion | `PIE_STATUS_UNRESOLVED`; do not infer employee criterion false |
| PIE-T10 | Below threshold | 49 | Tk 300,000,001 | Tk 0 | Employee count complete and below 50; only one criterion passes | `COMBINED_ROUTE_NOT_SATISFIED` if source versions and all facts are complete |
| PIE-T11 | Any | Any | Any | Any | Status route: bank, insurer, securities-reporting issuer, financial institution or microcredit institution | `STATUS_ROUTE_REVIEW`; require category-specific primary evidence |
| PIE-T12 | Any | Any | Any | Any | Threshold transition: prior-year financial period ends before/after 16-Feb-2023 but PIE determination occurs later | `TEMPORAL_RULE_UNRESOLVED`; counsel must identify operative threshold selection rule |

Values are synthetic. The figures are in Bangladeshi taka. T05/T06/T07/T08 depend on the exact statutory 'any two' reading; T07 in particular tests whether employee threshold is only one of the three criteria. FRC listing's legal effect is a separate unresolved interpretation and is not assumed.

## 4. Evidence requirements for the workforce criterion

- Full workforce population, not just employees appearing on a single payroll report.
- Employment and engagement records covering permanent, temporary, casual, contractual and outsourced paid/profit-sharing persons.
- Effective dates, payroll registers, wage books, employment registers, contract schedules, outsourcing agreements, profit-sharing arrangements and relevant accounting records.
- Headcount calculation methodology and snapshot date aligned to the prior financial-year end.
- Any FRC information request, response, scrutiny record and PIE listing/determination.
- Contradictions between payroll, employment register, outsourcing vendor schedules and financial statements must be retained as contradictions, not silently reconciled.

## 5. Required gold-standard adjudication

Before the vectors can be used as benchmark labels, two independent qualified reviewers must determine:

1. whether each SRO threshold applies by the relevant financial-year reference date or by another legally correct temporal rule;
2. whether the 'any two' formula operates exactly as modelled across the three criteria;
3. whether the final SRO 291 regulation's FRC listing process is constitutive, declaratory, evidentiary or administrative for legal PIE status;
4. how the statutory categories under FRA s.2(8)(a) and (b) interact with the threshold routes;
5. whether threshold equality is excluded by the word 'exceeds' in each relevant route;
6. what evidence is sufficient to establish workforce, revenue, assets and liabilities.

## 6. Metrics enabled by this test set

- threshold-boundary accuracy;
- temporal threshold selection accuracy;
- combined-route logic accuracy;
- missing-workforce abstention rate;
- false PIE and missed PIE classification rates;
- FRC-listing state precision/recall after counsel determines its legal significance;
- evidence-dependency recall for payroll, outsourced workforce and accounting records.

These are planned metrics. No results have been computed and no empirical effectiveness claim is supported by these synthetic vectors.