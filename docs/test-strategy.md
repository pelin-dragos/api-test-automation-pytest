# Test strategy

Scope: the REST API of Toolshop 2.0, an open-source practice web shop (tools catalogue, cart, checkout, invoices, accounts, contact form, admin functions). This document says what is tested, at which level, why, and when a run counts as good enough. Numbers are in [metrics.md](metrics.md), cases in [test-cases.md](test-cases.md), defects in [defects.md](defects.md).

## 1. Goals

1. Give a fast, trustworthy answer to "is the API safe to release?" (smoke: 18 tests, about 8 s; everything: about 100 s).
2. Find defects that matter to a shop: wrong money, wrong access, lost data.
3. Keep the suite cheap to maintain: independent tests, no sleeps, no retries.

## 2. Risk analysis

Tests are prioritised by the impact of a failure times how likely it is. Every test case carries a risk level (`high`, `medium`, `low`), which drives severity labels in the Allure report and lets us run `--risk high` first.

| Area | What can go wrong | Impact | Risk | Where |
|---|---|---|---|---|
| Authorization | A customer reads or changes another customer's invoice, message or favourite; anyone edits the catalogue | Data leak, fraud | High | `security/` |
| Money | Wrong discount, rounding, total; an empty or reused cart becomes an invoice; unchecked stock | Lost revenue, disputes | High | `shop/` |
| Authentication | Tokens that do not expire, accounts that stay usable after being disabled, password reset that reveals who has an account | Account takeover | High | `accounts/` |
| Input handling | 500 instead of a validation error, stack traces in responses | Instability, information leak | Medium | all areas |
| Catalogue | Wrong filtering, sorting or paging; products repeated or lost between pages | Customers cannot find products | Medium | `catalogue/` |
| Contact form | Messages lost, readable by others | Support gaps | Medium | `contact/` |

## 3. Test levels

| Level | What | Tool | Count | Needs the application |
|---|---|---|---|---|
| Unit | The framework itself: HTTP client, token handling, masking, selection, conventions, reporting | pytest, respx (HTTP mocked) | 130 tests, 100% line and branch coverage (gate: 95%) | No |
| API (integration) | One request or a short flow against the real API and database | pytest, httpx | 255 cases, 439 test items | Yes |
| Not covered | See section 6 | | | |

An SDET also tests the test code: a framework bug (for example a report writer that failed on a file upload) can turn into false failures, so the framework has its own safety net, and it runs first in CI.

The suite follows the test pyramid in spirit: many cheap checks of the framework, then the API tests, which are the product of this project. UI tests are a separate project (Playwright) and are not duplicated here.

## 4. Approach

- **Techniques:** equivalence classes and boundaries (quantities, ages, lengths), decision tables for the pricing rules (rental, location and eco discounts, in `pricing.py` as an independent oracle), state transitions (invoice statuses, token lifetime), access-control matrix (anonymous, other customer, owner, administrator against each protected resource), error guessing from the Postman project's findings.
- **Oracles:** the API contract (Pydantic models validate every response shape), the business rules read from the application's behaviour, and the Postman project's defect register.
- **Defects are documented by tests, not just by tickets.** A confirmed defect becomes a strict `xfail` test with its `DEF-nnn` ID. When the application is fixed the test starts to pass, which fails the build and tells us to remove the marker. `scripts/check_defects.py` keeps the register and the markers in step.
- **Organisation:** area folders, purpose markers (`smoke`, `regression`, `negative`), IDs. Any slice can be run: by area, ID, risk or defect.

## 5. Test data and environment

- The application under test is cloned at a pinned tag and commit (2.0, MIT) and started with Docker Compose: API, web server, database and a mail catcher (registration, password reset and contact flows send e-mail).
- Each test creates its own customer, cart or product through fixtures and removes it afterwards, even on failure. Nothing depends on data another test left behind. Tests that can leave real data behind when a defect is present track what they create and delete it.
- Tests that temporarily change data every other test reads (the catalogue) carry `mutates_shared_data` and run alone, after the parallel phase.
- Credentials: the seeded administrator of the disposable database is public in the upstream documentation. Nothing else is stored; test accounts are generated at run time. Logs and reports mask tokens and passwords.

## 6. Out of scope, and why

| Not tested | Reason |
|---|---|
| PDF generation of invoices, stock decrement after checkout | They run in background workers (cron, queue) that this stack does not start. Two defects (DEF-013/014) depend on them. |
| `POST /refresh` (resets the database) | It wipes shared data; running it would make every other test unreliable (DEF-019 recorded, not exercised). |
| Anonymous carts being readable by id (DEF-016) | A product decision: carts are anonymous by design. |
| The web UI | Separate project. |
| Load and performance | Separate project (k6). |
| Penetration testing, active scanning | Separate project (security in CI). This suite checks access control and error disclosure only. |

## 7. Entry and exit criteria

**Start a run when:** Toolshop answers on `/products` within 180 s of `toolshop.py up`, and the database is freshly seeded (`reset`).

**A run is good when all of these hold:**

1. No test failed unexpectedly (every red test is a regression or a new finding).
2. No expected failure (a documented defect) turned green without the marker being removed (strict xfail guarantees this).
3. Unit tests pass at 95% coverage or more.
4. `docs/test-cases.md` and `docs/defects.md` match the tests (checked in CI).
5. No more than 3 tests are quarantined, each with an issue and a reason.

**A release candidate of the application is blocked when:** a `high` risk case fails unexpectedly.

## 8. Reporting and metrics

Allure report per run (steps, masked request and response attachments, labels for area, severity, case and defect IDs), JUnit XML, and a run summary (`scripts/metrics.py`). Measured: run time serial versus parallel, flakiness rate across repeated runs, time by area, slowest tests. Published after every run on `main`.

## 9. Risks of this project

- The application under test is a practice shop: findings are real for this version, but they say nothing about any production system.
- Several defects are intermittent (DEF-022, DEF-030). They are documented with non-strict expected failures; a deliberate trade-off, because strictness would make the build flaky.
- Timings were measured on a 32-core workstation. A CI runner with 4 cores will show a smaller speed-up.
