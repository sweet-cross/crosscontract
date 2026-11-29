from typing import Any

import pandas as pd
import pytest

import crosscontract.exceptions as exceptions
from crosscontract.contracts.schema import TableSchema
from crosscontract.exceptions import SchemaValidationError, TargetValidationError
from crosscontract.exceptions.check_descriptions import describe_check
from tests.exceptions.conftest import MockSchemaErrors


def _error_from_checks(checks: list[str]) -> SchemaValidationError:
    """Build an error with one failing row on column `c` per check string."""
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
    """Validate `df` against `schema` and return the raised error."""
    with pytest.raises(SchemaValidationError) as exc_info:
        TableSchema.model_validate(schema).validate_dataframe(df)
    return exc_info.value


class TestDescribeCheck:
    """Tests for `describe_check`."""

    @pytest.mark.parametrize(
        ("check", "values"),
        [
            ("greater_than_or_equal_to(5)", ["5"]),
            ("less_than_or_equal_to(17)", ["17"]),
            ("isin(['red', 'green'])", ["red", "green"]),
            ("str_length(3, None)", ["3"]),
            ("str_length(None, 9)", ["9"]),
            ("str_length(3, 9)", ["3", "9"]),
            ("str_matches('(?:[A-Z]+)$')", ["[A-Z]+"]),
        ],
    )
    def test_value_checks_name_their_values(
        self, check: str, values: list[str]
    ) -> None:
        """The description is prose that carries the check's actual values."""
        description = describe_check(check)

        assert description != check
        assert all(value in description for value in values)

    @pytest.mark.parametrize(
        "check",
        [
            "dtype('int64')",
            "coerce_dtype('int64')",
            "not_nullable",
            "field_uniqueness",
            "column_in_schema",
            "column_in_dataframe",
        ],
    )
    def test_structural_checks_are_described(self, check: str) -> None:
        """Dtype, nullability, uniqueness and column checks get a sentence."""
        description = describe_check(check)

        assert description != check
        assert description.strip()

    @pytest.mark.parametrize("prefix", ["dtype", "coerce_dtype"])
    def test_string_dtype_spelling_does_not_change_the_description(
        self, prefix: str
    ) -> None:
        """The pandas 2 and pandas 3 spellings of the string dtype read alike."""
        assert describe_check(f"{prefix}('str')") == describe_check(
            f"{prefix}('string[pyarrow]')"
        )
        assert describe_check(f"{prefix}('str')") != f"{prefix}('str')"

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

    def test_is_not_exported_from_the_exceptions_package(self) -> None:
        """`describe_check` stays out of `crosscontract.exceptions.__all__`."""
        assert "describe_check" not in exceptions.__all__


class TestCheckDescriptionOnRows:
    """Tests for `check_description` on the failure rows."""

    def test_every_row_has_a_description(self) -> None:
        """Known checks get prose, unknown ones their raw string."""
        error = _error_from_checks(["greater_than_or_equal_to(5)", "<lambda>"])

        rows = {row["check"]: row for row in error.to_list()}

        assert rows["<lambda>"]["check_description"] == "<lambda>"
        assert rows["greater_than_or_equal_to(5)"]["check_description"] != (
            "greater_than_or_equal_to(5)"
        )
        assert "5" in rows["greater_than_or_equal_to(5)"]["check_description"]

    def test_check_values_are_unchanged(self) -> None:
        """Adding the description leaves the `check` strings as they were."""
        checks = ["greater_than_or_equal_to(5)", "isin(['a'])", "<lambda>"]

        error = _error_from_checks(checks)

        assert sorted(row["check"] for row in error.to_list()) == sorted(checks)

    def test_description_matches_describe_check(self) -> None:
        """A row's description is what `describe_check` gives for its check."""
        error = _error_from_checks(["isin(['a', 'b'])"])

        row = error.to_list()[0]

        assert row["check_description"] == describe_check("isin(['a', 'b'])")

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
        assert rows[0]["check_description"] != rows[0]["check"]
        assert "5" in rows[0]["check_description"]

    def test_condensed_rows_keep_the_description(self) -> None:
        """`to_list(max_errors=...)` carries the field on each kept row."""
        error = _error_from_checks(["isin(['a'])", "isin(['a'])", "<lambda>"])

        condensed = error.to_list(max_errors=1)

        assert len(condensed) == 2
        assert all("check_description" in row for row in condensed)
        assert {row["check"]: row["check_description"] for row in condensed} == {
            "isin(['a'])": describe_check("isin(['a'])"),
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

        assert len(rows) == 3
        for row in rows:
            assert row["check_description"] == describe_check(row["check"])
        assert {row["target"] for row in rows} == {"t1", "t2"}
