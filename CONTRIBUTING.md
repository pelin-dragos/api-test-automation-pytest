# Contributing

Thank you for looking. This is a portfolio project, but it is kept to the standard of a team repository.

## Set up

```bash
uv sync
uv run pre-commit install        # ruff, formatting and file checks before every commit
cp .env.example .env
uv run python scripts/toolshop.py up
```

## Workflow

1. Branch from `main`: `feat/...`, `fix/...`, `docs/...`, `ci/...`.
2. Make the change. Run the checks locally (below).
3. Open a pull request. Fill in the template. CI must be green.
4. Squash-merge. The pull request title becomes the commit message, so write it as a
   [Conventional Commit](https://www.conventionalcommits.org/): `feat:`, `fix:`, `test:`, `docs:`, `ci:`, `deps:`, `refactor:`.

## Checks before you push

```bash
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run pytest tests/unit --cov --cov-fail-under=95
uv run python scripts/list_cases.py          # regenerate docs/test-cases.md
uv run python scripts/check_defects.py
uv run python scripts/run_api_tests.py       # needs the application running
```

## Writing a test

- Every API test has a case ID (`@pytest.mark.case("INV-032")`, unique) and a risk level (`@pytest.mark.risk("high")`). The conventions are enforced when pytest collects the tests.
- Use the fixtures for data (`registered_user`, `make_customer`, `make_cart`): each test creates and cleans up its own data. Never depend on another test.
- A test that documents a known application defect is a strict `xfail` with `@pytest.mark.defect("DEF-nnn")`, and the defect gets a row in `docs/defects.md`. `scripts/check_defects.py` fails if the two disagree.
- No sleeps and no retries. Read [docs/flaky-test-policy.md](docs/flaky-test-policy.md).
- No secrets in the repository. Test accounts are created at run time and deleted afterwards.
- Everything in the repository is written in English.

## Application under test

Toolshop is pinned to tag **2.0** (MIT) and is cloned at run time. Later upstream tags are not under a free licence: do not copy any of its code or assets into this repository.
