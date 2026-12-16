from abc import ABC, abstractmethod
from datetime import UTC
from typing import Any, Generic, TypeVar

import numpy as np
import pandas as pd
import pandera.pandas as pa
from pandera.engines import pandas_engine

from crosscontract.contracts.schema.adapters.utils import parse_datetime
from crosscontract.contracts.schema.fields import (
    DateTimeField,
    IntegerField,
    ListField,
    NumberField,
    StringField,
)
from crosscontract.contracts.schema.fields.base import BaseField

T = TypeVar("T", bound=BaseField)


class BaseFieldConverter(ABC, Generic[T]):
    """Base class for converting schema fields to Pandera Columns."""

    def __init__(self, field: T):
        self.field = field

    @abstractmethod
    def get_pandera_type(self) -> Any:
        """Return the pandera dtype for this field."""
        pass

    def get_checks(self) -> list[pa.Check]:
        """Return a list of base pandera checks."""
        checks = []
        # Handle enum constraint
        if enum_constraint := getattr(self.field.constraints, "enum", None):
            checks.append(pa.Check.isin(enum_constraint))
        return checks

    def get_kwargs(self) -> dict[str, Any]:
        """Assemble the kwargs needed for pa.Column."""
        kwargs: dict[str, Any] = {
            "name": self.field.name,
            "dtype": self.get_pandera_type(),
            "title": self.field.title,
            "description": self.field.description,
            "checks": self.get_checks(),
            "required": True,
            "nullable": not self.field.constraints.required,
            "unique": self.field.constraints.unique,
            "coerce": True,  # Ensure the column is coerced to the correct dtype
        }

        if not kwargs["required"]:
            kwargs["nullable"] = True

        return kwargs

    def convert(self) -> pa.Column:
        """Convert the field into a Pandera Column."""
        return pa.Column(**self.get_kwargs())


class NumericFieldConverter(BaseFieldConverter[IntegerField | NumberField]):
    def get_pandera_type(self) -> str | type:
        return "Int64" if isinstance(self.field, IntegerField) else float

    def get_checks(self) -> list[pa.Check]:
        checks = super().get_checks()
        if self.field.constraints.minimum is not None:
            checks.append(pa.Check.ge(self.field.constraints.minimum))
        if self.field.constraints.maximum is not None:
            checks.append(pa.Check.le(self.field.constraints.maximum))
        return checks


class StringFieldConverter(BaseFieldConverter[StringField]):
    def get_pandera_type(self) -> type:
        return str

    def get_checks(self) -> list[pa.Check]:
        checks = super().get_checks()

        if self.field.constraints.pattern is not None:
            # str_matches anchors the start only; the group and `$` anchor the
            # end, because Frictionless patterns follow XML Schema regex syntax
            # and those match the whole value. The group survives alternation.
            checks.append(
                pa.Check.str_matches(f"(?:{self.field.constraints.pattern})$")
            )
        min_l = self.field.constraints.minLength
        max_l = self.field.constraints.maxLength

        if min_l is not None or max_l is not None:
            checks.append(pa.Check.str_length(min_value=min_l, max_value=max_l))
        return checks

    @staticmethod
    def _whole_number_to_string(value: Any) -> Any:
        """Convert a whole number to its integer string form.

        Integers and floats without a fractional part, Python and NumPy alike,
        become their integer form, e.g. `2030` and `2040.0` become `"2030"` and
        `"2040"`. Any other value, booleans included, is returned unchanged.

        Args:
            value (Any): A single value of the column.

        Returns:
            Any: The string form of a whole number, otherwise `value` itself.
        """
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, np.integer)):
            return str(int(value))
        if isinstance(value, (float, np.floating)) and value.is_integer():
            return str(int(value))
        return value

    def _parse(self, series: pd.Series) -> pd.Series:
        """Convert whole numbers to strings and type an all-string column.

        Whole numbers become their integer string form, see
        `_whole_number_to_string`. If every non-null value is then a string, the
        column is coerced to the pandera string dtype, nulls kept; an empty
        column counts as all strings. Otherwise the column is returned without
        the coercion, so the values that are not strings reach the dtype check,
        which rejects them.

        Args:
            series (pd.Series): The column to parse.

        Returns:
            pd.Series: The parsed column.
        """
        series = series.map(self._whole_number_to_string, na_action="ignore")
        if series.dropna().map(lambda v: isinstance(v, str)).all():
            series = pandas_engine.Engine.dtype(self.get_pandera_type()).coerce(series)
        return series

    def get_kwargs(self) -> dict[str, Any]:
        """Assemble the kwargs needed for `pa.Column`, with coercion turned off.

        Whole numbers are converted to their integer string form; any other
        value that is not a string is rejected rather than converted.

        Returns:
            dict[str, Any]: The keyword arguments for `pa.Column`.
        """
        kwargs = super().get_kwargs()
        # coercion would turn any value into a string before the dtype check
        # runs, so a value that is not a string could never fail it
        kwargs["coerce"] = False
        kwargs["parsers"] = [pa.Parser(self._parse)]
        return kwargs


