# WP 02: Download and delete a Submission

**Overview:** [00-overview.md](00-overview.md)
**Blocked by:** None (can start immediately)
**Status:** todo

## What to build
A user can download a Submission's original file as bytes, and a Manager can delete a whole
Submission, including a `current` one when asked explicitly.

## Interface (draft)
```python
class SubmissionContractService:
    def get_submission_file(self, uuid: UUID | str) -> bytes:
        """Download a Submission's original file, exactly as uploaded."""

    def delete_submission(self, uuid: UUID | str, delete_current: bool = False) -> None:
        """Delete a Submission: its record and files, and with `delete_current` its rows."""
```

## Acceptance criteria
- [ ] `get_submission_file` calls `GET /submission/{uuid}/data` and returns the response
  body unchanged.
- [ ] `delete_submission` sends `DELETE /submission/{uuid}`, with no `delete_current`
  parameter unless `delete_current=True`.
- [ ] A 409 raises `ConflictError`, a 403 `PermissionDeniedError`, a 404
  `ResourceNotFoundError`, and a 500 on download `ServerError`.
- [ ] The CLAUDE.md submission-service paragraph lists both methods.

## Notes
- Applies: "a Submission is its info plus its file", "info and file stay separate calls".
- The `delete_submission` docstring says: only `rejected`, `failed` or `superseded`
  Submissions are deleted without the flag; `received` / `processing` give a 409;
  `delete_current=True` removes the Submission's rows from every target and does not
  restore the predecessor; Manager or superuser only.
- Neither method is wrapped by `SubmissionContractResource`.
- Touches `crossclient/services/submission/submission_service.py`.
