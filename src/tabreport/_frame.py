"""Read any data frame."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from copy import copy
from decimal import Decimal
from importlib.util import find_spec
from typing import Any

import narwhals as nw

from . import _dates
from ._conditions import nearest
from ._errors import InputError
from ._text import Markdown, clean

_SAS_ZERO = 16.0**-65
"""pandas reads each 0 of a SAS transport file as this number, about 5e-79. Any other
small number stays: a p-value can be 1e-80."""


class Frame:
    """The columns of a data frame as lists, and the frame they came from."""

    def __init__(self, data: Any) -> None:
        native = getattr(data, "copy", None)
        if type(data).__module__.split(".")[0] == "pandas" and native is not None:
            data = data.copy()
        _check_names(data)
        frame = _zeros(_as_narwhals(data))
        self.native: Any = frame.to_native()
        labels = getattr(data, "attrs", {}).get("labels")
        self.labels: dict[str, str] = {
            name: label
            for name, label in (labels if isinstance(labels, Mapping) else {}).items()
            if isinstance(label, str)
        }
        """The labels that a pandas data frame carries."""
        self.frame = frame
        self.names: tuple[str, ...] = tuple(frame.columns)
        if not self.names:
            raise InputError("The data frame has no columns.")
        self.height = len(frame)
        self.columns: dict[str, list[Any]] = {}
        self.numeric: set[str] = set()
        for name in self.names:
            series = frame[name]
            values = [plain(v) for v in series.to_list()]
            if series.dtype == nw.Float32:
                # Else 0.1 prints with the digits that a double adds.
                values = [None if v is None else float(f"{v:.7g}") for v in values]
            self.columns[name] = values
            found = [v for v in values if v is not None]
            exact = bool(found) and all(isinstance(v, Decimal) for v in found)
            if series.dtype.is_numeric() or exact:
                self.numeric.add(name)

    def joining(self, joined: Mapping[str, Sequence[str]]) -> Frame:
        """With a column for some others together, in the place of the first one."""
        before = {parts[0]: name for name, parts in joined.items()}
        out = copy(self)
        out.names = tuple(
            one for n in self.names for one in (before.get(n), n) if one is not None
        )
        out.columns = self.columns | {name: [""] * self.height for name in joined}
        return out

    def check(self, name: object, where: str) -> str:
        """``name``, if it is a column; else an error that names the nearest."""
        if isinstance(name, str) and name in self.columns:
            return name
        raise InputError(
            f"{where}: there is no column {name!r}. {nearest(name, self.names)}"
        )


def is_frame(data: Any) -> bool:
    """Is it a data frame of any library?"""
    try:
        nw.from_native(data, eager_only=True)
    except nw.exceptions.DuplicateError:
        return True  # It is one, and its names are checked later.
    except TypeError:
        return hasattr(type(data), "__arrow_c_stream__")
    return True


def check_one(data: Any) -> None:
    """Stop at a single column of pandas or Polars."""
    try:
        name = nw.from_native(data, series_only=True).name
    except TypeError:
        return
    raise InputError(
        f"Report(): this is one column. Write df[[{name!r}]] to print it as a table."
    )


def _as_narwhals(data: Any) -> nw.DataFrame[Any]:
    try:
        frame: nw.DataFrame[Any] = nw.from_native(data, eager_only=True)
        return frame
    except TypeError:
        return nw.from_arrow(data, backend=a_library())


def a_library() -> Any:
    """The library for data that came without one."""
    for library in ("pandas", "polars", "pyarrow"):
        if find_spec(library):
            return library
    raise InputError("Report() needs pandas or Polars here. Install one of them.")


def from_rows(rows: Sequence[Mapping[str, Any]]) -> Any:
    """A list of dictionaries, one for each row, as a data frame."""
    names = dict.fromkeys(name for row in rows for name in row)
    for name in names:
        if not isinstance(name, str):
            raise InputError(
                f"The column name {name!r} is not text. Write it in quotes in each "
                f"row: {{{str(name)!r}: ...}}."
            )
    columns = {name: [row.get(name) for row in rows] for name in names}
    return nw.from_dict(columns, backend=a_library()).to_native()


def _check_names(data: Any) -> None:
    """What pandas allows and a table cannot show."""
    if type(data).__module__.split(".")[0] != "pandas" or not hasattr(data, "columns"):
        return
    columns = data.columns
    if columns.nlevels > 1:
        raise InputError(
            "The data frame has several levels of column names. Give every column "
            "one name: df.columns = ['_'.join(c) for c in df.columns]."
        )
    for name in columns:
        if not isinstance(name, str):
            raise InputError(
                f"The column name {name!r} is not text. Use "
                f"df.columns = df.columns.astype(str)."
            )
    if not columns.is_unique:
        twice = columns[columns.duplicated()][0]
        raise InputError(f"The data frame has two columns with the name {twice!r}.")
    index = data.index
    # Row numbers are fine, also with gaps after a filter or a sort.
    if index.nlevels > 1 or index.name is not None or index.dtype.kind not in "iu":
        raise InputError(
            "The index of the data frame holds values that would not be printed. "
            "Use df.reset_index() to print them, or "
            "df.reset_index(drop=True) to leave them out."
        )


def _zeros(frame: nw.DataFrame[Any]) -> nw.DataFrame[Any]:
    """The data that conditions see, with the zeros of a SAS file as 0."""
    small = [
        name
        for name in frame.columns
        if (values := frame[name]).dtype.is_float()
        and (values.abs() == _SAS_ZERO).any()
    ]
    if not small:
        return frame
    return frame.with_columns(
        nw.when(nw.col(name).abs() == _SAS_ZERO)
        .then(0.0)
        .otherwise(nw.col(name))
        .alias(name)
        for name in small
    )


def plain(value: Any) -> Any:
    """A missing value of any library as ``None``, and a zero of a SAS file as 0."""
    if value is None or type(value).__name__ in ("NAType", "NaTType"):
        return None
    if isinstance(value, float):
        if math.isnan(value):
            return None
        if abs(value) == _SAS_ZERO:
            return 0.0
    return value


def as_texts(
    values: Sequence[Any], name: str, dates: Sequence[_dates.Format] = ()
) -> list[str]:
    """The text of every value of a column. A missing one is empty."""
    return [as_text(_dates.as_said(v, dates), name) for v in _dates.days(values)]


def _without_exponent(text: str) -> str:
    """0.00001 and not 1e-05. Only a number with very many zeros keeps it."""
    most = 21
    number = Decimal(text) if "e" in text else None
    if number is None or not number.is_finite() or abs(number.adjusted()) > most:
        return text
    return format(number, "f")


def as_text(value: Any, name: str) -> str:
    """A value as text. Numbers have up to 15 digits, as in R."""
    if value is None:
        return ""
    if isinstance(value, float):
        if value.is_integer() and abs(value) <= 2**53:
            return str(int(value))
        return _without_exponent(f"{value:.15g}")
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, str):
        done = clean(value, f"column {name!r}")
        return Markdown(done) if isinstance(value, Markdown) else done
    return str(value)
