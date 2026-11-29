from typing import Any

import numpy as np
import pandas as pd
import pandera.pandas as pa
import pytest
from pandera import DateTime

from crosscontract.contracts.schema import TableSchema
from crosscontract.contracts.schema.adapters.pandera_pandas.field_convertors import (
    DateTimeFieldConverter,
    ListFieldConverter,
    NumericFieldConverter,
    StringFieldConverter,
    get_field_converter,
)
from crosscontract.contracts.schema.fields import (
    DateTimeField,
    IntegerField,
    ListField,
    NumberField,
    StringField,
)
from crosscontract.exceptions import SchemaValidationError


def _validation_rows(field: dict[str, Any], df: pd.DataFrame) -> list[dict[str, Any]]:
    """Validate `df` against a one-field schema and return the failure rows."""
    with pytest.raises(SchemaValidationError) as exc_info:
        TableSchema.model_validate({"fields": [field]}).validate_dataframe(df)
    return exc_info.value.to_list()


# These port the cases from
# src/tests/contracts/schema/adapters/pandera/test_pandera_pandas_adapter.py,
# which covered the same conversions as methods on the adapter. Only the
# construction is re-pointed: a converter holds its field, so there is no
# adapter fixture and no field argument.


# ---------------------------------------------------------------------------
# get_kwargs: shared column properties
# ---------------------------------------------------------------------------


class TestGetKwargs:
    """Test the shared kwargs assembly on the base converter."""

    def test_required_field_is_not_nullable(self):
        field = StringField(name="label", constraints={"required": True})
        kwargs = StringFieldConverter(field).get_kwargs()
        assert kwargs["required"] is True
        assert "nullable" not in kwargs

    def test_optional_field_is_nullable(self):
        field = StringField(name="label", constraints={"required": False})
        kwargs = StringFieldConverter(field).get_kwargs()
        assert kwargs["required"] is False
        assert kwargs["nullable"] is True

    def test_name_and_dtype_are_set(self):
        field = IntegerField(name="age")
        kwargs = NumericFieldConverter(field).get_kwargs()
        assert kwargs["name"] == "age"
        assert kwargs["dtype"] == "Int64"

    def test_enum_constraint_adds_isin_check(self):
        field = StringField(
            name="color", constraints={"enum": ["red", "green", "blue"]}
        )
        kwargs = StringFieldConverter(field).get_kwargs()
        assert len(kwargs["checks"]) == 1


# ---------------------------------------------------------------------------
# NumericFieldConverter
# ---------------------------------------------------------------------------


class TestNumericFieldConverter:
    """Test numeric field conversion."""

    def test_integer_field_uses_int64(self):
        col = NumericFieldConverter(IntegerField(name="age")).convert()
        assert str(col.dtype) == "Int64"

    def test_number_field_uses_float64(self):
        col = NumericFieldConverter(NumberField(name="score")).convert()
        assert str(col.dtype) == "float64"

    def test_no_constraints_produces_no_checks(self):
        col = NumericFieldConverter(IntegerField(name="age")).convert()
        assert col.checks == []

    def test_minimum_adds_ge_check(self):
        field = IntegerField(name="age", constraints={"minimum": 5})
        col = NumericFieldConverter(field).convert()
        assert len(col.checks) == 1

    def test_maximum_adds_le_check(self):
        field = IntegerField(name="age", constraints={"maximum": 10})
        col = NumericFieldConverter(field).convert()
        assert len(col.checks) == 1

    def test_both_constraints_add_two_checks(self):
        field = IntegerField(name="age", constraints={"minimum": 5, "maximum": 10})
        col = NumericFieldConverter(field).convert()
        assert len(col.checks) == 2

    def test_minimum_zero_is_not_skipped(self):
        field = IntegerField(name="age", constraints={"minimum": 0})
        col = NumericFieldConverter(field).convert()
        assert len(col.checks) == 1


# ---------------------------------------------------------------------------
# StringFieldConverter
# ---------------------------------------------------------------------------