class DateTimeFieldConverter(BaseFieldConverter[DateTimeField]):
    def get_pandera_type(self) -> Any:
        return pandas_engine.DateTime(
            tz=UTC,  # type: ignore[call-arg]
            to_datetime_kwargs={"format": self.field.format},
        )

    def get_checks(self) -> list[pa.Check]:
        checks = super().get_checks()
        fmt = self.field.format

        if self.field.constraints.minimum is not None:
            minimum = self.field.constraints.minimum
            checks.append(
                pa.Check(
                    lambda s: s.apply(
                        lambda dt: parse_datetime(dt, fmt)  # type: ignore[operator]
                        >= parse_datetime(minimum, fmt)
                    ),
                    name=f"greater_than_or_equal_to({minimum})",
                )
            )

        if self.field.constraints.maximum is not None:
            maximum = self.field.constraints.maximum
            checks.append(
                pa.Check(
                    lambda s: s.apply(
                        lambda dt: parse_datetime(dt, fmt)  # type: ignore[operator]
                        <= parse_datetime(maximum, fmt)
                    ),
                    name=f"less_than_or_equal_to({maximum})",
                )
            )
        return checks


class ListFieldConverter(BaseFieldConverter[ListField]):
    def get_pandera_type(self) -> Any:
        type_mapping: dict[str, type | str] = {
            "string": list[str],
            "integer": list[int],
            "number": list[float],
            "boolean": list[bool],
        }
        pandera_type = type_mapping.get(self.field.itemType)
        if pandera_type is None:
            raise ValueError(f"Unsupported itemType: {self.field.itemType}")
        return pandera_type

    def get_checks(self) -> list[pa.Check]:
        checks = super().get_checks()
        if self.field.constraints.minLength is not None:
            min_l = self.field.constraints.minLength
            checks.append(
                pa.Check(
                    lambda s: s.apply(lambda lst: len(lst) >= min_l),
                    name=f"list_length_at_least({min_l})",
                )
            )

        if self.field.constraints.maxLength is not None:
            max_l = self.field.constraints.maxLength
            checks.append(
                pa.Check(
                    lambda s: s.apply(lambda lst: len(lst) <= max_l),
                    name=f"list_length_at_most({max_l})",
                )
            )
        return checks


def get_field_converter(field: BaseField) -> BaseFieldConverter:
    """Factory method to get the correct converter for a field.

    Args:
        field (BaseField): The field for which to get the converter.

    Returns:
        BaseFieldConverter: The appropriate converter for the given field.

    Raises:
        NotImplementedError: If the field type is not supported.
    """
    match field:
        case IntegerField() | NumberField():
            return NumericFieldConverter(field)
        case StringField():
            return StringFieldConverter(field)
        case DateTimeField():
            return DateTimeFieldConverter(field)
        case ListField():
            return ListFieldConverter(field)
        case _:  # pragma: no cover
            raise NotImplementedError(
                f"Field type '{type(field).__name__}' not yet supported"
            )
