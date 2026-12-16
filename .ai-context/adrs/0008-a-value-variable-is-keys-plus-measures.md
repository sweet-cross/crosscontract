# A ValueVariable is keys plus measures

Date: 2026-09-09

A **ValueVariable** schema declares a non-empty primary key, every field outside the key
is `integer` or `number`, and there is at least one such field. Together the three rules
say what a fact table is: a key that identifies the row, plus the **Measures** taken at
it.

## Why the identity is declared rather than inferred

Code downstream needs to know which columns identify a row, and without a declaration it
guesses, for instance as "every column but `value`", which relies on a name no schema
mandates and silently absorbs any other attribute into the key. A key missing a
distinguishing column produces duplicate keys, which the primary-key check catches, so
the declaration can be trusted.

## Why the numeric rule is part of it

Rule 2 makes the split total: with no third kind of field, a column is either identity
or a measure, so a consumer takes the key as the grain and everything else as values,
with no fallback. It costs nothing because schema drift is not allowed: a non-numeric
column arrives only through a contract migration that fills it for every existing row,
which makes it part of the row's identity. The rule is an allow-list, so a new field type
is rejected outside the key until someone decides otherwise.

## Considered and rejected: key columns must reference a Dimension

That rule would split the key mechanically into axes and scalars. It was rejected: a
**Qualifier**, a key column referencing nothing, is a legitimate, permanent shape. So "in
the primary key" does not mean "safe to aggregate over", and code that aggregates must
not assume it does.

## Consequences

- **Breaking for stored contracts.** A ValueVariable's schema round-trips in full, unlike
  a **Dimension**'s, so a stored contract that breaks a rule no longer loads. The
  platform validates new contracts with the same models.
- **No leniency path.** A Dimension has a trusted-source path that regenerates its
  schema; a ValueVariable has none, deliberately. Add one only if the need arises.
- **General stays as a permanent escape hatch.** A dataset with a non-numeric outcome,
  such as a binding constraint's name, cannot be a ValueVariable.
- **The rules catch string mistakes, not integer ones.** An `integer` column left out of
  the key is a valid measure; only the uniqueness check, which always runs on a
  **Contract**'s data (ADR 0006), would catch it.
- **A referring field's type is not checked against the referenced field's**, only its
  name, so a mismatched type fails later, at coercion.
- **Relaxing later is backwards-compatible.** Removing a rule leaves every existing
  contract loadable.
