"""One writer for each file format. Each gets the finished table and no more."""

from __future__ import annotations

from dataclasses import replace

from .._model import Line, Look, Piece, Row, Table, Text


def row_height(size: float) -> float:
    """Least height of a row in points, as in R."""
    return size * 1.2 + 1


def above(table: Table, continued: bool = False) -> list[Line | Row]:
    """Everything over the column headers. An empty line has no text.

    With ``continued``, the first title says that the table goes on.
    """
    blank = Line(())
    titles = list(table.titles)
    if continued and table.panel and table.continuation:
        more = Piece(table.continuation)
        if titles:
            text = (*titles[0].text, Piece(" "), more)
            titles[0] = replace(titles[0], text=joined(text))
        else:
            titles = [Line((more,), Look(bold=True, align="center"))]
    out: list[Line | Row] = [blank, *titles, blank] if titles else []
    for row in table.header:
        if row.kind == "section":
            out += [blank, row, blank]
    return out


def joined(text: Text) -> Text:
    """Neighbours with the same look as one piece."""
    out: list[Piece] = []
    for piece in text:
        if out and replace(out[-1], text="") == replace(piece, text=""):
            piece = replace(piece, text=out.pop().text + piece.text)
        out.append(piece)
    return tuple(out)
