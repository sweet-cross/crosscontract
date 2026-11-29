import ast
import re
from collections import Counter
from collections.abc import Hashable
from typing import Any

import pandas as pd
import pandera.pandas as pa

from .check_descriptions import describe_check

# Checks built from the check classes report themselves as
#   Columns '<col>, <col>' in check '<label>' <what went wrong>.
# The leading column list both marks the failure as one whose report should carry
# the offending row's values — a key or reference violation, or a granularity one
# — and names the columns those values are read from.
CHECK_COLUMNS_PATTERN = r"^Columns '(?P<columns>[^']*)' in check '"


class SchemaValidationError(Exception):
    def __init__(
        self,
        message: str,
        schema_errors: pa.errors.SchemaErrors | pa.errors.SchemaError | None = None,
    ):
        """Initialize SchemaValidationError with optional pandera schema errors.

        Args:
            message (str): The error message.
            schema_errors (pa.errors.SchemaErrors, optional): Pandera SchemaErrors
                exception to parse for detailed error information.
        """
        super().__init__(message)
        self.message = message
        self._schema_errors: pa.errors.SchemaErrors | None = (
            self._convert_schema_error(schema_errors) if schema_errors else None
        )
        self._parsed_errors: list[dict[Hashable, Any]] | None = None

    @staticmethod
    def _convert_schema_error(
        error: pa.errors.SchemaError | pa.errors.SchemaErrors,
    ) -> pa.errors.SchemaErrors:
        """Convert a single pandera SchemaError to a SchemaErrors object
        for consistent parsing."""
        match error:
            case pa.errors.SchemaErrors():
                return error
            case pa.errors.SchemaError():
                # Create a SchemaErrors object with a single error case
                converted = pa.errors.SchemaErrors(
                    schema=error.schema, schema_errors=[error], data=pd.DataFrame()
                )
                return converted
            case _:
                raise TypeError(
                    f"Expected SchemaError or SchemaErrors, got {type(error)}"
                )

    @property
    def errors(self) -> list[dict[Hashable, Any]]:
        """Lazy-loads and parses the error details."""
        if self._parsed_errors is None:  # pragma: no cover
            self._parsed_errors = self._parse_pandera_errors()
        return self._parsed_errors

    def to_list(self, max_errors: int | None = None) -> list[dict[Hashable, Any]]:
        """Return the errors as a list of dictionaries.

        Useful for API responses (JSON serialization). Without `max_errors`, this
        is `errors`: one row per failure.

        Each row names the failed check twice: `check` is pandera's check string,
        a stable identifier, and `check_description` is a plain-English
        description of it, or the `check` string itself when no description is
        known.

        With `max_errors`, the report is condensed:

        - Rows sharing the same `schema_context`, `column`, `check` and
          `failure_case` merge into the first one, which keeps its `index` (the
          first failing row) and gains a `count` (the number of rows merged).
        - At most `max_errors` distinct `failure_case` values are kept per `check`
          and `column`. The limit counts distinct failing values, not rows: once it
          is reached, new values are dropped, while repeats of a kept value still
          add to its `count`.
        - Rows keep their original order.

        For example, the failing values `a, b, a, c` of one check and column give
        `a` (`count` 2) and `b` (`count` 1) with `max_errors=2`.

        Args:
            max_errors (int | None, optional): The maximum number of distinct
                failing values kept per check and column, at least 1. Defaults to
                `None`, which returns the full report.

        Returns:
            list[dict[Hashable, Any]]: The error rows.

        Raises:
            ValueError: If `max_errors` is smaller than 1.
        """
        if max_errors is None:
            return self.errors
        if max_errors < 1:
            raise ValueError(f"`max_errors` must be at least 1, got {max_errors}.")
        condensed: dict[tuple[Any, ...], dict[Hashable, Any]] = {}
        values_per_check: Counter[tuple[Any, Any]] = Counter()
        for error in self.errors:
            failure_case = error.get("failure_case")
            try:
                hash(failure_case)
            except TypeError:
                # a list, or a tuple holding one, is keyed by its repr
                failure_case = repr(failure_case)
            key = (
                error.get("schema_context"),
                error.get("column"),
                error.get("check"),
                failure_case,
            )
            if key in condensed:
                condensed[key]["count"] += 1
                continue
            check_key = (error.get("column"), error.get("check"))
            if values_per_check[check_key] >= max_errors:
                continue
            values_per_check[check_key] += 1
            condensed[key] = {**error, "count": 1}
        return list(condensed.values())

    def to_pandas(self, max_errors: int | None = None) -> pd.DataFrame:
        """Return the errors as a pandas DataFrame.

        Useful for client-side debugging in Jupyter Notebooks. Holds the rows of
        `to_list`, condensed in the same way when `max_errors` is given.

        Args:
            max_errors (int | None, optional): The maximum number of distinct
                failing values kept per check and column, at least 1. Defaults to
                `None`, which returns the full report.

        Returns:
            pd.DataFrame: The error rows, one per row of `to_list(max_errors)`.

        Raises:
            ValueError: If `max_errors` is smaller than 1.
        """
        return pd.DataFrame(self.to_list(max_errors))

    def _parse_pandera_errors(self) -> list[dict[Hashable, Any]]:
        """Parse pandera SchemaErrors into a list of error details.

        Returns:
            list[dict[str, Any]]: A list of error details dictionaries.
        """
        if self._schema_errors is None:
            return []
        e = self._schema_errors
        df_failures: pd.DataFrame = e.failure_cases

        # 1. CLEAN TYPE COERCION ERROR: We only keep the rows that failed coercion,
        # but delete the redundant dtype errors (for the whole column)
        coercion_mask = df_failures["check"].str.startswith("coerce_dtype")
        coercion_failed_cols = df_failures[coercion_mask]["column"].unique()
        is_redundant_dtype = (df_failures["check"].str.startswith("dtype")) & (
            df_failures["column"].isin(coercion_failed_cols)
        )
        df_failures = df_failures[~is_redundant_dtype].copy()

        # 2 CLEAN REFERENCE ERRORS
        df_failures = self._parse_reference_errors(df_failures, data=e.data)

        # 3. Describe each check in plain English
        df_failures = df_failures.assign(
            check_description=df_failures["check"].map(describe_check)
        )

        # 4. Format for Output (JSON safe)
        df_errors = (
            df_failures.replace({float("nan"): None})
            .sort_values(by=["check", "index"])
            .to_dict(orient="records")
        )
        return df_errors

    def _parse_reference_errors(
        self, df_failures: pd.DataFrame, data: pd.DataFrame | None
    ) -> pd.DataFrame:
        """Parse the pandera SchemaErrors whose check names its own columns by
        combining the error messages for multiple rows into a single message per
        violation. Key and reference violations are named this way, and so is a
        dimension granularity one.

        Note: The function relies on the columns being named in the check's
        message, in one of two shapes:
        "ForeignKeyError: ['col1', 'col2']" / "PrimaryKeyError: ['col1', 'col2']"
            as produced by the legacy adapter, or
        "Columns 'col1, col2' in check '<label>' ..."
            as produced by the check classes.

        Args:
            df_failure (pd.DataFrame): The DataFrame containing the pandera failure
                cases.
            data (pd.DataFrame | None): The original DataFrame that was validated.

        Returns:
            pd.DataFrame: DataFrame with combined reference error messages.
        """
        reference_errors = ["ForeignKeyError", "PrimaryKeyError"]

        # 1. Identify reference errors, in either the legacy adapter's naming or
        # the message shape the check classes produce. The latter is matched with
        # `re` rather than `str.contains`, which warns about the named group it
        # carries for `_extract_cols`.
        check_columns = re.compile(CHECK_COLUMNS_PATTERN)
        is_ref_error = df_failures["check"].str.contains(
            "|".join(reference_errors), regex=True
        ) | df_failures["check"].map(
            lambda value: check_columns.search(str(value)) is not None
        )
        df_refs = df_failures[is_ref_error].copy()
        # relax the type constraints on the dataframe as we collect all failure
        # cases
        df_others = df_failures[~is_ref_error]

        # relax the type constraints on the dataframe as we collect all failure cases
        df_refs["failure_case"] = df_refs["failure_case"].astype(object)
        df_others = df_others.astype(object)

        if df_refs.empty:
            return df_failures

        # 2. Remove duplicate rows per check type. We only need one row per check
        # and index to report the failure cases
        df_refs = df_refs.drop_duplicates(subset=["check", "index"]).copy()

        # 3. Lookup values of the failure cases from the original data
        for check_name in df_refs["check"].unique():
            target_cols = self._extract_cols(check_name)
            if not target_cols:  # pragma: no cover
                continue

            # Identify rows belonging to the current check
            mask = df_refs["check"] == check_name
            error_indices = df_refs.loc[mask, "index"]

            # Fetch the failure cases from the original data
            # that is only possible if the data are available which is not the
            # case for non-lazy validation where the error is raised immediately
            # upon the first failure and the data are not attached to the error object.
            if data is not None and not data.empty:
                try:
                    # Different handling for pandas and other backends could be
                    # implemented here
                    actual_values = self._lookup_values_pandas(
                        data, error_indices, target_cols
                    )

                    # Assign back to  the failure report
                    df_refs.loc[mask, "failure_case"] = pd.Series(
                        actual_values, index=df_refs.loc[mask].index
                    )
                    df_refs.loc[mask, "column"] = ", ".join(target_cols)
                except KeyError:  # pragma: no cover
                    # Fallback if indices/columns are missing (edge cases)
                    continue

        # 4. Recombine with non-reference errors and return
        df_out = pd.concat([df_others, df_refs], ignore_index=True)
        return df_out

    def _lookup_values_pandas(
        self, data: pd.DataFrame, indices: pd.Series, cols: list[str]
    ) -> list[Any]:
        """Fetch values from the original dataframe. Here it assumed that the
        original dataframe is a pandas DataFrame.

        Note: Implementations for other backends (e.g., Polars) would need to
            provide their own version of this method.

        Args:
            data (pd.DataFrame): The original DataFrame.
            indices (pd.Series): The indices of the rows to fetch.
            cols (list[str]): The columns to fetch.
        """
        subset = data.loc[indices, cols]

        # Handle potential index duplication in source data
        if len(subset) != len(indices):
            # is tested but coverage does not verify this branch
            subset = subset[~subset.index.duplicated(keep="first")]  # pragma: no cover

        # Return as list of tuples, with missing values (NaN, pd.NA, NaT) as None
        out_list = [
            tuple(None if pd.api.types.is_scalar(v) and pd.isna(v) else v for v in row)
            for row in subset.itertuples(index=False, name=None)
        ]
        return out_list

    @staticmethod
    def _extract_cols(check_name: str) -> list[str]:
        """Helper to parse list string from check name.

        Args:
            check_name (str): The name of the check containing the list string.

        Returns:
            list[str]: The parsed list of column names.
        """
        match = re.search(r"(\[.*?\])", str(check_name))
        # note: code is tested but coverage does not verify this branch
        if match:
            try:
                return ast.literal_eval(match.group(1))
            except (ValueError, SyntaxError):  # pragma: no cover
                pass
        match = re.search(CHECK_COLUMNS_PATTERN, str(check_name))
        if match:
            return [col.strip() for col in match.group("columns").split(",")]
        return []
