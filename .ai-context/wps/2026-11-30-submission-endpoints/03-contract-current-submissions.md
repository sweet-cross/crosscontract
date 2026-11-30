# WP 03: Current Submissions of a Submission contract

**Overview:** [00-overview.md](00-overview.md)
**Blocked by:** None (can start immediately)
**Status:** todo

## What to build
A user can see which data a Submission contract currently holds, as a long DataFrame with
one row per `current` Submission and target, from the service by name and from the
resource.

## Interface (draft)
```python
class SubmissionContractService:
    def get_current_submissions(self, name: str) -> pd.DataFrame:
        """One row per current Submission and target of a Submission contract."""

class SubmissionContractResource:
    def get_current_submissions(self) -> pd.DataFrame:
        """One row per current Submission and target of this Submission contract."""
```

## Acceptance criteria
- [ ] The columns are `uuid`, `submitted_by`, `created_at`, `original_filename`, one column
  per replace-key field, then `target`, `data_contract`, `rows`.
- [ ] With `replace_key: "all"` there are no replace-key columns, and each target gets one
  row.
- [ ] A contract with no current Submissions returns an empty DataFrame.
- [ ] `SubmissionContractResource.get_current_submissions()` calls the service with its own
  name.
- [ ] A 404 raises `ResourceNotFoundError`, through `raise_from_response`.
- [ ] The CLAUDE.md submission-service paragraph lists the method on service and resource.

## Notes
- Applies: "long DataFrames", "verbs on the view methods".
- Route: `GET /submission/contract/{name}/overview`. Response shape: `{submission_contract_name,
  project_name, replace_key, entries: [{uuid, submitted_by, created_at, original_filename,
  replace_key_values: dict, targets: [{target, data_contract, rows}]}]}`.
- Replace-key columns keep their plain names; the docstring names the fixed columns a
  replace-key field could clash with. No guard.
- WP 04 reuses the flattening of each overview entry.
- Touches `submission_service.py` and `submission_resource.py`.
