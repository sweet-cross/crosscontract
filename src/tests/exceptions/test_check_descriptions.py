from typing import Any

import pandas as pd
import pytest

import crosscontract.exceptions as exceptions
from crosscontract.contracts.schema import TableSchema
from crosscontract.contracts.schema.validation.checks import (
    HasNoDescendantInGroup,
    IsValidCrossDimension,
)
from crosscontract.exceptions import SchemaValidationError, TargetValidationError
from crosscontract.exceptions.check_descriptions import describe_check
from tests.exceptions.conftest import MockSchemaErrors

DUPLICATE = "must have unique values."
NULL = "contain null values."
EXISTS = "contain values that are among the provided values."
MISSING_REF = "contain values that do not exist in the referenced values."


def _error_from_checks(checks: list[str]) -> SchemaValidationError:
    """Build an error with one failing row on column `c` per check string.

    Args:
        checks (list[str]): The check strings, one failing row each.

    Returns:
        SchemaValidationError: The error holding those rows.
    """
    failure_cases = pd.DataFrame(
        {
            "schema_context": "Column",
            "check": checks,
            "column": "c",
            "index": range(len(checks)),
            "failure_case": "x",
        }
    )
    return SchemaValidationError(
        "Test", MockSchemaErrors(failure_cases, pd.DataFrame())
    )


def _validation_error(
    schema: dict[str, Any], df: pd.DataFrame
) -> SchemaValidationError:
    """Validate `df` against `schema` and return the raised error.

    Args:
        schema (dict[str, Any]): The table schema as a dict.
        df (pd.DataFrame): Data that fails the schema.

    Returns:
        SchemaValidationError: The raised error.
    """
    with pytest.raises(SchemaValidationError) as exc_info:
        TableSchema.model_validate(schema).validate_dataframe(df)
    return exc_info.value


def _check(columns: str, label: str, closing: str) -> str:
    """Write a key check string the way our key checks report it.

    Args:
        columns (str): The comma-separated column names.
        label (str): The check's label.
        closing (str): The closing phrase of the check's failure message.

    Returns:
        str: The check string.
    """
    return f"Columns '{columns}' in check '{label}' {closing}"


def _rows_ending_with(
    schema: dict[str, Any], df: pd.DataFrame, closing: str, **kwargs: Any
) -> list[dict[str, Any]]:
    """Validate `df` and return the failure rows whose check ends with `closing`.

    Args:
        schema (dict[str, Any]): The table schema as a dict.
        df (pd.DataFrame): Data that fails the schema.
        closing (str): The closing phrase the wanted rows' check ends with.
        **kwargs (Any): Passed on to `validate_dataframe`.

    Returns:
        list[dict[str, Any]]: The matching rows; at least one.
    """
    with pytest.raises(SchemaValidationError) as exc_info:
        TableSchema.model_validate(schema).validate_dataframe(df, **kwargs)
    rows = [r for r in exc_info.value.to_list() if r["check"].endswith(closing)]
    assert rows, f"no failure row ends with {closing!r}"
    return rows


# The dimension checks' real failure messages, which have no description.
DIMENSION_MESSAGES = [
    HasNoDescendantInGroup(
        column="region",
        group_columns=["year"],
        parent_map={},
        label="dimension granularity",
    ).failure_message(),
    *(
        check.error
        for check in IsValidCrossDimension(label="dimension hierarchy").to_pandera()
    ),
]


@pytest.fixture
def key_schema() -> dict[str, Any]:
    """Provide a schema with a composite primary key and a foreign key.

    Returns:
        dict[str, Any]: A table schema dict keyed on `region` and `year`, with a
            foreign key from `country` to another contract.
    """
    return {
        "fields": [
            {"name": "region", "type": "string"},
            {"name": "year", "type": "string"},
            {"name": "country", "type": "string"},
        ],
        "primaryKey": ["region", "year"],
        "foreignKeys": [
            {
                "fields": ["country"],
                "reference": {"resource": "countries", "fields": ["id"]},
            }
        ],
    }


