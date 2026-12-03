# 0005. Known defects are strict `xfail` tests

**Context.** The application has real defects. Options: leave failing tests red (CI is never green), skip them (they rot and nobody learns when a fix lands), or delete them (the knowledge is lost).

**Decision.** A test that documents a defect asserts the *correct* behaviour and is marked `xfail(strict=True)` plus `defect("DEF-nnn")`. The defect has a row in `docs/defects.md`. `scripts/check_defects.py` fails CI if a marker has no row or a row has no test.

**Consequences.**
- CI is green while the defect exists, and turns red when it is fixed, which is the signal to remove the marker.
- The register stays honest: it cannot drift from the tests.
- Intermittent defects (DEF-022, DEF-030) use non-strict `xfail`, because a strict one would make the build flaky; this is the one documented exception.
- Cost: a test that fails for the wrong reason is also "expected"; reviewers check the failure message when adding one.
