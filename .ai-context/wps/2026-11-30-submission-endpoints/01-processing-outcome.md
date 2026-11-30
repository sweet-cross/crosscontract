# WP 01: Processing outcome on `get_submission_info`

**Overview:** [00-overview.md](00-overview.md)
**Blocked by:** None (can start immediately)
**Status:** todo

## What to build
`get_submission_info` replaces `get_submission` and returns the Submission's metadata and
state together with its processing outcome, as typed models. A user can read the row counts
of a `current` Submission, or the failure rows and check summaries of a `rejected` one.
Upload and list are unchanged.

## Interface (draft)
```python
class FailureRow(BaseModel):
    """One failing value of a check, condensed, with the target it ran on."""
    target: str
    schema_context: str
    column: str | None
    check: str
    check_description: str | None = None
    check_number: int | None
    failure_case: Any
    index: int | None
    count: int

class CheckSummary(BaseModel):
    """The totals of one failed check on one column of one target."""
    target: str
    column: str | None
    check: str
    check_description: str | None = None
    affected_rows: int
    distinct_failure_cases: int
    listed_failure_cases: int

class ProcessingError(BaseModel):
    """One error that ended a Submission's processing."""
    type: str
    message: str
    failures: list[FailureRow] | None = None
    checks: list[CheckSummary] | None = None
    unclaimed_rows: list[dict[str, Any]] | None = None
    unclaimed_total: int | None = None

class ProcessingOutcome(BaseModel):
    """What processing a Submission produced."""
    row_counts: dict[str, int] | None = None
    replace_key_values: dict[str, Any] | None = None
    replaces: UUID | None = None
    errors: list[ProcessingError] | None = None

class Submission(BaseModel):
    ...  # existing fields
    processing_outcome: ProcessingOutcome | None = None  # only filled by get_submission_info

class SubmissionContractService:
    def get_submission_info(self, uuid: UUID | str) -> Submission:
        """Get a Submission's metadata, state and processing outcome by its uuid."""
```

## Acceptance criteria
- [ ] `get_submission` no longer exists; `get_submission_info` calls `GET /submission/{uuid}`.
- [ ] A `rejected` response with failure rows, check summaries and unclaimed rows parses into
  the typed models.
- [ ] `processing_outcome` is `None` for a response with a `null` outcome (`received`,
  `processing`, `failed`).
- [ ] A `current` outcome exposes `row_counts`, `replace_key_values` and `replaces`.
- [ ] Upload and list responses still parse into `Submission`, with `processing_outcome`
  `None`.
- [ ] `FailureRow`'s field names match those of `SchemaValidationError.to_list()` rows,
  apart from the added `target` and `count`.
- [ ] The `CrossSubmitter` docstring (`services/submitter/submitter.py:76`) and the `submit`
  docstring of `SubmissionContractResource` refer to `get_submission_info`.
- [ ] The CLAUDE.md submission-service paragraph names `get_submission_info` and the
  outcome field.

## Notes
- Applies: "renamed with no deprecated alias" (`feat!`), "typed, structure only", "a field
  on `Submission`, not a subclass".
- The field's description says it is filled only by `get_submission_info`, and is `None`
  while `received` / `processing` and for `failed`.
- Touches `crossclient/services/submission/schemas.py` and `submission_service.py`.
