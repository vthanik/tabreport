"""The headings a row stands under, and how they are printed on the next page."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from ._formats import joined
from ._model import Look, Piece, Row, Text
from ._settings import Settings
from ._text import pieces


def words(says: Settings) -> Text:
    """What stands after a heading that is printed again."""
    return pieces(says.continued, "texts()") if says.continued else ()


def parents(
    depths: Sequence[float | None], starts: Sequence[bool]
) -> list[tuple[int, ...]]:
    """For each row, the rows above it that it belongs to, from the outside in.

    These are the nearest rows above with a smaller indent. ``starts`` are the rows
    that belong to nothing above them. A row without a depth is never a heading.
    """
    out: list[tuple[int, ...]] = []
    open_: list[tuple[float, int]] = []
    for i, (depth, start) in enumerate(zip(depths, starts, strict=True)):
        if start:
            open_ = []
        if depth is not None:
            open_ = [one for one in open_ if one[0] < depth - 0.01]
        out.append(tuple(k for _, k in open_))
        if depth is not None:
            open_.append((depth, i))
    return out


def blanks(text: str) -> int:
    """The spaces that a text starts with."""
    return len(text) - len(text.lstrip(" \u00a0\u2002\u2003\u2007"))


def continued(row: Row, more: Text, at: int = 0) -> Row:
    """A heading as it is printed again: with ``more``, and without its numbers.

    The text may run over the columns of the numbers, unless one looks different.
    ``at`` is the cell of the heading. Names of sections can stand before it.
    """
    before, first, others = row.cells[:at], row.cells[at], [*row.cells[at + 1 :]]
    text = joined((*first.text, Piece(" "), *more)) if more else first.text
    first = replace(first, text=text, rows=1)
    others = [replace(cell, text=(), rows=1) for cell in others]
    if len({_around(cell.look) for cell in (first, *others)}) == 1:
        first = replace(first, columns=sum(c.columns for c in (first, *others)))
        others = []
    return replace(row, cells=(*before, first, *others), keep=True, under=())


def _around(look: Look) -> tuple[object, ...]:
    """What a cell without text shows. A line at a side is never the same."""
    side = object() if look.border_left or look.border_right else None
    return (look.background, look.border_top, look.border_bottom, side)
