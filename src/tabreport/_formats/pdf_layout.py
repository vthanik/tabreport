"""Decide what stands on which page of a PDF, and where each line breaks."""

from __future__ import annotations

import contextlib
import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from itertools import chain
from math import ceil
from typing import get_args

from .._errors import InputError, ReportError, too_high
from .._measure import SCRIPT_SIZE, basic, em
from .._model import Band as Edge
from .._model import (
    Border,
    Cell,
    Field,
    Image,
    Line,
    Look,
    Row,
    Script,
    Table,
    Text,
)
from .._text import merge
from . import above, even, inset, title_row
from .pdf_fonts import Face, face

_SLACK = 0.06
"""Points a text may be too wide: column edges are rounded to 1/20 pt."""
_RULE = 3.0
"""Space between the notes and the line beside them."""
_HAIR = 0.15
"""Points that a text in Word must be narrower than its cell, or it is broken."""
_BESIDE = 5.8
"""Points at each side of a cell of which the file does not say it, in Word."""
_RESERVE = 4.0
"""Points that stay free on a page of Word. The empty lines before and after a table
have 1 pt each, and 2 pt are for what Word rounds in another way."""
_EDGE = 36.0
"""Points from the edge of the paper to a header or footer that is empty in RTF."""
_LOW = 1.0
"""Points of the empty line that ends a page header or footer in Word."""


@dataclass(frozen=True, slots=True)
class Span:
    """Text in one font."""

    text: str
    font: str
    """The font it was measured with."""
    face: Face
    size: float
    look: Look
    script: Script | None
    link: str | None
    width: float
    """Width in the font of the PDF."""
    measure: float
    """Width as the columns were measured."""
    image: Image | None = None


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
        text = self.text_height
        if self.look.rotate:
            text = max((line.width for line in self.lines), default=0.0)
        return self.pad_top + text + self.pad_bottom


@dataclass(frozen=True, slots=True)
class Band:
    """A row with its height."""

    boxes: tuple[Box, ...]
    height: float
    blank: bool = False
    keep: bool = False
    under: tuple[Band, ...] = ()
    """What is printed again above this row if it starts a page."""
    first: Band | None = None
    """What stands there instead of this row if it starts a page."""
    heads: bool = False
    """The next row is part of what this row names, so they stand together."""
    inset: bool = False
    """The rule below each box is as wide as the room for its text."""
    row: Row | None = field(default=None, repr=False, compare=False)
    """The row of the table it was made of."""


@dataclass(frozen=True, slots=True)
class Word:
    """A file in which Word draws the pages."""

    heads: bool = False
    """Does any table of the file have a page header? Then the others have an empty one,
    which can be higher than a small margin."""
    feet: bool = False
    """The same for notes and the page footer."""


@dataclass(frozen=True, slots=True)
class Layout:
    head: tuple[Band, ...]
    """Titles and column headers of the first page."""
    head_later: tuple[Band, ...]
    """The same for the other pages, with the words that say it goes on."""
    pages: tuple[tuple[Band, ...], ...]
    notes: tuple[Band, ...]
    """Stand at the bottom of every page."""
    left: float
    """Where the table starts, in points from the left margin."""
    top: float
    """Where the first row starts, in points from the top of the paper."""
    page_top: float
    """The same for the page header."""
    foot: float
    """Height of the page footer."""
    room: float = 0.0
    """Height that the rows of a page can have."""
    parts: tuple[tuple[tuple[Band, ...], float, float], ...] = ()
    """The rows of each part of a page from ``one_page()``, and how far it stands from
    the left margin and below ``top``."""


