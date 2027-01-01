"""Several tables and figures on one page, below or beside each other."""

from __future__ import annotations

import math
import re
import warnings
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, fields, replace
from operator import attrgetter
from typing import TYPE_CHECKING, Any

from . import _figure
from ._bands import program
from ._errors import ALONE, InputError, too_high, warn
from ._formats import above, even, row_height, title_row
from ._measure import SCRIPT_SIZE, em
from ._model import BESIDE, Cell, Image, Look, Page, Row, Strip, Table, Text
from ._resolve import frame, notes_below
from ._settings import AROUND, Settings
from ._text import line, merge

if TYPE_CHECKING:
    from ._ready import Ready

Parts = tuple[tuple["Ready", ...], ...]
"""From top to bottom, and in each of them from left to right."""

_USUAL = Settings()
_SHORT = ("Abbreviations:", "Abbreviation:")
"""For several and for one."""
_LINE = 1.15
"""Height of a line of text, as a part of its size. Word and PDF have a little less."""
_PAD = 0.5


@dataclass(slots=True)
class _Part:
    """A part on its way to its place."""

    report: Ready
    number: int
    tables: tuple[Table, ...] = ()
    """Empty for a figure, until it has its size."""
    most: _figure.Size = (0.0, 0.0)
    least: _figure.Size = (0.0, 0.0)
    high: float = 0.0
    """Points that its titles need, and those of a table with all its rows."""
    width: float = field(default=0.0)
    """Inches of its place."""

    @property
    def figure(self) -> _figure.Figure | None:
        return self.report.figure

    @property
    def values(self) -> Mapping[str, str]:
        """What its titles and notes can name in braces. A table fills them itself."""
        return self.figure.values if self.figure else {}

    def at(self, width: float, size: _figure.Size) -> float:
        """How high it is, in points, with a figure of ``size`` or as wide as fits."""
        part = min(1.0, width / size[0]) if self.figure else 0.0
        return self.high + size[1] * part * 72


def settings(own: Settings, parts: Parts) -> Settings:
    """What the page says, and else its parts. The first that says something counts."""
    every = [own, *(one.says for row in parts for one in row)]

    def first(get: Callable[[Settings], Any]) -> Any:
        usual = get(_USUAL)
        return next((get(says) for says in every if get(says) != usual), usual)

    def around(says: Settings) -> Any:
        return tuple(s for s in says.styles if s.part in AROUND and s.rows is None)

    page = {one.name: first(attrgetter(f"page.{one.name}")) for one in fields(Page)}
    for name in ("font", "size"):  # What was set counts, also if it is the usual one.
        on_screen, on_paper = f"screen_{name}", name if name == "font" else "font_size"
        if some := [s.page for s in every if getattr(s.page, on_screen) is None]:
            page |= {on_paper: getattr(some[0], on_paper), on_screen: None}
    more = ("page_header", "page_footer", "lines")
    said = {name: first(attrgetter(name)) for name in more}
    look = own.styles or first(around)
    return replace(own, page=Page(**page), styles=look, **said)


