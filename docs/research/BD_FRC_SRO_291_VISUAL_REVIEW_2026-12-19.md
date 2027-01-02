# SRO 291-Ain/2023 — independent binary and visual page review

**Review date:** 19 December 2026  
**Repository:** \`nazmulbijoy9105-coder/nlc_platform\`  
**Branch:** \`research/dual-gate-accountability-dossier-20261215\`  
**Verification commit:** \`529ae3bd2d5cbf24bf4072dbe5c1c07b9719bd60\`  
**Actions run:** https://github.com/nazmulbijoy9105-coder/nlc_platform/actions/runs/50372116878  
**Artifact:** \`frc-gazette-independent-verification\` (ID \`17260047867\`)

## 1. Binary verification

The independent workflow checked all six archived FRC Gazette PDFs from the Git checkout. For each file it recomputed SHA-256, byte count, PDF signature and page count against the manifest. All six matched. The SRO 291 binary remains 111,257 bytes, SHA-256:

\`beec9f53f5ed2dd584ffdc568f29d194c4593e4f09396fab18ccb4c5fc2e2072\`

The run report records \`all_hashes_match=true\` and \`all_pdf_signatures_valid=true\`.

## 2. Visual inspection and corrected Gazette pagination

Both SRO 291 pages were rendered at 180 DPI and inspected as page images.

Visible features:
- Bangladesh Gazette, Extraordinary issue, dated Monday 23 October 2023.
- Financial Reporting Council notification identified as SRO 291-Ain/2023.
- Instrument date shown as 19 October 2023.
- The first and second printed Gazette page numbers are **14639 and 14640**.
- The Bangla text visibly includes the minimum-workforce criterion of 50 persons and related workforce-definition and FRC information-demand/scrutiny provisions.

**Correction:** the prior manifest/source-ledger reference to pages 14111-14112 was incorrect. The rendered source pages show 14639-14640. The manifest and research references are corrected in this commit. The earlier \`expected_numeric_markers_found_in_extracted_text=false\` value is retained as a historical extraction result; the Bengali text extraction was a false negative for basic instrument identity, not evidence of a bad PDF.

## 3. What this review does and does not establish

Established:
- The archived bytes are identical to the manifest SHA-256.
- The PDF has a valid signature and two pages.
- The rendered pages visibly identify the Gazette issue and SRO number/date.
- The printed page references are 14639-14640.

Not established:
- A certified translation of the full Bangla instrument.
- The exact legal construction of every workforce category or the scope of the FRC's powers.
- The instrument's commencement/effective date for every historical workforce measurement.
- Its interaction with all FRA s.2(8) PIE routes, the statutory any-two test or FRC listing.
- Independent counsel approval or a frozen ACC-002 gold label.

## 4. Required follow-up

1. Cross-check SRO number, title, instrument date and printed page numbers against the official Legislative Division SRO register and Gazette index.
2. Obtain qualified Bangla-to-English legal translation/review of the full two-page instrument.
3. Determine commencement, transition and temporal measurement rules.
4. Obtain independent Bangladesh counsel/accounting reviewer disposition before ACC-002 is eligible for gold-standard adjudication.

**Disposition:** binary integrity and basic visual identity checks PASS. Legal interpretation, temporal applicability, source-chain completeness and gold-standard approval remain OPEN.
