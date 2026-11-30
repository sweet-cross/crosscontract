# WP 02: Submit and wait in one call

**Overview:** [00-overview.md](00-overview.md)
**Blocked by:** WP 01
**Status:** todo

## What to build
`submit(..., wait=True)` uploads and then returns the processed Submission, on the
resource and on both submitter entry points.

## Interface (draft)

```python
# SubmissionContractResource
def submit(
    self,
    df: pd.DataFrame,
    filename: str | None = None,
    validate: bool = True,
    wait: bool = False,
    timeout: float = ...,
) -> Submission:
    """Validate, upload, and optionally wait until processed."""

# CrossSubmitter
def submit(
    self,
    name: str,
    df: pd.DataFrame,
    filename: str | None = None,
    validate: bool = True,
    wait: bool = False,
    timeout: float = ...,
) -> Submission:
    """Pass through to the resource's submit."""

def submit_file(
    self,
    name: str,
    path: str | Path,
    filename: str | None = None,
    validate: bool = True,
    wait: bool = False,
    timeout: float = ...,
) -> Submission:
    """Read the file, then submit."""
```

## Acceptance criteria
- [ ] With `wait=False` the behaviour is unchanged and the result is in state `received`.
- [ ] With `wait=True` the result is what `wait_until_processed` returns, with `timeout` passed through.
- [ ] Docstrings describe `wait`, `timeout`, the return value and `SubmissionTimeoutError`.
- [ ] `submit`'s docstring no longer points to `get_submission_info` to follow the state.

## Notes
- Uses `wait_until_processed` from WP 01; applies the overview decision to keep `wait` as a flag.