class TestStringFieldConverter:
    """Test string field conversion."""

    def test_no_constraints_produces_no_checks(self):
        col = StringFieldConverter(StringField(name="label")).convert()
        assert col.checks == []

    def test_pattern_becomes_a_value_check(self):
        """The pattern constrains the values, not the column name — `regex` on a
        pandera Column means the name is a pattern, which is not what this is."""
        field = StringField(name="code", constraints={"pattern": r"^[A-Z]+$"})
        col = StringFieldConverter(field).convert()
        assert col.checks[0].name == "str_matches"
        assert not col.regex

    @pytest.mark.parametrize(
        ("pattern", "value", "passes"),
        [
            pytest.param(r"^[A-Z]+$", "AB", True, id="anchored_full"),
            pytest.param(r"^[A-Z]+$", "ABxy", False, id="anchored_trailing"),
            pytest.param(r"[A-Z]+", "AB", True, id="unanchored_full"),
            pytest.param(r"[A-Z]+", "ABxy", False, id="unanchored_trailing"),
            pytest.param(r"ab|cd", "cd", True, id="alternation_full"),
            pytest.param(r"ab|cd", "cdx", False, id="alternation_trailing"),
        ],
    )
    def test_pattern_must_match_the_whole_value(
        self, pattern: str, value: str, passes: bool
    ):
        """Frictionless patterns follow XML Schema regex syntax, which matches
        the whole value, so an unanchored pattern still rejects a trailing
        remainder."""
        field = StringField(name="code", constraints={"pattern": pattern})
        check = StringFieldConverter(field).convert().checks[0]
        assert bool(check(pd.Series([value])).check_passed) is passes

    def test_min_length_only(self):
        field = StringField(name="label", constraints={"minLength": 5})
        col = StringFieldConverter(field).convert()
        assert len(col.checks) == 1
        assert col.checks[0]._check_kwargs["min_value"] == 5
        assert col.checks[0]._check_kwargs["max_value"] is None

    def test_max_length_only(self):
        field = StringField(name="label", constraints={"maxLength": 10})
        col = StringFieldConverter(field).convert()
        assert len(col.checks) == 1
        assert col.checks[0]._check_kwargs["min_value"] is None
        assert col.checks[0]._check_kwargs["max_value"] == 10

    def test_both_length_constraints(self):
        field = StringField(name="label", constraints={"minLength": 5, "maxLength": 10})
        col = StringFieldConverter(field).convert()
        assert len(col.checks) == 1
        assert col.checks[0]._check_kwargs["min_value"] == 5
        assert col.checks[0]._check_kwargs["max_value"] == 10


class TestStringFieldValues:
    @pytest.mark.parametrize(
        ("values", "expected"),
        [
            pytest.param(pd.Series([], dtype=object), [], id="empty"),
            pytest.param(["a", "b"], ["a", "b"], id="strings"),
            pytest.param(["a", None, float("nan")], ["a", None, None], id="nulls"),
            pytest.param(
                pd.Series([2030, 2035], dtype="int64"), ["2030", "2035"], id="int64"
            ),
            pytest.param([2040.0, float("nan")], ["2040", None], id="whole_float"),
            pytest.param(
                pd.Series([2030, "x", 2040.0], dtype=object),
                ["2030", "x", "2040"],
                id="mixed",
            ),
            pytest.param(
                pd.Series([np.int64(2030), "x"], dtype=object),
                ["2030", "x"],
                id="numpy_int_in_object",
            ),
            pytest.param(
                pd.Series([np.float32(2040.0), "x"], dtype=object),
                ["2040", "x"],
                id="numpy_float_in_object",
            ),
        ],
    )
    def test_strings_and_whole_numbers_are_accepted(
        self, values: list[Any] | pd.Series, expected: list[str | None]
    ) -> None:
        """Strings and nulls pass unchanged; whole numbers become integer strings."""
        col = StringFieldConverter(StringField(name="label")).convert()
        out = col.validate(pd.DataFrame({"label": values}))
        assert [None if pd.isna(v) else v for v in out["label"]] == expected

    @pytest.mark.parametrize(
        ("values", "rejected_rows"),
        [
            pytest.param([2040.5, 1.0], {0}, id="fractional_float"),
            pytest.param(
                pd.Series(["a", pd.Timestamp("2030-01-01")], dtype=object),
                {1},
                id="timestamp",
            ),
            pytest.param(
                pd.Series([pd.Timestamp("2030-01-01"), None], dtype=object),
                {0},
                id="timestamp_next_to_null",
            ),
            pytest.param(
                pd.to_datetime(["2030-01-01", "2031-01-01"]),
                {0, 1},
                id="datetime64",
            ),
            pytest.param(pd.Series([True, "a"], dtype=object), {0}, id="bool"),
        ],
    )
    def test_values_needing_a_format_are_rejected(
        self, values: list[Any] | pd.Series, rejected_rows: set[int]
    ) -> None:
        """Values without a unique string form are rejected row by row."""
        col = StringFieldConverter(StringField(name="label")).convert()
        with pytest.raises(pa.errors.SchemaErrors) as exc_info:
            col.validate(pd.DataFrame({"label": values}), lazy=True)
        assert set(exc_info.value.failure_cases["index"]) == rejected_rows


