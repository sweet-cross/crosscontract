from typing import Any, Self

import pandas as pd

from crosscontract.crossclient import CrossClient
from crosscontract.crossclient.services import ContractResource

from .base_dimension import CrossBaseDimension
from .base_variable import CrossBaseVariable
from .dimension import CrossDimension


class CrossDataVariable(CrossBaseVariable):
    """The data of a `General` or `ValueVariable` contract, loaded by a `CrossReader`.

    The dimensions the contract's foreign keys reference are attached to it,
    keyed by the referencing column, so `get_data` can filter, aggregate and
    label the data along them.

    Examples:
        ```python
        gdp = reader.gdp  # a CrossDataVariable

        gdp.dimensions  # {"sector": CrossDimension, ...}

        df = gdp.get_data(
            filters={"year": [2020, 2021]},
            aggregation={"sector": 1},  # needs a hierarchical Dimension
            use_titles=True,
        )
        ```
    """

    def __init__(
        self,
        contract_resource: ContractResource,
    ):
        """Initialize the data variable from a fetched contract.

        Args:
            contract_resource (ContractResource): The contract as fetched from
                the CROSS platform.
        """
        super().__init__(contract_resource=contract_resource)
        # a dictionary with the references for each dimension, keyed by the name
        # of the column referring to the dimension (i.e. the foreign key column name)
        self._dimensions: dict[str, CrossBaseDimension] = {}

    @classmethod
    def from_client(
        cls,
        client: CrossClient,
        contract_name: str,
    ) -> Self:
        """Build the data variable from a contract fetched through a client.

        No dimensions are attached; add them with `add_dimension`, or load the
        variable through a `CrossReader`, which attaches them.

        Args:
            client (CrossClient): The client to fetch the contract with.
            contract_name (str): The name of the contract.

        Returns:
            Self: The data variable.

        Raises:
            CrossClientError: If fetching the contract fails, e.g.
                `ResourceNotFoundError` if no contract is stored under
                `contract_name`.
        """
        cr = client.contracts.get(contract_name)
        return cls(contract_resource=cr)

    def __repr__(self) -> str:
        """Describe the variable by its name.

        Returns:
            str: `CrossDataVariable(name=...)`.
        """
        return f"CrossDataVariable(name={self.name})"

    @property
    def dimensions(self) -> dict[str, CrossBaseDimension]:
        """The dimensions attached to the variable.

        Returns:
            dict[str, CrossBaseDimension]: A copy of the mapping from each
                column referencing a dimension to that dimension, a
                `CrossDimension` or a `CrossFlexibleDimension`.
        """
        return self._dimensions.copy()

    def add_dimension(self, item: CrossBaseDimension):
        """Attach a dimension, keyed by each column whose foreign key references it.

        Attaching a dimension that is already attached does nothing.

        Args:
            item (CrossBaseDimension): The dimension to attach, a
                `CrossDimension` or a `CrossFlexibleDimension`.

        Raises:
            ValueError: If no foreign key of the variable references the
                dimension, a foreign key referencing it spans several columns,
                or a referencing column already has another dimension attached.
        """
        if item in self._dimensions.values():
            return

        matching_fks = [
            fk for fk in self.foreign_keys if fk.reference.resource == item.name
        ]
        if not matching_fks:
            raise ValueError(
                f"No foreign key in '{self.name}' references dimension '{item.name}'. "
                f"Available foreign keys: {self.foreign_keys}"
            )
        for fk in matching_fks:
            if len(fk.fields) != 1:
                raise ValueError(
                    f"Foreign key referencing '{item.name}' has multiple fields: "
                    f"{fk.fields}. Only single-column foreign keys are supported."
                )
            # add to dimensions under the name of the referring column
            ref_column = fk.fields[0]
            existing_dimension = self._dimensions.get(ref_column)
            if existing_dimension is not None and existing_dimension is not item:
                raise ValueError(
                    "Ambiguous foreign key mapping for column "
                    f"'{ref_column}' in '{self.name}': already mapped to "
                    f"dimension '{existing_dimension.name}', cannot also map to "
                    f"'{item.name}'."
                )
            self._dimensions[ref_column] = item

    @staticmethod
    def _get_filter_mask(df: pd.DataFrame, **filters: list[Any] | None) -> pd.Series:
        """Mark the rows whose columns hold one of the allowed values.

        Args:
            df (pd.DataFrame): The data to filter.
            **filters (list[Any] | None): The allowed values per column, e.g.
                `year=[2020, 2021]`. A column given `None` is not filtered.

        Returns:
            pd.Series: `True` for every row that passes all filters.

        Raises:
            KeyError: If a filter names a column `df` does not have.
        """
        # check that all filter keys are valid columns in the dataframe
        invalid = set(filters) - set(df.columns)
        if invalid:
            raise KeyError(
                f"Invalid filter columns: {invalid}. Valid columns are: "
                f"{df.columns.tolist()}"
            )

        mask = pd.Series(True, index=df.index)
        for column, values in filters.items():
            if values is not None:
                mask &= df[column].isin(values)
        return mask

    def _relabel_column_with_title(self, df: pd.DataFrame, column: str) -> pd.DataFrame:
        """Replace the IDs in a column with the labels of its dimension.

        IDs without a label, and a column without an attached dimension, stay
        as they are.

        Args:
            df (pd.DataFrame): The data holding the column.
            column (str): The name of the column to relabel.

        Returns:
            pd.DataFrame: The data with the column relabelled.

        Raises:
            CrossClientError: If fetching the dimension's data fails.
        """
        dimension = self.dimensions.get(column)
        if dimension is None:
            return df
        label_map = dimension.label_map
        df_out = df.copy()
        df_out[column] = df_out[column].map(label_map).fillna(df_out[column])
        return df_out

    @staticmethod
    def _aggregate(
        df: pd.DataFrame,
        dimension_col: str,
        dimension_map: dict[Any, Any],
        value_col: str = "value",
        agg_func: str = "sum",
    ) -> pd.DataFrame:
        """Remap a column's values, then combine the rows that now coincide.

        Rows are grouped by every column except `value_col`, whose values are
        combined with `agg_func`.

        Args:
            df (pd.DataFrame): The data to aggregate.
            dimension_col (str): The column whose values are remapped.
            dimension_map (dict[Any, Any]): The mapping from original to target
                values. Values not in the mapping stay as they are.
            value_col (str, optional): The column holding the values to
                combine. Defaults to `"value"`.
            agg_func (str, optional): The pandas aggregation function, e.g.
                `"sum"` or `"mean"`. Defaults to `"sum"`.

        Returns:
            pd.DataFrame: The aggregated data.
        """
        agg_cols = [c for c in df.columns if c != value_col]
        df_out: pd.DataFrame = (
            df.assign(  # is already copy
                **{
                    dimension_col: df[dimension_col]
                    .map(dimension_map)
                    .fillna(df[dimension_col])
                }
            )
            .groupby(agg_cols, as_index=False)[value_col]
            .agg(agg_func)  # type: ignore[assignment]
        )
        return df_out

    def _get_hierarchical_dimension(self, col: str) -> CrossDimension:
        """Get the hierarchical dimension attached to a column.

        Args:
            col (str): The column referencing the dimension.

        Returns:
            CrossDimension: The dimension attached to `col`.

        Raises:
            KeyError: If no dimension is attached to `col`.
            TypeError: If the dimension attached to `col` has no hierarchy.
        """
        dim = self._dimensions.get(col)
        if dim is None:
            raise KeyError(
                f"Column '{col}' has no dimension attached. Available dimensions: "
                f"{list(self._dimensions.keys())}"
            )
        if not isinstance(dim, CrossDimension):
            raise TypeError(
                f"Column '{col}' references a {type(dim).__name__}, which has no "
                "hierarchy."
            )
        return dim

    def _get_level_mapping(self, col: str, level: int) -> dict[Any, Any]:
        """Map every member of a column's dimension to its ancestor at a level.

        Args:
            col (str): The column referencing the dimension.
            level (int): The level to roll up to.

        Returns:
            dict[Any, Any]: The mapping from each member's ID to its ancestor's
                ID; empty for a level at or beyond the deepest one.

        Raises:
            KeyError: If no dimension is attached to `col`.
            TypeError: If the dimension attached to `col` has no hierarchy.
            CrossClientError: If fetching the dimension's data fails.
        """
        dim = self.dimensions.get(col)

        if dim is None:  # pragma: no cover
            # defensive: already checked in _get_aggregation_mapping
            raise KeyError(
                f"Aggregation specified for column '{col}', but it is not a "
                "registered dimension foreign key. Available dimensions: "
                f"{list(self.dimensions.keys())}"
            )
        if not isinstance(dim, CrossDimension):
            raise TypeError(
                f"Level-based aggregation is only supported on hierarchical "
                f"dimensions; column '{col}' references a "
                f"{type(dim).__name__}."
            )
        dim_map = dim.ancestor_maps.get(level)
        if dim_map is None:
            return {}  # level beyond max depth, no aggregation
        return dim_map

    def _get_ids_mapping(self, col: str, target_ids: list[Any]) -> dict[Any, Any]:
        """Map every member of a column's dimension to its nearest target member.

        Args:
            col (str): The column referencing the dimension.
            target_ids (list[Any]): The IDs of the target members. A target maps
                to itself; a member with no ancestor among the targets is left
                out of the mapping.

        Returns:
            dict[Any, Any]: The mapping from each member's ID to the ID of its
                nearest target.

        Raises:
            KeyError: If no dimension is attached to `col`.
            TypeError: If the dimension attached to `col` has no hierarchy.
            CrossClientError: If fetching the dimension's data fails.
        """
        if col not in self.dimensions:  # pragma: no cover
            # defensive: already checked in _get_aggregation_mapping
            raise KeyError(
                f"Aggregation specified for column '{col}', but it is not a "
                "registered dimension foreign key. Available dimensions: "
                f"{list(self.dimensions.keys())}"
            )
        dim = self.dimensions[col]
        if not isinstance(dim, CrossDimension):
            raise TypeError(
                f"ID-based aggregation is only supported on hierarchical "
                f"dimensions; column '{col}' references a "
                f"{type(dim).__name__}."
            )
        return dim.get_ancestor_map_by_ids(target_ids)

    def _get_aggregation_mapping(
        self,
        aggregation_spec: dict[str, int | list[Any] | dict[Any, Any]],
    ) -> dict[str, dict[Any, Any]]:
        """Turn an aggregation specification into one ID mapping per column.

        Args:
            aggregation_spec (dict[str, int | list[Any] | dict[Any, Any]]): The
                aggregation per column, in one of the four forms `get_data`
                describes for `aggregation`.

        Returns:
            dict[str, dict[Any, Any]]: The mapping from each column to a mapping
                from original to target IDs.

        Raises:
            KeyError: If a column has no dimension attached.
            TypeError: If a column's specification is not an `int`, `list` or
                `dict`, or a level or ID aggregation is asked of a dimension
                without a hierarchy.
            ValueError: If a specification has `keep` without `level`.
            CrossClientError: If fetching a dimension's data fails.
        """
        spec_keys = {"level", "keep"}

        mapping: dict[str, dict[Any, Any]] = {}
        for col, spec in aggregation_spec.items():
            if col not in self.dimensions:
                raise KeyError(
                    f"Aggregation specified for column '{col}', but it is not a "
                    "registered dimension foreign key. Available dimensions: "
                    f"{list(self.dimensions.keys())}"
                )
            # aggregation to single hierarchical level
            if isinstance(spec, int):
                dim_map = self._get_level_mapping(col, spec)

            # aggregation to specified set of IDs
            elif isinstance(spec, list):
                dim_map = self._get_ids_mapping(col, spec)

            # aggregation to level with exceptions for sub-categories
            elif isinstance(spec, dict) and spec.keys() & spec_keys:
                if "keep" in spec and "level" not in spec:
                    raise ValueError(
                        f"Aggregation spec for '{col}' has 'keep' without "
                        "'level'. 'keep' is only valid together with 'level'. "
                        "If you want to specify IDs to aggregate to without using "
                        " levels, use a list of IDs as the specification instead."
                    )
                elif "level" in spec and "keep" not in spec:
                    # treat as regular level-based aggregation if no exceptions
                    dim_map = self._get_level_mapping(col, spec["level"])
                else:
                    # aggregation to level with exceptions for sub-categories
                    # combine the level-based mapping with the exceptions specified in
                    # "keep" and use the id based mapping logic to map to the nearest
                    # ancestor in the combined set of target IDs
                    # 1. get the level-based mapping by id
                    level_map = self._get_level_mapping(col, spec["level"])
                    # 2. combine the level-based targets with the "keep" exceptions
                    #    to get the full list of target IDs for id-based aggregation
                    target_ids = list(
                        set(level_map.values()) | set(spec.get("keep", []))
                    )
                    # 3. call the mapping logic for id-based aggregation with
                    #    the combined target set
                    dim_map = self._get_ids_mapping(col, target_ids)

            elif isinstance(spec, dict):
                dim_map = spec

            else:
                raise TypeError(
                    f"Invalid aggregation spec for '{col}': expected int, "
                    f"list, or dict, got {type(spec).__name__}."
                )

            mapping[col] = dim_map

        return mapping

    def get_data(
        self,
        filters: dict[str, list[Any]] | None = None,
        columns: list[str] | None = None,
        use_titles: bool = False,
        aggregation: dict[str, int | list[Any] | dict[Any, Any]] | None = None,
        value_col: str = "value",
        agg_func: str = "sum",
        branches: dict[str, list[Any]] | None = None,
    ) -> pd.DataFrame:
        """Get the data of the variable, optionally filtered, aggregated and labelled.

        The arguments are applied in this order: `filters`, `branches`,
        `aggregation`, `use_titles`, `columns`.

        Args:
            filters (dict[str, list[Any]] | None, optional): The allowed values
                per column; only rows holding one of them in every named column
                are kept. Defaults to `None`, which keeps every row.
            columns (list[str] | None, optional): The columns to return, selected
                last. Defaults to `None`, which returns every column.
            use_titles (bool, optional): Whether to replace the IDs in every
                column with an attached dimension by the dimension's labels.
                Defaults to `False`.
            aggregation (dict[str, int | list[Any] | dict[Any, Any]] | None, optional):
                How to roll up each column with an attached
                dimension, applied column by column in the order given. Rows
                that end up identical apart from `value_col` are combined with
                `agg_func`. Each column takes one of four forms:

                - an `int`: roll every member up to its ancestor at that level;
                - a `list` of IDs: map every member to its nearest ancestor in
                  the list;
                - a `dict` with `level` and optionally `keep`: roll up to the
                  level, except that members below a kept ID roll up to that
                  ID;
                - any other `dict`: map IDs as given, leaving unmapped IDs as
                  they are.

                The `int`, `list` and `level` forms need a hierarchical
                `CrossDimension`. Defaults to `None`, which aggregates nothing.
            value_col (str, optional): The column holding the values to
                combine when aggregating. Defaults to `"value"`.
            agg_func (str, optional): The pandas aggregation function, e.g.
                `"sum"` or `"mean"`. Defaults to `"sum"`.
            branches (dict[str, list[Any]] | None, optional): The branches to
                keep per column with a hierarchical `CrossDimension`. A branch
                is a member together with every member below it: if `gas_ccgt`
                is below `gas`, which is below `thermal`, the branch `thermal`
                keeps the rows of all three. Several branches in one column keep
                all of them; branches on several columns, and `filters`, must
                all match. Defaults to `None`, which keeps every row.

        Returns:
            pd.DataFrame: The data, a copy.

        Raises:
            KeyError: If a filter or a selected column names a column the data
                does not have, or a branch or an aggregation names a column
                without an attached dimension.
            TypeError: If an aggregation is not an `int`, `list` or `dict`, or
                a branch, level or IDs are asked of a dimension without a
                hierarchy.
            ValueError: If a branch names an ID that is not a member of the
                column's dimension, or an aggregation has `keep` without
                `level`.
            CrossClientError: If fetching the data of the variable or of a
                dimension fails.

        Examples:
            ```python
            # Keep "energy" and every member below it.
            gdp.get_data(branches={"sector": ["energy"]})

            # Roll "sector" up to level 1 and sum the values.
            gdp.get_data(aggregation={"sector": 1})

            # Roll up to the top, but keep the breakdown below "energy".
            gdp.get_data(aggregation={"sector": {"level": 0, "keep": ["energy"]}})

            # Group IDs by hand.
            gdp.get_data(aggregation={"sector": {"coal": "fossil", "gas": "fossil"}})
            ```
        """
        df = self.data  # is already copy
        if filters:
            mask = self._get_filter_mask(df, **filters)
            df = df[mask]

        for col, ids in (branches or {}).items():
            dim = self._get_hierarchical_dimension(col)
            branch_map = dim.get_ancestor_map_by_ids(ids)
            unknown = set(ids) - set(branch_map)
            if unknown:
                raise ValueError(
                    f"Branches for column '{col}' name IDs that are not members of "
                    f"its dimension: {sorted(unknown, key=str)}"
                )
            df = df[df[col].isin(list(branch_map))]

        if aggregation is not None:
            agg_mappings = self._get_aggregation_mapping(aggregation)
            for col, dim_map in agg_mappings.items():
                df = self._aggregate(
                    df,
                    dimension_col=col,
                    dimension_map=dim_map,
                    value_col=value_col,
                    agg_func=agg_func,
                )
        if use_titles:
            cols = [c for c in df.columns if self.dimensions.get(c) is not None]
            for c in cols:
                df = self._relabel_column_with_title(df, c)
        if columns is not None:
            df = df[columns]
        return df