def lay_out(table: Table, file: Word | None = None) -> Layout:
    """``file``: for a file in which Word draws the pages. None is higher than there.

    Where nobody can know what Word does to a fraction of a point, it takes the larger
    height.
    """
    page, word = table.page, file is not None
    # As high as its text, as in Word: the pages end at the same rows.
    least = _band(Row((Cell((), Look()),)), (0.0, 72.0), table, 0.0, word=word).height
    edges = [0.0, *(edge / 20 for edge in table.edges)]
    space = max(
        (c.look.pad_top or 0.0 for r in table.body[:1] for c in r.cells), default=0
    )

    def title(line: Line | Row) -> Band:
        row, (begin, end) = title_row(table, line)
        end -= 2 * max(0.0, _BESIDE - page.pad_side) * word
        return _band(row, (begin, end), table, least, word=word)

    def head(goes_on: bool) -> tuple[Band, ...]:
        done = [title(one) for one in above(table, goes_on)]
        done += [
            _band(row, edges, table, least, word=word)
            for row in table.header
            if row.kind != "section"
        ]
        bands = _ruled(_spans(done))
        if not bands:
            return ()
        # Word lets the line below the header run into the space above the first row.
        line = max(0.0, _thick(bands[-1], "bottom") - space)
        last = _raised(bands[-1], 0.0, line)
        return (*bands[:-1], last)

    first, later = head(table.panel > 0), head(True)
    top, bottom = (page.margin_twips[i] / 20 for i in (0, 2))
    height = page.twips[1] / 20
    start = table.start / 20
    notes = _notes(table, start, edges[-1], word)
    # The page header stands in the margin. If that is too small, the table moves
    # down, as in Word.
    count = len(table.page_header)
    lines = min(1, count) if word else count
    page_top = max(18.0, top - 1.4 * page.font_size * lines)
    end = _LOW if word else 0.0
    if count:
        above_ = _height(page_edge(table, table.page_header, word=word))
        top = max(top, page_top + above_ + end)
    elif file and file.heads:
        top = max(top, _EDGE + least)
    foot = _height(page_edge(table, table.page_footer, word=word))
    if foot or (table.notes and table.notes[-1].look.border_bottom):
        foot += end
    elif file and file.feet and not table.notes:
        foot = max(_EDGE - bottom, 0.0) + least
    room = height - top - bottom - foot - _height((*later, *notes))
    room -= _width(table.closing) + (_RESERVE if word else 0.0)
    if table.strips:
        parts = _placed(table, _height(first), room, least)
        return Layout(
            first, later, ((),), notes, start, top, page_top, foot, room, parts
        )
    rows = _spans(_nested(table, edges, least, word))
    body = _ruled(rows, later[-1] if later else None)
    pages = _closed(_pages(body, room, word), table.closing)
    return Layout(first, later, pages, notes, start, top, page_top, foot, room)


def _tried(table: Table) -> Layout | None:
    """The layout, also for a font that a PDF cannot take and a Word file can."""
    for font in dict.fromkeys((table.page.font, basic(table.page.font))):
        with contextlib.suppress(ReportError):
            return lay_out(replace(table, page=replace(table.page, font=font)))
    return None


def pages_in(table: Table) -> int:
    """The number of pages of the table, with its notes at the foot of each."""
    made = _tried(table) if table.notes else None
    return len(made.pages) if made else 1


def filled(table: Table) -> Table:
    """A page without data: its words stand in the middle of the free room."""
    made = _tried(table)
    if made is None or len(made.pages) > 1:  # Full without it, or too full.
        return table
    words, *rest = table.body
    (cell,) = words.cells
    cell = replace(cell, look=replace(cell.look, valign="middle"))
    high = made.room - _height(made.pages[0][1:])
    return replace(table, body=(replace(words, cells=(cell,), height=high), *rest))


def _placed(
    table: Table, down: float, room: float, least: float
) -> tuple[tuple[tuple[Band, ...], float, float], ...]:
    """Put the parts of a page below and beside each other, ``down`` from the top."""
    out = []
    end = down + room
    for strip in table.strips:
        down += strip.gap * least
        heights = [0.0]
        for one in strip.tables:
            part = lay_out(one)
            bands = tuple(chain(part.head, *part.pages))
            left = (one.page.margins[3] - table.page.margins[3]) * 72 + part.left
            out.append((bands, left, down))
            heights.append(_height(bands))
        down += max(heights)
    if down > end + 1e-6:
        raise too_high(down - end)
    return tuple(out)


