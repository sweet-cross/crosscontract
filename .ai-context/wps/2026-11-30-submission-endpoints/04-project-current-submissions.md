# WP 04: Current Submissions of a project

**Overview:** [00-overview.md](00-overview.md)
**Blocked by:** WP 03
**Status:** todo

## What to build
A user can see which data every Submission contract of a project currently holds, as one
long DataFrame.

## Interface (draft)
```python
class SubmissionContractService:
    def get_project_current_submissions(self, project_name: str) -> pd.DataFrame:
        """One row per current Submission and target across a project's Submission contracts."""
```

## Acceptance criteria
- [ ] The columns are those of WP 03, with `submission_contract_name` first.
- [ ] Replace-key columns are combined across contracts, `NaN` where a contract lacks them.
- [ ] A contract without current Submissions has no rows; a project with none at all returns
  an empty DataFrame.
- [ ] The request goes to `GET /api/v1/project/{project_name}/submissions/overview`.
- [ ] A 404 raises `ResourceNotFoundError`, through `raise_from_response`.
- [ ] The CLAUDE.md submission-service paragraph lists the method and notes it is the one
  route outside `/submission`.

## Notes
- Applies: "the project view goes on `SubmissionContractService`", "long DataFrames".
- The response is a list of the WP 03 overview objects, sorted by contract name. WP 03
  builds its rows inline in `get_current_submissions`; if this WP needs the same rows,
  move that into one private method on the service that both call, rather than a
  per-row helper.
- Not wrapped by `SubmissionContractResource`, which has no project scope.
- Touches `submission_service.py`.
