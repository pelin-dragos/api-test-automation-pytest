# 0003. `uv` with a lockfile

**Context.** A test suite that installs different versions on different days is not reproducible. CI also needs a fast, cacheable install on three Python versions.

**Decision.** Manage the project with `uv`: `pyproject.toml` for intent, `uv.lock` for exact versions, `uv sync --locked` in CI (it fails if the lock is out of date). Dependabot updates the lock weekly.

**Consequences.**
- Same versions locally and in CI; a dependency change is a reviewed pull request.
- One tool for environments, Python versions and running scripts.
- Cost: contributors need `uv` (one command to install).