def _height(bands: Sequence[Band]) -> float:
    return sum(band.height for band in bands)


def page_edge(
    table: Table,
    edge: Sequence[Edge],
    numbers: Mapping[Field, int] | None = None,
    word: bool = False,
) -> tuple[Band, ...]:
    """The page header or footer of one page."""
    numbers = numbers or dict.fromkeys(get_args(Field), 9999)
    width = table.page.twips[0] / 20 - sum(table.page.margin_twips[1::2]) / 20
    out = []
    for band in edge:
        slots = band.slots
        cells = tuple(
            Cell(
                tuple(
                    replace(p, text=str(numbers[p.field]), field=None) if p.field else p
                    for p in text
                ),
                replace(_flat(band.look, _BESIDE if word else 0.0), align=align),
            )
            for align, text in slots
        )
        edges = [width * i / len(slots) for i in range(len(slots) + 1)]
        out.append(_band(Row(cells), edges, table, 0.0, word=word))
    return tuple(out)


def _flat(look: Look, side: float = 0.0) -> Look:
    return replace(look, pad_top=0.0, pad_bottom=0.0, pad_left=side, pad_right=side)


def _notes(
    table: Table, start: float, width: float, word: bool = False
) -> tuple[Band, ...]:
    """The notes, with the lines above and below them as wide as the table."""
    if not table.notes:
        return ()
    page = table.page
    room = page.twips[0] / 20 - sum(page.margin_twips[1::2]) / 20
    wide = [table.notes_start / 20, room]

    def text(line: Line) -> Band:
        look = replace(_flat(line.look), border_top=None, border_bottom=None)
        return _band(Row((Cell(line.text, look),)), wide, table, 0.0, word=word)

    def rule(border: Border | None) -> list[Band]:
        if border is None:
            return []
        look = Look(border_top=border)
        box = Box(look, start, start + width, start, start, 0.0, 0.0, ())
        return [Band((box,), _RULE + _width(border))]

    return (
        *[text(Line(()))] * table.gaps.notes_above,
        *rule(table.notes[0].look.border_top),
        *map(text, table.notes),
        *rule(table.notes[-1].look.border_bottom),
    )


def _band(
    row: Row,
    edges: Sequence[float],
    table: Table,
    least: float,
    broken: dict[object, tuple[TextLine, ...]] | None = None,
    word: bool = False,
) -> Band:
    """``broken``: the lines of each text so far. A listing repeats its texts."""
    broken = {} if broken is None else broken
    boxes = []
    at = 0
    source, row = row, even(row)
    for cell in row.cells:
        look, side = cell.look, table.page.pad_side
        left, right = edges[at], edges[at + cell.columns]
        at += cell.columns
        text_left = left + (side if look.pad_left is None else look.pad_left)
        text_left += cell.indent * table.indent
        text_right = right - (side if look.pad_right is None else look.pad_right)
        room = 1e6 if look.rotate else text_right - text_left
        key = (cell.text, look, room)
        if key not in broken:
            lines = break_lines(cell.text, look, table, room - _HAIR * word)
            broken[key] = _as_word(lines, table) if word else lines
        boxes.append(
            Box(
                look=look,
                left=left,
                right=right,
                text_left=text_left,
                text_right=text_right,
                pad_top=look.pad_top or 0.0,
                pad_bottom=look.pad_bottom or 0.0,
                lines=broken[key],
                rows=cell.rows,
            )
        )
    least = least if row.height is None else row.height
    height = max(least, *(box.height for box in boxes if box.rows == 1), 0.0)
    blank = row.kind == "blank"
    return Band(tuple(boxes), height, blank, row.keep, inset=inset(row), row=source)


