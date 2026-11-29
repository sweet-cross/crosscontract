"""Plain-English descriptions of the check strings pandera reports."""

import re
from collections.abc import Callable

# Checks pandera reports without arguments.
_FIXED_DESCRIPTIONS = {
    "not_nullable": "Value must not be empty.",
    "field_uniqueness": "Values in this column must be unique.",
    "column_in_schema": "Column is not defined in the contract.",
    "column_in_dataframe": "Column required by the contract is missing.",
}

# The kind of value a dtype stands for, matched on the start of the dtype name.
_DTYPE_KINDS = (
    ("str", "text"),
    ("int", "a whole number"),
    ("float", "a number"),
    ("datetime", "a date"),
    ("bool", "true or false"),
    ("list", "a list"),
)


def _describe_str_length(min_value: str, max_value: str) -> str:
    """Describe a `str_length` check from its reported bounds.

    Args:
        min_value (str): The reported minimum length, the string `"None"` when
            unbounded.
        max_value (str): The reported maximum length, the string `"None"` when
            unbounded.

    Returns:
        str: The description.
    """
    if min_value == max_value:
        return f"Text must be exactly {min_value} characters long."
    if min_value == "None":
        return f"Text must be at most {max_value} characters long."
    if max_value == "None":
        return f"Text must be at least {min_value} characters long."
    return f"Text must be between {min_value} and {max_value} characters long."


def _describe_str_matches(pattern: str) -> str:
    """Describe a `str_matches` check, showing the pattern as the contract wrote it.

    Args:
        pattern (str): The reported pattern.

    Returns:
        str: The description.
    """
    # the field convertor anchors a contract pattern as `(?:<pattern>)$`
    if pattern.startswith("(?:") and pattern.endswith(")$"):
        pattern = pattern[3:-2]
    return f"Text must match the pattern {pattern}."


def _describe_dtype(dtype: str) -> str:
    """Describe a `dtype` or `coerce_dtype` check by the kind of value expected.

    Args:
        dtype (str): The reported dtype name.

    Returns:
        str: The description.
    """
    kind = next(
        (kind for prefix, kind in _DTYPE_KINDS if dtype.lower().startswith(prefix)),
        f"of type {dtype}",
    )
    return f"Value must be {kind}."


_PATTERN_DESCRIPTIONS: list[tuple[re.Pattern[str], Callable[..., str]]] = [
    (
        re.compile(r"greater_than_or_equal_to\((.*)\)"),
        lambda value: f"Value must be at least {value}.",
    ),
    (
        re.compile(r"less_than_or_equal_to\((.*)\)"),
        lambda value: f"Value must be at most {value}.",
    ),
    (
        re.compile(r"isin\(\[(.*)\]\)"),
        lambda values: f"Value must be one of: {values}.",
    ),
    (re.compile(r"str_length\((\S+), (\S+)\)"), _describe_str_length),
    (re.compile(r"str_matches\('(.*)'\)"), _describe_str_matches),
    (re.compile(r"(?:coerce_)?dtype\('(.*)'\)"), _describe_dtype),
    (
        re.compile(r"list_length_at_least\((.*)\)"),
        lambda value: f"List must have at least {value} entries.",
    ),
    (
        re.compile(r"list_length_at_most\((.*)\)"),
        lambda value: f"List must have at most {value} entries.",
    ),
    # The key checks report `Columns '<cols>' in check '<label>' <closing phrase>`,
    # with the label set in `PanderaAdapter._derive_checks` and the closing phrase
    # in each check's `failure_message`; change them together.
    (
        re.compile(
            r"Columns '([^']*)' in check 'primary key' must have unique values\."
        ),
        lambda columns: f"Key ({columns}) must appear only once.",
    ),
    (
        re.compile(r"Columns '([^']*)' in check 'primary key' contain null values\."),
        lambda columns: f"Key ({columns}) must not be empty.",
    ),
    (
        re.compile(
            r"Columns '([^']*)' in check 'primary key' contain values that are "
            r"among the provided values\."
        ),
        lambda columns: f"Key ({columns}) already exists.",
    ),
    (
        re.compile(
            r"Columns '([^']*)' in check 'foreign key' contain values that do not "
            r"exist in the referenced values\."
        ),
        lambda columns: f"Value of ({columns}) is not among the referenced entries.",
    ),
]


def describe_check(check: str) -> str:
    """Return a plain-English description of a pandera check string.

    The description depends only on the check string. A string with no known
    description, and a value that is not a string, is returned unchanged.

    Args:
        check (str): The `check` value of a pandera failure case.

    Returns:
        str: The description with the check's actual values filled in, or `check`
        itself when no description is known.
    """
    # pandera always reports a string, but a stray value must not break the report
    if not isinstance(check, str):
        return check
    if check in _FIXED_DESCRIPTIONS:
        return _FIXED_DESCRIPTIONS[check]
    for pattern, describe in _PATTERN_DESCRIPTIONS:
        if match := pattern.fullmatch(check):
            return describe(*match.groups())
    return check
