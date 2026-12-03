# 0001. `httpx` as the HTTP client

**Context.** The framework needs an HTTP client with timeouts, connection reuse, custom auth and the ability to log and mask every exchange. `requests` is the usual choice; `httpx` has the same style plus a pluggable auth flow and first-class transports.

**Decision.** Use `httpx`, wrapped in one `ApiClient` class. Tests never call `httpx` directly.

**Consequences.**
- Token handling is an `httpx.Auth` (`TokenAuth`: lazy login, renewal 30 s before expiry, no retry on 401), so tests never handle tokens.
- Unit tests mock the network with `respx`, so the framework is tested without the application.
- The wrapper is the single place for logging, masking, the Allure steps and `expect_status`. Swapping the library later touches one module.
- Cost: a dependency that is younger than `requests`; accepted, it is mature and typed.
