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


DUPLICATE = "must have unique values."
NULL = "contain null values."
EXISTS = "contain values that are among the provided values."
MISSING_REF = "contain values that do not exist in the referenced values."


def _check(columns: str, label: str, closing: str) -> str:
    """Write a key check string the way our key checks report it."""
    return f"Columns '{columns}' in check '{label}' {closing}"


def _rows_ending_with(
    schema: dict[str, Any], df: pd.DataFrame, closing: str, **kwargs: Any
) -> list[dict[str, Any]]:
    """Validate `df` and return the failure rows whose check ends with `closing`."""
    with pytest.raises(SchemaValidationError) as exc_info:
        TableSchema.model_validate(schema).validate_dataframe(df, **kwargs)
    rows = [r for r in exc_info.value.to_list() if r["check"].endswith(closing)]
    assert rows, f"no failure row ends with {closing!r}"
    return rows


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
        ("check", "values"),
        [
            ("greater_than_or_equal_to(5)", ["5"]),
            ("less_than_or_equal_to(17)", ["17"]),
            ("isin(['red', 'green'])", ["red", "green"]),
            ("str_length(3, None)", ["3"]),
            ("str_length(None, 9)", ["9"]),
            ("str_length(3, 9)", ["3", "9"]),
            ("str_matches('(?:[A-Z]+)$')", ["[A-Z]+"]),
            ("str_matches('[A-Z]+')", ["[A-Z]+"]),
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


class TestKeyCheckDescriptionsFromRealValidation:
    """Key violations produced by real validation are described."""

    def test_duplicate_primary_key_names_its_columns(
        self, key_schema: dict[str, Any]
    ) -> None:
        """A duplicated key gets a description naming both key columns."""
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

        for row in rows:
            assert row["check"].startswith("Columns 'region, year' in check")
            assert row["check_description"] != row["check"]
            assert "region" in row["check_description"]
            assert "year" in row["check_description"]

    def test_empty_primary_key_names_its_columns(
        self, key_schema: dict[str, Any]
    ) -> None:
        """An empty key column gets a description naming the key columns."""
        df = pd.DataFrame(
            {
                "region": ["a", None],
                "year": ["1", "1"],
                "country": ["CH", "CH"],
            }
        )

        rows = _rows_ending_with(key_schema, df, NULL, primary_key_values=[])

        assert rows[0]["check_description"] != rows[0]["check"]
        assert "region" in rows[0]["check_description"]
        assert "year" in rows[0]["check_description"]

    def test_existing_primary_key_names_its_columns(
        self, key_schema: dict[str, Any]
    ) -> None:
        """A key that already exists gets a description naming the key columns."""
        df = pd.DataFrame(
            {"region": ["a", "b"], "year": ["1", "1"], "country": ["CH", "CH"]}
        )

        rows = _rows_ending_with(
            key_schema, df, EXISTS, primary_key_values=[("a", "1")]
        )

        assert rows[0]["check_description"] != rows[0]["check"]
        assert "region" in rows[0]["check_description"]
        assert "year" in rows[0]["check_description"]

    def test_missing_reference_names_its_column(
        self, key_schema: dict[str, Any]
    ) -> None:
        """A reference to a missing entry gets a description naming the column."""
        df = pd.DataFrame(
            {"region": ["a", "b"], "year": ["1", "1"], "country": ["CH", "XX"]}
        )

        rows = _rows_ending_with(
            key_schema,
            df,
            MISSING_REF,
            foreign_key_values={("country",): [("CH",)]},
        )

        assert rows[0]["check_description"] != rows[0]["check"]
        assert "country" in rows[0]["check_description"]


class TestKeyCheckDescriptionMatching:
    """`describe_check` matches key checks on label and closing phrase."""

    @pytest.mark.parametrize(
        ("label", "closing"),
        [
            ("primary key", DUPLICATE),
            ("primary key", NULL),
            ("primary key", EXISTS),
            ("foreign key", MISSING_REF),
        ],
    )
    def test_single_column_is_named(self, label: str, closing: str) -> None:
        """The column from the message appears in the description."""
        check = _check("country_id", label, closing)

        description = describe_check(check)

        assert description != check
        assert "country_id" in description

    def test_composite_columns_are_all_named(self) -> None:
        """Every column of a composite key appears in the description."""
        description = describe_check(_check("region, year", "primary key", DUPLICATE))

        assert "region" in description
        assert "year" in description

    @pytest.mark.parametrize(
        "check",
        [
            _check("id", "other label", DUPLICATE),
            _check("id", "other label", NULL),
            _check("id", "other label", EXISTS),
            _check("id", "other label", MISSING_REF),
            _check("id", "foreign key", DUPLICATE),
            _check("id", "primary key", MISSING_REF),
            _check("id", "dimension hierarchy", "contain invalid hierarchies."),
            _check("id", "dimension granularity", "report a member and a descendant."),
        ],
    )
    def test_other_label_or_phrase_falls_back_to_raw_string(self, check: str) -> None:
        """Unrecognised label/phrase pairs and dimension checks stay raw."""
        assert describe_check(check) == check


class TestListLengthDescriptions:
    """`describe_check` describes the named list-length checks."""

    @pytest.mark.parametrize(
        ("check", "limit"),
        [
            ("list_length_at_least(2)", "2"),
            ("list_length_at_most(10)", "10"),
        ],
    )
    def test_list_length_names_its_limit(self, check: str, limit: str) -> None:
        """The description is prose that carries the limit."""
        description = describe_check(check)

        assert description != check
        assert limit in description
