"""One writer for each file format. Each gets the finished table and no more."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from .._model import (
    Align,
    Border,
    Cell,
    Field,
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
    # A page without data is full. Word must not start another one for a hair.
    spare = 240 if row.kind == "nothing" else 0
    return max(0, round(row.height * 20) - top - low - spare)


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

    With ``continued``, the label of the page says that the table goes on.
    """
    blank = Line(())
    gaps = table.gaps
    out: list[Line | Row] = []
    if table.titles:
        out = [
            *[blank] * gaps.title_above,
            *table.titles,
            *[blank] * gaps.title_below,
        ]
    for row in table.header:
        if row.kind == "section":
            if continued and table.continued:
                (cell,) = row.cells
                text = joined((*cell.text, Piece(" " + table.continued)))
                row = replace(row, cells=(replace(cell, text=text),))
            out += [*[blank] * table.label_above, row, *[blank] * gaps.section_below]
    return out


OWN: tuple[Field, ...] = ("table_page", "table_pages")


def reports(tables: Sequence[Table]) -> list[list[Table]]:
    """The tables of each report: one for each value of ``pages=``, and so on."""
    out: list[list[Table]] = []
    for table in tables:
        if out and table.goes_on:
            out[-1].append(table)
        else:
            out.append([table])
    return out


def fields(table: Table) -> set[Field]:
    """The numbers in its page header and footer."""
    bands = (*table.page_header, *table.page_footer)
    texts = [text for band in bands for _, text in band.slots]
    return {piece.field for text in texts for piece in text if piece.field}


def field_code(field: Field, mark: str, alone: bool) -> str:
    """What Word calculates. A field inside it stands in brackets.

    ``mark`` is the bookmark at the start of the report. The numbers of the pages do not
    begin again, because a list of tables needs them. ``alone``: it is one section.
    """
    if field == "table_pages" and not alone:
        return f"= {{PAGEREF {mark}_end}} - {{PAGEREF {mark}}} + 1"
    return {
        "page": "PAGE",
        "pages": "NUMPAGES",
        "table_page": f"= {{PAGE}} - {{PAGEREF {mark}}} + 1",
        "table_pages": "SECTIONPAGES",
    }[field]


def entries(tables: Sequence[Table]) -> dict[int, tuple[str, str]]:
    """What a list of tables says about each table, by its ``id``.

    With the letter of the list in Word: T for tables and F for figures. Pages of one
    report with the same title are one entry. If a page with several parts has no title,
    its parts have.
    """
    out: dict[int, tuple[str, str]] = {}
    before: set[str] = set()
    for table in tables:
        some = [table] if table.entry else table.every[1:]
        if not table.goes_on:
            before = set()
        for one in some:
            if one.entry and one.entry not in before:
                drawn = any(r.kind == "figure" for t in one.every for r in t.body)
                out[id(one)] = "F" if drawn else "T", one.entry
        before = {one.entry for one in some}
    return out


def title_row(table: Table, line: Line | Row) -> tuple[Row, tuple[float, float]]:
    """A line of ``above`` as a row with one cell, and where that begins and ends.

    In points from the left edge of the table, because it can be wider than that.
    """
    one = line.cells[0] if isinstance(line, Row) else line
    start, end = (at - table.start for at in table.title_room(one.look))
    return Row((Cell(one.text, one.look),)), (start / 20, end / 20)


def beyond(table: Table, line: Line | Row) -> tuple[int, int] | None:
    """Where a line of ``above`` begins and ends, if it is wider than the table.

    In 1/20 pt from the left margin.
    """
    look = line.cells[0].look if isinstance(line, Row) else line.look
    room = table.title_room(look)
    return None if room == (table.start, table.start + table.edges[-1]) else room


def joined(text: Text) -> Text:
    """Neighbours with the same look as one piece."""
    out: list[Piece] = []
    for piece in text:
        if out and replace(out[-1], text="") == replace(piece, text=""):
            piece = replace(piece, text=out.pop().text + piece.text)
        out.append(piece)
    return tuple(out)


def inset(row: Row) -> bool:
    """Is the line below each label only as wide as the room for its text?

    Else the lines below two labels side by side would look like one. A line
    between the columns would not meet a shorter one, so then they are full.
    """
    lines = any(c.look.border_left or c.look.border_right for c in row.cells)
    return row.kind == "spanner" and not lines


def under(row: Row, cell: Cell) -> tuple[Border | None, int, Cell]:
    """The line below a label in Word and RTF, its distance in twips, and the cell.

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
