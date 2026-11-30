# WP 02: Submit and wait in one call

**Overview:** [00-overview.md](00-overview.md)
**Blocked by:** WP 01
**Status:** todo

## What to build
`submit(..., wait=True)` uploads and then returns the processed Submission, on the
resource and on both submitter entry points. With `verbose=True` on the submitter, a
provider watching a notebook or terminal sees the wait progress: one line per state,
updated in place at every poll.

## Interface (draft)

```python
# SubmissionContractService (extends WP 01)
def wait_until_processed(
    self,
    submission: Submission | UUID | str,
    timeout: float = 300.0,
    poll_interval: float = 2.0,
    on_poll: Callable[[Submission], None] | None = None,
) -> Submission:
    """Poll until final; call on_poll with each polled Submission, the final one included."""

# SubmissionContractResource
def submit(
    self,
    df: pd.DataFrame,
    filename: str | None = None,
    validate: bool = True,
    wait: bool = False,
    timeout: float = 300.0,
    on_poll: Callable[[Submission], None] | None = None,
) -> Submission:
    """Validate, upload, and optionally wait until processed."""

# CrossSubmitter
def wait_until_processed(
    self,
    submission: Submission | UUID | str,
    timeout: float = 300.0,
    poll_interval: float = 2.0,
    verbose: bool = False,
) -> Submission:
    """Pass through to the service; with verbose, print the progress."""

def submit(
    self,
    name: str,
    df: pd.DataFrame,
    filename: str | None = None,
    validate: bool = True,
    wait: bool = False,
    timeout: float = 300.0,
    verbose: bool = False,
) -> Submission:
    """Pass through to the resource's submit."""

def submit_file(
    self,
    name: str,
    path: str | Path,
    filename: str | None = None,
    validate: bool = True,
    wait: bool = False,
    timeout: float = 300.0,
    verbose: bool = False,
) -> Submission:
    """Read the file, then submit."""
```

## Acceptance criteria
- [ ] With `wait=False` the behaviour is unchanged and the result is in state `received`.
- [ ] With `wait=True` the result is what `wait_until_processed` returns, with `timeout` passed through.
- [ ] `on_poll` is called once per poll with the polled Submission, the final one included; without it, nothing changes.
- [ ] With `verbose=True`, each poll rewrites the current line (`end="\r"`) with the state and the time spent in it; a state change starts a new line; the final state ends its line with a newline.
- [ ] With `verbose=False` (the default) nothing is printed.
- [ ] `verbose` without `wait` on `submit` / `submit_file` prints nothing.
- [ ] Docstrings describe `wait`, `timeout`, `on_poll`, `verbose`, the return value and `SubmissionTimeoutError`.
- [ ] `submit`'s docstring no longer points to `get_submission_info` to follow the state.

## Notes
- Uses `wait_until_processed` from WP 01; applies the overview decisions to keep `wait` as a flag and on progress output.
- The printing lives in `services/submitter/` only, as an `on_poll` callback the submitter builds; `crossclient/` never prints.
- Line format, roughly: `received    after 1 min 42 s`, `current     after 2 min 08 s`.
- On `SubmissionTimeoutError` the in-place line has no newline yet; end it before the error propagates, so the traceback starts on its own line.
- The `print` is an opt-in exception to the `python.md` "never `print`" rule; the rule change is tracked centrally (jabrell/claude-stuff#4). Do not edit `python.md` here.
