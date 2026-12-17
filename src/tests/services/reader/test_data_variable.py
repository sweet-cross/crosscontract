# test_data_variable.py


import pandas as pd
import pytest

from crosscontract.services.reader import (
    CrossDataVariable,
    CrossDimension,
    CrossFlexibleDimension,
)

# ---------------------------------------------------------------------------
# Dimension contract & data (reused from test_dimensions)
# ---------------------------------------------------------------------------
dim_contract = {
    "name": "dim_region",
    "description": "A hierarchical dimension",
    "title": "Region",
    "tableschema": {
        "primaryKey": ["id"],
        "fields": [
            {"name": "id", "type": "string"},
            {"name": "label", "type": "string"},
            {"name": "level", "type": "integer"},
            {"name": "parent_id", "type": "string"},
        ],
    },
}

dim_data = pd.DataFrame(
    {
        "id": ["total", "cat_a", "cat_b", "leaf_1", "leaf_2", "leaf_3"],
        "label": ["Total", "Category A", "Category B", "Leaf 1", "Leaf 2", "Leaf 3"],
        "level": [0, 1, 1, 2, 2, 2],
        "parent_id": [None, "total", "total", "cat_a", "cat_a", "cat_b"],
    }
)

# ---------------------------------------------------------------------------
# Data variable contract & data
# ---------------------------------------------------------------------------
var_contract = {
    "name": "my_data",
    "description": "Test data variable",
    "title": "My Data",
    "tableschema": {
        "fields": [
            {"name": "region", "type": "string"},
            {"name": "year", "type": "string"},
            {"name": "value", "type": "number"},
        ],
        "foreignKeys": [
            {
                "fields": ["region"],
                "reference": {"resource": "dim_region", "fields": ["id"]},
            }
        ],
    },
}

var_data = pd.DataFrame(
    {
        "region": ["leaf_1", "leaf_2", "leaf_3", "leaf_1", "leaf_2", "leaf_3"],
        "year": ["2024", "2024", "2024", "2025", "2025", "2025"],
        "value": [10.0, 20.0, 30.0, 100.0, 200.0, 300.0],
    }
)

# Contract without foreign keys
var_no_fk_contract = {
    "name": "simple_data",
    "description": "No foreign keys",
    "title": "Simple",
    "tableschema": {
        "fields": [
            {"name": "category", "type": "string"},
            {"name": "value", "type": "number"},
        ],
    },
}

