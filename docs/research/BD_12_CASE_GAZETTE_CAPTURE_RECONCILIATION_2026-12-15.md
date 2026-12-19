# 12-Case Gazette Capture Reconciliation — 2026-12-15

## Scope and integrity result

The GitHub Actions source-acquisition artifact for run `49598119235` was downloaded and unpacked.

- Artifact: `85-rule-source-capture-49b671d9cd64059e5e7e754cd963129d2dc94fff.zip`
- Artifact ID: `16908855302`
- ZIP SHA-256 (recomputed): `83f4ea182a89848b51cc3a3042e6b49c14a10704d720691aa156d8b2ff90d7eb`
- GitHub artifact digest: `sha256:83f4ea182a89848b51cc3a3042e6b49c14a10704d720691aa156d8b2ff90d7eb`
- Acquisition manifest SHA-256 (recomputed): `faa1eb9ebebeb1f988eb691f363c5bba90cf44c7e625d995ef01514f857c33a0`
- Manifest: 51 recorded source URLs; 51 captured; 0 failed/rejected; 0 rule rows missing a recorded source URL.
- Per-file verification: all 51 manifest records have an existing artifact file whose recomputed SHA-256 and byte count match the manifest (51/51).

**Interpretation limit:** this proves byte integrity against the downloaded manifest and successful retrieval of the URLs already registered. It does not prove issuer authenticity, legal correctness, complete amendment history, or that the register contains every source necessary for each legal proposition. The manifest itself labels records `BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED`.

## Primary Gazette PDFs newly verified in the artifact

| Instrument | Artifact path | Bytes | SHA-256 | Status |
|---|---|---:|---|---|
| SRO 321-Law/1994 | `artifacts/BD_DPP_SRO_321_LAW_1994.pdf` | 73,337 | `d6635802c5a1c18623cd3641d2e9905e81b4acdd57685ad1b56eeba3c3bc21ba` | Captured; not legally authenticated |
| Companies (Amendment) Act 2020, Act 7 | `artifacts/BD_ACT_7_2020.pdf` | 107,115 | `e77a7a1d045cdb7d8d234aa0be7acf70055181b8e666c709d808462c8f60dfb5` | Captured; not legally authenticated |
| Companies (Second Amendment) Act 2020, Act 24 | `artifacts/BD_ACT_24_2020.pdf` | 205,042 | `66634fe8f2d520585f39e89a87346898fc2e39daaa4f5cb38343582e37cb5d13` | Captured; matches the previously recorded metadata hash |
| Financial Reporting Act 2015, Act 16 | `artifacts/BD_ACT_16_2015_FINANCIAL_REPORTING.pdf` | 252,664 | `4521930145d4d1af972f12bce4e16d7b9c92393ef1993578f3270c3940e66242` | Captured; not legally authenticated |

## What the capture register actually covers for the 12 pilot cases

The per-rule candidate count below is the count in the acquisition manifest, not a count of all legally necessary sources. In the captured records, the Companies Act consolidated BDLaws HTML is the only recorded source candidate for most cases.

| Pilot case | Manifest candidate count | Captured case-linked source records | Immediate conclusion |
|---|---:|---|---|
| AGM-001 | 1 | Companies Act 1994 consolidated HTML | Primary Act text only; original Gazette, commencement and full amendment-chain search remain open |
| AGM-002 | 1 | Companies Act 1994 consolidated HTML | Same |
| AGM-003 | 4 | Companies Act HTML; Act 7/2020 HTML+PDF; Act 24/2020 HTML | Act 24 is the relevant 21-day notice amendment; Act 7 changes seal wording, not the notice period |
| ACC-001 | 1 | Companies Act 1994 consolidated HTML | Primary Act text only; amendment/version search remains open |
| ACC-002 | 3 | Companies Act HTML; FRA 2015 HTML+Gazette PDF | FRA 2015 s.62(b) inserts s.190(1A) for public-interest entities; do not apply indiscriminately to all private companies |
| ACC-003 | 1 | Companies Act 1994 consolidated HTML | Primary Act text only; amendment/version search remains open |
| AR-001 | 1 | Companies Act 1994 consolidated HTML | SRO 321 is present in the artifact but is not mapped to AR-001 in this manifest; Schedule X and procedural-source chain still require case-level verification |
| AUD-001 | 1 | Companies Act 1994 consolidated HTML | Primary Act text only; amendment/version search remains open |
| BOD-001 | 1 | Companies Act 1994 consolidated HTML | Primary Act text only; amendment/version search remains open |
| OFF-001 | 1 | Companies Act 1994 consolidated HTML | Primary Act text only; amendment/version search remains open |
| CAP-002 | 1 | Companies Act 1994 consolidated HTML | Primary Act text only; charge-category and amendment-chain verification remain open |
| REG-001 | 1 | Companies Act 1994 consolidated HTML | Primary Act text only; amendment/version search remains open |

