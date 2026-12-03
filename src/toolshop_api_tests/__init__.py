"""Test framework for the Toolshop practice application.

How the modules fit together, from the bottom up:

- `config`, `redact`: settings from the environment, and masking of secrets. No HTTP.
- `client`, `auth`: the HTTP layer. One client class, one authentication class.
- `models`, `factories`: typed request/response shapes and unique test data.
- `users`, `carts`, `invoices`, ...: one small class per API area. They hold URLs and request
  bodies so that tests read like the business ("add to cart"), not like HTTP.
- `pricing`: the invoice pricing rules as a pure function, used as an independent oracle.
- `conventions`, `selection`, `reporting`, `metrics`: test infrastructure (rules every test must
  follow, choosing tests by ID or risk, report content, run statistics).

Tests import from here and never use `httpx` directly (see docs/adr/0001).
"""
