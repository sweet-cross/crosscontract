# WP 01: Failure rows carry a description for pandera's built-in checks

**Overview:** [00-overview.md](00-overview.md)
**Blocked by:** None (can start immediately)
**Status:** done

## What to build
Every row of `SchemaValidationError.to_list()` and `TargetValidationError.to_list()`, with
and without `max_errors`, has a `check_description`. It is a plain-English sentence for
the built-in pandera checks crosscontract uses, and the raw `check` string for anything
else. This is the tracer bullet: the whole path from parser to report, with the common
rules in place.

## Interface (draft)

```python
# src/crosscontract/exceptions/check_descriptions.py
def describe_check(check: str) -> str:
    """Return a plain-English description of a pandera check string, or the
    string itself when no description is known."""
```

## Acceptance criteria
- [ ] `describe_check` gives a description with the actual values filled in for: `greater_than_or_equal_to(…)`, `less_than_or_equal_to(…)`, `isin([...])`, `str_length(…)` (min only, max only, both), `str_matches(…)`, `dtype(…)` and `coerce_dtype(…)` (including both `dtype('str')` and `dtype('string[pyarrow]')`), `not_nullable`, `field_uniqueness`, `column_in_schema`, `column_in_dataframe`.
- [ ] An unknown check string, including `<lambda>` and a `Columns '…' in check '…' …` message, is returned unchanged.
- [ ] `_parse_pandera_errors` adds `check_description` to every row; `check` values are unchanged.
- [ ] `to_list(max_errors=…)` keeps the field on condensed rows, and `TargetValidationError.to_list()` carries it.
- [ ] `describe_check` isn't in `crosscontract.exceptions.__all__`, and `check_descriptions.py` imports nothing from the rest of the package.
- [ ] `SchemaValidationError.to_list()`'s docstring lists `check_description` among the row keys; the CLAUDE.md `exceptions/` section mentions the new module.
- [ ] `contract_tutorial.ipynb` gets one sentence on `check_description`. Saved failure-table outputs are refreshed where the notebook runs offline.

## Notes
- Applies the overview decisions *the description depends only on `check`* and *the mapping lives in its own module*.
- The convertor wraps a contract `pattern` as `(?:…)$` before passing it to `str_matches`. Decide in the session whether the description strips the wrapper or shows the pattern as written.
- Orientation: `exceptions/schema_exceptions.py` (`_parse_pandera_errors`, `to_list`), `exceptions/submission_exceptions.py` (`TargetValidationError.to_list`), `contracts/schema/adapters/pandera_pandas/field_convertors.py` (where the built-in checks come from).
- Until WP 02 lands, the notebook outputs show the raw string for key and lambda checks.
