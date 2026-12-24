# Primary-source capture and integrity reconciliation — 18 December 2026

**Repository:** `nazmulbijoy9105-coder/nlc_platform`  
**Branch:** `research/dual-gate-accountability-dossier-20261215`  
**Scope:** Existing GitHub Actions source-capture artifact and the Bangladesh Companies Act / FRA amendment instruments relevant to the 12-case research benchmark.  
**Result:** FOUR Gazette PDFs independently re-downloaded from the retained Actions artifact and SHA-256 recomputed. This is an integrity verification of the artifact bytes, not a legal-authenticity certificate and not permanent repository archival.

## 1. Actions artifact provenance and integrity

- Workflow run: [GitHub Actions run #485](https://github.com/nazmulbijoy9105-coder/nlc_platform/actions/runs/49598119235)
- Artifact ID: `16908855302`
- Artifact name: `85-rule-source-capture-49b671d9cd64059e5e7e754cd963129d2dc94fff`
- Downloaded again on 18-Dec-2026 as `85-rule-source-capture.zip`.
- Downloaded ZIP size: 22,237,250 bytes.
- Independently recomputed ZIP SHA-256: `83f4ea182a89848b51cc3a3042e6b49c14a10704d720691aa156d8b2ff90d7eb`.
- ZIP contents: 56 files; acquisition manifest records 51 unique source URLs, 51 captured, 0 failed/rejected; hash application report records 85/85 canonical rule rows with a primary-source hash and explicitly says hashes do not establish authenticity or legal effect.
- Artifact expiry stated by prior GitHub artifact metadata: 15-Mar-2027. It is therefore not permanent archival.

The manifest itself warns that the source register may be incomplete. A successful 51/51 acquisition gate only establishes capture of the recorded URLs, not completeness of the candidate-source register.

## 2. Per-file binary re-hash

The following PDFs were extracted from the downloaded ZIP, checked to begin with the PDF magic bytes, and independently hashed from the extracted bytes on 18-Dec-2026.

| Source ID | File within Actions artifact | Bytes | SHA-256 recomputed 18-Dec-2026 | Result |
|---|---|---:|---|---|
| BD_DPP_SRO_321_LAW_1994 | `artifacts/BD_DPP_SRO_321_LAW_1994.pdf` | 73,337 | `d6635802c5a1c18623cd3641d2e9905e81b4acdd57685ad1b56eeba3c3bc21ba` | Matches prior recorded value |
| BD_ACT_7_2020 | `artifacts/BD_ACT_7_2020.pdf` | 107,115 | `e77a7a1d045cdb7d8d234aa0be7acf70055181b8e666c709d808462c8f60dfb5` | Matches prior recorded value |
| BD_ACT_24_2020 | `artifacts/BD_ACT_24_2020.pdf` | 205,042 | `66634fe8f2d520585f39e89a87346898fc2e39daaa4f5cb38343582e37cb5d13` | Matches prior recorded value; committed repo copy still needs independent hash comparison |
| BD_ACT_16_2015_FRA | `artifacts/BD_ACT_16_2015_FINANCIAL_REPORTING.pdf` | 252,664 | `4521930145d4d1af972f12bce4e16d7b9c92393ef1993578f3270c3940e66242` | Matches prior recorded value |

The exact extracted PDF bytes match the previously recorded per-file hashes. The Actions artifact's overall ZIP digest also matches its previously recorded digest.

## 3. What this resolves

- The FRA 2015 PDF previously recorded as captured in Actions is present in the downloaded artifact and its 252,664-byte binary hash is independently reproduced.
- Act 7/2020, Act 24/2020 and SRO 321-Law/1994 are likewise present in the artifact and their hashes are independently reproduced.
- The earlier source-ledger hash for the captured consolidated Companies Act HTML is also reconciled to the artifact copy: `SRC-618b6f0bce839c6c.html`, 2,030,544 bytes, SHA-256 `2db897f169eb0753435b21b816e5eef13b29351ae49a45705b90ad5fa08146b8`. This equals the hash recorded in the prior source register and Actions artifact record. It does **not** explain why the repository's `SHA256SUMS.txt` gives `6a15465aa07f84bea0097f5bf1a3c894e51cb9543293f36fced25c8e63745c89`; nor does it explain the separate historical value `c383e1154a5a1e5bc2cce000116068b6ea58f151f9c1ff44eb0c3d65d300de3f`. The latter two likely refer to different snapshots or capture states, but that is not established without retrieving and hashing each exact stored byte sequence. Keep the discrepancy open.

## 4. What is still missing

The downloaded 56-file artifact does **not** contain named binary captures for these PIE instruments:
- SRO 179/FRC/FRM/Notification/2020-01;
- SRO 34-Ain/2023;
- SRO 35-Ain/2023;
- SRO 36-Ain/2023;
- SRO 291-Ain/2023;
- draft SRO 223-Ain/2023.

These instruments are present as official-source locators in the source-version ledger, and some official PDFs/index pages have been viewed, but their exact binary bytes have not been obtained into the current working archive or hashed in this pass. Do not populate hashes from PDF text extraction, search snippets, file metadata or a URL. A SHA-256 must be computed from the exact downloaded binary.

The direct network download attempt from the current container failed at DNS resolution for DPP and the Legislative Division's object-storage host. This is an acquisition-environment limitation, not evidence that the official sources are unavailable. The official DPP index result confirms the 6-Jul-2020 SRO 179/FRC/FRM/Notification/2020-01 entry and its subject; the official DPP search result exposes the Gazette record. The FRA 2015 official Gazette PDF is independently indexed by DPP and its page 7056 shows the insertion of Companies Act s.190(1A).

## 5. Permanent archival still required

The PDFs above are currently preserved in a time-limited GitHub Actions artifact, not all as permanent files on the research branch. The branch's Act 24/2020 PDF already exists, but its exact repository binary must be independently re-hashed and compared with the artifact binary. Act 7/2020, FRA 2015 and SRO 321 must be added as binary files to the research archive through an approved binary-capable Git upload path; the text-only contents API is not suitable for silently converting binary PDFs.

Recommended archive layout:
`docs/research/source_archive/companies_act/`
`docs/research/source_archive/fra_frc/`

Do not embed base64 PDF payloads in Markdown or a CSV. Preserve source URL, retrieval timestamp, HTTP status, content type, byte count, SHA-256, artifact provenance and legal-authentication status in a machine-readable manifest alongside the binary.

## 6. Gate update

| Gate | Status |
|---|---|
| Actions ZIP re-downloaded and digest verified | PASS |
| Four identified Gazette PDFs extracted and SHA-256 reproduced | PASS |
| Captured consolidated Act HTML artifact hash reproduced | PASS |
| Companies Act HTML historical hash discrepancy resolved | NOT PASSED |
| Act 24 committed repo binary compared with artifact bytes | NOT PASSED |
| FRA/Act 7/SRO 321 permanently archived on research branch | NOT PASSED |
| PIE threshold/workforce Gazette binaries captured and hashed | NOT PASSED |
| Legal authenticity / operative effect / completeness | NOT CERTIFIED |
| Independent counsel/accounting approval | NOT OBTAINED |
| Gold labels / benchmark execution | NOT AUTHORISED |

**Bottom line:** the previous Actions capture is real, recoverable and byte-integrity verified for the four PDFs listed above. It is not a permanent archive. The FRC threshold/workforce Gazette binaries remain the immediate acquisition bottleneck. No production code, migrations, release flags or deployments were changed.
