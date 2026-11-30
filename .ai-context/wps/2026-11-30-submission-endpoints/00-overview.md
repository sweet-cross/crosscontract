# Submission endpoints and the processing outcome in the client

**Source:** [sweet-cross/crosscontract#160](https://github.com/sweet-cross/crosscontract/issues/160)

## Goal
Submitters and project managers working from Python can use every submission endpoint
cross_back offers today without falling back to raw HTTP: read a Submission's processing
outcome, download its original file, delete it, and see which Submissions a Submission
contract or a project currently holds. All of it lands on the transport layer,
`crossclient.services.submission.SubmissionContractService`.

## Decisions
- **One resource, as in `crossclient/services/contract`**: `SubmissionContractService` holds
  every call; `SubmissionContractResource` wraps only the contract-scoped ones. Calls keyed
  by a Submission's uuid are public on the service and not wrapped. A separate Submission
  resource or `SubmissionFileResource` was rejected: it would add a class for what the
  contract package solves with service methods.
- **A Submission is its info plus its file**: `get_submission_info` and
  `get_submission_file` each name the part they return; `delete_submission` names the
  whole, because that is what it removes (record, both stored files and, with
  `delete_current=True`, its rows in every target). `delete_submission_file` was rejected
  because it would suggest the info survives.
- **Info and file stay separate calls**: the info is polled after `submit()` until the
  state settles; fetching the file on every poll would download the whole upload each time.
- **`get_submission` is renamed to `get_submission_info`, with no deprecated alias**: the old
  name did not say whether it returns the info or the file. Breaking: the PR title needs
  `feat!`.
- **The processing outcome is typed, structure only**: `ProcessingOutcome`,
  `ProcessingError`, `FailureRow`, `CheckSummary` mirror cross_back's
  `backend/app/schemas/submission.py`, with no presentation helpers. Presenting the outcome
  is #154.
- **The outcome is a field on `Submission`, not a subclass**: `processing_outcome:
  ProcessingOutcome | None = None`, filled only by `get_submission_info`. A
  `SubmissionDetail` subclass was rejected as a class for one field; the cost is that
  `None` also means "not fetched" on Submissions from upload and list, which the field's
  description states.
- **The current-Submissions views are long DataFrames**: one row per `current` Submission
  and target, replace-key values spread into columns with their plain names. Easy to filter
  and pivot.
- **Verbs on the view methods**: `get_current_submissions` and
  `get_project_current_submissions`, following the `get_` prefix of the services. The
  existing `overview(project_name)` lists Submission contracts, not their data, and is
  unchanged.
- **The project view goes on `SubmissionContractService`**: a deliberate break of
  one-service-per-route-prefix, because the response is submission data shaped like the
  contract view. A project service belongs to #162.

## Scope
- **In:** `get_submission_info` with the typed outcome, `get_submission_file`,
  `delete_submission`, `get_current_submissions` (service and resource),
  `get_project_current_submissions`; respx tests following
  `src/tests/crossclient/submission/test_submission_service.py`; the CLAUDE.md
  submission-service paragraph.
- **Out:** presenting the outcome (#154); the `/project` member and access endpoints and a
  `CrossManager` in `crosscontract.services` (#162); saving a downloaded file to a path;
  updating the text of #160 (done by hand).

## Edge cases & failure modes
- Every error goes through `raise_from_response`: 403 → `PermissionDeniedError`,
  404 → `ResourceNotFoundError`, 409 → `ConflictError`, 500 → `ServerError`.
- Fields the server adds later are ignored by the models, so parsing does not break.

## Related ADRs
- [0011](../../adrs/0011-submission-execution-lives-in-handlers-transport-in-crossclient.md):
  all new code is transport and stays in `crossclient/`; nothing touches `handlers/`.

## Work packages

| WP | Title | Blocked by |
|----|-------|------------|
| 01 | Processing outcome on `get_submission_info` | — |
| 02 | Download and delete a Submission | — |
| 03 | Current Submissions of a Submission contract | — |
| 04 | Current Submissions of a project | 03 |
