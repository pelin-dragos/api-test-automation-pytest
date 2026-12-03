# toolshop-api-tests

API test automation for the [Toolshop](https://github.com/testsmith-io/practice-software-testing)
practice application, built with Python, pytest and httpx.

> Work in progress (stage 6 of 7). The full README, test strategy and reports come in later stages.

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
| Framework unit tests | 122 tests, 100% line and branch coverage, about 2 s |
| Share of test time by area | shop 39%, security 21%, accounts 19%, catalogue 11%, contact 9% |

Reproduce: `uv run python scripts/run_api_tests.py --workers 4 --report-dir reports/run-1 --allure`, then `uv run python scripts/metrics.py reports/run-1`. How unstable tests are handled: [docs/flaky-test-policy.md](docs/flaky-test-policy.md).

The application under test is cloned at a pinned tag into `.toolshop/` (ignored by Git) and is
never copied into this repository.
