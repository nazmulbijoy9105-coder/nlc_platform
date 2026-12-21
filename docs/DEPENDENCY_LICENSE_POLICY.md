# Dependency License Policy

**Project:** NLC Platform  
**Project license:** Proprietary — All rights reserved  
**Owner decision updated:** 2026-12-19 (supersedes the prior PSFL disposition for production release)

## 1. Separate project and dependency licensing

NLC Platform is proprietary software. The project's proprietary status does
not change the license terms of third-party dependencies, and acceptance of a
dependency license does not grant a license to NLC Platform.

Each dependency must be assessed under its own applicable license and any
relevant notice, attribution, source-disclosure, offer, or redistribution
obligations.

## 2. Explicitly approved dependency licenses

The following license families are approved for use, subject to retaining and
providing applicable license texts, copyright notices, attribution, and
NOTICE materials when required:

- MIT.
- BSD-2-Clause and BSD-3-Clause.
- Apache-2.0.
- ISC.
- Unlicense.
- Python License, Version 2 (SPDX Python-2.0), subject to exact package metadata and evidence review; this is not a blanket approval of unversioned PSFL metadata.
- CMU License (SPDX MIT-CMU).
- Tcl/Tk License (TCL).

The project owner expressly accepts the permissive CMU License and the
Tcl/Tk License. The prior blanket PSFL acceptance recorded on 2026-11-27 is
superseded for the 2026-12-19 production release: unversioned PSFL metadata is
not approved for production runtime use. Defusedxml must remain outside the
production runtime image unless a new explicit written approval is recorded.
The CI-only security inventory may use its transitive PSFL dependency only in
the non-distributed CI environment; it must not be copied into the application
runtime requirements or customer-facing image.

The CI allowlist is intentionally narrower than this explanatory list where
metadata is ambiguous or compound. A package whose metadata cannot be
unambiguously mapped to an approved license expression remains blocked until
the expression is reviewed and represented exactly in the checker.

## 3. Requires case-by-case written review

The following categories are not approved by default and block release until
the exact license, use, distribution model, and obligations have been reviewed
and the decision is recorded:

- LGPL.
- MPL.
- EPL.
- GPL.
- AGPL.
- SSPL.
- BUSL.
- Dual-licensed, custom, source-available, or other non-standard terms.
- Public-domain or compound expressions that the checker cannot safely
  interpret.
- Unknown, missing, conflicting, or unverified license metadata.

A dependency in this category must be replaced, excluded, or expressly approved
in a dated project-owner/legal-review record before it can be allowlisted.
Scanner labels alone are not a legal determination.

## 4. Evidence and release controls

For each release dependency audit, retain:

1. The dependency inventory, including package name and version.
2. The detected license identifier and source used to verify it.
3. Applicable license and NOTICE texts for distributed dependencies.
4. Written approvals and conditions for dependencies requiring case-by-case
   review.
5. A record of unresolved, unknown, or disallowed findings and their disposition.

Unknown or unapproved licenses are release blockers. A passing scanner result
does not waive notice or attribution obligations.

## 5. Current dependency dispositions (2026-12-09)