def lay_out(
    parts: Parts,
    says: Settings,
    fitted: bool = True,
    drawn: bool = True,
    endless: bool = False,
) -> Table:
    """The page as one table with the others inside.

    Without ``fitted``, the text has no page and no widths, as in Markdown. Without
    ``drawn``, a figure is only named. An ``endless`` page has room for all of it.
    """
    known: dict[str, str] = {}
    numbers = iter(range(1, 1 + sum(map(len, parts))))
    rows = [[_Part(one, next(numbers)) for one in row] for row in parts]
    every = [part for row in rows for part in row]
    middle: list[str | Text] = []
    for part in every:
        middle += (_filled(text, part.values) for text in part.report.says.notes)
        if part.figure:
            continue
        part.tables = _tables(part, known, fitted, says.page)
        if fitted and len(part.tables) > 1:
            raise InputError(
                f"one_page(): part {part.number} has {len(part.tables)} pages of its "
                "own, because of pages= or column_groups=. Give a part that has one "
                f"page, {ALONE}."
            )
        # Those with a mark. The others have been taken out of it.
        middle += [one.text for made in part.tables for one in made.notes]
        part.tables = tuple(replace(made, notes=()) for made in part.tables)
    notes = _notes([part.report.says for part in every], middle, says)
    around = frame(says, _titles(says), notes)
    wide, high = _figure.room(around)
    for part in every:
        if part.figure and drawn:
            part.most = _figure.most(part.figure, wide / 72, max(high, 36) / 72)
    if fitted:
        for row in rows:
            _widen(row, says, known, wide / 72)
        gaps = (len(rows) - 1) * row_height(says.page.font_size)
        # Word wants a paragraph of 1 pt between and after tables.
        gaps += 2 + sum(len(row) > 1 for row in rows)
        _size(rows, math.inf if endless else high - gaps, says)
    strips = []
    for number, row in enumerate(rows):
        made = _strip(row, says, fitted, drawn, wide / 72)
        strips.append(Strip(made, int(number > 0)))
    return replace(around, widths=(wide / 72,), strips=tuple(strips))


def _tables(
    part: _Part, known: dict[str, str], fitted: bool, page: Page
) -> tuple[Table, ...]:
    """A table without what the page has: its paper, header, footer and notes."""
    own = part.report.says
    if fitted:
        font = page.font if own.page.screen_font else own.page.font
        size = page.font_size if own.page.screen_size else own.page.font_size
        page = replace(page, font=font, font_size=size)
    own = replace(
        own,
        page=page,
        page_header={},
        page_footer={},
        notes=(),
        short={},
        listed={},
        theme_notes=(),
        continued="",
    )
    tables = part.report.tables(own, known, fitted)
    return tuple(
        replace(made, gaps=replace(made.gaps, title_above=0)) for made in tables
    )


# ---- titles and notes -------------------------------------------------------


def _titles(says: Settings, values: Mapping[str, str] | None = None) -> list[Text]:
    return [line(text, "title()", values) for text in says.titles]


def _filled(text: str, values: Mapping[str, str]) -> str | Text:
    """A note of a part. Without a name in it, it can be the same as another one."""
    named = any(f"{{{name}}}" in text for name in values)
    return line(text, "add_footnote()", program() | dict(values)) if named else text


def _notes(
    every: Sequence[Settings], middle: Sequence[str | Text], says: Settings
) -> list[Text]:
    """The notes of all parts and of the page, each of them once."""
    texts: list[str | Text] = [*middle, *says.notes]
    texts += [text for one in every for text in one.last_notes]
    texts += says.last_notes
    last = dict.fromkeys(text for one in (*every, says) for text in one.theme_notes)
    once = [text for text in dict.fromkeys(texts) if text not in last]
    short = [t for t in once if isinstance(t, str) and t.startswith(_SHORT)]
    rest = [t for t in once if t not in short]
    now = program()
    return [
        line(text, "add_footnote()", now) if isinstance(text, str) else text
        for text in (*rest, *_joined(short), *last)
    ]


def _joined(lines: Sequence[str]) -> Iterator[str]:
    """The lines of abbreviations as one, from A to Z. ``n`` stands before ``N``.

    Text with Markdown and text without it cannot stand in one line.
    """
    for kind in dict.fromkeys(map(type, lines)):
        same = [one for one in lines if type(one) is kind]
        if len(same) == 1:
            yield same[0]
            continue
        entries: dict[str, str] = {}
        """Each explanation, and the short form that it explains."""
        for one in same:
            text = one.partition(":")[2].strip().removesuffix(".")
            for entry in filter(None, map(str.strip, re.split(r";\s", text))):
                entries.setdefault(entry, re.split(r"\s*(?:,|=|:)\s", entry)[0])
        shorts = [*entries.values()]
        for name in dict.fromkeys(n for n in shorts if shorts.count(n) > 1):
            warn(
                f"one_page(): {name!r} has {shorts.count(name)} meanings in the "
                "abbreviations of the parts. Both are printed."
            )
        order = sorted(
            entries, key=lambda e: (entries[e].lower(), entries[e].swapcase())
        )
        yield kind(f"{_SHORT[len(order) == 1]} {'; '.join(order)}.")


