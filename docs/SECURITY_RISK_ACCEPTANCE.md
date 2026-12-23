# Security Remediation Status

Updated: 2026-11-25
Updated: 2026-11-26
Updated: 2026-11-27
Updated: 2026-12-19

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
| filelock | Upgrade to 4.3.0 to address the 2026 advisory set. |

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

The production image is built only from `requirements-runtime.txt`; the
developer/security inventory toolchain in `requirements.txt` is not installed
or copied into that image. Defusedxml 0.7.1 is not approved for production
runtime use. It has been removed from the runtime manifest together with its
unused CI/SBOM support pins, and the Dockerfile now fails if Defusedxml or its
serialization/SBOM modules enter the production image. The package remains
transitive only in the non-distributed CI security-audit toolchain. This is a
production-artifact scope exclusion, not a license approval.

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
   resolved production requirements and retain machine-readable PyPI and OSV
   reports with exact-pin reconciliation.
   Evidence: [dependency audit reports, hashes and environment](security-evidence/2026-11-26-security-closure.md).
   Status: CLOSED
   Closed 2026-12-20: GitHub Actions run
   [50582378028](https://github.com/nazmulbijoy9105-coder/nlc_platform/actions/runs/50582378028)
   audited the PR's resolved requirements graph on CPython 3.11/Linux x86_64.
   Both PyPI and OSV reported 198 dependencies, zero vulnerable dependencies,
   and zero vulnerabilities. The validator reconciled all 198 resolved
   packages to 198 active exact requirements pins, reported no errors, and
   verified the required Tornado 6.6.1, Pillow 13.0.0, FastAPI 0.165.0,
   Starlette 1.10.0, and Filelock 4.3.0 versions. Retained evidence:
   [run artifact 17348048154](https://github.com/nazmulbijoy9105-coder/nlc_platform/actions/runs/50582378028/artifacts/17348048154).
   Artifact summary SHA-256:
   `a583fb35ff7a7f961d4dc2e0a9aa006eb9cbb48045ba2bb2345c80038063a961`.
   Requirements SHA-256:
   `017c8f1c52a8a246458d11c450915c93831e32b0d5d590259a6b1e89b0c3b446`.
   **NOTE (2026-12-23):** The requirements file has changed since that audited digest. Current `requirements.txt` SHA-256: `2f208b80fc60c96e0c16c180f533b7566f51cf6f6832c59664d3edc85b9635c6` (recorded 2026-12-23). A fresh full dependency audit against this manifest must be completed and its artifact retained before this closure item remains valid. The prior 2026-12-20 audit does not cover the current requirements set.
   **Accepted-risk note (2026-12-24):** CVE-2026-137940 affects Pillow 13.0.0 (`ImageMath` integer divide exception; CVSS 4.0 5.7; local/High/UI-required; availability-only; no fix version reported by PyPI or OSV). Repository grep found no `ImageMath` usage, so the vulnerable API is not reachable from this application. The release gate and CI audits ignore exactly CVE-2026-137940 / GHSA-rr9w-vmjp-9cg9 until Pillow 13.1.0 is available; a patched custom wheel (upstream commit f1d7ae17) is the preferred follow-up. Review date: 2027-01-15. This note does not add another status line for item 2.
3. **Compatibility:** run the complete backend suite against the upgraded
   FastAPI/Starlette, filelock, Pillow, and other dependency versions before
   deployment. Do not deploy this branch based only on successful resolution.
   Evidence: [backend compatibility verification](security-evidence/2026-11-26-security-closure.md).
   Status: CLOSED
   Closed 2026-11-25: the complete backend suite ran green against the
   upgraded dependency set in [GitHub Actions run 45495092857](https://github.com/nazmulbijoy9105-coder/nlc_platform/actions/runs/45495092857)
   (7/7 jobs) on the merged remediation commit; deployments re-run the same
   suite in CI before the release gate.
4. **Defusedxml production runtime exclusion:** the package metadata identifies
   PSFL, but no PSFL approval is granted for this production release. Repository
   search found no application import of Defusedxml or py-serializable. Both,
   together with the CycloneDX/boolean support pins, have been removed from
   `requirements-runtime.txt`. The production Dockerfile installs only that
   runtime manifest and fails the image build if the Defusedxml, serializable,
   CycloneDX or boolean modules are present. Defusedxml remains a transitive
   dependency only in the non-distributed CI audit-tool environment through
   pip-audit/CycloneDX; that environment is not copied into the customer image.
   This closes the production distribution finding by exclusion, not by
   accepting or approving PSFL terms. Any future runtime reintroduction remains
   blocked pending a new explicit written license decision.
   Evidence: [Defusedxml runtime exclusion and build guard](security-evidence/2026-12-19-defusedxml-runtime-exclusion.json),
   [Defusedxml license metadata](security-evidence/2026-11-26-security-closure.md),
   [production dependency license policy](DEPENDENCY_LICENSE_POLICY.md),
   [proprietary project license](../LICENSE), and
   [project license metadata](../pyproject.toml).
   Status: CLOSED
   Closed 2026-12-19: the production runtime manifest and Docker image exclude
   Defusedxml; the build guard makes reintroduction fail closed. No PSFL license
   approval or redistribution permission is claimed.
5. **Tornado:** upgraded to 6.6.1. This is required because 6.5.10 remains
   affected by the October/November 2026 RedirectHandler open-redirect and
   related advisories; 6.6.1 includes the subsequent triple-slash redirect fix.
   Evidence: [resolved Tornado version and advisory results](security-evidence/2026-11-26-security-closure.md).
   Status: CLOSED
   Closed 2026-11-25: tornado is pinned to 6.6.1 in requirements.txt, which
   includes the triple-slash redirect fix; the pin is enforced by the resolved
   dependency graph in CI.

No production deployment is claimed by this document alone. The current
pinned dependency graph has passed the live PyPI/OSV and exact-pin audit above;
that evidence is time-bounded and must be regenerated at release. Finding 4 is
closed only for the production artifact scope because Defusedxml is excluded
from the runtime image; its PSFL terms are not approved and no redistribution
permission is claimed. Remaining release blockers include successful isolated
Neon migration rehearsals, full compatibility tests, and protected production
environment verification. Any future production runtime inclusion of
Defusedxml requires a new explicit written license decision.