| Package / version | Detected license | Decision | Release treatment |
|---|---|---|---|
| Defusedxml 0.7.1 | PSFL | Not approved for production runtime; removed from runtime manifest and image. Its transitive presence in non-distributed CI inventory tooling is isolated and not shipped. | Reintroduction into the production runtime requires a new explicit written approval. |
| PyMuPDF 1.27.1 | AGPL-3.0 or Artifex commercial | Removed from runtime and development requirement sets after repository search found no application import or use. No AGPL/commercial acceptance is granted. | Not installed by the application; reintroduction requires a new review. |
| pypdfium2 5.5.0 | BSD-3-Clause / Apache-2.0 plus PDFium bundled dependency licenses | Removed from the production runtime dependency set after repository search found no application import or use. | Reintroduction requires review of the exact wheel's bundled PDFium notices and every included license. |
| greenlet 3.3.1 | MIT AND Python-2.0 | Approved under the exact Python-2.0 disposition and MIT approval; retain both sets of applicable notices. | Allowlisted as an explicitly reviewed compound expression. |
| certifi 2026.11.20 | MPL-2.0 | Approved 2026-12-13 in commit 825c1e85. | Approved. |
| Pillow 13.0.0 | MIT-CMU | Approved as the distinct CMU License under the owner decision above; preserve notices and the no-endorsement condition. | Allowed when the license text and notices are retained. |
| chardet 7.7.0 | LGPL-2.1-or-later | Direct runtime pin removed after repository search found no application import. No LGPL approval is granted. | If installed transitively, remains a release blocker pending replacement or written review. |
| pyphen 0.19.0 | MPL-1.1 (elected from tri-license) | Approved 2026-12-13 in commit 825c1e85; GPL/LGPL alternatives rejected. | Approved. |
| python-bidi 0.6.7 | LGPL | Removed from the production runtime dependency set together with the unused OCR stack; no LGPL approval is granted. | The resolved runtime inventory must confirm it is no longer installed transitively; otherwise release remains blocked. |
| tqdm 4.67.3 | MPL-2.0 AND MIT | Removed from the production runtime dependency set with the unused OCR/scientific stack; no MPL approval is granted. | The resolved runtime inventory must confirm it is no longer installed transitively; otherwise release remains blocked. |
| ujson 6.0.0 | BSD-3-Clause AND TCL | Direct pin removed after repository search found no application import. BSD-3-Clause and Tcl/Tk License are explicitly approved; retain both notices and verify bundled double-conversion notices in the installed distribution. | Allowed only if the actual inventory and bundled notices match this reviewed expression; unknown bundled licenses still block. |

Removal decisions above are based on the absence of repository references, not on a licence exception. Transitive packages remain in scope: removing a direct pin does not resolve a package that is still installed through another dependency. Re-run the inventory after every dependency change and review the actual resolved package set.

### 5.1 Exact legacy BSD metadata normalisations (2026-12-08)

The following mappings are limited to the exact package versions and raw
metadata strings shown. They do not create a general approval for the vague
label "BSD License". Each mapping is tied to the exact package version and an identified evidence source. Evidence may be an upstream release-tagged LICENSE file, release metadata, or a distribution source package; the table labels the source type rather than treating every reference as an upstream license file.