# ---- widths -----------------------------------------------------------------


def _widen(
    row: Sequence[_Part], says: Settings, known: dict[str, str], wide: float
) -> None:
    """Give each part its width. A table is made again if it gets less room."""
    for part in row:
        part.width = wide
        if part.tables:
            _check_width(sum(part.tables[0].widths), wide)
        if part.figure:
            part.least = part.most
    if len(row) == 1:
        return
    room = wide - BESIDE * (len(row) - 1)
    for part in row:
        if part.figure:
            part.least = _figure.least(part.figure, part.most)
            part.width = part.least[0]
        else:
            part.width = sum(part.tables[0].widths)
    figures = [part for part in row if part.figure]
    tables = sum(part.width for part in row if part.tables)
    left = room - sum(part.width for part in figures)
    sizes = [part.least for part in figures]
    if left <= 0:
        _check_width(wide - left + tables, wide, sizes)
    if tables > left:
        page = says.page
        for part in row:
            if part.tables:
                part.width *= left / tables
                own = replace(page, margins=_margins(page, 0.0, part.width))
                with warnings.catch_warnings():
                    # It has told all this already, when it had the whole page.
                    warnings.simplefilter("ignore")
                    part.tables = _tables(part, known, True, own)
        tables = sum(sum(part.tables[0].widths) for part in row if part.tables)
        _check_width(wide + tables - left, wide, sizes)
    free = [part for part in figures if part.least[0] < part.most[0]]
    for part in free:
        part.width += (left - tables) / len(free)


def _check_width(
    needs: float, wide: float, figures: Iterable[_figure.Size] = ()
) -> None:
    if needs > wide + 0.005:
        raise InputError(
            f"one_page(): the parts are too wide: they need {needs:.2f} in, and the "
            f"page has {wide:.2f} in. {_least(figures)}Use a smaller font, "
            ".page(fontsize=8), smaller margins or fewer columns. Parts beside each "
            "other can also stand below each other: tr.one_page([a, b])."
        )


def _margins(page: Page, at: float, width: float) -> tuple[float, float, float, float]:
    """The margins that leave a place of this width, ``at`` inches from the left."""
    top, right, bottom, left = page.margins
    return top, right + page.available - at - width, bottom, left + at


# ---- heights ----------------------------------------------------------------


def _size(rows: Sequence[Sequence[_Part]], room: float, says: Settings) -> None:
    """Make the figures as large as the tables allow. ``most`` is then their size."""
    for row in rows:
        for part in row:
            made = part.tables[0] if part.tables else _around(part, says)
            # Beside another part, a title has only the width of its own one.
            place = part.width if len(row) == 1 else sum(made.widths)
            page = replace(made.page, margins=_margins(says.page, 0.0, place))
            part.high = height(replace(made, page=page))
    want = [max(p.at(p.width, p.most) for p in row) for row in rows]
    if sum(want) > room:
        for part in (part for row in rows for part in row):
            if part.figure and part.least == part.most:
                part.least = _figure.least(part.figure, part.most, part.width)
    need = [max(p.at(p.width, p.least) for p in row) for row in rows]
    if sum(need) > room + 1e-6:
        figures = [part.least for row in rows for part in row if part.figure]
        if any(_figure.draws_itself(p.figure) for row in rows for p in row):
            raise too_high(sum(need) - room, _texts(figures))
        raise too_high(sum(need) - room, _least(figures))
    more = sum(want) - sum(need)
    share = min(1.0, (room - sum(need)) / more) if more > 0 else 0.0
    for row, low, high in zip(rows, need, want, strict=True):
        free = low + share * (high - low)
        for part in row:
            if part.figure:
                wide, tall = part.most
                if _figure.draws_itself(part.figure):  # its letters keep their size
                    size = min(wide, part.width), min(tall, (free - part.high) / 72)
                    part.least, part.most = part.most, size
                    continue
                scale = min(1.0, part.width / wide, (free - part.high) / 72 / tall)
                part.least, part.most = part.most, (wide * scale, tall * scale)


