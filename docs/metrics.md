# Measured metrics

Measured on 2026-12-02 against Toolshop 2.0 running locally in Docker (Windows 11, 32 logical cores, 32 GB of memory). Numbers from a smaller machine, such as a CI runner with 2 to 4 cores, will show a smaller speed-up.

## Speed

Six consecutive runs of the whole API suite (`scripts/run_api_tests.py`): phase 1 in parallel, phase 2 (the tests that change shared data) on its own.

| Workers | Wall-clock time | Speed-up over serial |
|---|---|---|
| 0 (serial) | 361 s | 1.0x |
| 2 | 163 s | 2.2x |
| 4 | 94 to 104 s (3 runs) | 3.5x to 3.8x |
| 8 | 86 s | 4.2x |

Going from 4 to 8 workers saves only about 10 s: phase 2 (about 23 s) is serial by design and the first test of every worker pays the fixed cost of logging in and loading the catalogue once. Four workers is the default.

## Stability

All six runs, with four different amounts of parallelism, gave the same outcome for all 439 tests: **0 unstable tests (0.00%)**. No test is quarantined.

## Details of the comparison

- Runs compared: 6
- Tests per run: 439 (385 passed, 54 xfailed)
- Wall-clock time per run: 361s, 163s, 103s, 104s, 94s, 86s
- Unstable tests (different outcome between runs): 0 (0.00%)

## Time by area (sum of test durations, first run)

| Area | Seconds |
|---|---|
| shop | 140.8 |
| security | 75.6 |
| accounts | 68.8 |
| catalogue | 37.8 |
| contact | 32.2 |
| (top level) | 3.7 |

## Slowest tests (first run)

| Test | Seconds |
|---|---|
| `tests.api.security.test_catalogue_writes::test_an_administrator_can_create_change_and_delete_a_product` | 6.4 |
| `tests.api.shop.test_invoices::test_another_customer_cannot_change_an_invoice_they_do_not_own` | 5.4 |
| `tests.api.accounts.test_session::test_a_disabled_account_can_neither_log_in_nor_use_an_existing_token` | 4.8 |
| `tests.api.accounts.test_password::test_changing_the_password_replaces_the_old_one` | 4.6 |
| `tests.api.security.test_favorites::test_a_customer_can_remove_a_favourite` | 4.2 |
| `tests.api.security.test_access_control::test_who_may_read_an_invoice` | 4.0 |
| `tests.api.shop.test_invoices::test_an_invalid_status_or_status_message_is_rejected[message-too-long]` | 3.5 |
| `tests.api.security.test_access_control::test_contact_message_lists_and_replies_need_a_login` | 3.4 |
| `tests.api.shop.test_invoices::test_another_customers_invoice_looks_like_it_does_not_exist` | 3.4 |
| `tests.api.security.test_access_control::test_nobody_but_an_administrator_may_delete_or_list_users` | 3.2 |
