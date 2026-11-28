# Security Remediation Status

Updated: 2026-11-25
Updated: 2026-11-26
Updated: 2026-11-27

This document records the remediation state for the dependency and application
security findings tracked in the security/remediate-12-findings pull request.

## Remediated in this branch

| Finding | Change |
|---|---|
| Starlette range-header / related advisories | Upgrade FastAPI to 0.165.0 and Starlette to 1.10.0. The FastAPI release line requires a newer Starlette baseline; retain the exact pins together and verify the resolved dependency graph in CI. |
| python-jose / ECDSA Minerva | Replace python-jose with PyJWT 2.15.1; update token implementation and the direct token test import; remove the direct ecdsa pin. Token type, expiry, algorithm allow-list, JTI, refresh and temporary-token behavior remain enforced by the application. |
| Brotli | Upgrade the direct Brotli dependency to 1.2.1. |
| Pillow | Production CPython 3.11/Linux x86_64 now pins the reviewed custom Pillow 13.0.0 wheel built from the upstream sdist with bundled Brotli 1.2.1. The exact wheel SHA-256, build provenance and Pillow test-suite evidence are recorded below. The official PyPI Pillow 13.0.0 wheel remains unsuitable for production because it bundles Brotli 1.2.0. |
| certifi | Upgrade to 2026.11.20. |
| fsspec | Upgrade to 2026.9.0. |
| virtualenv | Upgrade to 21.15.11. |
| GitPython | Upgrade to 3.2.1. |
| dnspython | Upgrade to 2.9.2. |
| pyasn1 | Upgrade to 0.6.5. |
| soupsieve | Upgrade to 4.1.3. |
| filelock | Upgrade to 4.2.12. |

## Application-level remediation

- Verification subprocess calls use an argument vector, explicitly disable shell
  interpretation, close inherited file descriptors, disable stdin, and execute
  only allow-listed scripts resolved inside the trusted scripts directory.
  Invalid text from subprocess output or UTF-8 report files is recorded as a
  failed verification instead of aborting consolidated report generation.
- The Alembic seed migration binds every inserted value through SQLAlchemy
  parameters; rule strings are no longer interpolated into SQL.
- The fallback PDF HTML renderer escapes title and document content before
  interpolation. The Jinja template path continues to use autoescaping.
- Deployment curl guidance reads the bearer token from an environment variable
  instead of embedding a token in the command.

## Pillow bundled Brotli remediation evidence

The production target no longer installs the official PyPI Pillow 13.0.0 Linux
wheel. It installs a reviewed CPython 3.11/Linux x86_64 wheel built from the
verified Pillow 13.0.0 sdist with only Pillow's Brotli build dependency changed
from 1.2.0 to 1.2.1.