def _texts(figures: Iterable[_figure.Size]) -> str:
    sizes = " and ".join(f"{w:.1f} x {h:.1f} in" for w, h in figures)
    return f"The texts of a figure need at least {sizes}. "


def _least(figures: Iterable[_figure.Size]) -> str:
    """Why the figures cannot be smaller, and what to do."""
    sizes = " and ".join(f"{w:.1f} x {h:.1f} in" for w, h in figures)
    if not sizes:
        return ""
    return (
        f"A figure needs at least {sizes}: smaller, its letters are under "
        f"{_figure.LETTERS} pt. Draw the plot in a smaller size, or choose the size "
        "yourself: tr.Report(plot, width=4, height=2). "
    )


def height(table: Table) -> float:
    """Points that a table needs in Word and PDF, or a little more."""
    page, edges = table.page, [edge / 20 for edge in table.edges]
    out: list[float] = []
    header = (row for row in table.header if row.kind != "section")
    for one in above(table):
        row, (start, end) = title_row(table, one)
        out.append(_row_height(row, page, [end - start], table.indent))
    for row in (*header, *table.body):
        out.append(_row_height(row, page, edges, table.indent))
    for i, row in enumerate(table.body, len(out) - len(table.body)):
        for at, cell in _places(row):
            if cell.rows > 1:
                need = _cell_height(cell, page, edges, at, table.indent)
                last = i + cell.rows - 1
                out[last] += max(0.0, need - sum(out[i : last + 1]))
    return sum(out)


def _places(row: Row) -> Iterator[tuple[int, Cell]]:
    at = 0
    for cell in row.cells:
        yield at, cell
        at += cell.columns


def _row_height(row: Row, page: Page, edges: Sequence[float], indent: float) -> float:
    least = row_height(page.font_size) if row.height is None else row.height
    if row.kind == "figure":
        return least
    row = even(row)
    cells = [
        _cell_height(cell, page, edges, at, indent)
        for at, cell in _places(row)
        if cell.rows == 1
    ]
    # Word puts the lines of a table between its rows, and not into them.
    lines = [cell.look.border_bottom or cell.look.border_top for cell in row.cells]
    thick = (one.width * (3 if one.style == "double" else 1) for one in lines if one)
    return max(least, *cells) + max(thick, default=0.0)


def _cell_height(
    cell: Cell, page: Page, edges: Sequence[float], at: int, indent: float
) -> float:
    look, side = cell.look, page.pad_side
    room = edges[at + cell.columns - 1] - (edges[at - 1] if at else 0.0)
    room -= side if look.pad_left is None else look.pad_left
    room -= side if look.pad_right is None else look.pad_right
    lines = _lines(
        cell.text, look, page, 1e6 if look.rotate else room - cell.indent * indent
    )
    text = (
        max(wide for wide, _ in lines)
        if look.rotate
        else sum(high for _, high in lines)
    )
    top = _PAD if look.pad_top is None else look.pad_top
    return top + text + (_PAD if look.pad_bottom is None else look.pad_bottom)