SRO 321-Law/1994 is recorded in the manifest as a primary instrument and linked to AR-002/AR-003, not AR-001 or the other Companies Act cases. Because it is the commencement instrument for the parent Act, the case-level legal source model should assess whether it belongs in the temporal provenance chain for every tested Companies Act provision. Do not silently infer that the manifest's rule mapping is complete.

## Legal distinctions preserved

1. Act 7/2020 is not the source of the 21-day AGM notice period. Its s.8 changes the seal wording in Companies Act s.85(2)(ch).
2. Act 24/2020 s.5(a) changes Companies Act s.85(1)(a) from fourteen to twenty-one days. The PDF's Gazette publication/effective date is 26-Nov-2020; its s.1(2) states immediate effect.
3. FRA 2015 s.62(b) inserts Companies Act s.190(1A) for public-interest entities. PIE status and the relevant FRC standards/notifications must be established before applying that overlay.
4. SRO 321 metadata preserves distinct dates: DPP index/instrument date 10-Nov-1994, scanned Gazette masthead publication date 14-Nov-1994, and Companies Act commencement date 1-Dec-1994 (also stated in the BDLaws s.1 footnote). Do not collapse these into one date.

## Unresolved integrity and coverage issues

- The Companies Act consolidated HTML has multiple competing hashes in the pre-existing repository records. The newly downloaded artifact copy is 2,030,544 bytes with SHA-256 `2db897f169eb0753435b21b816e5eef13b29351ae49a45705b90ad5fa08146b8`. This is a third value, distinct from both prior recorded values (`6a15465a...` and `c383e115...`). These may represent different captures/bytes. Reconcile exact files, retrieval timestamps, encoding and capture method; do not select a hash by recency.
- The 85-rule hash register maps 85 rules to 11 unique primary-source artifacts and expressly treats amendment-chain completeness as a separate requirement. Its 85/85 status is not a finding that all 12 legal histories are complete.
- SRO 321, Act 7, Act 24 and FRA 2015 bytes now exist in the downloaded Actions artifact. They are not yet a permanent source archive in this research branch. The artifact expires 15-Mar-2027; preserve it or commit a controlled source archive with provenance and hash metadata.
- The source-acquisition manifest has 51 records, but the 12-case matrix shows that only AGM-003 and ACC-002 have relevant amendment candidates explicitly associated in this capture set. Other cases require a Gazette-level amendment, corrigendum, commencement, savings and delegated-instrument search.
- No real company-specific factual records were acquired by this source-capture step. Synthetic fixtures remain test data, not empirical evidence.

## Gate decision

**Source-byte acquisition gate: PASS for the 51 URLs already registered (51/51 hash and byte-count checks).**

**12-case legal-source completeness gate: NOT PASSED.**

Do not freeze gold-standard legal labels or report B0/B1/P1/C1 performance until each case has a bounded and independently reviewed source/version chain, factual evidence bundle, and adjudication record. The next task is to expand the case-level Gazette search, reconcile the consolidated Act snapshots, and permanently archive the primary PDFs with provenance.
