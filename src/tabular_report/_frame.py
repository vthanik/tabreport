"""Read any data frame, and work out conditions on it."""

from __future__ import annotations

import datetime as dt
import math
from collections.abc import Callable, Iterable, Mapping, Sequence
from difflib import get_close_matches
from typing import Any

import narwhals as nw

from ._errors import InputError, warn
from ._text import clean, markdown

Mask = tuple[bool, ...]

_SAS_ZERO = 1e-70
"""pandas reads a 0 in a SAS transport file as about 5e-79. So a number nearer to 0
than this is 0."""


class Frame:
    """The columns of a data frame as lists, and the frame they came from."""

    def __init__(self, data: Any) -> None:
        native = getattr(data, "copy", None)
        if type(data).__module__.split(".")[0] == "pandas" and native is not None:
            data = data.copy()
        _check_names(data)
        try:
            frame = nw.from_native(data, eager_only=True)
        except TypeError:
            raise InputError(
                f"Report() needs a data frame (pandas, Polars, ...) or a "
                f"great_tables table, not {type(data).__name__!r}. For a plot, use "
                "tr.figure()."
            ) from None
        frame = _zeros(frame)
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
            values = [_plain(v) for v in series.to_list()]
            if series.dtype == nw.Float32:
                # Else 0.1 prints with the digits that a double adds.
                values = [None if v is None else float(f"{v:.7g}") for v in values]
            self.columns[name] = values
            if series.dtype.is_numeric():
                self.numeric.add(name)

    def check(self, name: object, where: str) -> str:
        """``name``, if it is a column; else an error that names the nearest."""
        if isinstance(name, str) and name in self.columns:
            return name
        near = get_close_matches(str(name), self.names, 1, 0.5)
        hint = (
            f"Did you mean {near[0]!r}?"
            if near
            else f"The columns are: {', '.join(map(repr, self.names))}."
        )
        raise InputError(f"{where}: there is no column {name!r}. {hint}")

    def rows(self, condition: Any) -> Mask:
        """The rows that ``rows=`` picks."""
        if isinstance(condition, Mapping):
            picked = [True] * self.height
            for name, wanted in condition.items():
                values = self.columns[self.check(name, "rows=")]
                many = isinstance(wanted, Iterable) and not isinstance(wanted, str)
                options = list(wanted) if many else [wanted]
                picked = [
                    p and any(v is not None and v == w for w in options)
                    for p, v in zip(picked, values, strict=True)
                ]
            mask = tuple(picked)
        else:
            found = self._evaluate(condition, "rows=")
            if len(found) != 1:
                raise InputError(
                    "rows= needs one condition for each row, not several columns. "
                    "To mark cells by their own values, use cells=."
                )
            mask = next(iter(found.values()))
        if not any(mask) and self.height:
            warn("rows= matches no row, so this style changes nothing.")
        return mask

    def cells(self, condition: Any) -> dict[str, Mask]:
        """For each column that ``cells=`` speaks about, the cells it picks."""
        if isinstance(condition, Mapping):
            raise InputError(
                "cells= takes a condition, not a dictionary. "
                "To pick rows by their values, use rows=."
            )
        parts = condition if isinstance(condition, list | tuple) else [condition]
        out: dict[str, Mask] = {}
        for part in parts:
            for name, mask in self._evaluate(part, "cells=").items():
                self.check(name, "cells=")
                old = out.get(name)
                out[name] = (
                    tuple(a or b for a, b in zip(old, mask, strict=True))
                    if old
                    else mask
                )
        return out

    def _evaluate(self, condition: Any, where: str) -> dict[str, Mask]:
        """Work a condition out on the data of the report."""
        library = type(condition).__module__.split(".")[0]
        own = nw.get_native_namespace(self.frame).__name__
        kind = type(condition).__name__
        try:
            if isinstance(condition, nw.Expr):
                result: Any = self.frame.select(condition).to_native()
            elif library == "polars" and kind in ("Expr", "Selector"):
                if own != "polars":
                    raise InputError(
                        f"{where}: this is a Polars condition, but the data is a "
                        f"{own} data frame. Use a function: "
                        f"{where}lambda df: df[...] > 10."
                    )
                result = self.native.select(condition)
            elif library == "pandas" and kind == "Expression":
                if own != "pandas" or where == "cells=":
                    raise InputError(
                        f"{where} cannot use pd.col() here. "
                        f"Use a function: {where}lambda df: df[...] > 10."
                    )
                result = self.native.assign(__condition=condition)["__condition"]
            elif callable(condition):
                result = condition(self.native)
            else:
                raise InputError(
                    f"{where} got a {kind}. If it was worked out before, give the "
                    f"condition itself, so that it is worked out on this table: "
                    f"{where}lambda df: df[...] > 10, or a Polars condition."
                )
        except InputError:
            raise
        except Exception as error:
            raise InputError(f"{where} failed: {error}") from error
        return self._masks(result, where)

    def _masks(self, result: Any, where: str) -> dict[str, Mask]:
        try:
            table = nw.from_native(result, eager_only=True, allow_series=True)
        except TypeError:
            table = None
        columns: dict[str, list[Any]]
        if isinstance(table, nw.DataFrame):
            columns = {n: table[n].to_list() for n in table.columns}
        elif isinstance(table, nw.Series) or hasattr(result, "__len__"):
            if where == "cells=":
                raise InputError(
                    "cells= needs a data frame of true and false, with the names of "
                    "the columns to mark: cells=lambda df: df[['a', 'b']] < 0."
                )
            values = table.to_list() if isinstance(table, nw.Series) else list(result)
            columns = {"": values}
        else:
            raise InputError(f"{where} gave a single {type(result).__name__}.")
        out = {}
        for name, raw in columns.items():
            if len(raw) != self.height:
                raise InputError(
                    f"{where} gave {len(raw)} values for {self.height} rows."
                )
            values = [_plain(v) for v in raw]
            if not all(v is None or _is_bool(v) for v in values):
                raise InputError(f"{where} must give true or false for each row.")
            out[name] = tuple(bool(v) for v in values)
        return out