def _as_word(lines: Sequence[TextLine], table: Table) -> tuple[TextLine, ...]:
    """The lines at least as high as in Word, which counts in 1/20 pt.

    The end of a paragraph is as high as the font of the page. A raised sign, and a sign
    that Word takes from another font, can make its line higher.
    """
    page = table.page
    base = _line((), _span("", Look(), table, None, None)).height

    def high(span: Span) -> float:
        other = (
            span.face.name
            != face(span.font, bool(span.look.bold), bool(span.look.italic)).name
        )
        wide = other and any(unicodedata.east_asian_width(c) in "WF" for c in span.text)
        return span.size * (1.75 if wide else 1.35 if other else 0.0)

    out = []
    for i, line in enumerate(lines):
        height = line.height
        if any(span.script for span in line.spans):
            height += 0.06 * page.font_size
        height = max([height, *map(high, line.spans), base * (i == len(lines) - 1)])
        out.append(replace(line, height=ceil(height * 20 - 1e-6) / 20))
    return tuple(out)


def _nested(
    table: Table, edges: Sequence[float], least: float, word: bool = False
) -> list[Band]:
    """The rows of the body, each with the labels that a new page repeats."""
    known: dict[int, Band] = {}
    broken: dict[object, tuple[TextLine, ...]] = {}
    out = []
    for row, after in zip(table.body, (*table.body[1:], None), strict=True):
        for one in row.under:
            if id(one) not in known:
                known[id(one)] = _band(one, edges, table, least, broken, word)
        band = _band(row, edges, table, least, broken, word)
        deeper = after is not None and len(after.under) > len(row.under)
        heads = deeper and not band.blank
        under = tuple(known[id(one)] for one in row.under)
        again = row.first
        first = _band(again, edges, table, least, broken, word) if again else None
        out.append(
            replace(
                band, keep=band.keep or heads, heads=heads, under=under, first=first
            )
        )
    return out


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


def _width(border: Border | None) -> float:
    """What a line takes from the height of the page. Two lines have a gap between."""
    if border is None:
        return 0.0
    return border.width * (3 if border.style == "double" else 1)


def _thick(band: Band, side: str) -> float:
    return max(
        (_width(getattr(box.look, f"border_{side}")) for box in band.boxes), default=0.0
    )


def _raised(band: Band, top: float, bottom: float = 0.0) -> Band:
    if not top and not bottom:
        return band
    boxes = tuple(
        replace(box, pad_top=box.pad_top + top, pad_bottom=box.pad_bottom + bottom)
        for box in band.boxes
    )
    first = _raised(band.first, top, bottom) if band.first else None
    return replace(band, boxes=boxes, height=band.height + top + bottom, first=first)


def _ruled(bands: Sequence[Band], before: Band | None = None) -> list[Band]:
    """Give each row the width of the line above it, as Word does.

    The line below ``before``, the header, is part of the header.
    """
    out: list[Band] = []
    for band in bands:
        line = _thick(band, "top")
        if before:
            line = max(line, _thick(before, "bottom"))
        if before and not out:
            line -= _thick(before, "bottom")
        out.append(_raised(band, line))
        before = band
    return out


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


def _pages(
    rows: Sequence[Band], room: float, word: bool = False
) -> list[tuple[Band, ...]]:
    """Rows by page. A row that ``keep`` marks stands with the next row.

    A page that starts inside a group has the labels of the group first. They are
    left out if they leave no room for a row. Word does not divide a row that fits on a
    page, and there they need room for a whole one.
    """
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
    again = 0

    def turn() -> None:
        nonlocal current, left, again
        while current and current[-1].blank:
            current.pop()
        pages.append(tuple(current))
        current, left, again = [], room, 0

    def begin(row: Band) -> Band:
        """Print the labels again that are still open above ``row``.

        In a listing, give the row the names of its groups instead.
        """
        nonlocal left, again
        needed = least(row) if word else _smallest(row)
        if not current and _height(row.under) + needed <= room:
            current.extend(row.under)
            again = len(row.under)
            left -= _height(row.under)
        return row.first if not current and row.first and pages else row

    def least(row: Band) -> float:
        return _smallest(row) if row.height > room else row.height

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
        if _height(block) > left + 1e-6 and current:
            turn()
        for k, row in enumerate(block):
            if row.blank and not current:
                continue
            row = begin(row)
            # The last row of a block longer than a page does not stand alone, and no
            # label does.
            stop = k + 1
            while block[stop - 1].heads:
                stop += 1
            stop += len(block) > 2 and k == len(block) - 2 and not row.heads
            needed = _height(block[k:stop])
            if needed > room - _height(row.under) and not row.heads:
                needed = row.height  # No page has room for both.
            # A page with nothing but labels is not full, however long the row is.
            begun = not all(one.heads for one in current[again:])
            if needed > left + 1e-6 and begun:
                turn()
                if row.blank:
                    continue
                row = begin(row)
            while row.height > left + 1e-6:
                part, row = _split(row, left)
                put(part)
                turn()
                begin(row)
            put(row)
    if current or not pages:
        turn()
    return pages