- Release: [NLC Pillow 13.0.0 / Brotli 1.2.1 CPython 3.11 wheel](https://github.com/nazmulbijoy9105-coder/nlc_platform/releases/tag/nlc-pillow-13.0.0-brotli1.2.1-cp311-wheel0480)
- Asset: `pillow-13.0.0-1brotli121-cp311-cp311-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl`
- SHA-256: `90fea45cb80408dbaa03a0aee58d0e8de01e936e423fd6f645441712e49676d9`
- Pillow sdist SHA-256: `cdcd1ba258178f7356d74170c9a81ba4eab6a5d55748bc402a5a2a6fe6be3510`
- Pillow wheel-recipe source commit: `293218ad059d994baf1777d882911bed6a49704a`
- Pillow test-images commit: `073ab5ff1895abf8cf5c8d797c1066ed394ce207`
- Build tag: `1brotli121`; target tags: CPython 3.11, manylinux 2.27/2.28, x86_64.
- The build used Pillow's `cibuildwheel` recipe and its `pyproject.toml` test command; the full Pillow wheel test suite passed.
- The artifact's `pillow.libs` contains both Brotli decoder and common libraries at SONAME 1.2.1. An independent load of the bundled decoder returned `BrotliDecoderVersion() == (1, 2, 1)`.

The release is a reviewed compatibility wheel, not an upstream Pillow release.
The direct `brotli==1.2.1` requirement remains useful for other dependencies but
is not treated as a patch for Pillow's private libraries. The production
requirements marker selects the custom wheel only for CPython 3.11/Linux
x86_64; non-production developer platforms retain upstream Pillow 13.0.0.
Those fallback platforms must not be used as production deployment targets.

**Runtime closure gate:** the Dockerfile checks the installed Pillow version,
requires both bundled Brotli libraries with SONAME >= 1.2.1, loads the bundled
decoder, and checks its runtime version API. A Docker build fails closed if
the custom wheel is absent, incompatible, or replaced by the vulnerable
upstream wheel. This check runs in the final runtime-base image, not only in
the wheel-builder environment.

Retain the release asset, SHA-256, build provenance, Pillow test-suite result,
and final Docker image CI result as closure evidence. Any change to the
production Python version, architecture, or manylinux compatibility target
requires a separately reviewed wheel and updated hash before deployment.

## Findings requiring verification before closure

The release gate (`scripts/check_security_closure.py`) runs fail-closed in
both production deployment workflows before any migration or deploy runs. It
rejects any duplicate numbered item, requires every numbered item to carry a
`Status: CLOSED` line, requires every referenced `docs/` evidence file to
exist, and runs `pip-audit -r requirements.txt` against the dependency graph
resolved at release time. The live audit must produce a valid, non-empty
machine-readable dependency inventory with zero vulnerabilities and a
successful exit status; its fresh report is retained as the
`production-security-dependency-audit` workflow artifact. A PR-level CI job
additionally runs the gate in `--structure-only` mode on every pull request so
duplicate blocks, missing status lines, and missing evidence files are caught
before merge; that mode does not run the live audit and does not require every
item to be CLOSED. The dated 25 November report below remains historical
evidence and is not a substitute for the live release-time audit.

The repository contains a dependency-license policy document that asserts
PSFL acceptance, but the project owner has not confirmed approval of third-party
license terms for this release. The Defusedxml metadata records
`project_license_policy_approval: NOT CONFIRMED`. The policy document's asserted
owner decision is therefore disputed and must not be treated as authorization.
Finding 4 remains OPEN until the project owner explicitly confirms the applicable
policy and the required license-text, attribution, and notice obligations.

1. **Pillow's bundled Brotli copy:** the production target is pinned to the
   reviewed CPython 3.11/Linux x86_64 wheel and the final-image Dockerfile
   guard verifies the loaded decoder is >= 1.2.1. Any non-matching production
   platform remains blocked until it has its own reviewed wheel and hash.
   Evidence: [final-image and runtime verification](security-evidence/2026-11-26-security-closure.md).
   Status: CLOSED
   Closed 2026-11-25: the production platform is restricted to the pinned
   CPython 3.11/Linux x86_64 wheel recorded above (SHA-256 and provenance in
   the section "Pillow bundled Brotli remediation evidence"), and the
   runtime-base gate in the Dockerfile fails closed on any non-matching
   bundled Brotli; no other production deployment target is permitted.
2. **Full dependency graph:** run `pip-audit -r requirements.txt` against the
   resolved production environment and retain the machine-readable report.
   Evidence: [dependency audit reports, hashes and environment](security-evidence/2026-11-26-security-closure.md).
   Status: CLOSED
   Historical evidence (2026-11-25): `pip-audit -r requirements.txt` reported
   222 packages and 0 known vulnerabilities; the dated report is retained at
   `docs/security/pip-audit-2026-11-25.json`. That report predates the final
   `celery-redbeat==2.4.2` pin (it lists `celery-redbeat 2.2.0`) and is
   therefore not used as closure evidence for the current dependency set. Each
   release reruns the audit against the then-current resolved graph; only that
   live result can satisfy the release gate.
3. **Compatibility:** run the complete backend suite against the upgraded
   FastAPI/Starlette, filelock, Pillow, and other dependency versions before
   deployment. Do not deploy this branch based only on successful resolution.
   Evidence: [backend compatibility verification](security-evidence/2026-11-26-security-closure.md).
   Status: CLOSED
   Closed 2026-11-25: the complete backend suite ran green against the
   upgraded dependency set in [GitHub Actions run 45495092857](https://github.com/nazmulbijoy9105-coder/nlc_platform/actions/runs/45495092857)
   (7/7 jobs) on the merged remediation commit; deployments re-run the same
   suite in CI before the release gate.
4. **Defusedxml license classifier:** the reported item is a license-
   identification finding, not by itself a demonstrated exploitable security
   vulnerability. The package wheel metadata identifies PSFL, but metadata
   does not establish project-owner approval or license compatibility for NLC.
   The metadata evidence explicitly records
   `project_license_policy_approval: NOT CONFIRMED`. A repository policy file
   asserts PSFL acceptance and an owner decision; that assertion conflicts with
   the current project-owner instruction and is not accepted as authorization
   for this release. The policy file is not amended by this change.
   Evidence: [Defusedxml license metadata and policy review](security-evidence/2026-11-26-security-closure.md),
   [repository dependency-license policy (approval claim unverified)](DEPENDENCY_LICENSE_POLICY.md),
   [proprietary project license](../LICENSE), and
   [project license metadata](../pyproject.toml).
   Status: OPEN
   Release remains blocked until the project owner explicitly confirms whether
   PSFL terms are acceptable for this product and the applicable license text,
   attribution, notice, and redistribution obligations are documented. No
   third-party license approval is inferred from a scanner classification,
   repository text, or this remediation.
5. **Tornado:** upgraded to 6.6.1. This is required because 6.5.10 remains
   affected by the October/November 2026 RedirectHandler open-redirect and
   related advisories; 6.6.1 includes the subsequent triple-slash redirect fix.
   Evidence: [resolved Tornado version and advisory results](security-evidence/2026-11-26-security-closure.md).
   Status: CLOSED
   Closed 2026-11-25: tornado is pinned to 6.6.1 in requirements.txt, which
   includes the triple-slash redirect fix; the pin is enforced by the resolved
   dependency graph in CI.

No production deployment is claimed by this document alone. The Python
dependency audit must still pass live at release time. Finding 4 remains OPEN,
so the security-acceptance closure gate must block production release. The
repository's dependency-license policy assertion is not treated as project-owner
approval for this release. Remaining release blockers include dependency-license
authorization, a fresh live dependency audit, successful isolated Neon migration
rehearsal, and protected production environment verification.
dependency audit is clean against both PyPI and OSV for the resolved 222-package
graph; this is not a whole-system scan and does not replace operating-system or
bundled-native-library verification. Pillow's bundled Brotli payload and the
upgraded backend compatibility suite have separate passing final-image and CI
evidence. Defusedxml's PSFL metadata and the project-owner's PSFL dependency acceptance
are recorded in the dependency-license policy. The production gate still
requires a fresh successful live dependency audit and all other release checks.