class TestDescribeCheck:
    """Tests for `describe_check`."""

    @pytest.mark.parametrize(
        ("check", "expected"),
        [
            ("greater_than_or_equal_to(5)", "Value must be at least 5."),
            ("less_than_or_equal_to(17)", "Value must be at most 17."),
            ("isin(['red', 'green'])", "Value must be one of: 'red', 'green'."),
            ("str_length(3, None)", "Text must be at least 3 characters long."),
            ("str_length(None, 9)", "Text must be at most 9 characters long."),
            ("str_length(3, 9)", "Text must be between 3 and 9 characters long."),
            ("str_length(3, 3)", "Text must be exactly 3 characters long."),
            ("str_matches('(?:[A-Z]+)$')", "Text must match the pattern [A-Z]+."),
            ("str_matches('[A-Z]+')", "Text must match the pattern [A-Z]+."),
            ("dtype('int64')", "Value must be a whole number."),
            ("coerce_dtype('Int64')", "Value must be a whole number."),
            ("dtype('float64')", "Value must be a number."),
            ("dtype('str')", "Value must be text."),
            ("dtype('string[pyarrow]')", "Value must be text."),
            ("coerce_dtype('str')", "Value must be text."),
            ("dtype('datetime64[ns, UTC]')", "Value must be a date."),
            ("dtype('bool')", "Value must be true or false."),
            ("dtype('list[str]')", "Value must be a list."),
            ("dtype('object')", "Value must be of type object."),
            ("not_nullable", "Value must not be empty."),
            ("field_uniqueness", "Values in this column must be unique."),
            ("column_in_schema", "Column is not defined in the contract."),
            ("column_in_dataframe", "Column required by the contract is missing."),
            ("list_length_at_least(2)", "List must have at least 2 entries."),
            ("list_length_at_most(10)", "List must have at most 10 entries."),
        ],
    )
    def test_describes_check(self, check: str, expected: str) -> None:
        """A known check string gets its sentence, with its values filled in."""
        assert describe_check(check) == expected

    @pytest.mark.parametrize(
        "check",
        [
            "<lambda>",
            "check1",
            "Columns 'a, b' in check 'unique' found 2 duplicated values.",
        ],
    )
    def test_unknown_check_is_returned_unchanged(self, check: str) -> None:
        """A check with no known description falls back to its raw string."""
        assert describe_check(check) == check

    @pytest.mark.parametrize("check", [None, float("nan"), 3, ["a", "b"]])
    def test_non_string_check_is_returned_unchanged(self, check: Any) -> None:
        """A value that is not a string falls back to itself instead of raising."""
        assert describe_check(check) is check

    def test_is_not_exported_from_the_exceptions_package(self) -> None:
        """`describe_check` stays out of `crosscontract.exceptions.__all__`."""
        assert "describe_check" not in exceptions.__all__


class TestCheckDescriptionOnRows:
    """Tests for `check_description` on the failure rows."""

    def test_every_row_has_a_description(self) -> None:
        """Known checks get prose, unknown ones their raw string."""
        error = _error_from_checks(["greater_than_or_equal_to(5)", "<lambda>"])

        rows = {row["check"]: row["check_description"] for row in error.to_list()}

        assert rows == {
            "greater_than_or_equal_to(5)": "Value must be at least 5.",
            "<lambda>": "<lambda>",
        }

    def test_check_values_are_unchanged(self) -> None:
        """Adding the description leaves the `check` strings as they were."""
        checks = ["greater_than_or_equal_to(5)", "isin(['a'])", "<lambda>"]

        error = _error_from_checks(checks)

        assert sorted(row["check"] for row in error.to_list()) == sorted(checks)

    def test_real_validation_failure_carries_a_description(self) -> None:
        """A failure from an actual validation run is described."""
        error = _validation_error(
            {
                "fields": [
                    {
                        "name": "x",
                        "type": "integer",
                        "constraints": {"minimum": 5},
                    }
                ]
            },
            pd.DataFrame({"x": [1, 7]}),
        )

        rows = error.to_list()

        assert len(rows) == 1
        assert rows[0]["check"] == "greater_than_or_equal_to(5)"
        assert rows[0]["check_description"] == "Value must be at least 5."

    def test_condensed_rows_keep_the_description(self) -> None:
        """`to_list(max_errors=...)` carries the field on each kept row."""
        error = _error_from_checks(["isin(['a'])", "isin(['a'])", "<lambda>"])

        condensed = error.to_list(max_errors=1)

        assert {row["check"]: row["check_description"] for row in condensed} == {
            "isin(['a'])": "Value must be one of: 'a'.",
            "<lambda>": "<lambda>",
        }

    @pytest.mark.parametrize("max_errors", [None, 1])
    def test_target_validation_error_rows_carry_the_description(
        self, max_errors: int | None
    ) -> None:
        """`TargetValidationError.to_list()` keeps the field on every row."""
        error = TargetValidationError(
            {
                "t1": _error_from_checks(["isin(['a'])", "<lambda>"]),
                "t2": _error_from_checks(["not_nullable"]),
            }
        )

        rows = error.to_list(max_errors=max_errors)

        assert {
            (row["target"], row["check"], row["check_description"]) for row in rows
        } == {
            ("t1", "isin(['a'])", "Value must be one of: 'a'."),
            ("t1", "<lambda>", "<lambda>"),
            ("t2", "not_nullable", "Value must not be empty."),
        }


