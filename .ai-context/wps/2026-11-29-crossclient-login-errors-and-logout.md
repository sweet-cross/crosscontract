# WP: CrossClient — clear login errors and logout on close

**Source:** [sweet-cross/crosscontract#159](https://github.com/sweet-cross/crosscontract/issues/159) (points 1 and 2; originally #145), conversation 2026-11-29
**Blocked by:** None (can start immediately)
**Status:** todo

## Goal
A failed login tells the user what to check, without revealing anything the server
deliberately hides (it returns one `LOGIN_BAD_CREDENTIALS` for an unknown user, a wrong
password and an inactive account). Closing a client logs it out, because the backend now
allows several logins per user and nothing else ends them before they expire.

## What to build
- Creating a `CrossClient` with an empty or `None` username or password raises
  `ValueError` before any request is sent. This covers clients created by `CrossReader`
  and `CrossSubmitter`, which construct a `CrossClient`.
- A failed login, at construction or on a later re-login in `request()`, raises
  `AuthenticationError` whose message lists what to check, followed by a technical-details
  line with the raw status and `detail` for bug reports.
- `close()` (and so `__exit__`) sends `POST /user/auth/logout` best-effort, then closes the
  HTTP client. A failing logout never raises.

## Decisions
- **Raise the existing `AuthenticationError`, not `HTTPStatusError` or a new class**: it
  already lives in `crosscontract.exceptions`, carries `status_code`, and is what a caller
  expects from a failed login. This breaks code that catches `HTTPStatusError` from login;
  the PR title needs a `!`.
- **Build the message in `authenticate()`, not in `raise_from_response`**: the generic
  status mapping knows nothing about login codes and maps `400` to a plain
  `CrossClientError`.
- **One message for the first login and for a re-login**: with several logins per user
  allowed, a re-login fires only after expiry, so the same causes apply.
- **Raw code always shown, labelled as technical details for reporting**; an unknown code
  falls back to the generic checks, so nothing is hidden.
- **The server line names the URL and says it should be correct if not manually changed**,
  identical whether or not `base_url` was set. It never mentions other environments, since
  that would leak non-public deployment information.
- **Transport failures are wrapped**: `httpx.TransportError` during login is re-raised as
  `AuthenticationError(...) from exc`, with `status_code=None`.

### Message shape
Agreed wording for the bad-credentials case:

```
Login failed. Please check that:
  - your username/email and password are correct
  - your account is active
  - the URL of the server is correct (should be correct if not manually
    changed): https://backend.sweet-cross.ch
Technical details (please include them when reporting this problem):
  HTTP 400, LOGIN_BAD_CREDENTIALS
```

Checks per case (the technical-details line is always present):

| Case | Checks listed |
|---|---|
| `400 LOGIN_BAD_CREDENTIALS` | credentials, account active, server URL line |
| `400 LOGIN_USER_NOT_VERIFIED` | verify the account via the email link |
| `404` / `405` on the login endpoint | server URL line |
| `5xx` | server problem, not your credentials; try again later |
| Transport error (no response) | server URL line, network connection; technical details carry the httpx error type and text |
| Any other status or code | server URL line (generic) |

## Interface (draft)

```python
class CrossClient:
    def __init__(
        self,
        username: str,
        password: str,
        base_url: str = DEFAULT_URL,
        verify: bool = True,
    ) -> None:
        """Raise ValueError for an empty or None credential, before any request."""

    def authenticate(self) -> str:
        """Log in and return the token; raise AuthenticationError on failure.

        status_code is the HTTP status, or None for a transport failure (raised from
        the httpx error).
        """

    def close(self) -> None:
        """Log out best-effort, then close the HTTP client; never raises on logout."""
```

## Scope
- **In:** credential check, login error messages, logout on `close()`.
- **Out:** the expired-token `403` refresh (#159 point 3; needs verification against a
  real expired token first); whitespace-only credentials (left to the server); changes
  to `raise_from_response`.

## Acceptance criteria
- [ ] An empty or `None` username or password raises `ValueError` before any request,
      for clients created directly and through `CrossReader` / `CrossSubmitter`.
- [ ] Each case in the table raises `AuthenticationError` with the listed checks and a
      technical-details line holding the status and the raw `detail`.
- [ ] The server line shows `base_url` with the agreed wording and never names another
      environment.
- [ ] A transport failure during login raises `AuthenticationError` with
      `status_code=None` and the httpx error as `__cause__`.
- [ ] A failed re-login inside `request()` raises the same `AuthenticationError`.
- [ ] `close()` sends `POST /user/auth/logout` once; a logout that returns an error status
      or fails in transport does not raise, and the HTTP client is still closed.
- [ ] Calling `close()` again (`__exit__`, `atexit`, `__del__`) sends no second logout and
      does not raise.
- [ ] Tests use mocked HTTP (respx); the existing test expecting `HTTPStatusError` from
      login is updated.

## Notes
- Edge cases: `close()` runs from `__exit__`, `atexit` and `__del__`, so it must be
  idempotent. Skip the logout when no token was ever obtained (login failed). The logout
  must bypass `request()`, so a `401` on logout cannot trigger a re-login.
- `__del__` may run during interpreter shutdown, when a network call can fail in odd ways;
  best-effort covers it, but keep the logout fully inside the `try`.
- `CrossReader` and `CrossSubmitter` keep their own `None` checks; the new check in
  `CrossClient` is what covers empty strings for them.
- Touches `crossclient/crossclient.py` and `src/tests/crossclient/test_crossclient.py`;
  the `authenticate` docstring gains a `Raises:` section.
