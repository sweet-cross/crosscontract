# test_reader.py
import warnings
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from crosscontract.services.reader import (
    CrossDataVariable,
    CrossDimension,
    CrossFlexibleDimension,
    CrossReader,
    CrossRegistry,
)

# ---------------------------------------------------------------------------
# Contracts & data
# ---------------------------------------------------------------------------
# Rigid Dimension: tableschema is auto-injected from the DimensionSchema
# template (id, level, parent_id, label, description). The data DataFrame
# below mirrors what `cr.get_data()` returns to the reader-side wrapper.
dim_contract_dict = {
    "name": "dim_region",
    "description": "A hierarchical dimension",
    "title": "Region",
    "contract_type": "Dimension",
    "tableschema": {},
}

dim_data = pd.DataFrame(
    {
        "id": ["total", "cat_a", "cat_b"],
        "label": ["Total", "Category A", "Category B"],
        "level": [0, 1, 1],
        "parent_id": [None, "total", "total"],
    }
)

flex_dim_contract_dict = {
    "name": "dim_currency",
    "description": "A flexible (non-hierarchical) dimension",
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
        "description": ["European currency", "American currency"],
    }
)

data_contract_dict = {
    "name": "my_data",
    "description": "Test data variable",
    "title": "My Data",
    "tableschema": {
        "fields": [
            {"name": "region", "type": "string"},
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

data_df = pd.DataFrame(
    {
        "region": ["cat_a", "cat_b"],
        "value": [10.0, 20.0],
    }
)

flex_fk_contract_dict = {
    "name": "prices",
    "description": "Data variable with FK to a flexible dimension",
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

flex_fk_df = pd.DataFrame(
    {
        "currency": ["EUR", "USD"],
        "value": [1.0, 1.1],
    }
)

simple_contract_dict = {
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

simple_data = pd.DataFrame(
    {
        "category": ["a", "b"],
        "value": [1.0, 2.0],
    }
)

composite_dim_contract_dict = {
    "name": "dim_scenario",
    "description": "Composite-key scenario dimension",
    "title": "Scenario",
    "contract_type": "FlexibleDimension",
    "tableschema": {
        "primaryKey": ["model", "scenario_name"],
        "fields": [
            {"name": "model", "type": "string"},
            {"name": "scenario_name", "type": "string"},
            {"name": "label", "type": "string"},
            {"name": "description", "type": "string"},
        ],
    },
}

composite_dim_data = pd.DataFrame(
    {
        "model": ["m1", "m2"],
        "scenario_name": ["s1", "s2"],
        "label": ["M1/S1", "M2/S2"],
        "description": ["", ""],
    }
)

composite_fk_contract_dict = {
    "name": "uses_scenario",
    "description": "References dim_scenario via composite FK",
    "title": "Uses scenario",
    "tableschema": {
        "fields": [
            {"name": "model", "type": "string"},
            {"name": "scenario_name", "type": "string"},
            {"name": "value", "type": "number"},
        ],
        "foreignKeys": [
            {
                "fields": ["model", "scenario_name"],
                "reference": {
                    "resource": "dim_scenario",
                    "fields": ["model", "scenario_name"],
                },
            }
        ],
    },
}

composite_fk_df = pd.DataFrame(
    {"model": ["m1", "m2"], "scenario_name": ["s1", "s2"], "value": [1.0, 2.0]}
)

self_ref_contract_dict = {
    "name": "hierarchical",
    "description": "Self-referencing",
    "title": "Hierarchical",
    "tableschema": {
        "fields": [
            {"name": "id", "type": "string"},
            {"name": "parent_id", "type": "string"},
            {"name": "value", "type": "number"},
        ],
        "foreignKeys": [
            {
                "fields": ["parent_id"],
                "reference": {"resource": None, "fields": ["id"]},
            }
        ],
    },
}

self_ref_df = pd.DataFrame(
    {"id": ["a", "b"], "parent_id": [None, "a"], "value": [1.0, 2.0]}
)

non_dim_fk_contract_dict = {
    "name": "var_a",
    "description": "References a non-dimension",
    "title": "A",
    "tableschema": {
        "fields": [
            {"name": "ref_id", "type": "string"},
            {"name": "value", "type": "number"},
        ],
        "foreignKeys": [
            {
                "fields": ["ref_id"],
                "reference": {"resource": "var_b", "fields": ["ref_id"]},
            }
        ],
    },
}

non_dim_fk_df = pd.DataFrame({"ref_id": ["x"], "value": [1]})

non_dim_target_contract_dict = {
    "name": "var_b",
    "description": "A plain data variable, not a dimension",
    "title": "B",
    "tableschema": {
        "fields": [
            {"name": "ref_id", "type": "string"},
            {"name": "score", "type": "number"},
        ],
    },
}

non_dim_target_df = pd.DataFrame({"ref_id": ["x"], "score": [99]})

overview_df = pd.DataFrame(
    {
        "name": ["price", "dim_region", "dim_currency", "volume"],
        "title": ["Price", "Region", "Currency", "Volume"],
        "description": ["P", "R", "C", "V"],
        "contract_type": [
            "ValueVariable",
            "Dimension",
            "FlexibleDimension",
            "ValueVariable",
        ],
        "extra_col": ["x", "y", "z", "w"],
    }
)

# ---------------------------------------------------------------------------
# Map of contract name -> (contract_dict, dataframe)
# Used by the mock client to return the correct resource for each name
# ---------------------------------------------------------------------------
_contract_catalog = {
    "dim_region": (dim_contract_dict, dim_data),
    "dim_currency": (flex_dim_contract_dict, flex_dim_data),
    "dim_scenario": (composite_dim_contract_dict, composite_dim_data),
    "my_data": (data_contract_dict, data_df),
    "prices": (flex_fk_contract_dict, flex_fk_df),
    "simple_data": (simple_contract_dict, simple_data),
    "uses_scenario": (composite_fk_contract_dict, composite_fk_df),
    "hierarchical": (self_ref_contract_dict, self_ref_df),
    "var_a": (non_dim_fk_contract_dict, non_dim_fk_df),
    "var_b": (non_dim_target_contract_dict, non_dim_target_df),
}


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture
def mock_client(make_contract_resource) -> MagicMock:
    """A mock `CrossClient` serving the contracts of `_contract_catalog`.

    Returns:
        MagicMock: A client whose `contracts.get(name)` returns a mocked
            `ContractResource` for the catalog entry `name`.
    """

    def _lookup(name: str) -> MagicMock:
        contract_dict, df = _contract_catalog[name]
        return make_contract_resource(data=df, contract_dict=contract_dict)

    client = MagicMock()
    client.contracts.get.side_effect = _lookup
    return client


@pytest.fixture
def reader(mock_client) -> CrossReader:
    """A reader on the mock client.

    Returns:
        CrossReader: A reader with no variables loaded yet.
    """
    return CrossReader(client=mock_client)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------
class TestInit:
    def test_registry_warns_and_is_a_reader(self, mock_client):
        """`CrossRegistry` emits one `FutureWarning` naming `CrossReader`."""
        with pytest.warns(FutureWarning, match="CrossReader") as record:
            reader = CrossRegistry(client=mock_client)
        assert len(record) == 1
        assert isinstance(reader, CrossReader)

    def test_missing_password_raises(self):
        with pytest.raises(ValueError, match="username and password"):
            CrossReader(username="user")

    def test_with_username_password(self):
        with patch("crosscontract.services.reader.reader.CrossClient") as mock_cls:
            reader = CrossReader(username="user", password="pass")
            mock_cls.assert_called_once_with(username="user", password="pass")
            assert reader._client is mock_cls.return_value


class TestContractOverview:
    def test_contract_overview_returns_all_contracts(
        self, reader: CrossReader, mock_client
    ):
        mock_client.contracts.overview.return_value = overview_df

        result = reader.contract_overview

        assert list(result.columns) == [
            "name",
            "title",
            "description",
            "contract_type",
        ]
        assert set(result["name"].values) == {
            "price",
            "dim_region",
            "dim_currency",
            "volume",
        }

    @pytest.mark.parametrize(
        ("contract_type", "expected"),
        [
            ("Dimension", {"dim_region"}),
            (["Dimension", "FlexibleDimension"], {"dim_region", "dim_currency"}),
        ],
        ids=["single", "multiple"],
    )
    def test_get_contract_overview_filters_by_type(
        self, reader: CrossReader, mock_client, contract_type, expected
    ):
        mock_client.contracts.overview.return_value = overview_df

        result = reader.get_contract_overview(contract_type=contract_type)

        assert set(result["name"].values) == expected


class TestLoadVariable:
    def test_load_data_variable(self, reader: CrossReader, mock_client) -> None:
        var = reader.get_variable("simple_data")
        assert isinstance(var, CrossDataVariable)
        mock_client.contracts.get.assert_called_with("simple_data")

    @pytest.mark.parametrize(
        ("name", "wrapper_cls"),
        [("dim_region", CrossDimension), ("dim_currency", CrossFlexibleDimension)],
        ids=["dimension", "flexible"],
    )
    def test_load_dimension_wraps_by_contract_type(
        self, reader: CrossReader, name, wrapper_cls
    ) -> None:
        assert isinstance(reader.get_variable(name), wrapper_cls)

    @pytest.mark.parametrize(
        ("name", "dim_name", "fk_column", "wrapper_cls"),
        [
            ("my_data", "dim_region", "region", CrossDimension),
            ("prices", "dim_currency", "currency", CrossFlexibleDimension),
        ],
        ids=["dimension", "flexible"],
    )
    def test_load_data_variable_resolves_fk_dimensions(
        self, reader: CrossReader, name, dim_name, fk_column, wrapper_cls
    ) -> None:
        """Loading a data variable loads its FK dimension and attaches it."""
        var = reader.get_variable(name)
        assert isinstance(reader._variables[dim_name], wrapper_cls)
        assert var.dimensions[fk_column] is reader._variables[dim_name]

    def test_loaded_variable_returned_without_fetching_again(
        self, reader: CrossReader, mock_client
    ) -> None:
        """A second `get_variable` returns the loaded variable without a fetch."""
        first = reader.get_variable("simple_data")
        mock_client.contracts.get.reset_mock()
        assert reader.get_variable("simple_data") is first
        mock_client.contracts.get.assert_not_called()

    def test_fk_dimension_not_fetched_twice(
        self, reader: CrossReader, mock_client
    ) -> None:
        """A dimension already loaded is reused by a data variable referencing it."""
        reader.get_variable("dim_region")
        mock_client.contracts.get.reset_mock()
        reader.get_variable("my_data")
        calls = [c.args[0] for c in mock_client.contracts.get.call_args_list]
        assert "dim_region" not in calls

    def test_composite_fk_dimension_loaded_but_not_attached(
        self, reader: CrossReader
    ) -> None:
        """A composite-FK dimension is loaded into the reader but not attached."""
        var = reader.get_variable("uses_scenario")

        assert isinstance(reader._variables["dim_scenario"], CrossFlexibleDimension)
        assert var.dimensions == {}

    def test_self_referencing_fk_skipped(self, reader: CrossReader) -> None:
        """A self-referencing FK (resource=None) triggers no recursive loading."""
        var = reader.get_variable("hierarchical")
        assert var.dimensions == {}

    def test_non_dimension_fk_target_not_added_as_dimension(
        self, reader: CrossReader
    ) -> None:
        """An FK target that is not a dimension is loaded but not attached."""
        var = reader.get_variable("var_a")

        assert isinstance(reader._variables["var_b"], CrossDataVariable)
        assert var.dimensions == {}

    def test_not_found_raises_key_error(self, reader: CrossReader, mock_client) -> None:
        mock_client.contracts.get.side_effect = Exception("Not found")
        with pytest.raises(KeyError, match="Could not load variable"):
            reader.get_variable("nonexistent")

    def test_loading_raises_no_warning(self, reader: CrossReader) -> None:
        """Loading by method, attribute, item and the FK walk raises no warning."""
        with warnings.catch_warnings():
            warnings.simplefilter("error", FutureWarning)
            reader.get_variable("my_data")
            _ = reader.prices
            _ = reader["simple_data"]


class TestRefreshVariable:
    def test_refresh_reloads_data_variable(
        self, reader: CrossReader, mock_client
    ) -> None:
        """`refresh=True` fetches the contract again and returns a new variable."""
        first = reader.get_variable("simple_data")
        mock_client.contracts.get.reset_mock()

        refreshed = reader.get_variable("simple_data", refresh=True)

        assert refreshed is not first
        assert reader.get_variable("simple_data") is refreshed
        mock_client.contracts.get.assert_called_once_with("simple_data")

    def test_refresh_keeps_referenced_dimensions(
        self, reader: CrossReader, mock_client
    ) -> None:
        """Refreshing a data variable reuses its loaded dimensions unfetched."""
        reader.get_variable("my_data")
        dim = reader.get_variable("dim_region")
        mock_client.contracts.get.reset_mock()

        refreshed = reader.get_variable("my_data", refresh=True)

        mock_client.contracts.get.assert_called_once_with("my_data")
        assert refreshed.dimensions["region"] is dim

    def test_refresh_loads_variable_not_yet_loaded(self, reader: CrossReader) -> None:
        var = reader.get_variable("simple_data", refresh=True)
        assert isinstance(var, CrossDataVariable)

    def test_refresh_dimension_raises_value_error(self, reader: CrossReader) -> None:
        reader.get_variable("dim_region")
        with pytest.raises(ValueError, match="Dimension.*cannot be refreshed"):
            reader.get_variable("dim_region", refresh=True)


class TestAddVariableDeprecated:
    def test_add_variable_warns_and_loads(self, reader: CrossReader) -> None:
        """`add_variable` emits one `FutureWarning` naming `get_variable`."""
        with pytest.warns(FutureWarning, match="get_variable") as record:
            var = reader.add_variable("simple_data")
        assert len(record) == 1
        assert reader.get_variable("simple_data") is var

    def test_add_variable_overwrite_replaces_data_variable(
        self, reader: CrossReader
    ) -> None:
        """`overwrite=True` replaces a loaded data variable with a new one."""
        first = reader.get_variable("simple_data")
        with pytest.warns(FutureWarning):
            var = reader.add_variable("simple_data", overwrite=True)
        assert var is not first
        assert reader.get_variable("simple_data") is var

    @pytest.mark.parametrize(
        ("name", "overwrite", "match"),
        [
            ("simple_data", False, "already exists"),
            ("dim_region", True, "Dimension.*cannot be overwritten"),
        ],
        ids=["loaded", "dimension"],
    )
    def test_add_variable_rejects_loaded_variable(
        self, reader: CrossReader, name: str, overwrite: bool, match: str
    ) -> None:
        """`add_variable` keeps rejecting a loaded variable it may not replace."""
        reader.get_variable(name)
        with pytest.warns(FutureWarning), pytest.raises(ValueError, match=match):
            reader.add_variable(name, overwrite=overwrite)


class TestDunderMethods:
    def test_getattr_lazy_load(self, reader: CrossReader):
        var = reader.simple_data
        assert isinstance(var, CrossDataVariable)

    def test_getattr_underscore_raises(self, reader: CrossReader):
        with pytest.raises(AttributeError):
            _ = reader._nonexistent

    def test_getattr_not_found_raises_attribute_error(
        self, reader: CrossReader, mock_client
    ):
        mock_client.contracts.get.side_effect = Exception("Not found")
        with pytest.raises(AttributeError):
            _ = reader.nonexistent

    def test_getitem_lazy_load(self, reader: CrossReader):
        var = reader["simple_data"]
        assert isinstance(var, CrossDataVariable)

    def test_dir_includes_attributes_and_variables(self, reader: CrossReader) -> None:
        reader.get_variable("simple_data")
        reader.get_variable("dim_region")
        entries = dir(reader)
        assert {"add_variable", "get_variable", "simple_data", "dim_region"} <= set(
            entries
        )
