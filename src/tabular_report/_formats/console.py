"""The table as plain text, for a terminal, a log and ``print()``."""

from __future__ import annotations

import textwrap
from collections.abc import Sequence

from .._model import Cell, Line, Row, Table, Text

WIDEST = 40
"""Longer texts in a cell go on in the next line."""
LONG, SOME = 60, 25
"""A longer table shows this many rows, if ``.view()`` says nothing."""
_SMALL = dict(
    zip(
        "0123456789abcdefghijklmnoprstuvwxyz*+-",
        "⁰¹²³⁴⁵⁶⁷⁸⁹ᵃᵇᶜᵈᵉᶠᵍʰⁱʲᵏˡᵐⁿᵒᵖʳˢᵗᵘᵛʷˣʸᶻ*⁺⁻",
        strict=True,
    )
)


def render(tables: Sequence[Table], rows: int | str | None) -> str:
    """All sections below each other. Titles and notes stand once if they are equal."""
    out: list[str] = []
    for i, table in enumerate(tables):
        if table.strips:
            inside = render(table.every[1:], rows).splitlines()
            width = max(map(len, inside), default=0)
            out += [*_lines(table.titles, width), *inside]
            out += _lines(table.notes, max(width, 70), "left")
            continue
        before = tables[i - 1] if i else None
        after = tables[i + 1] if i + 1 < len(tables) else None
        grid = _grid(table, rows)
        width = max(map(len, grid), default=0)
        if before is None or before.titles != table.titles:
            out += _lines(table.titles, width)
        out += grid
        if after is None or after.notes != table.notes:
            out += _lines(table.notes, max(width, 70), "left")
        out += [""] * (after is not None)
    return "\n".join(line.rstrip() for line in out)


def _lines(lines: Sequence[Line], width: int, align: str = "center") -> list[str]:
    out = []
    for line in lines:
        for part in _plain(line.text).split("\n"):
            for one in textwrap.wrap(part, max(width, WIDEST)) or [""]:
                out.append(_put(one, width, line.look.align or align))
    return out


def _grid(table: Table, rows: int | str | None) -> list[str]:
    # What great_tables has below the table is a row too.
    end = len(table.body) - table.foot
    most = rows or (SOME if end > LONG else end)
    body = table.body[: end if most == "all" else min(end, int(most))]
    names = [r for r in table.header if r.kind in ("section", "title")]
    heads = [r for r in table.header if r.kind not in ("section", "title", "blank")]
    width = _widths([*heads, *body], len(table.widths))
    total = sum(width) + 2 * (len(width) - 1)
    rule = "─" * total
    out = [_put(line, total, "left") for r in names for line in _split(r.cells[0])]
    out.append(rule)
    for row in heads:
        lines = _row(row, width)
        out += lines if any(line.strip() for line in lines) else []
        if row.kind == "spanner":
            out.append(_under(row, width))
    if any(cell.plain for row in heads for cell in row.cells):
        out.append(rule)
    for row in body:
        out += [""] if row.kind == "blank" else _row(row, width)
    out.append(rule)
    if left := end - len(body):
        out.append(f'… and {left} more rows. .view(rows="all") shows all of them.')
    for row in table.body[end:]:
        out += [line for cell in row.cells for line in _split(cell)]
    return out


def _widths(rows: Sequence[Row], count: int) -> list[int]:
    """Room for each column. A text over several columns makes the last one wider."""
    width = [1] * count
    for wide in (False, True):
        for row in rows:
            at = 0
            for cell in row.cells:
                end = at + cell.columns
                # The heading of a group may be longer than the table.
                if (cell.columns > 1) == wide and not (wide and row.kind == "group"):
                    need = max(map(len, _split(cell)))
                    room = sum(width[at:end]) + 2 * (cell.columns - 1)
                    width[end - 1] += max(0, need - room)
                at = end
    return width


def _row(row: Row, width: Sequence[int]) -> list[str]:
    cells, at = [], 0
    for cell in row.cells:
        end = at + cell.columns
        room = sum(width[at:end]) + 2 * (cell.columns - 1)
        cells.append((_split(cell), room, cell.look.align or "left"))
        at = end
    deep = max(len(lines) for lines, _, _ in cells)
    return [
        "  ".join(
            _put(lines[k] if k < len(lines) else "", room, align)
            for lines, room, align in cells
        )
        for k in range(deep)
    ]


def _under(row: Row, width: Sequence[int]) -> str:
    """The line below a heading over several columns."""
    out, at = [], 0
    for cell in row.cells:
        end = at + cell.columns
        room = sum(width[at:end]) + 2 * (cell.columns - 1)
        out.append(("─" if cell.plain.strip() else " ") * room)
        at = end
    return "  ".join(out)


def _split(cell: Cell) -> list[str]:
    before = "  " * cell.indent
    most = WIDEST if cell.columns == 1 else 10**6
    lines = [
        one
        for part in _plain(cell.text).split("\n")
        # Spaces that line up the numbers do not break.
        for one in (textwrap.wrap(part, most) if len(part) > most else [part])
    ]
    return [before + line for line in lines]


def _put(text: str, room: int, align: str) -> str:
    text = text.replace("\u00a0", " ")
    if align == "right":
        return text.rjust(room)
    # The odd space stands on the right, so that aligned numbers stay aligned.
    return text.ljust(room) if align == "left" else _center(text, room)


def _center(text: str, room: int) -> str:
    return (" " * ((room - len(text)) // 2) + text).ljust(room)


def _plain(text: Text) -> str:
    return "".join(
        "[picture]"
        if piece.image
        else "".join(_SMALL.get(x, x) for x in piece.text)
        if piece.script == "super"
        else piece.text
        for piece in text
    )