| Package / version | Exact inventory metadata | Verified SPDX | Evidence source and type |
|---|---|---|---|
| amqp 5.3.1 | `BSD; BSD License` | BSD-3-Clause | [celery/py-amqp LICENSE](https://github.com/celery/py-amqp/blob/main/LICENSE) (upstream license file; current branch, not a release-tagged URL) explicitly identifies the 3-clause BSD license. |
| billiard 4.3.0 | `BSD; BSD License` | BSD-3-Clause | [billiard v4.3.0 LICENSE.txt](https://github.com/celery/billiard/blob/v4.3.0/LICENSE.txt) contains the three BSD conditions. |
| flower 2.2.0 | `BSD; BSD License` | BSD-3-Clause | [Flower v2.2.0 LICENSE](https://github.com/mher/flower/blob/v2.2.0/LICENSE) contains the three BSD conditions. |
| click-plugins 1.1.1.2 | `BSD License; New BSD` | BSD-3-Clause | [click-plugins v1.1.1.2 LICENSE.txt](https://github.com/click-contrib/click-plugins/blob/1.1.1.2/LICENSE.txt) identifies the New BSD license and includes the non-endorsement condition. |
| pyasn1-modules 0.4.2 | `BSD; BSD License` | BSD-2-Clause | [pyasn1-modules v0.4.2 LICENSE.txt](https://github.com/pyasn1/pyasn1-modules/blob/v0.4.2/LICENSE.txt) contains the two BSD redistribution conditions and no non-endorsement condition. |
| vine 5.1.0 | `BSD; BSD License` | BSD-3-Clause | [vine v5.1.0 LICENSE](https://github.com/celery/vine/blob/v5.1.0/LICENSE) explicitly identifies the 3-clause BSD license. |
| webencodings 0.5.1 | `BSD; BSD License` | BSD-3-Clause | [webencodings v0.5.1 LICENSE](https://github.com/CourtBouillon/webencodings/blob/v0.5.1/LICENSE) contains the contributor non-endorsement condition. |

The project-owner decision recorded in Section 2 on 2026-11-27 approves the BSD-2-Clause, BSD-3-Clause and Apache-2.0 license families. The mappings below are technical normalisations of exact package/version metadata into those already-approved families, not new package-specific license exceptions. The python-dateutil `Apache-2.0 AND BSD-3-Clause` expression reflects the upstream notice that different contributions are governed by the two already-approved licenses; it is not an unreviewed OR-choice. No additional license family is approved by these mappings.

The checker accepts these only when package name, version, and raw metadata
match the tuple exactly. A new version, changed metadata, or any other package
with the same generic label remains subject to the ordinary fail-closed parser.
The checker no longer treats a standalone generic "BSD License" label as
sufficient evidence.

Additional exact-release mappings added after the runtime inventory was inspected:

| Package / version | Exact inventory metadata | Verified SPDX | Evidence source and type |
|---|---|---|---|
| Jinja2 3.1.6 | `BSD License` | BSD-3-Clause | [LICENSE.txt](https://github.com/pallets/jinja/blob/3.1.6/LICENSE.txt) |
| MarkupSafe 2.1.5 | `BSD License; BSD-3-Clause` | BSD-3-Clause | [LICENSE.rst](https://github.com/pallets/markupsafe/blob/2.1.5/LICENSE.rst) |
| colorama 0.4.6 | `BSD License` | BSD-3-Clause | [LICENSE.txt](https://github.com/tartley/colorama/blob/0.4.6/LICENSE.txt) |
| commonmark 0.9.2 | `BSD License; BSD-3-Clause` | BSD-3-Clause | [Debian source package 0.9.2-1 LICENSE](https://sources.debian.org/src/commonmark/0.9.2-1/LICENSE) and [setup.py](https://sources.debian.org/src/commonmark/0.9.2-1/setup.py) (distribution source evidence, not an upstream release tag). |
| cssselect2 0.9.0 | `BSD License` | BSD-3-Clause | [LICENSE](https://github.com/Kozea/cssselect2/blob/0.9.0/LICENSE) |
| httpx 0.28.1 | `BSD License; BSD-3-Clause` | BSD-3-Clause | [release-tagged pyproject metadata](https://github.com/encode/httpx/blob/0.28.1/pyproject.toml) (package metadata, not a standalone LICENSE file). |
| itsdangerous 2.2.0 | `BSD License` | BSD-3-Clause | [LICENSE.txt](https://github.com/pallets/itsdangerous/blob/2.2.0/LICENSE.txt) |
| prompt-toolkit 3.0.52 | `BSD License` | BSD-3-Clause | [LICENSE](https://github.com/prompt-toolkit/python-prompt-toolkit/blob/3.0.52/LICENSE) |
| pydyf 0.12.1 | `BSD License` | BSD-3-Clause | [LICENSE](https://github.com/CourtBouillon/pydyf/blob/v0.12.1/LICENSE) |
| tinycss2 1.5.1 | `BSD License` | BSD-3-Clause | [LICENSE](https://github.com/Kozea/tinycss2/blob/v1.5.1/LICENSE) |
| WeasyPrint 70.0 | `BSD License` | BSD-3-Clause | [LICENSE](https://github.com/Kozea/WeasyPrint/blob/v70.0/LICENSE) |
| smmap 5.0.3 | `BSD License; BSD-3-Clause` | BSD-3-Clause | [LICENSE](https://github.com/gitpython-developers/smmap/blob/v5.0.3/LICENSE) |
| python-dateutil 2.9.0 | `Apache Software License; BSD License; Dual License` | Apache-2.0 AND BSD-3-Clause | [LICENSE](https://github.com/dateutil/dateutil/blob/2.9.0/LICENSE) states Apache-2.0 applies to later contributions and BSD-3-Clause applies to all code. |

The Apache metadata aliases `Apache 2` and `Apache License, Version 2.0` are
also normalized as Apache-2.0. They do not authorize any other Apache-family
or custom terms.


### Mandatory PDF dependency still awaiting licence disposition

WeasyPrint 70.0 imports `pyphen` at module import time in its release source
([line_break.py](https://github.com/Kozea/WeasyPrint/blob/v70.0/weasyprint/text/line_break.py)),
and NLC's PDF rendering service imports WeasyPrint
(`app/services/pdf_render.py`). It is therefore not safe to remove Pyphen
from the production dependency graph without replacing or substantially
modifying the PDF renderer. The runtime requirements now pin the actually
pinned `pyphen==0.19.0` consistently in the runtime and development manifests so the Docker image and SBOM do not omit a required
runtime module. This is a technical dependency correction, **not** a licence
approval. Its GPL/LGPL/MPL alternative expression remains a release blocker.

Certifi remains a required dependency of the current Requests-based HTTP
stack. No tested drop-in replacement has been established in this change.
Its MPL-2.0 terms therefore remain blocked; do not remove it or substitute a
system CA path without integration tests covering every Requests and SDK TLS
call path. A separate HTTP transport migration or a documented owner
disposition is required before release.

### 5.2 Safe-mode disposition for required PDF and TLS dependencies (2026-12-09)

No licence exception or new licence-family approval is made by this disposition.

- **Pyphen 0.19.0:** retain the exact runtime pin because WeasyPrint 70.0 imports
  Pyphen at module import time and the production PDF renderer uses WeasyPrint.
  Do not remove Pyphen, replace its dictionaries, or disable the import through
  monkey-patching until a replacement renderer has passed document-fidelity,
  Unicode/Bangla-font, pagination, accessibility, performance, and security
  regression tests on representative production reports. The installed
  Pyphen distribution remains a GPL/LGPL/MPL review blocker; version pinning
  is inventory accuracy only.
- **Certifi 2026.11.20:** retain the exact runtime pin while Requests and the
  current Botocore/S3 SDK dependency graph require it. Do not uninstall it,
  shadow its Python module, or globally inject a system trust store. Do not
  switch TLS verification off. An OS trust-store migration may be evaluated
  only as a separate transport change with explicit system-CA configuration
  and integration tests for Requests, Botocore/S3, HTTPX, outbound API calls,
  proxy configuration, certificate rotation, and invalid/expired certificate
  rejection. The currently installed Certifi distribution remains an
  MPL-2.0 review blocker.
- **Release behavior:** dependency-license CI remains fail-closed while either
  package is installed and lacks an authorised, dated disposition. These
  packages are retained for runtime correctness, not allowlisted. Production
  image promotion, deployment, and release acceptance remain blocked. No
  blanket exception, scanner suppression, or weakened checker is permitted.

The alternative-renderer and system-trust-store work must be implemented and
validated in a separate, reviewable change before either dependency can be
removed from the resolved runtime inventory. Re-run the complete installed
runtime inventory and preserve exact-SHA test evidence before changing either
disposition.

## 6. Change control

Changes to accepted license categories, or exceptions for a particular
dependency, require a documented decision by the project owner or an expressly
authorized legal reviewer. Record the dependency, version, license, rationale,
conditions, approver, and decision date in the relevant release evidence.

This policy does not provide legal advice and does not replace review of the
actual license texts or applicable law.

### 2026-12-13 — MPL approval for certifi and pyphen

| Package / version | Detected license | Decision | Release treatment |
|---|---|---|---|
| certifi 2026.11.20 | MPL-2.0 | **Approved 2026-12-13** by product owner. Transitive TLS trust-store dependency; included unmodified; MPL-2.0 file-level copyleft obligations accepted and recorded in `docs/THIRD_PARTY_NOTICES.md`. | Allowlisted. |
| pyphen 0.19.0 | GPL-2.0-or-later OR LGPL-2.1-or-later OR MPL-1.1 | **Approved 2026-12-13** by product owner. MPL-1.1 elected from the OR expression. GPL-2.0-or-later and LGPL-2.1-or-later branches are **not** accepted. Included unmodified. | Allowlisted as MPL-1.1. |

