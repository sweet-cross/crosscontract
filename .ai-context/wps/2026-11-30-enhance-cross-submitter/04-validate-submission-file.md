# WP 04: Validate a file without uploading it

**Overview:** [00-overview.md](00-overview.md)
**Blocked by:** WP 03
**Status:** todo

## What to build
A data provider can check a CSV, parquet or Excel file against a stored submission
contract and get the same errors `submit_file` would raise, with nothing uploaded.

## Interface (draft)

```python
# CrossSubmitter
def validate_submission_file(
    self,
    name: str,
    path: str | Path,
    check_existing_primary_key: bool = False,
    check_existing_foreign_key: bool = True,
    check_dimension_granularity: bool = True,
    lazy: bool = True,
) -> dict[str, pd.DataFrame]:
    """Read the file like submit_file, then validate_submission."""
```

## Acceptance criteria
- [ ] Same extension dispatch as `submit_file`: an unsupported extension raises `ValueError`, a missing file `FileNotFoundError`, unreadable content `FileReadError`.
- [ ] An Excel file is read with the stored contract's `excel_processor`.
- [ ] The validation flags are passed through to `validate_submission`.
- [ ] An Excel file with a mixed-type column raises the parquet error (from WP 03).
- [ ] `_upload_submission` is never called.
- [ ] `submit_file` and `validate_submission_file` share the reading code, with no duplicate dispatch.

## Notes
- Applies the overview decision replacing `dry_run` with the validate methods.
- Touches `services/submitter/submitter.py`.
