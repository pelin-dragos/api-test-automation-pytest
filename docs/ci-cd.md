# CI/CD

One workflow, `.github/workflows/ci.yml`, covers pull requests, `main` and the nightly run.

## Jobs

| Job | Runs on | What it proves |
|---|---|---|
| Lint and type-check | Python 3.13 | `ruff`, `mypy --strict`, `docs/test-cases.md` and `docs/defects.md` match the tests |
| Unit tests | Python 3.12, 3.13, 3.14 | the framework itself, 95% coverage gate (100% today) |
| API tests | Python 3.12, 3.13, 3.14 | the Toolshop API, after a smoke run that fails fast |
| Publish Allure report | after `main` and nightly only | the report on GitHub Pages, with history |

The matrix uses `fail-fast: false`: one failing Python version does not hide the result of the others.

## Speed and cost

- `uv` caches downloaded packages between runs (`enable-cache`).
- Runs of the same pull request cancel each other; runs on `main` never do, so each merge keeps its report.
- Every job has a `timeout-minutes`, so a hung stack cannot burn minutes.
- API tests run with 4 workers (see `docs/metrics.md` for the measurements).

## Reports and failures

- Every API job uploads `reports/` as `test-reports-py<version>`: JUnit files, Allure results, and `containers.log` when the job failed. Retention is 14 days.
- The job summary shows run time, slowest tests and time per area (`scripts/metrics.py`).
- The publish job downloads the Python 3.13 results, restores the previous `history/` from the `gh-pages` branch, runs `allure generate` and pushes the result back. The Allure archive is checked against a SHA-256 before it is unpacked.

## Supply chain

- Every action is pinned to a full commit SHA, with the version in a comment. Dependabot proposes updates weekly (`.github/dependabot.yml`), grouped, for actions and for `uv.lock`.
- The default token is read-only (`permissions: contents: read`). Only the publish job gets `contents: write`, and only to push `gh-pages`.
- No secrets are used. The Toolshop admin credentials in the workflow belong to a disposable database and are public in the upstream documentation.
- The pull request workflow runs on `pull_request`, not `pull_request_target`, so code from a fork never runs with write access.

## Quality gate (branch protection)

`.github/rulesets/main.json` is the ruleset for `main`: no deletion, no force-push, linear history, changes only through a pull request with resolved conversations, and these checks must pass with the branch up to date:

`Lint and type-check`, `Unit tests (Python 3.12|3.13|3.14)`, `API tests (Python 3.12|3.13|3.14)`.

It is not applied yet, because the repository is not on GitHub. After approval to publish:

```powershell
gh api repos/<owner>/<repo>/rulesets --method POST --input .github/rulesets/main.json
```

Also after publishing: Settings → Pages → Source "Deploy from a branch" → `gh-pages` / root (the branch exists after the first run on `main`), and the README badge:

```markdown
[![CI](https://github.com/<owner>/<repo>/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/<owner>/<repo>/actions/workflows/ci.yml)
```

## Not verified locally

The workflow cannot run before the repository is on GitHub. Verified here: YAML parses, the commands in each step run on the local stack, unit tests pass on Python 3.12 and 3.15, and every pinned SHA resolves to its release tag. Not verified: Python 3.14 (not installed here), the Pages publish job, and the first matrix run on GitHub.

## Security scan

A separate workflow, `.github/workflows/security.yml`, calls the reusable scan of
[security-automation-ci](https://github.com/pelin-dragos/security-automation-ci), pinned to its
release `v1.0.0`: Semgrep, Trivy and a check for committed secrets, on every pull request and
on `main`. A new high or critical finding fails it. It is not a required check of the branch
ruleset. Exceptions are decided in that repository, with an owner, a reason and an expiry date.