def _closed(
    pages: Sequence[tuple[Band, ...]], closing: Border | None
) -> tuple[tuple[Band, ...], ...]:
    """Every page ends with the line that is below the table.

    Without one, a line between two rows stands on both pages if the page ends there.
    """
    out = []
    for rows, after in zip(pages, (*pages[1:], None), strict=True):
        if after:
            last, below = rows[-1], after[0]
            lines = [closing] * len(last.boxes)
            if closing is None and len(last.boxes) == len(below.boxes):
                lines = [box.look.border_top for box in below.boxes]
            boxes = tuple(
                replace(
                    box,
                    look=replace(
                        box.look, border_bottom=box.look.border_bottom or line
                    ),
                )
                for box, line in zip(last.boxes, lines, strict=True)
            )
            rows = (*rows[:-1], replace(last, boxes=boxes))
        out.append(rows)
    return tuple(out)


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
                if span.image:
                    if line and not fits([*line, span]):
                        close()
                    line.append(span)
                    continue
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
    above = max(s.face.above * s.size for s in all_)
    height = max((s.face.above + s.face.below + s.face.gap) * s.size for s in all_)
    for span in spans:
        if span.image:
            # A picture stands with its middle at the middle of the letters.
            low = height - above
            above = max(above, span.image.height / 2 + MIDDLE * base.size)
            low = max(low, span.image.height / 2 - MIDDLE * base.size)
            height = above + low
    return TextLine(tuple(joined), above, height)


def _same(a: Span, b: Span) -> bool:
    return (
        not (a.image or b.image)
        and a.face is b.face
        and (a.size, a.look, a.script, a.link)
        == (
            b.size,
            b.look,
            b.script,
            b.link,
        )
    )


def _words(text: Text, look: Look, table: Table) -> list[list[Span]]:
    """Words, spaces and line breaks. A word can have several looks."""
    out: list[list[Span]] = []
    around = replace(look, background=None)
    for piece in text:
        own = merge(around, piece.look)
        base = _span("", own, table, piece.script, piece.link)
        if piece.image:
            wide = piece.image.width
            span = replace(
                base, text="\ufffc", image=piece.image, width=wide, measure=wide
            )
            if out and out[-1][0].text[0] not in " \n":
                out[-1].append(span)
            else:
                out.append([span])
            continue
        base.face.check(piece.text)
        for part in re.findall(r"\n|[ \t]+|[^ \t\n]+", piece.text):
            for own_face, some in base.face.split(part):
                span = _again(replace(base, face=own_face), some)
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
    empty = Span("", font, own, size, look, script, link, 0.0, 0.0)
    return _again(empty, text)


def _again(span: Span, text: str) -> Span:
    """The same look for another text."""
    if text == "\n":
        return replace(span, text=text)
    size = span.size * (SCRIPT_SIZE if span.script else 1)
    look = span.look
    measured = em(text, span.font, bool(look.bold), bool(look.italic))
    return replace(
        span,
        text=text,
        width=span.face.width(text) * size / 1000,
        measure=measured * size / 1000,
    )


MIDDLE = 0.3
"""The middle of the letters above the line they stand on, for 1 pt text."""
