# FRC Gazette binary recovery and permanent archive — 18 December 2026

**Repository:** `nazmulbijoy9105-coder/nlc_platform`  
**Branch:** `research/dual-gate-accountability-dossier-20261215`  
**Workflow run:** [50368099472](https://github.com/nazmulbijoy9105-coder/nlc_platform/actions/runs/50368099472)  
**Binary archive commit:** `2f1d3100`  
**Source-version ledger update commit:** `5033a0be`  
**Archive directory:** `docs/research/source_archive/fra_frc/`

## 1. Result

All six FRC PIE threshold/workforce Gazette source files previously missing from the 56-file Actions artifact were fetched from their exact official DPP / Legislative Division source URLs by a GitHub Actions runner, validated as PDF binaries, SHA-256 hashed from the exact downloaded bytes, and committed as permanent binary files on the research branch.

- 6/6 source URLs returned HTTP 200.
- 6/6 files passed the PDF magic-byte check and were larger than 5 KB.
- 6/6 files were parsed by Poppler; page counts recorded.
- 5/6 files matched the expected numeric instrument/year markers in extracted text.
- SRO 291/2023 binary SHA-256, byte count, PDF signature and two-page structure were independently rechecked on 19-Dec-2026. Both pages were rendered and visually inspected. This confirms the Gazette title/date and SRO 291-Ain/2023 identifier, and exposes a prior Gazette page-reference error: the printed pages are 14639-14640, not 14111-14112. Bengali text extraction failed to detect the numeric markers; this is recorded as an extraction false negative, not evidence of a bad PDF. Official-register reconciliation and counsel interpretation remain pending.
- The SHA-256 values prove byte identity for the archived files; they do not prove legal interpretation, operative effect, completeness, or counsel approval.

## 2. Archived binary inventory

| Source ID | Gazette / instrument | Pages | Bytes | SHA-256 | Binary/content status |
|---|---|---:|---:|---|---|
| BD_FRC_SRO_179_2020_PIE_THRESHOLDS | SRO 179/FRC/FRM/Notification/2020-01; Gazette 6-Jul-2020, p.6771; instrument dated 11-Mar-2020 | 1 | 298,252 | `29bf3c38dd1b6e1c7bcb51a957eb7a19b827a516d4f96de84c33b42e86396fb6` | PDF valid; markers match |
| BD_FRC_SRO_34_2023_PIE_REVENUE | SRO 34-Ain/2023; Gazette 16-Feb-2023, p.2325; instrument dated 8-Feb-2023 | 1 | 86,758 | `e086707701f5e3f640fbe16b822aabf5a7ca2730cc3648b261d7835b573e02db` | PDF valid; markers match |
| BD_FRC_SRO_35_2023_PIE_ASSETS | SRO 35-Ain/2023; Gazette 16-Feb-2023, p.2327; instrument dated 8-Feb-2023 | 1 | 86,818 | `4258ddd93fe34ff83ffc6628eb548159c8458fe62439aa6962c8f85b2382dc30` | PDF valid; markers match |
| BD_FRC_SRO_36_2023_PIE_LIABILITIES | SRO 36-Ain/2023; Gazette 16-Feb-2023, p.2329; instrument dated 8-Feb-2023 | 1 | 86,688 | `6ca7acb6715bf9bbb5209cf10492e83b2d98948bf089377c0f9e27a288076fcc` | PDF valid; markers match |
| BD_FRC_SRO_223_2023_PIE_EMPLOYEE_RULE_DRAFT | Draft SRO 223-Ain/2023; Gazette 26-Jul-2023, pp.9975–9976; instrument dated 12-Jul-2023 | 2 | 100,085 | `055ba69a3570983b0322c246ff65a52e56667fd2af08cdf997d395eb731630ee` | PDF valid; markers match; draft only |
| BD_FRC_SRO_291_2023_PIE_EMPLOYEE_RULE_FINAL | SRO 291-Ain/2023; Gazette 23-Oct-2023, printed pp.14639–14640 (corrected 19-Dec-2026 by visual review); instrument dated 19-Oct-2023 | 2 | 111,257 | `beec9f53f5ed2dd584ffdc568f29d194c4593e4f09396fab18ccb4c5fc2e2072` | PDF valid; SHA-256/bytes/pages independently matched; rendered pages visually confirm SRO number/title/date; official-register/counsel review pending |

## 3. Permanent file paths

- `docs/research/source_archive/fra_frc/BD_FRC_SRO_179_2020_Gazette.pdf`
- `docs/research/source_archive/fra_frc/BD_FRC_SRO_34_2023_Gazette.pdf`
- `docs/research/source_archive/fra_frc/BD_FRC_SRO_35_2023_Gazette.pdf`
- `docs/research/source_archive/fra_frc/BD_FRC_SRO_36_2023_Gazette.pdf`
- `docs/research/source_archive/fra_frc/BD_FRC_SRO_223_2023_DRAFT_Gazette.pdf`
- `docs/research/source_archive/fra_frc/BD_FRC_SRO_291_2023_FINAL_Gazette.pdf`
- `docs/research/source_archive/fra_frc/FRC_GAZETTE_BINARY_MANIFEST.json`

The manifest records the exact official URL, final URL, HTTP status, content type, byte count, SHA-256, PDF page count, extracted-text marker result, and legal-status caveat for each file.

## 4. Instrument distinctions that must be preserved

1. SRO 179/2020 is the earlier PIE threshold notification. Its instrument date (11-Mar-2020) is distinct from the Gazette publication date (6-Jul-2020).
2. SRO 34/2023 is the revenue threshold instrument (Tk 50 crore); do not mislabel it as SRO 04/2023 based on the erroneous third-party ICAB extract.
3. SRO 35/2023 is the assets threshold instrument (Tk 30 crore).
4. SRO 36/2023 is the liabilities-excluding-equity threshold instrument (Tk 10 crore).
5. SRO 223/2023 is a draft proposal, not the operative final workforce regulation.
6. SRO 291/2023 is the final workforce regulation. The 19-Dec-2026 visual review resolves the numeric-marker false negative for basic identity: the archived page images show the Bangladesh Gazette Extra issue dated 23-Oct-2023 and SRO 291-Ain/2023 dated 19-Oct-2023. The printed pages are 14639-14640; the prior 14111-14112 reference was wrong. The visual check does not replace an official-register cross-check, qualified Bangla interpretation or counsel approval.

## 5. Remaining gates

- **Binary acquisition and permanent archival:** PASS for all six files.
- **PDF structural validation:** PASS for all six.
- **SHA-256 capture:** PASS for all six.
- **Extracted numeric marker check:** PASS for five; SRO 291 text-extraction marker check is a recorded false negative, resolved for basic identity by visual page review on 19-Dec-2026.
- **Legal authenticity and operative-effect review:** NOT CERTIFIED; independent Bangladesh counsel review remains necessary.
- **Temporal PIE applicability / interaction with Companies Act 1994 s.190(1A):** OPEN; do not infer a single static PIE threshold for all reporting periods.
- **Draft-to-final relation:** preserve SRO 223 as draft and SRO 291 as final.

No production code, migrations, release flags, production data, or deployments were changed by this operation. The work was confined to the research branch and its research source archive.
