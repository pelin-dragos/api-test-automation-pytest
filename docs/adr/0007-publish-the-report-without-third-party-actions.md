# 0007. Publish the Allure report with our own steps

**Context.** Allure history (trend across runs) needs the previous report. Several marketplace actions do this, but they run with a write token and are one more supply-chain link.

**Decision.** One job in `ci.yml` downloads the results, installs the Allure command line from the official release after checking its SHA-256, restores `history/` from the `gh-pages` branch, generates the report and pushes it back. Only that job gets `contents: write`. Every action in the workflow is pinned by commit SHA.

**Consequences.**
- No third-party code with write access to the repository.
- The report is plain static files, viewable from any host.
- Cost: about 30 lines of shell to maintain. Pages needs a public repository or a paid plan.