# ---------------------------------------------------------------------------
# ListFieldConverter
# ---------------------------------------------------------------------------


class TestListFieldConverter:
    """Test list field conversion."""

    def test_no_constraints_produces_no_checks(self):
        field = ListField(name="tags", itemType="string")
        col = ListFieldConverter(field).convert()
        assert col.checks == []

    def test_min_length_adds_check(self):
        field = ListField(name="tags", itemType="string", constraints={"minLength": 2})
        col = ListFieldConverter(field).convert()
        assert len(col.checks) == 1

    def test_max_length_adds_check(self):
        field = ListField(name="tags", itemType="string", constraints={"maxLength": 10})
        col = ListFieldConverter(field).convert()
        assert len(col.checks) == 1

    def test_both_length_constraints_add_two_checks(self):
        field = ListField(
            name="tags",
            itemType="string",
            constraints={"minLength": 2, "maxLength": 10},
        )
        col = ListFieldConverter(field).convert()
        assert len(col.checks) == 2

    def test_min_length_check_is_named_with_the_minimum(self) -> None:
        """The check is named `list_length_at_least(<min>)`."""
        field = ListField(name="tags", itemType="string", constraints={"minLength": 2})

        (check,) = ListFieldConverter(field).convert().checks

        assert check.name == "list_length_at_least(2)"

    def test_max_length_check_is_named_with_the_maximum(self) -> None:
        """The check is named `list_length_at_most(<max>)`."""
        field = ListField(name="tags", itemType="string", constraints={"maxLength": 5})

        (check,) = ListFieldConverter(field).convert().checks

        assert check.name == "list_length_at_most(5)"

    def test_min_length_violation_reports_named_check_and_description(self) -> None:
        """A too-short list reports the named check, described with the limit."""
        rows = _validation_rows(
            {
                "name": "tags",
                "type": "list",
                "itemType": "string",
                "constraints": {"minLength": 2},
            },
            pd.DataFrame({"tags": [["a"], ["a", "b"]]}),
        )

        assert len(rows) == 1
        assert rows[0]["check"] == "list_length_at_least(2)"
        assert "2" in rows[0]["check_description"]
        assert rows[0]["check_description"] != rows[0]["check"]

    def test_max_length_violation_reports_named_check_and_description(self) -> None:
        """A too-long list reports the named check, described with the limit."""
        rows = _validation_rows(
            {
                "name": "tags",
                "type": "list",
                "itemType": "string",
                "constraints": {"maxLength": 2},
            },
            pd.DataFrame({"tags": [["a", "b"], ["a", "b", "c"]]}),
        )

        assert len(rows) == 1
        assert rows[0]["check"] == "list_length_at_most(2)"
        assert "2" in rows[0]["check_description"]
        assert rows[0]["check_description"] != rows[0]["check"]

    def test_unsupported_item_type_raises(self):
        """`itemType` is a `Literal`, so pydantic rejects a bad value at
        construction. `BaseField` does not set `validate_assignment`, so
        assigning one afterwards reaches the guard."""
        field = ListField(name="tags", itemType="string")
        field.itemType = "bogus"  # type: ignore[assignment]
        with pytest.raises(ValueError):
            ListFieldConverter(field).get_pandera_type()


# ---------------------------------------------------------------------------
# DateTimeFieldConverter
# ---------------------------------------------------------------------------


