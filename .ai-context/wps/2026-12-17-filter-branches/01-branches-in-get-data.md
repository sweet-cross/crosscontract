# WP 01: Keep whole branches in the reader's `get_data`

**Overview:** [00-overview.md](00-overview.md)
**Blocked by:** None (can start immediately)
**Status:** todo

## What to build

A data consumer calls `CrossDataVariable.get_data(branches={"technology": ["thermal"]})`
and gets the rows of `thermal` and of every member below it, also in combination with
`filters` and `aggregation`, e.g. rolling the branch up to level 3.

## Interface (draft)

```python
class CrossDataVariable(CrossBaseVariable):
    def get_data(
        self,
        filters: dict[str, list[Any]] | None = None,
        branches: dict[str, list[Any]] | None = None,
        columns: list[str] | None = None,
        use_titles: bool = False,
        aggregation: dict[str, int | list[Any] | dict[Any, Any]] | None = None,
        value_col: str = "value",
        agg_func: str = "sum",
    ) -> pd.DataFrame:
        """Get the data of the variable, optionally filtered, aggregated and labelled."""
```

## Acceptance criteria

- [ ] The listed member's own rows are kept, not only its descendants'.
- [ ] Several members in one column keep the union of their branches; overlapping
      branches (`["thermal", "coal"]`, `coal` under `thermal`) return each row once.
- [ ] Branches on several columns are combined with AND, and with `filters` on the same
      or other columns.
- [ ] Branches apply before aggregation: `branches={"technology": ["thermal"]}` with
      `aggregation={"technology": 3}` returns only `thermal`'s branch, rolled up to level 3.
- [ ] `KeyError` for a column with no dimension attached.
- [ ] `TypeError` for a column whose dimension is a `FlexibleDimension`.
- [ ] `ValueError` for a listed member that is not in the dimension.
- [ ] `branches=None` or `{}` leaves the result unchanged.
- [ ] The `get_data` docstring lists `branches`, its place in the order of application
      and its errors; `docs/reader/index.md` shows an example.

## Notes

- Decisions and edge cases: see the overview (keyed by column, list per column,
  combining, parent kept, errors).
- The members of a branch are the keys of `CrossDimension.get_ancestor_map_by_ids(ids)`;
  no new dimension method is needed.
- The `KeyError` and `TypeError` come from a new private helper,
  `_get_hierarchical_dimension(col) -> CrossDimension`. Moving the aggregation mappings
  onto it is out of scope.
- Area: `services/reader/variables/data_variable.py` and its tests.
