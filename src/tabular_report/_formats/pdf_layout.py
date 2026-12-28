"""Decide what stands on which page of a PDF, and where each line breaks."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, replace

from .._errors import InputError
from .._measure import em
from .._model import Cell, Line, Look, Piece, Row, Script, Table, Text
from .._text import merge
from . import above, row_height
from .pdf_fonts import Face, face

_SLACK = 0.06
"""Points a text may be too wide: column edges are rounded to 1/20 pt."""
_PAD = 0.5
"""Space above and below the text of a body row, as in R."""


@dataclass(frozen=True, slots=True)
class Span:
    """Text in one font."""

    text: str
    face: Face
    size: float
    look: Look
    script: Script | None
    link: str | None
    width: float
    """Width in the font of the PDF."""
    measure: float
    """Width as the columns were measured."""


@dataclass(frozen=True, slots=True)
class TextLine:
    spans: tuple[Span, ...]
    above: float
    height: float

    @property
    def width(self) -> float:
        return sum(s.width for s in self.spans)


@dataclass(frozen=True, slots=True)
class Box:
    """A cell with its lines. ``left`` and ``right`` are in points."""

    look: Look
    left: float
    right: float
    text_left: float
    text_right: float
    pad_top: float
    pad_bottom: float
    lines: tuple[TextLine, ...]
    rows: int = 1
    """How many rows it covers. 0 if it comes down from an upper row."""

    @property
    def text_height(self) -> float:
        return sum(line.height for line in self.lines)

    @property
    def height(self) -> float:
        return self.pad_top + self.text_height + self.pad_bottom


@dataclass(frozen=True, slots=True)
class Band:
    """A row with its height."""

    boxes: tuple[Box, ...]
    height: float
    blank: bool = False
    keep: bool = False
    trim: float = 0.0
    """Points the rule below is shorter at both ends of each box."""


@dataclass(frozen=True, slots=True)
class Layout:
    head: tuple[Band, ...]
    """Titles and column headers of the first page."""
    head_later: tuple[Band, ...]
    """The same for the other pages, with the words that say it goes on."""
    pages: tuple[tuple[Band, ...], ...]
    notes: tuple[Band, ...]
    """Stand at the bottom of every page."""


def lay_out(table: Table) -> Layout:
    page = table.page
    least = row_height(page.font_size)
    edges = [0.0, *(edge / 20 for edge in table.edges)]
    lines = above(table)
    if table.continuation and not lines:
        lines = [Line(())]

    def head(goes_on: bool) -> tuple[Band, ...]:
        rows = list(lines)
        if goes_on and table.continuation:
            look = Look(italic=True, align="left")
            rows[-1] = Line((Piece(table.continuation),), look)
        done = [
            row
            if isinstance(row, Row)
            else Row((Cell(row.text, row.look, len(table.widths)),))
            for row in rows
        ]
        done += [row for row in table.header if row.kind != "section"]
        return tuple(_spans([_band(row, edges, table, least) for row in done]))

    first, later = head(table.panel > 0), head(True)
    body = _spans([_band(row, edges, table, least) for row in table.body])
    top, right, bottom, left = (m / 20 for m in page.margin_twips)
    width, height = (t / 20 for t in page.twips)
    wide = [0.0, width - left - right]
    notes = tuple(_note(line, wide, table) for line in table.notes)
    room = height - top - bottom - sum(b.height for b in (*later, *notes))
    return Layout(first, later, tuple(_pages(body, room)), notes)


def _note(line: Line, edges: Sequence[float], table: Table) -> Band:
    look = replace(line.look, pad_top=0.0, pad_bottom=0.0, pad_left=0.0, pad_right=0.0)
    return _band(Row((Cell(line.text, look),)), edges, table, 0.0)


def _band(row: Row, edges: Sequence[float], table: Table, least: float) -> Band:
    boxes = []
    at = 0
    for cell in row.cells:
        look, side = cell.look, table.page.pad_side
        left, right = edges[at], edges[at + cell.columns]
        at += cell.columns
        text_left = left + (side if look.pad_left is None else look.pad_left)
        text_left += cell.indent * table.indent
        text_right = right - (side if look.pad_right is None else look.pad_right)
        boxes.append(
            Box(
                look=look,
                left=left,
                right=right,
                text_left=text_left,
                text_right=text_right,
                pad_top=_PAD if look.pad_top is None else look.pad_top,
                pad_bottom=_PAD if look.pad_bottom is None else look.pad_bottom,
                lines=break_lines(cell.text, look, table, text_right - text_left),
                rows=cell.rows,
            )
        )
    height = max(least, *(box.height for box in boxes if box.rows == 1), 0.0)
    trim = table.page.pad_side if row.kind == "spanner" else 0.0
    return Band(tuple(boxes), height, row.kind == "blank", row.keep, trim)


def _spans(bands: list[Band]) -> list[Band]:
    """Make room for cells that cover several rows, and keep those rows together."""
    for i, band in enumerate(bands):
        for box in band.boxes:
            if box.rows < 2:
                continue
            last = i + box.rows - 1
            more = box.height - sum(b.height for b in bands[i : last + 1])
            if more > 0:
                bands[last] = replace(bands[last], height=bands[last].height + more)
            for k in range(i, last + 1):
                bands[k] = _inside(bands[k], box, k == i, k == last)
    return bands


def _inside(band: Band, over: Box, first: bool, last: bool) -> Band:
    """One of the rows under a cell: no lines run through the cell."""
    boxes = []
    for box in band.boxes:
        if box.left == over.left:
            look = box.look if first else replace(box.look, border_top=None)
            look = look if last else replace(look, border_bottom=None)
            box = replace(box, look=look)
        boxes.append(box)
    return replace(band, boxes=tuple(boxes), keep=band.keep or not last)


# ---- pages ------------------------------------------------------------------


def _pages(rows: Sequence[Band], room: float) -> list[tuple[Band, ...]]:
    """Rows by page. A row that ``keep`` marks stands with the next row."""
    needed = max(_smallest(row) for row in rows)
    if needed > room + 1e-6:
        raise InputError(
            f"The titles, column headers and footnotes leave no room for the rows: "
            f"{(needed - room) / 72:.2f} in are missing. Use smaller margins, a "
            f"smaller font or fewer lines."
        )
    pages: list[tuple[Band, ...]] = []
    current: list[Band] = []
    left = room

    def turn() -> None:
        nonlocal current, left
        while current and current[-1].blank:
            current.pop()
        pages.append(tuple(current))
        current, left = [], room

    def put(row: Band) -> None:
        nonlocal left
        current.append(row)
        left -= row.height

    i = 0
    while i < len(rows):
        if rows[i].blank and (not current or rows[i].height > left + 1e-6):
            i += 1
            continue
        end = i + 1
        while rows[end - 1].keep and end < len(rows):
            end += 1
        block = rows[i:end]
        i = end
        height = sum(row.height for row in block)
        if height > left + 1e-6 and current:
            turn()
        for row in block:
            if row.height > left + 1e-6 and current:
                turn()
            while row.height > left + 1e-6:
                part, row = _split(row, left)
                put(part)
                turn()
            put(row)
    if current or not pages:
        turn()
    return pages


def _smallest(row: Band) -> float:
    """What must fit on a page: one line of each cell."""
    return max(
        box.pad_top + max((ln.height for ln in box.lines), default=0) + box.pad_bottom
        for box in row.boxes
    )


def _split(row: Band, room: float) -> tuple[Band, Band]:
    """The part of a row that fits, and the rest."""
    now, later = [], []
    for box in row.boxes:
        free = room - box.pad_top - box.pad_bottom
        count = 0
        while count < len(box.lines) and box.lines[count].height <= free + 1e-6:
            free -= box.lines[count].height
            count += 1
        open_look = replace(box.look, border_bottom=None)
        now.append(replace(box, look=open_look, lines=box.lines[:count]))
        rest_look = replace(box.look, border_top=None)
        later.append(replace(box, look=rest_look, lines=box.lines[count:]))
    rest = max(box.height for box in later)
    return (
        replace(row, boxes=tuple(now), height=room),
        replace(row, boxes=tuple(later), height=rest),
    )


# ---- lines ------------------------------------------------------------------


def break_lines(
    text: Text, look: Look, table: Table, room: float
) -> tuple[TextLine, ...]:
    """Break text to lines that fit into ``room`` points.

    A text is too long only if both measures say so: the one the columns were made
    with, and the font of the PDF. So a PDF has no line that Word does not have.
    """
    base = _span("", look, table, None, None)
    lines: list[TextLine] = []
    line: list[Span] = []
    gap: list[Span] = []

    def fits(spans: Sequence[Span]) -> bool:
        width = min(sum(s.width for s in spans), sum(s.measure for s in spans))
        return width <= room + _SLACK

    def close() -> None:
        lines.append(_line(line, base))
        line.clear()

    for word in _words(text, look, table):
        kind = word[0].text[:1]
        if kind == "\n":
            line += gap
            gap.clear()
            close()
        elif kind == " ":
            gap += word
        elif fits([*line, *gap, *word]):
            line += [*gap, *word]
            gap.clear()
        else:
            if line:
                close()
            gap.clear()
            for span in word:
                rest = span.text
                while not fits([*line, _again(span, rest)]):
                    count = len(rest) - 1
                    while count > 0 and not fits([*line, _again(span, rest[:count])]):
                        count -= 1
                    if count == 0 and not line:
                        count = 1  # narrower than one letter
                    if count:
                        line.append(_again(span, rest[:count]))
                        rest = rest[count:]
                    if not rest:
                        break
                    close()
                if rest:
                    line.append(_again(span, rest))
    line += gap
    close()
    return tuple(lines)


def _line(spans: Sequence[Span], base: Span) -> TextLine:
    all_ = spans or [base]
    joined: list[Span] = []
    for span in spans:
        if joined and _same(joined[-1], span):
            joined[-1] = _again(span, joined[-1].text + span.text)
        else:
            joined.append(span)
    return TextLine(
        tuple(joined),
        max(s.face.above * s.size for s in all_),
        max((s.face.above + s.face.below + s.face.gap) * s.size for s in all_),
    )


def _same(a: Span, b: Span) -> bool:
    return a.face is b.face and (a.size, a.look, a.script, a.link) == (
        b.size,
        b.look,
        b.script,
        b.link,
    )


def _words(text: Text, look: Look, table: Table) -> list[list[Span]]:
    """Words, spaces and line breaks. A word can have several looks."""
    out: list[list[Span]] = []
    for piece in text:
        own = merge(look, piece.look)
        base = _span("", own, table, piece.script, piece.link)
        base.face.check(piece.text)
        for part in re.findall(r"\n|[ \t]+|[^ \t\n]+", piece.text):
            span = _again(base, part)
            word = part[0] not in " \t\n"
            if word and out and out[-1][0].text[0] not in " \n":
                out[-1].append(span)
            else:
                out.append([span])
    return out


def _span(
    text: str, look: Look, table: Table, script: Script | None, link: str | None
) -> Span:
    font = look.font or table.page.font
    size = look.size or table.page.font_size
    own = face(font, bool(look.bold), bool(look.italic))
    empty = Span("", own, size, look, script, link, 0.0, 0.0)
    return _again(empty, text)


def _again(span: Span, text: str) -> Span:
    """The same look for another text."""
    if text == "\n":
        return replace(span, text=text)
    size = span.size * (SCRIPT_SIZE if span.script else 1)
    look = span.look
    kind = span.face.name.split(":")[1]
    measured = em(text, kind, bool(look.bold), bool(look.italic))
    return replace(
        span,
        text=text,
        width=span.face.width(text) * size / 1000,
        measure=measured * size / 1000,
    )


SCRIPT_SIZE = 0.65
"""Raised and lowered text, as a part of the normal size."""
