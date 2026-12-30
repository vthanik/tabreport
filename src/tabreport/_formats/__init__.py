"""One writer for each file format. Each gets the finished table and no more."""

from __future__ import annotations

from dataclasses import replace

from .._model import (
    Align,
    Border,
    Cell,
    Line,
    Look,
    Piece,
    Row,
    Table,
    Text,
    VAlign,
)


def row_height(size: float) -> float:
    """Least height of a row in points, as in R."""
    return size * 1.2 + 1


def tail(look: Look) -> int:
    """How much of the space below the text belongs to its paragraph, in twips.

    Word draws a line only down to the bottom of its box, rounded to whole pixels,
    and not into the space of the cell: letters such as "g" lose their lowest pixels.
    1 pt in the paragraph keeps them whole. The cell gives it up, so the row stays
    as high.
    """
    return 0 if look.rotate else min(20, round((look.pad_bottom or 0) * 20))


def least(row: Row) -> int:
    """The least height of a row as Word wants it, in twips: without the padding."""
    if row.height is None or row.kind == "figure":
        return round((row.height or 0) * 20)
    looks = [cell.look for cell in row.cells]
    top = max(round((look.pad_top or 0) * 20) for look in looks)
    low = max(round((look.pad_bottom or 0) * 20) - tail(look) for look in looks)
    return max(0, round(row.height * 20) - top - low)


def even(row: Row) -> Row:
    """The row as Word draws it.

    The most space above and below the text of a cell counts for the whole row.
    """
    looks = [cell.look for cell in row.cells if cell.rows == 1]
    if len({(look.pad_top or 0, look.pad_bottom or 0) for look in looks}) < 2:
        return row
    top = max(look.pad_top or 0 for look in looks)
    low = max((look.pad_bottom or 0) - tail(look) / 20 for look in looks)
    cells = (
        replace(
            cell,
            look=replace(cell.look, pad_top=top, pad_bottom=low + tail(cell.look) / 20),
        )
        for cell in row.cells
    )
    return replace(row, cells=tuple(cells))


def turned(look: Look) -> Look:
    """The same place in a cell with turned text, whose lines run up or down.

    There ``align`` is a place along the text, and ``valign`` one across it.
    """
    if look.rotate is None:
        return look
    up = look.rotate == 90
    first: Align = "left" if up else "right"
    last: Align = "right" if up else "left"
    top: VAlign = "top" if up else "bottom"
    low: VAlign = "bottom" if up else "top"
    along: Align = {"top": last, "middle": "center", "bottom": first}[
        look.valign or "top"
    ]
    across: VAlign = {"left": top, "center": "middle", "right": low}[
        look.align or "left"
    ]
    return replace(look, align=along, valign=across)


def above(table: Table, continued: bool = False) -> list[Line | Row]:
    """Everything over the column headers. An empty line has no text.

    With ``continued``, the first title says that the table goes on.
    """
    blank = Line(())
    gaps = table.gaps
    titles = list(table.titles)
    if continued and table.panel and table.continuation:
        more = Piece(table.continuation)
        if titles:
            text = (*titles[0].text, Piece(" "), more)
            titles[0] = replace(titles[0], text=joined(text))
        else:
            titles = [Line((more,), Look(bold=True, align="center"))]
    out: list[Line | Row] = []
    if titles:
        out = [*[blank] * gaps.title_above, *titles, *[blank] * gaps.title_below]
    for row in table.header:
        if row.kind == "section":
            out += [*[blank] * gaps.section_above, row, *[blank] * gaps.section_below]
    return out


def joined(text: Text) -> Text:
    """Neighbours with the same look as one piece."""
    out: list[Piece] = []
    for piece in text:
        if out and replace(out[-1], text="") == replace(piece, text=""):
            piece = replace(piece, text=out.pop().text + piece.text)
        out.append(piece)
    return tuple(out)


def inset(row: Row) -> bool:
    """Is the line below each heading only as wide as the room for its text?

    Else the lines below two headings side by side would look like one. A line
    between the columns would not meet a shorter one, so then they are full.
    """
    lines = any(c.look.border_left or c.look.border_right for c in row.cells)
    return row.kind == "spanner" and not lines


def under(row: Row, cell: Cell) -> tuple[Border | None, int, Cell]:
    """The line below a heading in Word and RTF, its distance in twips, and the cell.

    There the line of a cell always runs into the next cell. That of a paragraph is
    as wide as the room for the text. The cell gives up its line and the space above.
    """
    look = cell.look
    line = look.border_bottom
    if not line or not inset(row) or cell.rows != 1 or look.rotate:
        return None, 0, cell
    space = min(31, round(look.pad_bottom or 0))
    look = replace(
        look,
        border_bottom=None,
        pad_bottom=max(0, (look.pad_bottom or 0) - space),
        valign="bottom",
    )
    return line, space * 20, replace(cell, look=look)
