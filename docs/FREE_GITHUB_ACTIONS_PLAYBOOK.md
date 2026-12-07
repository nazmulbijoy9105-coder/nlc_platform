# NB TECH — Free GitHub Actions playbook

## Objective

Reduce avoidable GitHub-hosted runner minutes and duplicated workflow maintenance without weakening tests, security, legal controls, migration checks, or release evidence.

## Shared workflows

This repository publishes reusable workflows:

- `.github/workflows/reusable-python-quality.yml`
- `.github/workflows/reusable-node-quality.yml`

Call them from another repository with `workflow_call`. For production use, pin the `uses:` reference to an immutable commit SHA. A version tag is acceptable only when protected from movement.

### Python caller example

```yaml
name: CI
on:
  pull_request:
    paths:
      - "app/**"
      - "tests/**"
      - "requirements*.txt"
      - "pyproject.toml"
      - ".github/workflows/**"
  push:
    branches: [main]
    paths:
      - "app/**"
      - "tests/**"
      - "requirements*.txt"
      - "pyproject.toml"
      - ".github/workflows/**"

permissions:
  contents: read

concurrency:
  group: ci-${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true

jobs:
  quality:
    uses: nazmulbijoy9105-coder/nlc_platform/.github/workflows/reusable-python-quality.yml@<PINNED_COMMIT_SHA>
    with:
      python-version: "3.12"
      install-command: "python -m pip install -e '.[dev]'"
      lint-command: "ruff check app tests migrations"
      test-command: "pytest -q"
      cache-dependency-path: "pyproject.toml"
```

Replace the placeholder with the immutable commit SHA of the reviewed shared workflow. Do not copy the angle-bracket placeholder literally.

### Node caller example

```yaml
jobs:
  quality:
    uses: nazmulbijoy9105-coder/nlc_platform/.github/workflows/reusable-node-quality.yml@<PINNED_COMMIT_SHA>
    with:
      node-version: "22"
      install-command: "npm ci"
      lint-command: "npm run lint"
      test-command: "npm test -- --run"
      build-command: "npm run build"
```

Adapt commands to the actual scripts in each caller repository.

## Cost controls to apply to ordinary CI

1. Use `paths` / `paths-ignore` only where omitted paths cannot affect the job's result. Always include workflow files and shared configuration in relevant filters.
2. Use `concurrency` with `cancel-in-progress: true` for superseded PR and branch CI.
3. Set realistic `timeout-minutes` on jobs.
4. Cache package-manager downloads, not build outputs that could conceal stale or unsafe artifacts.
5. Avoid uploading duplicate reports. Keep only reports needed for debugging, audit, or release evidence.
6. Set artifact `retention-days` explicitly. Preserve legally or operationally required release evidence in an appropriate durable store; GitHub artifacts are not the sole archive.
7. Run expensive full suites on merge, nightly, or manual dispatch only when the risk model permits. Keep fast security, unit, RLS, migration and contract gates on every relevant PR.
8. Use workflow-level permissions with least privilege. Reusable quality workflows above request read-only repository contents.

## Private repository compute

Reusable workflows do not transfer or eliminate the caller repository's Actions billing. They reduce duplication and can reduce execution time, but private caller jobs still consume the applicable included minutes.

A self-hosted runner can avoid GitHub-hosted runner charges, but its hardware, electricity, network, maintenance and security are the operator's responsibility. Do not attach a persistent self-hosted runner to workflows that execute untrusted fork pull-request code. Use ephemeral or tightly isolated runners for trusted private workloads.

## NLC-specific non-negotiable controls

Do not remove or weaken:

- PostgreSQL integration tests and fresh-database migration rehearsals.
- RLS enforcement and tenant-isolation/forged-token regression tests.
- Legal rule identity, source/citation and scoring guard tests.
- Production deployment SHA checks, readiness checks and release evidence.
- Independent approval and controlled production migration gates.

The shared Python workflow is an optional common quality layer. It does not replace NLC's existing specialized CI or release workflows.

## Rollout

1. Merge and validate these reusable workflows in this public repository.
2. Pin the merged workflow commit SHA in one low-risk caller.
3. Verify the caller's workflow succeeds and inspect actual billed minutes.
4. Migrate remaining repositories incrementally.
5. Keep each repository's specialized gates local.
6. Compare monthly Actions usage before and after; do not claim savings without measured usage.