class TestKeyCheckDescriptionsFromRealValidation:
    """Key violations produced by real validation are described."""

    def test_duplicate_primary_key(self, key_schema: dict[str, Any]) -> None:
        """A duplicated key is described as appearing more than once."""
        df = pd.DataFrame(
            {
                "region": ["a", "a", "b"],
                "year": ["1", "1", "1"],
                "country": ["CH", "CH", "CH"],
            }
        )

        rows = _rows_ending_with(
            key_schema,
            df,
            DUPLICATE,
            primary_key_values=[],
            foreign_key_values={("country",): [("CH",)]},
        )

        assert {row["check_description"] for row in rows} == {
            "Key (region, year) must appear only once."
        }

    def test_empty_primary_key(self, key_schema: dict[str, Any]) -> None:
        """An empty key column is described as an empty key."""
        df = pd.DataFrame(
            {
                "region": ["a", None],
                "year": ["1", "1"],
                "country": ["CH", "CH"],
            }
        )

        rows = _rows_ending_with(key_schema, df, NULL, primary_key_values=[])

        assert rows[0]["check_description"] == "Key (region, year) must not be empty."

    def test_existing_primary_key(self, key_schema: dict[str, Any]) -> None:
        """A key that is already stored is described as existing."""
        df = pd.DataFrame(
            {"region": ["a", "b"], "year": ["1", "1"], "country": ["CH", "CH"]}
        )

        rows = _rows_ending_with(
            key_schema, df, EXISTS, primary_key_values=[("a", "1")]
        )

        assert rows[0]["check_description"] == "Key (region, year) already exists."

    def test_missing_reference(self, key_schema: dict[str, Any]) -> None:
        """A reference to a missing entry is described as not referenced."""
        df = pd.DataFrame(
            {"region": ["a", "b"], "year": ["1", "1"], "country": ["CH", "XX"]}
        )

        rows = _rows_ending_with(
            key_schema,
            df,
            MISSING_REF,
            foreign_key_values={("country",): [("CH",)]},
        )

        assert rows[0]["check_description"] == (
            "Value of (country) is not among the referenced entries."
        )


class TestKeyCheckDescriptionMatching:
    """`describe_check` matches key checks on label and closing phrase."""

    @pytest.mark.parametrize(
        ("check", "expected"),
        [
            (
                _check("country_id", "primary key", DUPLICATE),
                "Key (country_id) must appear only once.",
            ),
            (
                _check("region, year", "primary key", DUPLICATE),
                "Key (region, year) must appear only once.",
            ),
            (
                _check("country_id", "primary key", NULL),
                "Key (country_id) must not be empty.",
            ),
            (
                _check("country_id", "primary key", EXISTS),
                "Key (country_id) already exists.",
            ),
            (
                _check("country_id", "foreign key", MISSING_REF),
                "Value of (country_id) is not among the referenced entries.",
            ),
        ],
    )
    def test_describes_key_check(self, check: str, expected: str) -> None:
        """A key check gets its sentence, naming the columns from the message."""
        assert describe_check(check) == expected

    @pytest.mark.parametrize(
        "check",
        [
            _check("id", "other label", DUPLICATE),
            _check("id", "other label", NULL),
            _check("id", "other label", EXISTS),
            _check("id", "other label", MISSING_REF),
            _check("id", "foreign key", DUPLICATE),
            _check("id", "primary key", MISSING_REF),
            *DIMENSION_MESSAGES,
        ],
    )
    def test_other_label_or_phrase_falls_back_to_raw_string(self, check: str) -> None:
        """Unrecognised label/phrase pairs and dimension checks stay raw."""
        assert describe_check(check) == check