def _is_bool(value: object) -> bool:
    return isinstance(value, bool) or type(value).__name__ in ("bool_", "bool")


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
        if frame[name].dtype.is_float()
        and any(v and _plain(v) == 0 for v in frame[name].to_list())
    ]
    if not small:
        return frame
    return frame.with_columns(
        nw.when(nw.col(name).abs() < _SAS_ZERO)
        .then(0.0)
        .otherwise(nw.col(name))
        .alias(name)
        for name in small
    )


def _plain(value: Any) -> Any:
    """A missing value of any library as ``None``, and a zero of a SAS file as 0."""
    if value is None or type(value).__name__ in ("NAType", "NaTType"):
        return None
    if isinstance(value, float):
        if math.isnan(value):
            return None
        if 0 < abs(value) < _SAS_ZERO:
            return 0.0
    return value


def as_texts(
    values: Sequence[Any],
    name: str,
    spec: str | Callable[[Any], Any] | None,
    missing: str,
) -> list[str]:
    """The text of every value of a column."""
    if spec is None:
        midnight = all(
            isinstance(v, dt.datetime) and v.time() == dt.time() and v.tzinfo is None
            for v in values
            if v is not None
        )
        return [
            missing if v is None else as_text(v.date() if midnight else v, name)
            for v in values
        ]
    out = []
    for value in values:
        if value is None:
            out.append(missing)
            continue
        try:
            made = spec(value) if callable(spec) else format(value, spec)
        except Exception as error:
            raise InputError(
                f"format= failed for column {name!r} on the value {value!r}: {error}"
            ) from error
        out.append(as_text(made, name))
    return out


def as_text(value: Any, name: str) -> str:
    """A value as text. Numbers have up to 15 digits, as in R."""
    if value is None:
        return ""
    if isinstance(value, float):
        if value.is_integer() and abs(value) <= 2**53:
            return str(int(value))
        return f"{value:.15g}"
    if isinstance(value, str):
        done = clean(value, f"column {name!r}")
        return markdown(done) if isinstance(value, markdown) else done
    return str(value)
