# WP 03: Validation catches what the parquet upload would reject

**Overview:** [00-overview.md](00-overview.md)
**Blocked by:** None (can start immediately)
**Status:** todo

## What to build
A bundle that passes validation but cannot be written as parquet now fails in
`validate_submission`, before anything is uploaded. Both `submit(validate=True)` and
`CrossSubmitter.validate_submission` pick this up.

## Interface (draft)
No new seam. `SubmissionContractResource.validate_submission` keeps its signature and
additionally raises `pyarrow.ArrowException`.

## Acceptance criteria
- [ ] A bundle with a column mixing `str` and `int` that passes the schema checks raises `ArrowTypeError` or `ArrowInvalid` from `validate_submission`.
- [ ] `submit(validate=True)` on that bundle never calls `_upload_submission`.
- [ ] A valid bundle still returns the target dict unchanged.
- [ ] The docstrings of the resource and of `CrossSubmitter.validate_submission` list the parquet error; `submit`'s "can occur even when validation passes" note now applies only to `validate=False`.

## Notes
- Applies the overview decision on the parquet check: it runs on the bundle as delivered, not on the coerced target frames; `SubmissionHandler` stays unchanged.
- Touches `crossclient/services/submission/submission_resource.py` and the submitter's docstrings.
