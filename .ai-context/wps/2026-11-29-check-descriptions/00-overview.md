# Human-readable check descriptions

**Source:** [sweet-cross/crosscontract#149](https://github.com/sweet-cross/crosscontract/issues/149)

## Goal
Every validation failure row gets a `check_description`: a plain-English sentence
describing the check that failed, for submitters and for the frontend or mail acting for
them. It is computed once in crosscontract when the failure report is parsed, and
reaches cross_back unchanged through `to_list()`. A row with no known description falls
back to its raw `check` string.

## Decisions
- **The description is computed when the report is parsed, not attached when the schema is built**: the dtype, nullability, uniqueness and column-presence checks don't come from our field convertors, so a mapping is needed for them anyway. Using it for every check gives one mechanism in one module. Attaching at build time would also mean passing descriptions through `validate_dataframe` into the exception, because `pa.Check(error=...)` replaces the `check` string and `pa.Check(description=...)` never reaches `failure_cases`. The issue preferred the build-time approach; this decision overrides it.
- **English prose only, with no rule key or parameters**: the consumers need English only. Organise the mapping by rule so a structured key could be added later.
- **The description depends only on `check`, never on `failure_case`**: it stays the same within a check, so cross_back can group a summary by check. `failure_case` isn't always a value either: for a column-level dtype failure it is the column's dtype. The row already shows the offending value.
- **`check` stays unchanged, with one deliberate exception**: it is the stable identifier, and the parser relies on it to recognise key and reference checks. The exception is the four lambda checks for datetime minimum/maximum and list length. Today they report `<lambda>`; they get a `name=` with the limit built in (WP 02).
- **Our own key checks are described by mapping, not by changing `failure_message`**: the `failure_message` is the `check` string. Changing it would break `CHECK_COLUMNS_PATTERN` and the grouping cross_back relies on.
- **The mapping lives in its own module, `exceptions/check_descriptions.py`, behind one function**: `SchemaValidationError` imports it directly. It is not added to `crosscontract.exceptions.__all__`: callers need the field, not the function, and an export is easy to add later but breaking to remove.

## Scope
- **In:** `describe_check` and its rules; the `check_description` field on every row of `SchemaValidationError.to_list()` / `TargetValidationError.to_list()`; names for the four lambda checks in `field_convertors.py`; the `to_list()` docstring; the CLAUDE.md `exceptions/` section; one sentence and refreshed outputs in the tutorial notebooks.
- **Out:** changes to `failure_message` or `CHECK_COLUMNS_PATTERN`; replacing the datetime lambdas with `pa.Check.ge` / `pa.Check.le`, which would change how values are compared; descriptions for the dimension granularity and hierarchy checks; descriptions that vary by failing value; translations; schema changes in this repo (none are needed). cross_back's typed `FailureRow` is handled in sweet-cross/cross_back#604.

## Edge cases & failure modes
- **An unknown check string** returns itself unchanged, so every row has a non-empty `check_description`.
- **The dtype check string differs by pandas version**: `dtype('str')` on pandas 2, `dtype('string[pyarrow]')` on pandas 3. Both get the same description.
- **A change in pandera's check-string format** degrades the affected rows to the raw-string fallback rather than failing. Tests pin the strings, so an upgrade that changes them shows up as a failing test.
- **`max_errors` condensing is unaffected**: `check_description` is carried along on each kept row.

## Related ADRs
- [0006 Validation is a set of check objects](../../adrs/0006-validation-is-a-set-of-check-objects.md): complies. Checks are still identified by their failure message, which stays as it is. The description is derived from it after validation.

## Work packages

| WP | Title | Blocked by |
|----|-------|------------|
| 01 | Failure rows carry a description for pandera's built-in checks | — |
| 02 | Key violations and datetime/list constraint checks get descriptions | 01 |
