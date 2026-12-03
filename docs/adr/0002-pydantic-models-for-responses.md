# 0002. Pydantic models validate every response

**Context.** Checking `response.json()["total"] == 3` scatters knowledge of the response shape through the tests, and a renamed field fails with a `KeyError` far from the cause.

**Decision.** Each resource has a Pydantic model (`models.py`); the API helpers return models. A response that does not match fails at the helper with the field name.

**Consequences.**
- The shape of the API is checked on every call, so the contract is tested as a side effect.
- Tests read like the business (`invoice.total`), not like JSON.
- Cost: models must be kept in step with the API; unit tests and the first failure make drift visible.
