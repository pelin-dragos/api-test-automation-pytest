# 0006. No retries; parallel runs in two phases

**Context.** 439 tests take 361 s serially, too slow for a pull request. Parallel runs and retries are the usual fixes, and both can hide problems.

**Decision.**
1. No blind retries (`--reruns`). A flaky test is investigated, fixed or quarantined with an issue (cap: 3). See `docs/flaky-test-policy.md`.
2. `pytest-xdist` runs everything that only reads shared data in parallel (phase 1). The few tests marked `mutates_shared_data` run alone afterwards (phase 2). `scripts/run_api_tests.py` does both and writes one JUnit file per phase.
3. Four workers by default.

**Consequences.**
- 361 s becomes 94-104 s (3.5x); 8 workers only reach 86 s because phase 2 is serial.
- 0 of 439 tests were unstable across 6 runs with different parallelism.
- Retries would have hidden two real defects found while building the suite.
- Cost: each test makes its own data, which is slower than sharing; speed comes from parallelism instead.
