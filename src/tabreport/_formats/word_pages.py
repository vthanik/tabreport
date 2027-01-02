"""End the pages of a table for Word, where a new page repeats what stands once.

Word ends a page by itself and repeats the titles and the column headers. It does not
repeat the label of a section, nor a value that stands in the first row of its group
only. So a table with such rows becomes one table for each page. We end a page a little
before Word does: if Word did it first, a page with two or three rows would follow.
"""

from __future__ import annotations

from collections.abc import Sequence
from contextlib import suppress
from dataclasses import replace
from itertools import dropwhile
from typing import TYPE_CHECKING

from .._errors import ReportError
from .._measure import basic
from .._model import Row, Table

if TYPE_CHECKING:
    from .pdf_layout import Band, Layout, Word


def parts(table: Table, heads: bool, feet: bool) -> list[Table]:
    """The table of each page, or the whole table if Word can end its pages.

    ``heads`` and ``feet``: does any table of the file have a page header, or a footer?
    """
    if not any(row.under or row.first for row in table.body):
        return [table]
    from .pdf_layout import Word

    made = _laid_out(table, Word(heads, feet))
    if made is None or len(made.pages) < 2:
        return [table]
    if len(made.pages) == 2:
        drawn = _laid_out(table)
        if drawn and len(drawn.pages) == 1:  # It fits on one page.
            return [table]
    pages = _joined(made.pages)
    if any(cell.rows == 0 for page in pages for cell in page[0].cells):
        return [table]  # A page begins in the middle of a cell.
    notes = {id(row) for row in table.body[len(table.body) - table.foot :]}
    return [
        replace(
            table,
            body=page,
            foot=sum(id(row) in notes for row in page),
            panel=table.panel or min(i, 1),
        )
        for i, page in enumerate(pages)
    ]


def _laid_out(table: Table, file: Word | None = None) -> Layout | None:
    """None if it has no room on the page, or nobody knows how large its font is."""
    # Loaded here, because most tables need neither this nor ReportLab.
    from .pdf_fonts import measuring
    from .pdf_layout import lay_out

    page = table.page
    with measuring():
        for font in dict.fromkeys((page.font, basic(page.font))):
            with suppress(ReportError):
                return lay_out(replace(table, page=replace(page, font=font)), file)
    return None


def _joined(pages: Sequence[Sequence[Band]]) -> list[tuple[Row, ...]]:
    """The rows of each page. Word itself divides a row that is longer than a page."""
    out: list[list[Row]] = []
    ends: list[Band] = []
    long: set[int] = set()
    for page in pages:
        rows = [band.row for band in page if band.row]
        last = out[-1][-1] if out else None
        at = next((i for i, row in enumerate(rows) if row is last), None)
        if at is None:
            out.append(rows)
            ends.append(page[-1])
        else:
            # The rows after it get a page of their own, with the labels on top.
            long.add(id(last))
            after = [*dropwhile(lambda row: row.kind == "blank", rows[at + 1 :])]
            if after:
                out.append([*rows[:at], after[0].first or after[0], *after[1:]])
                ends.append(page[-1])
    for some in out:
        for i, row in enumerate(some):
            if id(row) in long:
                some[i] = replace(row, divided=True, keep=False)
    for some, end in zip(out[:-1], ends, strict=False):
        some[-1] = _last(some[-1], end)
    return [tuple(some) for some in out]


def _last(row: Row, band: Band) -> Row:
    """The last row of a page, with the line below it. No row follows to stay with."""
    cells = (
        replace(cell, look=replace(cell.look, border_bottom=box.look.border_bottom))
        for cell, box in zip(row.cells, band.boxes, strict=True)
    )
    return replace(row, cells=tuple(cells), keep=False)
