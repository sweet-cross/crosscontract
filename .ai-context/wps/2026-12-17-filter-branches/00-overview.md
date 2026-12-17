# Filter by branch

**Source:** [#175](https://github.com/sweet-cross/crosscontract/issues/175)

## Goal

A data consumer can keep whole **Branches** of a hierarchical **Dimension**: a member plus
every member below it, such as everything under `thermal`. Today `filters` match exact
values only, so keeping a branch means listing its descendants by hand. The reader's
`get_data` gains this first, then the **Release spec**, so the issue's YAML case works
declaratively too.

## Decisions

- **A new argument `branches`, separate from `filters`**: `filters` keeps one meaning
  (exact values) and its plain `dict[str, list[Any]]` type. Extending `filters` with a
  dict form, as `aggregation` does, was rejected: it would make the type a union in
  `get_data` and in `FetchSpec`.
- **Keyed by column**: one ID can exist in several dimensions (every hierarchical
  dimension has an `other` member, ADR 0001), and two columns can reference the same
  dimension (e.g. `origin_region` and `destination_region`).
- **A list per column**: several branches of one column are kept as their union; a dict
  can hold each column only once. Same shape as `filters`.
- **Combining**: union within a column; AND across columns and with `filters`.
- **The listed member stays in the result**: ADR 0009 allows data reported at the
  parent's level beside detail in other groups, so the parent's own rows must survive.
- **Applied before aggregation**, like `filters`.
- **Errors**: `KeyError` for a column with no dimension attached, `TypeError` for a
  `FlexibleDimension`, `ValueError` for a listed member that is not in the dimension. The
  `ValueError` departs from `filters`, which silently return an empty result: a branch ID
  must be a member, and a typo would otherwise look like "no data".

## Scope

- **In:** `CrossDataVariable.get_data`, a private helper for the column checks,
  `FetchSpec.branches` and `get_data_kwargs`, their tests, `docs/reader/index.md`,
  `docs/release/index.md`.
- **Out:** moving `_get_level_mapping`, `_get_ids_mapping` and `_get_aggregation_mapping`
  onto the new helper; validating branches in `FetchSpec` against the platform; changing
  how `filters` handle unknown values.

## Edge cases & failure modes

- Overlapping branches (`["thermal", "coal"]`, `coal` under `thermal`) return each row
  once; this is a filter, not a sum.
- `branches=None` or `{}` changes nothing.
- The same column in `filters` and `branches` keeps the intersection.

## Related ADRs

- [ADR 0001](../../adrs/0001-dimensions-are-strict-trees.md): branches rely on the strict
  tree; complies, no change.
- [ADR 0009](../../adrs/0009-fact-data-is-reported-at-one-granularity-per-group.md): the
  reason the listed member's own rows are kept; complies, no change.
- [ADR 0012](../../adrs/0012-release-specs-live-in-contracts.md): `FetchSpec` stays
  declarative and platform-free; complies, no change.

## Work packages

| WP | Title | Blocked by |
|----|-------|------------|
| 01 | Keep whole branches in the reader's `get_data` | — |
| 02 | Branches in the release spec | 01 |
