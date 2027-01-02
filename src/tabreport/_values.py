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
from ._model import Cell, Row, Table

KINDS = ("csv", "parquet", "json")


@dataclass(frozen=True, slots=True)
class Values:
    """The text of every printed cell, and of the labels above it."""

    names: list[str]
    rows: list[list[str]]


def of_tables(tables: Sequence[Table]) -> Values:
    """Of one table, or of its pages. The label of a page becomes a row.

    What only this page has in its labels, such as its number of subjects, stands in
    this row too.
    """
    heads = [
        [_across(row.cells) for row in table.header if row.kind != "section"]
        for table in tables
    ]
    labels = [
        [_shared(texts) for texts in zip(*level, strict=True)]
        for level in zip(*heads, strict=True)
    ]
    rows = []
    for table, head in zip(tables, heads, strict=True):
        own = _own(head, labels)
        sections = [_one(row) for row in table.header if row.kind == "section"]
        if sections and any(own):
            sections[0] = [a or b for a, b in zip(sections[0], own, strict=True)]
        rows += sections
        rows += [_one(row) for row in table.body if row.kind != "blank"]
    return _values(labels, rows)


def _one(row: Row) -> list[str]:
    """The text of each column. That of a wide cell stands in its first one."""
    return [
        text for cell in row.cells for text in (cell.plain, *[""] * (cell.columns - 1))
    ]


def _across(cells: Iterable[Cell]) -> list[str]:
    """The text of a row of the header, once for each column."""
    return [cell.plain for cell in cells for _ in range(cell.columns)]


def _shared(texts: Sequence[str]) -> str:
    """The lines that all the texts have."""
    others = [text.split("\n") for text in texts[1:]]
    first = texts[0].split("\n")
    both = [line for line in first if all(line in lines for lines in others)]
    return "\n".join(both or first)


def _own(head: Sequence[Sequence[str]], labels: Sequence[Sequence[str]]) -> list[str]:
    """For each column, the lines of its labels that not every page has."""
    levels = [
        [
            [line for line in text.split("\n") if line not in label.split("\n")]
            for text, label in zip(texts, names, strict=True)
        ]
        for texts, names in zip(head, labels, strict=True)
    ]
    return [
        " ".join(line for lines in column for line in lines)
        for column in zip(*levels, strict=True)
    ]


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
    names = map(on_one_line, zip(*labels, strict=True))
    return Values(list(unique(names)), [list(map(_line, row)) for row in rows])


def on_one_line(texts: Iterable[str], between: str = " | ") -> str:
    """Several texts as one name."""
    return between.join(text for text in map(_line, texts) if text)


def _line(text: str) -> str:
    """Text on one line, without spaces at its ends. N gets brackets: "Drug (N=96)"."""
    text = re.sub(r"(?<=\S)\s*\n(N\s?=\s?\d+)(?=\n|$)", r" (\1)", text)
    return re.sub(r"\s*\n\s*", " ", text).replace("\u00a0", " ").strip()


def unique(names: Iterable[str]) -> Iterator[str]:
    """The same names, with a number behind one that was there before."""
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
