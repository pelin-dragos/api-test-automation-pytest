# 0004. Pin Toolshop 2.0 and clone it at run time

**Context.** The application under test is open source, but only tag 2.0 and earlier are MIT-licensed; later tags are "all rights reserved". Copying it into this repository would also freeze a large codebase that is not ours.

**Decision.** `scripts/toolshop.py` clones the upstream repository at tag `2.0` and checks the commit hash (`fbe6d41...`); a mismatch fails loudly in case the tag is ever moved. The clone lives in `.toolshop/`, ignored by Git. Nothing from upstream is committed.

**Consequences.**
- No licence problem and a small repository.
- Results are reproducible: every run tests the same code.
- Cost: the first start downloads and builds the stack (a few minutes in CI). Newer upstream behaviour is not covered.
