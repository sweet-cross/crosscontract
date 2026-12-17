# CrossReader

The `CrossReader` is the data consumer's entry point to the CROSS platform. It fetches
the data of a contract by its name, and lets you filter, aggregate and label that data
along the dimensions the contract references.

```python
from crosscontract import CrossReader

reader = CrossReader(username="me@example.org", password="...")
```

Like the `CrossSubmitter`, it can also be built from an existing client:
`CrossReader(client=client)`.

`CrossReader` was previously called `CrossRegistry`. The old name still works but is
deprecated: building a `CrossRegistry` emits a `FutureWarning`. Use `CrossReader` instead.

## Finding contracts

`contract_overview` lists every contract on the platform, with its `name`, `title`,
`description` and `contract_type`. `get_contract_overview` does the same, restricted to
one or more contract types:

```python
reader.contract_overview
reader.get_contract_overview(contract_type="ValueVariable")
reader.get_contract_overview(contract_type=["Dimension", "FlexibleDimension"])
```

## Loading variables

A variable is the data of one contract. Access it by the contract's name, either as an
attribute or as an item; the reader loads it from the platform on first access:

```python
gdp = reader.gdp
gdp = reader["gdp"]  # the same variable
```

`get_variable(name)` does the same as a method call. A variable is loaded once and
then returned as loaded. To fetch a data variable's contract and data again, pass
`refresh=True`; this returns a new variable, and the dimensions it references are not
reloaded. A dimension cannot be refreshed; build a new `CrossReader` instead.

```python
gdp = reader.get_variable("gdp", refresh=True)
```

What you get back depends on the contract type:

| Contract type | Variable |
| --- | --- |
| `General`, `ValueVariable` | `CrossDataVariable` |
| `Dimension` | `CrossDimension`, with a hierarchy |
| `FlexibleDimension` | `CrossFlexibleDimension`, without a hierarchy |

When a data variable is loaded, the dimensions its foreign keys reference are loaded
with it and attached to the variable, so you never fetch them yourself.
`gdp.dimensions` holds them, keyed by the column that references them.

## Getting data

`get_data()` returns a data variable's data as a DataFrame. Its arguments are applied
in this order:

1. `filters` keeps only the rows whose columns hold one of the listed values.
2. `branches` keeps only the rows inside the listed members' branches (see below).
3. `aggregation` rolls dimension columns up and combines their values (see below).
4. `use_titles=True` replaces the IDs in dimension columns with their labels.
5. `columns` selects the columns to return.

```python
gdp.get_data(
    filters={"country": ["CH", "DE"], "year": [2020, 2021]},
    aggregation={"sector": 1},
    use_titles=True,
)
```

### Keeping branches of a dimension

`branches` filters a column with a hierarchical `Dimension` by branch: a member
together with every member below it. If `gas_ccgt` is below `gas`, which is below
`thermal`, the branch `thermal` keeps the rows of all three.

```python
power = reader.power  # a variable with a "technology" column

# Keep thermal, gas, gas_ccgt and every other member below thermal.
power.get_data(branches={"technology": ["thermal"]})

# The same branch, rolled up to level 3.
power.get_data(
    branches={"technology": ["thermal"]},
    aggregation={"technology": 3},
)
```

Several branches in one column keep all of them. Branches on several columns, and
`filters`, must all match.

A column without an attached dimension raises a `KeyError`, a `FlexibleDimension`
a `TypeError`, and a listed ID that is not a member of the dimension a `ValueError`.

### Aggregating along a dimension

`aggregation` maps a dimension column to how it is rolled up. Rows that end up with
the same IDs are combined with `agg_func` (default `"sum"`) over `value_col` (default
`"value"`). Each column takes one of four forms:

| Form | Example | Effect |
| --- | --- | --- |
| `int` | `{"sector": 1}` | Roll every member up to its ancestor at that level |
| `list` | `{"sector": ["energy", "industry"]}` | Map every member to its nearest ancestor in the list |
| `dict` with `level` and `keep` | `{"sector": {"level": 0, "keep": ["energy"]}}` | Roll up to the level, except below the kept IDs, which roll up to those IDs |
| any other `dict` | `{"sector": {"coal": "fossil", "gas": "fossil"}}` | Map IDs as given; unmapped IDs stay as they are |

The level and list forms need a hierarchical `Dimension`. Aggregations on several
columns are applied in the order they appear in the dictionary.

## Working with dimensions

A dimension is a variable like any other: `get_data()` and `data` return its members.
It also offers lookups to label and colour your data:

- `label_map` maps each member's ID to its label.
- `color_map` maps each member's ID to its colour, if the dimension has a `color`
  field; otherwise it is empty.
- `ancestor_maps` (hierarchical dimensions only) maps each level to a mapping from
  every member to its ancestor at that level.

```python
sector = reader.sector  # or gdp.dimensions["sector"]
sector.label_map
```

## Caching

A variable fetches its data once and keeps it. Call `clear_data_cache()` on the
variable to fetch the data again on the next access.

The [tutorial](../notebooks/reader_tutorial.ipynb) walks through these steps with a
code example. See the [API reference](../reference/reader.md) for full signatures.
