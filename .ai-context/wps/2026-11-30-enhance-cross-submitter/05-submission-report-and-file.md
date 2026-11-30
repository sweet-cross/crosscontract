# WP 05: Get a Submission's report and file from the submitter

**Overview:** [00-overview.md](00-overview.md)
**Blocked by:** None (can start immediately)
**Status:** todo

## What to build
A data provider can get a Submission's state and processing outcome, and download the
file they submitted, from `CrossSubmitter`.

## Interface (draft)

```python
# CrossSubmitter
def get_submission_report(self, uuid: UUID | str) -> Submission:
    """Pass through to client.submissions.get_submission_info."""

def get_submission_file(self, uuid: UUID | str) -> bytes:
    """Pass through to client.submissions.get_submission_file."""
```

## Acceptance criteria
- [ ] Each method delegates to its service method with the same argument and returns its result unchanged.
- [ ] `CrossClientError` propagates.
- [ ] `get_submission_report`'s docstring says the result holds the state and, once processing has produced one, `processing_outcome` (otherwise `None`).
- [ ] `get_submission_file`'s docstring says the bytes are the file as uploaded, and that `Submission.original_filename` gives its name and format.

## Notes
- Pure pass-throughs (ADR 0011); the service methods keep their names.
- Touches `services/submitter/submitter.py`.
