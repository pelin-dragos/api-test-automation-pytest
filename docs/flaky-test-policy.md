# Flaky-test policy

A test is **flaky** when it gives different results for the same code against the same application. A flaky test is worse than no test: people learn to ignore red builds. This is how we prevent, find and handle them.

## Rules

1. **No blind retries.** We do not use `--reruns` or any "run it again until it passes" setting. A retry turns a real signal into noise, and it would have hidden two of the defects this suite found (DEF-030 and the order dependence behind DEF-022).
2. **No sleeps.** Waiting for something uses a deadline and polling (see `MailCatcher.wait_for`), never a fixed pause.
3. **Find the cause before anything else.** Classify the flake:

   | Cause | Example from this project | What we do |
   |---|---|---|
   | The test shares state | A fixed e-mail address passed on the first run and for the wrong reason on the second | Fix the test: unique data per test (`build_registration`, `make_customer`, `make_cart`) |
   | The test depends on the clock | Setting an invoice to its current status inside the same second returns 404 | If it is the application, record a defect (DEF-030); if it is the test, remove the dependency |
   | The application is unstable | Sorting by a column with ties repeats and skips products depending on database state (DEF-022) | Document it as a defect: `@pytest.mark.defect(...)` with a non-strict `xfail` |
   | The environment is unstable | Stale cache after a database reset showed IDs from an old seed | Fix the environment (`toolshop.py reset` clears the cache) |
   | Tests run in parallel and collide | A test that creates catalogue records while others read the catalogue | Mark it `mutates_shared_data`; `scripts/run_api_tests.py` runs it alone |

4. **Isolation is the default.** Every test creates the data it needs and does not depend on another test's data or order. Anything shared is read-only and created once per session.

## How flaky tests are found

- `scripts/run_api_tests.py` runs the suite in parallel, which is already a good stress test for hidden shared state.
- `scripts/metrics.py reports/run-1 reports/run-2 reports/run-3` compares repeated runs and lists every test whose outcome changed; it exits with a failure when the list is not empty. Today this is run by hand; a scheduled nightly job that does it automatically is part of the CI/CD stage.
- The flakiness rate (unstable tests divided by all tests) is reported with every comparison and kept in the README metrics.

## Quarantine

When a test is flaky and the cause is not yet known, it may be quarantined so the build stays trustworthy while someone investigates:

```python
@pytest.mark.quarantine("FLAKY-001", reason="fails about one run in ten when two tests share X")
```

- The test **still runs** and still appears in every report, as an expected failure with the issue ID in the reason. Passing quietly is not a way out either: it keeps showing in the metrics.
- A tracking issue ID and a reason are **required**; collection stops otherwise (`conventions.py`).
- The quarantine is **capped at 3 tests** (`MAX_QUARANTINED`). More than that stops the run: a growing quarantine means the policy is failing, not that the tests are.
- A quarantined test is fixed or deleted within two weeks. It is never deleted silently: the issue records why.

Known application defects that behave intermittently are *not* quarantined; they are documented as defects (`docs/defects.md`) with a non-strict `xfail`, because their cause is known.

## Current state

No test is quarantined. Intermittent behaviour known today: DEF-022 and DEF-030, both application defects (see `docs/defects.md`).