var_no_fk_data = pd.DataFrame(
    {
        "category": ["a", "b", "c"],
        "value": [1.0, 2.0, 3.0],
    }
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture
def dimension(make_contract_resource) -> CrossDimension:
    cr = make_contract_resource(data=dim_data, contract_dict=dim_contract)
    return CrossDimension(contract_resource=cr)


@pytest.fixture
def data_variable(make_contract_resource) -> CrossDataVariable:
    cr = make_contract_resource(data=var_data, contract_dict=var_contract)
    return CrossDataVariable(contract_resource=cr)


@pytest.fixture
def data_variable_with_dim(data_variable, dimension) -> CrossDataVariable:
    """Data variable with the region dimension already attached."""
    data_variable.add_dimension(dimension)
    return data_variable


@pytest.fixture
def simple_variable(make_contract_resource) -> CrossDataVariable:
    """Data variable without foreign keys."""
    cr = make_contract_resource(data=var_no_fk_data, contract_dict=var_no_fk_contract)
    return CrossDataVariable(contract_resource=cr)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------
class TestInit:
    def test_dimensions_empty_on_init(self, data_variable: CrossDataVariable):
        assert data_variable.dimensions == {}

    def test_repr_names_the_variable(self, data_variable: CrossDataVariable) -> None:
        """The repr shows the variable's name."""
        assert repr(data_variable) == "CrossDataVariable(name=my_data)"


class TestAddDimension:
    def test_add_dimension(self, data_variable: CrossDataVariable, dimension):
        data_variable.add_dimension(dimension)
        assert "region" in data_variable.dimensions
        assert data_variable.dimensions["region"] is dimension

    def test_duplicate_dimension_is_noop(
        self, data_variable: CrossDataVariable, dimension
    ):
        data_variable.add_dimension(dimension)
        data_variable.add_dimension(dimension)
        assert data_variable.dimensions["region"] is dimension

    def test_no_matching_fk_raises(self, simple_variable, dimension):
        with pytest.raises(ValueError, match="No foreign key"):
            simple_variable.add_dimension(dimension)

    def test_multi_field_fk_raises(self, make_contract_resource, dimension):
        contract = {
            "name": "multi_fk_data",
            "description": "Composite FK",
            "title": "Multi FK",
            "tableschema": {
                "fields": [
                    {"name": "region", "type": "string"},
                    {"name": "region2", "type": "string"},
                    {"name": "value", "type": "number"},
                ],
                "foreignKeys": [
                    {
                        "fields": ["region", "region2"],
                        "reference": {"resource": "dim_region", "fields": ["id", "id"]},
                    }
                ],
            },
        }
        cr = make_contract_resource(data=var_no_fk_data, contract_dict=contract)
        var = CrossDataVariable(contract_resource=cr)
        with pytest.raises(ValueError, match="multiple fields"):
            var.add_dimension(dimension)

    def test_conflicting_dimension_for_same_column_raises(
        self, make_contract_resource, data_variable: CrossDataVariable, dimension
    ) -> None:
        """A second dimension claiming an already mapped FK column raises."""
        data_variable.add_dimension(dimension)

        # a different object with the same resource name bypasses the early return
        other_cr = make_contract_resource(data=dim_data, contract_dict=dim_contract)
        other_dimension = CrossDimension(contract_resource=other_cr)

        with pytest.raises(ValueError, match="Ambiguous foreign key mapping"):
            data_variable.add_dimension(other_dimension)


class TestGetFilterMask:
    def test_multiple_filters(self, data_variable: CrossDataVariable):
        df = data_variable.data
        mask = CrossDataVariable._get_filter_mask(df, year=["2024"], region=["leaf_1"])
        assert mask.sum() == 1

    def test_invalid_column_raises(self, data_variable: CrossDataVariable):
        df = data_variable.data
        with pytest.raises(KeyError, match="Invalid filter columns"):
            CrossDataVariable._get_filter_mask(df, nonexistent=["x"])

    def test_none_value_skipped(self, data_variable: CrossDataVariable):
        df = data_variable.data
        mask = CrossDataVariable._get_filter_mask(df, year=None)
        # None means no filtering on that column
        assert mask.all()


class TestGetData:
    def test_basic(self, data_variable: CrossDataVariable):
        df = data_variable.get_data()
        pd.testing.assert_frame_equal(df, var_data)

    def test_returns_copy(self, data_variable: CrossDataVariable):
        df1 = data_variable.get_data()
        df2 = data_variable.get_data()
        assert df1 is not df2

    def test_with_filters(self, data_variable: CrossDataVariable):
        df = data_variable.get_data(filters={"year": ["2025"]})
        assert len(df) == 3
        assert (df["year"] == "2025").all()

    def test_with_columns(self, data_variable: CrossDataVariable):
        df = data_variable.get_data(columns=["region", "value"])
        assert list(df.columns) == ["region", "value"]

    def test_filters_and_columns(self, data_variable: CrossDataVariable):
        df = data_variable.get_data(
            filters={"year": ["2024"]}, columns=["region", "value"]
        )
        assert len(df) == 3
        assert "year" not in df.columns

    def test_does_not_mutate_cache(self, data_variable: CrossDataVariable):
        """Filtering in get_data must not alter the cached data."""
        _ = data_variable.get_data(filters={"year": ["2024"]})
        df_full = data_variable.get_data()
        assert len(df_full) == 6


class TestRelabelColumnWithTitle:
    def test_non_fk_column_unchanged(self, data_variable_with_dim: CrossDataVariable):
        df = data_variable_with_dim.data
        result = data_variable_with_dim._relabel_column_with_title(df, "year")
        pd.testing.assert_series_equal(result["year"], df["year"])


class TestAggregate:
    def test_does_not_mutate_input(self, data_variable: CrossDataVariable):
        df = data_variable.data
        original_regions = df["region"].tolist()
        dimension_map = {"leaf_1": "cat_a", "leaf_2": "cat_a", "leaf_3": "cat_b"}
        _ = CrossDataVariable._aggregate(df, "region", dimension_map)
        assert df["region"].tolist() == original_regions

    def test_custom_value_col(self):
        df = pd.DataFrame({"region": ["a", "b", "c"], "amount": [1.0, 2.0, 3.0]})
        dimension_map = {"a": "x", "b": "x", "c": "y"}
        result = CrossDataVariable._aggregate(
            df, "region", dimension_map, value_col="amount"
        )
        row = result[result["region"] == "x"]
        assert row["amount"].iloc[0] == 3.0


class TestGetAggregationMapping:
    """Tests for _get_aggregation_mapping and _get_level_mapping."""

    # --- int (level-based) ---

    @pytest.mark.parametrize("spec", [1, {"level": 1}], ids=["int", "dict-level-only"])
    def test_level_mapping(
        self, data_variable_with_dim: CrossDataVariable, spec: int | dict
    ) -> None:
        """A bare level, as an int or a dict, maps every leaf to its level-1 parent."""
        result = data_variable_with_dim._get_aggregation_mapping({"region": spec})
        assert result["region"]["leaf_1"] == "cat_a"
        assert result["region"]["leaf_2"] == "cat_a"
        assert result["region"]["leaf_3"] == "cat_b"

    def test_int_level_0(self, data_variable_with_dim: CrossDataVariable):
        result = data_variable_with_dim._get_aggregation_mapping({"region": 0})
        assert result["region"]["leaf_1"] == "total"
        assert result["region"]["cat_a"] == "total"

    def test_int_level_beyond_max_returns_empty(
        self, data_variable_with_dim: CrossDataVariable
    ):
        result = data_variable_with_dim._get_aggregation_mapping({"region": 99})
        assert result["region"] == {}

    def test_int_non_dimension_col_raises(
        self, data_variable_with_dim: CrossDataVariable
    ):
        with pytest.raises(KeyError, match="registered dimension foreign key"):
            data_variable_with_dim._get_aggregation_mapping({"year": 0})

    # --- dict with spec keys (level + keep) ---

    def test_level_with_keep_rolls_up_outside_kept_subtree(
        self, data_variable_with_dim: CrossDataVariable
    ) -> None:
        """The kept subtree maps to the kept node, everything else to the level."""
        result = data_variable_with_dim._get_aggregation_mapping(
            {"region": {"level": 0, "keep": ["cat_a"]}}
        )
        assert result["region"] == {
            "total": "total",
            "cat_a": "cat_a",
            "cat_b": "total",
            "leaf_1": "cat_a",
            "leaf_2": "cat_a",
            "leaf_3": "total",
        }

    def test_keep_leaf_node(self, data_variable_with_dim: CrossDataVariable):
        """Keeping a leaf at level 0 means that leaf maps to itself."""
        result = data_variable_with_dim._get_aggregation_mapping(
            {"region": {"level": 0, "keep": ["leaf_1"]}}
        )
        assert result["region"]["leaf_1"] == "leaf_1"
        assert result["region"]["leaf_2"] == "total"
        assert result["region"]["leaf_3"] == "total"

    def test_dict_keep_without_level_raises(
        self, data_variable_with_dim: CrossDataVariable
    ):
        with pytest.raises(ValueError, match="'keep' without 'level'"):
            data_variable_with_dim._get_aggregation_mapping(
                {"region": {"keep": ["cat_a"]}}
            )

    # --- dict without spec keys (raw passthrough) ---

    def test_raw_dict_passthrough(self, data_variable_with_dim: CrossDataVariable):
        raw = {"leaf_1": "group_x", "leaf_2": "group_x"}
        result = data_variable_with_dim._get_aggregation_mapping({"region": raw})
        assert result["region"] is raw

    # --- invalid types ---

    def test_invalid_type_raises(self, data_variable_with_dim: CrossDataVariable):
        with pytest.raises(TypeError, match="expected int, list, or dict"):
            data_variable_with_dim._get_aggregation_mapping({"region": "invalid"})

    @pytest.mark.parametrize(
        ("spec", "level"),
        [
            ({"level": 0, "keep": ["cat_a", "cat_b"]}, 1),
            ({"level": 1, "keep": ["cat_a"]}, 1),
            ({"level": 0, "keep": []}, 0),
        ],
        ids=["keep-whole-level", "keep-at-target-level", "empty-keep"],
    )
    def test_keep_equivalent_to_plain_level(
        self, data_variable_with_dim: CrossDataVariable, spec: dict, level: int
    ) -> None:
        """A `keep` that adds no target maps the same as the bare `level`.

        The two forms reach different branches (plain level-mapping vs. the
        id-based combine path), but must agree. `FetchSpec.get_data_kwargs`
        relies on this for an empty `keep`: it drops it so a bare
        `LevelKeepSpec` round-trips to `{"level": N}` and takes the plain
        branch.
        """
        with_keep = data_variable_with_dim._get_aggregation_mapping({"region": spec})
        plain = data_variable_with_dim._get_aggregation_mapping({"region": level})
        assert with_keep["region"] == plain["region"]


class TestAggregationOnFlexibleDimension:
    """Hierarchical aggregation must reject FlexibleDimension FK targets."""

    flex_dim_contract = {
        "name": "dim_currency",
        "description": "Flexible (non-hierarchical) dimension",
        "title": "Currency",
        "contract_type": "FlexibleDimension",
        "tableschema": {
            "primaryKey": ["code"],
            "fields": [
                {"name": "code", "type": "string"},
                {"name": "label", "type": "string"},
                {"name": "description", "type": "string"},
            ],
        },
    }
    flex_dim_data = pd.DataFrame(
        {
            "code": ["EUR", "USD"],
            "label": ["Euro", "US Dollar"],
            "description": ["", ""],
        }
    )
    var_contract = {
        "name": "prices",
        "description": "Variable with FK to a flexible dimension",
        "title": "Prices",
        "tableschema": {
            "fields": [
                {"name": "currency", "type": "string"},
                {"name": "value", "type": "number"},
            ],
            "foreignKeys": [
                {
                    "fields": ["currency"],
                    "reference": {"resource": "dim_currency", "fields": ["code"]},
                }
            ],
        },
    }
    var_data = pd.DataFrame({"currency": ["EUR", "USD"], "value": [1.0, 1.1]})

    @pytest.fixture
    def variable_with_flex_dim(self, make_contract_resource) -> CrossDataVariable:
        cr_dim = make_contract_resource(
            data=self.flex_dim_data, contract_dict=self.flex_dim_contract
        )
        flex_dim = CrossFlexibleDimension(contract_resource=cr_dim)
        cr_var = make_contract_resource(
            data=self.var_data, contract_dict=self.var_contract
        )
        var = CrossDataVariable(contract_resource=cr_var)
        var.add_dimension(flex_dim)
        return var

    def test_level_aggregation_raises(self, variable_with_flex_dim: CrossDataVariable):
        with pytest.raises(TypeError, match="Level-based aggregation"):
            variable_with_flex_dim._get_aggregation_mapping({"currency": 0})

    def test_ids_aggregation_raises(self, variable_with_flex_dim: CrossDataVariable):
        with pytest.raises(TypeError, match="ID-based aggregation"):
            variable_with_flex_dim._get_aggregation_mapping({"currency": ["EUR"]})


class TestGetDataUseTitles:
    def test_use_titles_replaces_ids_with_labels(
        self, data_variable_with_dim: CrossDataVariable
    ):
        df = data_variable_with_dim.get_data(use_titles=True)
        assert set(df["region"]) == {"Leaf 1", "Leaf 2", "Leaf 3"}

    def test_use_titles_does_not_affect_non_fk_columns(
        self, data_variable_with_dim: CrossDataVariable
    ):
        df = data_variable_with_dim.get_data(use_titles=True)
        assert set(df["year"]) == {"2024", "2025"}

    def test_use_titles_does_not_mutate_cache(
        self, data_variable_with_dim: CrossDataVariable
    ):
        _ = data_variable_with_dim.get_data(use_titles=True)
        df = data_variable_with_dim.get_data(use_titles=False)
        assert set(df["region"]) == {"leaf_1", "leaf_2", "leaf_3"}


class TestFromClient:
    def test_from_client_fetches_the_contract_by_name(
        self, make_contract_resource
    ) -> None:
        """`from_client` builds the variable from the contract fetched by its name."""
        from unittest.mock import MagicMock

        cr = make_contract_resource(data=var_data, contract_dict=var_contract)
        client = MagicMock()
        client.contracts.get.return_value = cr

        var = CrossDataVariable.from_client(client, "my_data")

        client.contracts.get.assert_called_once_with("my_data")
        assert var.contract_resource is cr


class TestGetDataWithAggregation:
    # --- int (level-based) ---

    def test_level_0_sums_all(self, data_variable_with_dim: CrossDataVariable):
        df = data_variable_with_dim.get_data(aggregation={"region": 0})
        assert (df["region"] == "total").all()
        row_2024 = df[df["year"] == "2024"]
        assert row_2024["value"].iloc[0] == 60.0

    def test_level_beyond_max_returns_unchanged(
        self, data_variable_with_dim: CrossDataVariable
    ):
        df = data_variable_with_dim.get_data(aggregation={"region": 99})
        assert len(df) == 6

    def test_filter_then_aggregate(self, data_variable_with_dim: CrossDataVariable):
        df = data_variable_with_dim.get_data(
            filters={"year": ["2024"]}, aggregation={"region": 0}
        )
        assert len(df) == 1
        assert df["value"].iloc[0] == 60.0

    def test_aggregate_with_mean(self, data_variable_with_dim: CrossDataVariable):
        df = data_variable_with_dim.get_data(aggregation={"region": 1}, agg_func="mean")
        row = df[(df["region"] == "cat_a") & (df["year"] == "2024")]
        assert row["value"].iloc[0] == 15.0

    # --- list (target IDs) ---

    def test_list_aggregation(self, data_variable_with_dim: CrossDataVariable):
        df = data_variable_with_dim.get_data(aggregation={"region": ["cat_a", "cat_b"]})
        assert set(df["region"]) == {"cat_a", "cat_b"}
        row = df[(df["region"] == "cat_a") & (df["year"] == "2025")]
        assert row["value"].iloc[0] == 300.0  # 100 + 200

    def test_list_partial_target_keeps_unmapped(
        self, data_variable_with_dim: CrossDataVariable
    ):
        """Targeting only cat_a leaves cat_b subtree unmapped (kept as-is)."""
        df = data_variable_with_dim.get_data(aggregation={"region": ["cat_a"]})
        # leaf_1/leaf_2 aggregate to cat_a, leaf_3 stays as leaf_3
        assert "cat_a" in df["region"].values
        assert "leaf_3" in df["region"].values

    # --- dict without spec keys (raw passthrough) ---

    def test_raw_mapping(self, data_variable_with_dim: CrossDataVariable):
        df = data_variable_with_dim.get_data(
            aggregation={"region": {"leaf_1": "x", "leaf_2": "x", "leaf_3": "y"}}
        )
        assert set(df["region"]) == {"x", "y"}
        row = df[(df["region"] == "x") & (df["year"] == "2024")]
        assert row["value"].iloc[0] == 30.0

    # --- combined with titles ---

    def test_aggregate_then_titles(self, data_variable_with_dim: CrossDataVariable):
        df = data_variable_with_dim.get_data(aggregation={"region": 1}, use_titles=True)
        assert set(df["region"]) == {"Category A", "Category B"}

    # --- combined with columns ---

    def test_aggregate_then_select_columns(
        self, data_variable_with_dim: CrossDataVariable
    ):
        df = data_variable_with_dim.get_data(
            aggregation={"region": 0}, columns=["region", "value"]
        )
        assert list(df.columns) == ["region", "value"]
        assert (df["region"] == "total").all()
