# WP 02: Key violations and datetime/list constraint checks get descriptions

**Overview:** [00-overview.md](00-overview.md)
**Blocked by:** WP 01
**Status:** todo

## What to build
A submitter sees what's wrong with their key data: a duplicated key, an empty key column,
a key that already exists, or a reference to an entry that doesn't exist. The messages
name the affected columns. Datetime minimum/maximum and list `minLength`/`maxLength`
failures report a meaningful `check` instead of `<lambda>`, with a description that
includes the limit.

## Acceptance criteria
- [ ] *Key checks:* `describe_check` describes the three primary key messages (`must have unique values.`, `contain null values.`, `contain values that are among the provided values.` with label `primary key`) and the foreign key message (`contain values that do not exist in the referenced values.` with label `foreign key`), naming the columns from the message.
- [ ] The same closing phrase with any other label, and the dimension granularity and hierarchy messages, fall back to the raw string.
- [ ] Tests build each key violation through real validation (not only hand-written strings), so drift in a label in `_derive_checks` or in a `failure_message` breaks a test. `failure_message` and `CHECK_COLUMNS_PATTERN` are unchanged.
- [ ] *Named checks, first test:* a custom `pa.Check` with `name=` and no `error=` reports exactly its name as `check`. If pandera appends anything, stop and revisit the naming before going on.
- [ ] The four lambda checks in `field_convertors.py` carry `name=`: `greater_than_or_equal_to(<minimum>)` and `less_than_or_equal_to(<maximum>)` for datetime, `list_length_at_least(<min>)` and `list_length_at_most(<max>)` for lists, with the value as written in the contract.
- [ ] The datetime failures get their description from WP 01's existing range rules; `describe_check` gains the two list-length rules. The comparison logic (`parse_datetime` with the field's format) is unchanged.

## Notes
- Applies the overview decisions *our own key checks are described by mapping* and *`check` stays unchanged, with one deliberate exception*. Renaming the lambdas is that exception.
- Key checks are matched on `(label, closing phrase)`; `CHECK_COLUMNS_PATTERN` is used to extract the columns. The labels come from `PanderaAdapter._derive_checks` (`primary key`, `foreign key`); the closing phrases come from the `failure_message` methods in `contracts/schema/validation/checks/base_checks.py`.
- The primary key's "already exists" row appears only when existing keys are checked. Submission validation defaults `check_existing_primary_key` to `False`, so submitters mostly meet it through `add_data`.
- The two halves touch different modules (`exceptions/check_descriptions.py` and `contracts/schema/adapters/pandera_pandas/field_convertors.py`), so either can be done first.