class TestDateTimeFieldConverter:
    """Test datetime field conversion."""

    def test_dtype_is_datetime(self):
        col = DateTimeFieldConverter(DateTimeField(name="created_at")).convert()
        assert isinstance(col.dtype, DateTime)

    def test_no_constraints_produces_no_checks(self):
        col = DateTimeFieldConverter(DateTimeField(name="created_at")).convert()
        assert col.checks == []

    def test_minimum_adds_check(self):
        field = DateTimeField(
            name="created_at", constraints={"minimum": "2023-01-01 00:00"}
        )
        col = DateTimeFieldConverter(field).convert()
        assert len(col.checks) == 1

    def test_maximum_adds_check(self):
        field = DateTimeField(
            name="created_at", constraints={"maximum": "2023-12-31 00:00"}
        )
        col = DateTimeFieldConverter(field).convert()
        assert len(col.checks) == 1

    def test_both_constraints_add_two_checks(self):
        field = DateTimeField(
            name="created_at",
            constraints={
                "minimum": "2023-01-01 00:00",
                "maximum": "2023-12-31 00:00",
            },
        )
        col = DateTimeFieldConverter(field).convert()
        assert len(col.checks) == 2

    def test_minimum_check_is_named_with_the_minimum(self) -> None:
        """The minimum check is named `greater_than_or_equal_to(<minimum>)`."""
        field = DateTimeField(name="t", constraints={"minimum": "2023-01-01 00:00"})

        (check,) = DateTimeFieldConverter(field).convert().checks

        assert check.name == "greater_than_or_equal_to(2023-01-01 00:00)"

    def test_maximum_check_is_named_with_the_maximum(self) -> None:
        """The maximum check is named `less_than_or_equal_to(<maximum>)`."""
        field = DateTimeField(name="t", constraints={"maximum": "2023-12-31 00:00"})

        (check,) = DateTimeFieldConverter(field).convert().checks

        assert check.name == "less_than_or_equal_to(2023-12-31 00:00)"

    def test_limit_is_named_as_written_in_a_custom_format(self) -> None:
        """The name shows the limit string as the contract wrote it."""
        field = DateTimeField(
            name="t", format="%d.%m.%Y", constraints={"minimum": "01.02.2023"}
        )

        (check,) = DateTimeFieldConverter(field).convert().checks

        assert check.name == "greater_than_or_equal_to(01.02.2023)"

    def test_minimum_violation_reports_named_check_and_description(self) -> None:
        """A too-early value reports the named check, described with the limit."""
        rows = _validation_rows(
            {
                "name": "t",
                "type": "datetime",
                "constraints": {"minimum": "2023-01-01 00:00"},
            },
            pd.DataFrame({"t": ["2022-06-01 00:00", "2023-06-01 00:00"]}),
        )

        assert len(rows) == 1
        assert rows[0]["check"] == "greater_than_or_equal_to(2023-01-01 00:00)"
        assert "2023-01-01 00:00" in rows[0]["check_description"]
        assert rows[0]["check_description"] != rows[0]["check"]

    def test_maximum_violation_reports_named_check_and_description(self) -> None:
        """A too-late value reports the named check, described with the limit."""
        rows = _validation_rows(
            {
                "name": "t",
                "type": "datetime",
                "constraints": {"maximum": "2023-12-31 00:00"},
            },
            pd.DataFrame({"t": ["2023-06-01 00:00", "2024-06-01 00:00"]}),
        )

        assert len(rows) == 1
        assert rows[0]["check"] == "less_than_or_equal_to(2023-12-31 00:00)"
        assert "2023-12-31 00:00" in rows[0]["check_description"]
        assert rows[0]["check_description"] != rows[0]["check"]


# ---------------------------------------------------------------------------
# Named custom checks in pandera
# ---------------------------------------------------------------------------


class TestPanderaNamedCheck:
    """Pandera reports a custom named check by exactly its name."""

    def test_named_check_without_error_reports_exactly_its_name(self) -> None:
        """A `pa.Check` with `name=` and no `error=` has that name as `check`."""
        schema = pa.DataFrameSchema(
            {"x": pa.Column(int, pa.Check(lambda s: s > 0, name="positive(0)"))}
        )

        with pytest.raises(pa.errors.SchemaErrors) as exc_info:
            schema.validate(pd.DataFrame({"x": [1, -1]}), lazy=True)

        assert list(exc_info.value.failure_cases["check"]) == ["positive(0)"]


# ---------------------------------------------------------------------------
# get_field_converter: dispatch
# ---------------------------------------------------------------------------


class TestGetFieldConverter:
    """Test that each field type reaches its own converter."""

    @pytest.mark.parametrize(
        ("field", "expected"),
        [
            pytest.param(IntegerField(name="age"), NumericFieldConverter, id="integer"),
            pytest.param(NumberField(name="score"), NumericFieldConverter, id="number"),
            pytest.param(StringField(name="label"), StringFieldConverter, id="string"),
            pytest.param(
                DateTimeField(name="created_at"),
                DateTimeFieldConverter,
                id="datetime",
            ),
            pytest.param(
                ListField(name="tags", itemType="string"),
                ListFieldConverter,
                id="list",
            ),
        ],
    )
    def test_field_type_selects_its_converter(self, field, expected):
        converter = get_field_converter(field)
        assert isinstance(converter, expected)
        assert converter.field is field