def _lines(
    text: Text, look: Look, page: Page, room: float
) -> list[tuple[float, float]]:
    """Width and height of each line that the text breaks into."""
    size = look.size or page.font_size
    out = [(0.0, size * _LINE)]
    word = 0.0
    """The width of the word that is not yet finished."""
    gap = 0.0

    def put() -> None:
        nonlocal word, gap
        used, high = out[-1]
        if used and used + gap + word > room + 0.06:
            out.append((0.0, size * _LINE))
            used, high, gap = 0.0, size * _LINE, 0.0
        out[-1] = (used + gap + word, high)
        while out[-1][0] > room + 0.06 and room > 1:  # A word longer than its cell.
            out[-1:] = [(room, high), (out[-1][0] - room, high)]
        word = gap = 0.0

    for piece in text:
        own = merge(look, piece.look)
        points = own.size or page.font_size
        if piece.image:
            word += piece.image.width
            out[-1] = (out[-1][0], max(out[-1][1], piece.image.height + size / 2))
            continue
        for part in re.findall(r"\n|[ \t]+|[^ \t\n]+", piece.text):
            wide = em(part, own.font or page.font, bool(own.bold), bool(own.italic))
            wide *= points * (SCRIPT_SIZE if piece.script else 1) / 1000
            if part[0] in " \t\n" and word:
                put()
            if part == "\n":
                out.append((0.0, size * _LINE))
                gap = 0.0
            elif part[0] in " \t":
                gap += wide
            else:
                word += wide
                used, high = out[-1]
                out[-1] = (used, max(high, points * _LINE))
    if word:
        put()
    return out


# ---- the finished parts -----------------------------------------------------


def _strip(
    row: Sequence[_Part], says: Settings, fitted: bool, drawn: bool, wide: float
) -> tuple[Table, ...]:
    """The tables of one row, each with its place on the paper."""
    if not fitted:
        return tuple(
            made for part in row for made in part.tables or (_named(part, says, drawn),)
        )
    single = len(row) == 1
    if not single:
        for part in row:
            if part.figure is None:
                part.width = sum(part.tables[0].widths)
            elif part.figure.align == "center":
                part.width = part.most[0]
    high = max(part.at(part.width, part.most) for part in row)
    out = []
    for part in row:
        if part.figure is None:
            out.append(part.tables[0])
            continue
        image = _image(part, says)
        tall = image.height if single else high - part.high
        # A row that is a hair lower than the picture would cut it in Word.
        body = (_figure.cell(part.figure, image, max(tall, image.height)),)
        out.append(_with_title(part, replace(_around(part, says), body=body)))
    total = sum(part.width for part in row) + BESIDE * (len(row) - 1)
    free = max(0.0, wide - total)
    at = 0.0 if single else {"left": 0.0, "right": free}.get(out[0].place, free / 2)
    placed = []
    for part, made in zip(row, out, strict=True):
        margins = _margins(says.page, at, part.width)
        placed.append(replace(made, page=replace(made.page, margins=margins)))
        at += part.width + BESIDE
    return tuple(placed)


def _around(part: _Part, says: Settings) -> Table:
    """The titles of a figure, as wide as its place."""
    own = part.report.says
    around = frame(
        replace(own, page=says.page, page_header={}, page_footer={}),
        _titles(own, part.values),
    )
    gaps = replace(around.gaps, title_above=0)
    return replace(around, widths=(part.width or 1.0,), gaps=gaps)


def _with_title(part: _Part, made: Table) -> Table:
    """In an article the title of a figure stands below it."""
    if not part.report.says.title_in_line:
        return made
    return notes_below(replace(made, titles=(), notes=made.titles))


def _image(part: _Part, says: Settings) -> Image:
    """The plot in its size. ``least`` holds the most that it could have."""
    figure, size = part.figure, part.most
    assert figure is not None
    own = _figure.draws_itself(figure)
    canvas = size if own else _figure.canvas(figure, part.least)
    return _figure.picture(
        figure, size, canvas if canvas[0] > size[0] else size, _alt(part, says)
    )


def _alt(part: _Part, says: Settings) -> str:
    figure, titles = part.figure, part.report.says.titles or says.titles
    if figure is not None and figure.alt is not None:
        return figure.alt
    texts = [line(text, "title()", part.values) for text in titles]
    return " ".join("".join(piece.text for piece in text) for text in texts)


def _named(part: _Part, says: Settings, drawn: bool) -> Table:
    """A figure for a text without pages. Without ``drawn`` it is only named."""
    assert part.figure is not None
    image = Image(b"", *part.most, _alt(part, says))
    if drawn:
        image = _figure.picture(part.figure, part.most, part.most, image.alt)
    body = (_figure.cell(part.figure, image, 0.0),)
    return _with_title(part, replace(_around(part, says), body=body))
