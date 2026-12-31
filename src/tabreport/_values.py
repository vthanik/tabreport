"""The printed values of a table as a data frame, and files of it."""

from __future__ import annotations

import io
import json
import re
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from typing import Any

import narwhals as nw

from ._errors import InputError
from ._frame import as_text, plain
from ._html_table import HtmlCell, HtmlTable
from ._model import Cell, Table

KINDS = ("csv", "parquet", "json")


@dataclass(frozen=True, slots=True)
class Values:
    """The text of every printed cell, and of the labels above it."""

    names: list[str]
    rows: list[list[str]]


def of_tables(tables: Sequence[Table]) -> Values:
    """Of one table, or of its sections. The line of a section becomes a row."""
    heads, rows = [], []
    for table in tables:
        above = [row for row in table.header if row.kind != "section"]
        heads.append([_across(row.cells) for row in above])
        sections = [row for row in table.header if row.kind == "section"]
        for row in (*sections, *table.body):
            if row.kind != "blank":
                rows.append(
                    [
                        text
                        for cell in row.cells
                        for text in (cell.plain, *[""] * (cell.columns - 1))
                    ]
                )
    # The number of subjects can be another one in each section.
    labels = [
        [_shared(texts) for texts in zip(*level, strict=True)]
        for level in zip(*heads, strict=True)
    ]
    return _values(labels, rows)


def _across(cells: Iterable[Cell]) -> list[str]:
    """The text of a row of the header, once for each column."""
    return [cell.plain for cell in cells for _ in range(cell.columns)]


def _shared(texts: Sequence[str]) -> str:
    """The lines that all the texts have."""
    others = [text.split("\n") for text in texts[1:]]
    first = texts[0].split("\n")
    both = [line for line in first if all(line in lines for lines in others)]
    return "\n".join(both or first)


def of_html(table: HtmlTable) -> Values:
    """Of a ``great_tables`` table, without its titles, notes and marks of notes."""
    labels, rows = [], []
    for row in table.rows:
        texts = [""] * table.count
        for cell in row.cells:
            wide = cell.columns if row.part == "thead" else 1
            for column in range(cell.column, cell.column + wide):
                texts[column] = _text(cell)
        if row.part == "tbody":
            rows.append(texts)
        elif row.part == "thead" and "gt_heading" not in row.classes:
            labels.append(texts)
    return _values(labels, rows)


def _text(cell: HtmlCell) -> str:
    # A space as wide as a digit is only there to line numbers up.
    text = "".join(run.text for run in cell.runs if not run.mark)
    return text.replace("\u2007", "")


def _values(labels: Sequence[Sequence[str]], rows: Iterable[Sequence[str]]) -> Values:
    names = [
        " | ".join(text for text in map(_line, column) if text)
        for column in zip(*labels, strict=True)
    ]
    return Values(list(_unique(names)), [list(map(_line, row)) for row in rows])


def _line(text: str) -> str:
    """Text on one line, without spaces at its ends."""
    return re.sub(r"\s*\n\s*", " ", text).replace("\u00a0", " ").strip()


def _unique(names: Iterable[str]) -> Iterator[str]:
    used: set[str] = set()
    for name in names:
        new, count = name, 1
        while new in used:
            count += 1
            new = f"{name} ({count})"
        used.add(new)
        yield new


def as_frame(values: Values, library: Any) -> Any:
    """A data frame of this library, such as pandas or Polars, with only text."""
    columns = {
        name: [row[i] for row in values.rows] for i, name in enumerate(values.names)
    }
    schema = dict.fromkeys(values.names, nw.String())
    return nw.from_dict(columns, schema, backend=library).to_native()


# ---- files ------------------------------------------------------------------


def written(frame: Any, kind: str) -> bytes:
    """A data frame as the content of a file."""
    try:
        data = nw.from_native(frame, eager_only=True)
    except TypeError:
        raise InputError(
            "The frame of this figure is not a data frame, but "
            f"{type(frame).__name__!r}."
        ) from None
    if kind == "parquet":
        return _parquet(data)
    columns = [[plain(v) for v in data[name].to_list()] for name in data.columns]
    rows = list(zip(*columns, strict=True))
    if kind == "json":
        records = [dict(zip(data.columns, row, strict=True)) for row in rows]
        text = json.dumps(records, ensure_ascii=False, indent=1, default=str)
        return (text + "\n").encode()
    lines = (",".join(map(_quoted, row)) for row in (data.columns, *rows))
    # Excel needs the mark at the start to read signs such as "≥" right.
    return "".join(f"{line}\n" for line in lines).encode("utf-8-sig")


def _quoted(value: Any) -> str:
    """Text stands in quotes, so that 001 is text for a program that reads it."""
    if value is None:
        return ""
    if isinstance(value, int | float) and not isinstance(value, bool):
        return as_text(value, "")
    return '"' + str(value).replace('"', '""') + '"'


def _parquet(data: nw.DataFrame[Any]) -> bytes:
    out = io.BytesIO()
    try:
        data.write_parquet(out)
    except ImportError as error:
        raise InputError(
            "To write a parquet file, this data frame needs pyarrow: "
            "pip install pyarrow. A .csv or .json file needs nothing."
        ) from error
    return out.getvalue()
