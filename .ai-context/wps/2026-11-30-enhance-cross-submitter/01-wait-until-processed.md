# WP 01: Wait until a Submission is processed

**Overview:** [00-overview.md](00-overview.md)
**Blocked by:** None (can start immediately)
**Status:** todo

## What to build
A data provider can hand over a Submission or its uuid and get it back once it reaches a
final state, with its processing outcome. If processing takes longer than the timeout,
they get an error naming the last state seen. This is the tracer bullet through
schemas → exceptions → service → submitter.

## Interface (draft)

```python
# crossclient/services/submission/schemas.py
FINAL_SUBMISSION_STATES: frozenset[SubmissionState]  # current, rejected, failed, superseded

# exceptions/client_exceptions.py
class SubmissionTimeoutError(TimeoutError):
    """A Submission did not reach a final state within the timeout."""

    last_state: SubmissionState

# SubmissionContractService
def wait_until_processed(
    self,
    submission: Submission | UUID | str,
    timeout: float = ...,
    poll_interval: float = ...,
) -> Submission:
    """Poll get_submission_info until the Submission is in a final state."""

# CrossSubmitter
def wait_until_processed(
    self,
    submission: Submission | UUID | str,
    timeout: float = ...,
    poll_interval: float = ...,
) -> Submission:
    """Pass through to client.submissions.wait_until_processed."""
```

## Acceptance criteria
- [ ] Returns the latest `Submission` as soon as its state is in `FINAL_SUBMISSION_STATES`, including when the state is already final on the first poll.
- [ ] A `rejected` or `failed` Submission is returned, not raised.
- [ ] Accepts a `Submission`, a `UUID` or a `str`.
- [ ] Raises `SubmissionTimeoutError` with `last_state` set once `timeout` passes without a final state.
- [ ] `CrossClientError` from `get_submission_info` propagates unchanged.
- [ ] `SubmissionTimeoutError` is exported from `crosscontract.exceptions`.
- [ ] Tests do not actually sleep (time and sleep are patched or injected).

## Notes
- Applies the overview decisions on the final states, not raising on `rejected` / `failed`, and the timeout error.
- Keep a one-line comment on `superseded`: the server should not produce it mid-wait; it is there for robustness.
- Decide the default `timeout` and `poll_interval` here.
- Touches `crossclient/services/submission/` (schemas, service), `exceptions/`, `services/submitter/`.
