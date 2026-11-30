# Enhance CrossSubmitter

**Source:** https://github.com/sweet-cross/crosscontract/issues/161

## Goal
A data provider can check a file without uploading it, submit and wait for the processed
result in one call, see why a Submission was rejected, and download what they submitted,
all from `CrossSubmitter` without knowing the platform's states or endpoints.

## Decisions
- **Waiting is a blocking call on the service, `SubmissionContractService.wait_until_processed`**: it only polls one endpoint (`get_submission_info`), so it is transport. On the service, the resource and the submitter both pass through to it. The name says it blocks until done; `monitor_*` was rejected because it suggests ongoing or background observation.
- **The final states are defined once, next to `SubmissionState`**: `current`, `rejected`, `failed` and `superseded`. `superseded` is included for robustness only; the server should not produce it mid-wait. Callers never list states themselves.
- **`rejected` and `failed` are returned, not raised**: the outcome is data the provider wants to inspect, and acting on it is the caller's responsibility. Only the timeout raises.
- **The timeout raises `SubmissionTimeoutError`, a `TimeoutError` subclass** in `exceptions/client_exceptions.py`, carrying `last_state`. It is not a `CrossClientError` because it is not an HTTP failure.
- **`submit(..., wait=True)` stays as a flag** on `SubmissionContractResource.submit`, `CrossSubmitter.submit` and `CrossSubmitter.submit_file`: one call submits and waits. The return type stays `Submission`.
- **Progress output is opt-in, and only the user-facing layer prints**: a provider waiting in a notebook would otherwise see nothing for minutes, and configuring a logger is too much to ask. The service gets an `on_poll` callback (no printing in `crossclient/`); `CrossSubmitter` turns `verbose=True` (default `False`) into a callback that rewrites one line per state in place at every poll (`end="\r"`), so a long stay in `received` stays visibly alive without flooding the output. Printing only on state change was rejected because it hides a blocked pipeline; one new line per poll, because of the volume. The per-poll `DEBUG` log stays. This is an opt-in exception to the never-`print` rule, tracked centrally in jabrell/claude-stuff#4.
- **No `dry_run` flag**: a dry run has no `Submission` to return, which would force `Submission | None` and combinations like `dry_run=True, wait=True` that mean nothing. "Check without uploading" is `validate_submission` plus a new `validate_submission_file`, mirroring `submit` / `submit_file`.
- **`SubmissionContractResource.validate_submission` also tries the parquet conversion**: `submit` uploads the bundle as delivered, not the coerced frames validation produces, so a column mixing text and whole numbers (typical in Excel) passes validation (ADR 0014) and then fails in `to_parquet`. The check sits in the resource, which owns `submit` and its conversion, so every caller gets it and `CrossSubmitter` stays a pass-through. `SubmissionHandler` stays offline and format-agnostic. Fixing at the source (casting mixed columns before upload) was rejected: it changes what the platform receives.
- **Reads on the submitter are pass-throughs**: `get_submission_report` (to `get_submission_info`) and `get_submission_file` (to `get_submission_file`). The file is returned as bytes, not parsed: the format depends on how it was uploaded, and choosing a reader by extension is #142's job. Service method names stay unchanged.

## Scope
- **In:** `wait_until_processed` (service and submitter), `FINAL_SUBMISSION_STATES`, `SubmissionTimeoutError`, `wait`/`timeout` on the three submit entry points, `on_poll` on the service and resource, `verbose` on the submitter, the parquet check in the resource's `validate_submission`, `CrossSubmitter.validate_submission_file`, `CrossSubmitter.get_submission_report`, `CrossSubmitter.get_submission_file`.
- **Out:** listing a contract's Submissions or its current Submissions on the submitter (`list_submissions`, `get_current_submissions`, `get_project_current_submissions`), deferred until their naming is settled; `delete_submission` (planned `CrossManager`, #162); parsing a downloaded file into a DataFrame (#142); a `dry_run` flag; renaming service methods.

## Edge cases & failure modes
- A Submission already in a final state on the first poll is returned at once.
- `CrossClientError` from any platform call propagates unchanged.
- The parquet conversion runs on the bundle as delivered, never on the coerced target frames.
- Open, decided in WP 01: the default `timeout` and `poll_interval`.

## Related ADRs
- [0007](../../adrs/0007-the-submitter-is-the-provider-side-mirror-of-the-registry.md) — `CrossSubmitter` stays the data provider's entry point over one `CrossClient`.
- [0011](../../adrs/0011-submission-execution-lives-in-handlers-transport-in-crossclient.md) — the submitter passes through by name; the parquet check lives in the transport-side resource, not in `SubmissionHandler`.
- [0014](../../adrs/0014-a-string-field-accepts-text-and-whole-numbers-only.md) — why a mixed text/number column can pass validation yet fail the parquet conversion.

## Work packages

| WP | Title | Blocked by |
|----|-------|------------|
| 01 | Wait until a Submission is processed | — |
| 02 | Submit and wait in one call | 01 |
| 03 | Validation catches what the parquet upload would reject | — |
| 04 | Validate a file without uploading it | 03 |
| 05 | Get a Submission's report and file from the submitter | — |
