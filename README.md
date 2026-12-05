# toolshop-api-tests

[![CI](https://github.com/pelin-dragos/api-test-automation-pytest/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/pelin-dragos/api-test-automation-pytest/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Allure report](https://img.shields.io/badge/report-Allure-purple.svg)](https://pelin-dragos.github.io/api-test-automation-pytest/)

API test automation for [Toolshop 2.0](https://github.com/testsmith-io/practice-software-testing), an open-source practice web shop, built with Python, pytest and httpx. It is written as a team would write it: independent tests, typed framework, tests for the framework itself, a quality gate in CI and a published report.

**In numbers:** 255 test cases (439 test items) in 5 areas, 36 documented application defects, 130 framework unit tests at 100% coverage, a full run in about 100 s on 4 workers (361 s serial), 0 unstable tests across 6 runs.

## What it tests

| Area | Examples |
|---|---|
| Catalogue | search, filtering, sorting, paging, product detail |
| Shop | cart, payments, invoice creation and its pricing rules (rental, location and eco discounts) |
| Accounts | registration, profile, sessions and token lifetime, password change and reset |
| Contact | contact form, replies, e-mails sent by the application |
| Security | access control matrix (anonymous, other customer, owner, administrator), catalogue write permissions, error disclosure |

Every test has an ID, a risk level and, when it documents a bug, a defect ID: see [docs/test-cases.md](docs/test-cases.md). The reasoning behind it all is in [docs/test-strategy.md](docs/test-strategy.md).

## What it does not test, and why

PDF generation and stock decrement (background workers this stack does not start), the database reset endpoint (it would break every other test), the web UI, load and active security scanning (separate projects). The full list with reasons is in section 6 of the [test strategy](docs/test-strategy.md).

## Findings

The suite documents **36 defects** of Toolshop 2.0 ([docs/defects.md](docs/defects.md)): for example any logged-in customer can change the status of another customer's invoice (DEF-011), anyone can create products without logging in (DEF-017), stock is never checked (DEF-026). Each defect is a strict `xfail` test, so CI stays green while it exists and turns red when the application is fixed ([ADR 0005](docs/adr/0005-known-defects-are-strict-xfail-tests.md)).

## How to read a report

After every run on `main` the [Allure report](https://pelin-dragos.github.io/api-test-automation-pytest/) is published (see [docs/ci-cd.md](docs/ci-cd.md)); every run also keeps its raw results as a workflow artifact. In the report:

- **Suites / Behaviors:** tests by area and by severity (the severity is the test's risk level).
- **A test's steps:** every HTTP exchange is a step, with the request and response attached (tokens and passwords are masked).
- **Expected failures:** tests that document a known defect (labelled with their `DEF-nnn` ID) are expected to fail. Any other failure is a regression or a new finding.
- **Trend:** history across runs shows pass rate and duration over time.

## Quick start

Requirements: Docker, Git, [uv](https://docs.astral.sh/uv/).

```bash
uv sync                                  # install pinned dependencies
cp .env.example .env                     # local settings (never committed)
uv run python scripts/toolshop.py up     # clone Toolshop 2.0, build, start, seed the database
uv run pytest tests/unit                 # unit tests of the framework
uv run python scripts/run_api_tests.py   # API tests: parallel, then the tests that change shared data
uv run python scripts/toolshop.py down   # stop and clean up
```

Unit tests of the framework need no application: `uv run pytest tests/unit --cov`.

## Running the tests

Start the application under test once, run what you need, stop it when you are done:

```bash
uv run python scripts/toolshop.py up      # build and start Toolshop, seed the database
uv run python scripts/toolshop.py reset   # fresh data without rebuilding (do this before a full run)
uv run python scripts/toolshop.py down    # stop and clean up
```

| I want to... | Command |
|---|---|
| check the framework itself (no application needed) | `uv run pytest tests/unit` |
| a quick check after a deploy: the critical paths | `uv run python scripts/run_api_tests.py --suite smoke` |
| run everything | `uv run python scripts/run_api_tests.py --suite full` |
| run one area | `uv run python scripts/run_api_tests.py --suite shop` (see all with `--list-suites`) |
| run one test case by its ID | `uv run pytest tests/api --case INV-001` (several: `--case INV-001,CRT-002`) |
| run everything of a given risk | `uv run pytest tests/api --risk high` |
| run the tests of a known defect | `uv run pytest tests/api --defect DEF-007` |
| run tests by part of their name | `uv run pytest tests/api -k thor` |
| debug one test, with every HTTP exchange printed | `uv run pytest tests/api --case CRT-002 -x -s --log-cli-level=DEBUG` |
| get JUnit and Allure reports | `uv run python scripts/run_api_tests.py --allure --report-dir reports/run-1` |

`scripts/run_api_tests.py` is the normal entry point: it runs the tests that only read shared data in parallel, then the few that change the catalogue on their own (see [docs/metrics.md](docs/metrics.md)). Plain `pytest` runs everything in one process, which is fine for a handful of tests. Extra pytest options go after `--`, for example `--suite security -- --risk high`.

### How the tests are grouped

- **By area, in folders:** `catalogue/`, `shop/` (cart, payments, invoices), `accounts/`, `contact/`, `security/` under `tests/api/`. These are the area suites.
- **By purpose, with markers:** `smoke` (critical paths, a subset of regression), `regression` (everything functional), `negative` (invalid input and missing permissions), `defect` (documents a known defect), `mutates_shared_data`, `quarantine`.
- **By meaning, with IDs:** every test has a case ID (`INV-001`), a risk level and, when it documents a bug, a defect ID. `docs/test-cases.md` lists them all; `--case`, `--risk` and `--defect` select by them.

### When they run on their own

- Every pull request and every push to `main`: lint, type check, documents-match-tests checks, unit tests on Python 3.12, 3.13 and 3.14, then the API tests against a freshly built Toolshop, also on all three versions. A newer push to the same pull request cancels the older run.
- Every night at 02:17 UTC, on `main`: the same run, to catch drift in dependencies or in the pinned application.
- On demand, from the Actions tab (`workflow_dispatch`).
- After a run on `main`, the Allure report (with trend history) is published to GitHub Pages; the JUnit files, Allure results and container logs of every run are kept for 14 days as artifacts.

How the pipeline is protected and kept up to date: [docs/ci-cd.md](docs/ci-cd.md).

## Layout

```
src/toolshop_api_tests/   the framework: config, HTTP client, auth, models, factories, helpers
tests/unit/               tests of the framework itself (no application needed)
tests/api/                tests of the Toolshop API (need the application running)
docker/compose.yml        the application under test: API, web server, database, mail catcher
scripts/toolshop.py       fetch (pinned version), up, reset, down
scripts/list_cases.py     regenerates docs/test-cases.md from the test markers (--check in CI)
scripts/check_defects.py  checks docs/defects.md and the defect markers agree (CI)
scripts/run_api_tests.py  API tests in two phases (parallel, then serial), JUnit and Allure output
scripts/metrics.py        durations, slowest tests and unstable tests from JUnit reports
docs/flaky-test-policy.md how unstable tests are prevented, found and quarantined
docs/metrics.md           measured speed and stability
docs/test-cases.md        every API test case: ID, risk, type, behaviour (generated)
docs/defects.md           defects found or confirmed by the tests
```

## Metrics

Measured on 2026-12-02 (details and method in [docs/metrics.md](docs/metrics.md)):

| What | Result |
|---|---|
| API test cases / test items | 255 cases, 439 items (parametrized variants counted) |
| Outcome of the last runs | 385 pass, 54 documented defects (expected failures), 0 unexpected failures |
| Run time, serial | 361 s |
| Run time, 4 workers (default) | 94 to 104 s (about 3.5x faster) |
| Unstable tests across 6 runs | 0 of 439 (0.00%) |
| Quarantined tests | 0 (cap: 3) |
| Framework unit tests | 130 tests, 100% line and branch coverage, about 2 s |
| Share of test time by area | shop 39%, security 21%, accounts 19%, catalogue 11%, contact 9% |

Reproduce: `uv run python scripts/run_api_tests.py --workers 4 --report-dir reports/run-1 --allure`, then `uv run python scripts/metrics.py reports/run-1`. How unstable tests are handled: [docs/flaky-test-policy.md](docs/flaky-test-policy.md).

## Documentation

| Document | What it answers |
|---|---|
| [docs/test-strategy.md](docs/test-strategy.md) | Risks, levels, data, scope and exit criteria |
| [docs/adr/](docs/adr/README.md) | Why `httpx`, Pydantic, `uv`, a pinned application, strict `xfail`, no retries |
| [docs/ci-cd.md](docs/ci-cd.md) | Pipeline, quality gate and supply-chain choices |
| [docs/flaky-test-policy.md](docs/flaky-test-policy.md) | How unstable tests are prevented, found and quarantined |
| [docs/metrics.md](docs/metrics.md) | Measured speed and stability |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How to add a test and open a pull request |

## License

[MIT](LICENSE). Toolshop is a separate project (MIT up to tag 2.0) and is not part of this repository.
