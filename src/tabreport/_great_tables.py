"""Lay out a ``great_tables`` table on pages, with the look it has in a browser."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace
from functools import lru_cache
from itertools import pairwise
from typing import Any

import narwhals as nw

from ._bands import bands, program
from ._css import Line as Rule
from ._css import Style, length
from ._errors import InputError, warn
from ._html import read
from ._html_table import HtmlCell, HtmlRow, HtmlTable, Run, read_table
from ._measure import basic, em, generic
from ._model import (
    PLAIN,
    Border,
    Cell,
    Kind,
    Line,
    Look,
    Page,
    Piece,
    Row,
    Table,
    Text,
)
from ._nesting import blanks, continued, parents, words
from ._picture import drawn
from ._settings import Settings
from ._text import line

LEAST = 8.0
"""Smaller text than this is hard to read. Then the columns go on more pages."""
SCRIPT = 0.65
_STYLES = {"solid": "solid", "dashed": "dashed", "dotted": "dotted", "double": "double"}


@dataclass(frozen=True, slots=True)
class Styled:
    """A table that already has its look."""

    table: HtmlTable
    library: Any = "pandas"
    """What made the data frame inside, such as pandas or Polars."""

    @property
    def page(self) -> Page:
        root = self.table.style
        size = _half(root.size)
        return Page(
            font=font_of(root.fonts), font_size=size, screen_font=None, screen_size=None
        )

    def texts(self) -> Iterator[str]:
        """The text of every cell, label, title and note."""
        for row in self.table.rows:
            yield from ("".join(run.text for run in cell.runs) for cell in row.cells)

    def __str__(self) -> str:
        rows = sum(row.part == "tbody" for row in self.table.rows)
        return f"a great_tables table, {rows} rows, {self.table.count} columns"


def from_great_tables(table: Any) -> Styled:
    if not hasattr(table, "as_raw_html"):
        kind = type(table).__name__
        raise InputError(f"Report() takes a great_tables GT table, not {kind!r}.")
    from great_tables import GT

    if type(table) is GT and table._options.ihtml_active.value:
        table = table.opt_interactive(active=False)
    try:
        # Of GT, because the interactive GTI has its own, without the styles.
        html = GT.as_raw_html(table, inline_css=True)
    except ImportError as error:
        raise InputError(
            "To read a great_tables table, 'css-inline' is needed: "
            "pip install css-inline"
        ) from error
    own = nw.from_native(table._tbl_data, eager_only=True)
    return replace(from_html(html), library=nw.get_native_namespace(own))


def from_html(html: str) -> Styled:
    lost: dict[str, None] = {}

    def lose(what: str) -> None:
        lost.setdefault(what)

    tables = (node for node in read(html).walk() if node.tag == "table")
    table = next(tables, None)
    if table is None:
        raise InputError("great_tables gave no table.")
    out = read_table(table, lose, lambda svg, css, style: drawn(svg, css, style, lose))
    if not out.count:
        raise InputError("The great_tables table has no columns.")
    for rule in {r.style for row in out.rows for c in row.cells for r in c.lines if r}:
        if rule not in _STYLES:
            lose(f"a '{rule}' line, which is now solid")
    if lost:
        warn(f"Not kept from the great_tables table: {'; '.join(lost)}.")
    return Styled(out)


@lru_cache(maxsize=256)
def font_of(fonts: Sequence[str]) -> str:
    """The first font that this computer has."""
    from ._formats.pdf_fonts import installed

    for font in fonts:
        if kind := generic(font):
            return kind[0]
        if installed(font):
            return font
    return "Arial"


def _half(size: float) -> float:
    """Word knows no other sizes than whole and half points."""
    return max(1.0, round(size * 2) / 2)


# ---- pages ------------------------------------------------------------------


def lay_out(source: Styled, says: Settings, screen: bool = False) -> tuple[Table, ...]:
    """The finished table. A screen scrolls, so there it is never too wide."""
    page = says.page
    html = source.table
    start = page.font_size / html.style.size
    body = Counter(
        run.style.size
        for row in html.rows
        if row.part == "tbody"
        for cell in row.cells
        for run in cell.runs
    )
    usual = body.most_common(1)[0][0] if body else html.style.size
    lowest = min(start, LEAST / usual)
    room = page.available * 72
    if screen:
        return _Sheet(html, says, start).tables([range(html.count)], room, screen)

    scale = start
    while True:
        sheet = _Sheet(html, says, scale)
        need = sum(sheet.least) / room
        if need <= 1 + 1e-9:
            if scale < start:
                warn(
                    f"The table is too wide for the page, so it is "
                    f"{100 * (1 - scale / start):.0f}% smaller."
                )
            return sheet.tables([range(html.count)], room)
        if scale <= lowest:
            break
        scale = max(lowest, min(scale / need, scale - 0.02 * start))
    stub = _stub(html)
    count = min(2, max(1, html.count - stub))
    small = _Sheet(html, says, lowest)
    while count < html.count - stub and not small.fits(small.parts(stub, count), room):
        count += 1
    for tenth in range(11):
        sheet = _Sheet(html, says, start + (lowest - start) * tenth / 10)
        parts = sheet.parts(stub, count)
        if sheet.fits(parts, room):
            break
    warn(
        f"The table is too wide for the page, so its columns are on {count} pages, "
        f"with the first on each."
    )
    return sheet.tables(parts, room)


def _stub(html: HtmlTable) -> int:
    """How many columns hold the names of the rows. At least the first does."""
    return min(max([1, *_stubs(html)]), html.count - 1)


def _stubs(html: HtmlTable) -> list[int]:
    return [c.column + c.columns for r in html.rows for c in r.cells if c.stub]


class _Sheet:
    """The table at one size. ``natural`` and ``least`` are widths in points."""

    def __init__(self, html: HtmlTable, says: Settings, scale: float) -> None:
        self.html = html
        self.says = says
        self.scale = scale
        self.page = replace(says.page, font_size=_half(html.style.size * scale))
        self.root = self.font_of(html.style.fonts)
        self.looks: dict[int, Look] = {}
        self.texts = {
            id(cell): _text(cell, self) for row in html.rows for cell in row.cells
        }
        self.measure()

    # ---- looks --------------------------------------------------------------

    def font_of(self, fonts: Sequence[str]) -> str:
        font = font_of(fonts)
        return basic(font) if self.says.basic_fonts else font

    def run_look(self, style: Style) -> Look:
        """What a style says about text. The colour behind it comes from the cell."""
        if id(style) not in self.looks:
            font = self.font_of(style.fonts)
            size = _half(style.size * self.scale)
            self.looks[id(style)] = Look(
                font=None if font == self.root else font,
                size=None if size == self.page.font_size else size,
                color=None if style.color == "#000000" else style.color,
                bold=style.bold,
                italic=style.italic or None,
                underline=style.underline or None,
                strike=style.strike or None,
            )
        return self.looks[id(style)]

    def cell_look(self, cell: HtmlCell, width: float = 0.0) -> Look:
        style = cell.style
        top, right, bottom, left = (max(0.0, p) * self.scale for p in cell.pads)
        left += max(0.0, style.indent) * self.scale + style.share * width
        lines = [_border(rule) for rule in cell.lines]
        valign: Any = style.valign if style.valign in ("top", "bottom") else "middle"
        align: Any = style.align
        turned: Any = style.rotate or next(
            (run.style.rotate for run in cell.runs if run.text.strip()), 0
        )
        return replace(
            self.run_look(style),
            background=None if style.under == "#FFFFFF" else style.under,
            align=align,
            valign=valign,
            border_top=lines[0],
            border_right=lines[1],
            border_bottom=lines[2],
            border_left=lines[3],
            pad_top=top,
            pad_right=right,
            pad_bottom=bottom,
            pad_left=left,
            rotate=turned or None,
        )

    # ---- widths -------------------------------------------------------------

    def measure(self) -> None:
        count = self.html.count
        natural, least = [0.0] * count, [0.0] * count
        self.turned: dict[int, float] = {}
        """How long the text of a turned cell is."""
        wide: list[tuple[int, int, float, float]] = []
        for row in self.html.rows:
            for cell in row.cells:
                look = self.cell_look(cell)
                line_, word = self.text_width(self.texts[id(cell)], look)
                if look.rotate:
                    self.turned[id(cell)] = line_
                    line_ = word = self.high(cell, look)
                pads = (look.pad_left or 0) + (look.pad_right or 0)
                part = 1 - min(cell.style.share, 0.9)
                line_, word = (line_ + pads) / part, (word + pads) / part
                word = word if cell.style.wrap else line_
                at = cell.column
                if cell.columns == 1:
                    natural[at] = max(natural[at], line_)
                    least[at] = max(least[at], word)
                else:
                    wide.append((cell.columns, at, line_, word))
        for columns, at, line_, word in sorted(wide):
            for widths, need in ((natural, line_), (least, word)):
                have = sum(natural[at : at + columns])
                more = need - sum(widths[at : at + columns])
                if more > 0:
                    # Wide columns take more of it, as in a browser.
                    for i in range(at, at + columns):
                        share = natural[i] / have if have else 1 / columns
                        widths[i] += more * share
        room = self.page.available * 72
        self.natural = natural
        # No column can be wider than the page. Its words are cut then.
        self.least = [min(a, b, room) for a, b in zip(least, natural, strict=True)]
        self.said = [
            None if w == "auto" else length(w, room / self.scale)
            for w in self.html.columns
        ]
        for i, said in enumerate(self.said):
            if said:
                self.natural[i] = min(room, max(said * self.scale, self.least[i]))

    def high(self, cell: HtmlCell, look: Look) -> float:
        text = self.texts[id(cell)]
        lines = 1 + sum(piece.text.count("\n") for piece in text)
        return lines * (look.size or self.page.font_size) * 1.2

    def text_width(self, text: Text, look: Look) -> tuple[float, float]:
        """Of the widest line and the widest word."""
        lines, words = [0.0], [0.0]
        for piece in text:
            if piece.image:
                lines[-1] += piece.image.width
                words[-1] += piece.image.width
                continue
            for part in re.findall(r"\n| +|[^ \n]+", piece.text):
                if part == "\n":
                    lines.append(0.0)
                    words.append(0.0)
                    continue
                width = self.width(part, piece, look)
                lines[-1] += width
                if part[0] == " ":
                    words.append(0.0)
                else:
                    words[-1] += width
        return max(lines), max(words)

    def width(self, text: str, piece: Piece, look: Look) -> float:
        own = piece.look or PLAIN
        size = own.size or look.size or self.page.font_size
        bold = look.bold if own.bold is None else own.bold
        italic = look.italic if own.italic is None else own.italic
        font = own.font or look.font or self.page.font
        wide = em(text, font, bool(bold), bool(italic)) * size / 1000
        return wide * SCRIPT if piece.script else wide

    def fits(self, parts: Sequence[Sequence[int]], room: float) -> bool:
        return all(sum(self.least[i] for i in part) <= room + 1e-6 for part in parts)

    def parts(self, stub: int, count: int) -> list[list[int]]:
        """The columns in ``count`` parts of about the same width.

        Each part starts with the columns that name the rows.
        """
        first = list(range(stub))
        rest = self.least[stub:]

        def cut(most: float) -> list[list[int]]:
            out: list[list[int]] = [[]]
            for i, width in enumerate(rest):
                here = sum(rest[j] for j in out[-1])
                left = len(rest) - i
                if out[-1] and (here + width > most or left <= count - len(out)):
                    out.append([])
                out[-1].append(i)
            return out

        most = max(rest, default=0.0)
        while len(cut(most)) > count:
            most *= 1.02
        return [[*first, *(i + stub for i in part)] for part in cut(most)]

    def widths(
        self, part: Sequence[int], room: float, screen: bool = False
    ) -> list[float]:
        natural = [self.natural[i] for i in part]
        least = [self.least[i] for i in part]
        css = self.html.width
        whole = length(css, room / self.scale) if css != "auto" else None
        target = sum(natural)
        if whole and len(part) == self.html.count:
            target = max(whole * self.scale, sum(least))
        if screen:
            return natural
        target = min(target, room)
        spare = [n - s for n, s in zip(natural, least, strict=True)]
        more = target - sum(natural)
        if more < 0:
            share = max(0.0, target - sum(least)) / (sum(spare) or 1.0)
            return [s + d * share for s, d in zip(least, spare, strict=True)]
        # Columns without a width of their own take what is left.
        free = [
            n if self.said[i] is None else 0.0
            for i, n in zip(part, natural, strict=True)
        ]
        free = free if sum(free) else natural
        out = [n + more * f / sum(free) for n, f in zip(natural, free, strict=True)]
        # A column exactly as wide as its text gets a second line in Word.
        extra = min(1.0, max(0.0, room - sum(out)) / len(out))
        return [width + extra for width in out]

    # ---- the finished table -------------------------------------------------

    def tables(
        self, parts: Sequence[Sequence[int]], room: float, screen: bool = False
    ) -> tuple[Table, ...]:
        says, now = self.says, program()
        look = Look(bold=True, align="center")
        titles = tuple(Line(line(t, "title()"), look) for t in says.titles)
        base = Table(
            page=self.page,
            widths=(),
            titles=titles,
            page_header=bands(says.page_header, "page_header", PLAIN),
            page_footer=bands(says.page_footer, "page_footer", PLAIN),
            continued=says.continued,
            place=says.place or self.html.place,
        )
        out = []
        for number, part in enumerate(parts):
            widths = self.widths(part, room, screen)
            made = list(self.rows(part, widths))
            head = tuple(row for tag, row in made if tag == "thead")
            body = [row for tag, row in made if tag == "tbody"]
            if says.blocks is not None:
                body = self.grouped(body)
            body = self.nested(body)
            foot = [row for tag, row in made if tag == "tfoot"]
            own = Look(align="left", pad_top=2.0, pad_left=0.0, pad_right=0.0)
            foot += [
                Row(
                    (Cell(line(text, "add_footnote()", now), own, len(part)),), height=0
                )
                for text in (*says.notes, *says.last_notes, *says.theme_notes)
            ]
            body = body or [Row((Cell((), PLAIN, len(part)),), height=0.0)]
            if foot:
                # Notes are never alone on a page.
                body[-1] = replace(body[-1], keep=True)
                foot = [*(replace(row, keep=True) for row in foot[:-1]), foot[-1]]
            out.append(
                replace(
                    base,
                    widths=tuple(width / 72 for width in widths),
                    header=head,
                    body=(*body, *foot),
                    labels=max(_stubs(self.html), default=0),
                    foot=len(foot),
                    panel=number,
                )
            )
        return tuple(out)

    def grouped(self, body: Sequence[Row]) -> list[Row]:
        """The rows, with each group on one page, and the summary of all rows."""
        source = [row for row in self.html.rows if row.part == "tbody"]
        starts = [i for i, row in enumerate(source) if _begins(row)]
        out = list(body)
        for start, stop in pairwise([*starts, len(source)]):
            for i in range(start, stop - 1):
                out[i] = replace(out[i], keep=True)
        return out

    def nested(self, body: Sequence[Row]) -> list[Row]:
        """The rows, with the labels that are printed again on the next page."""
        source = [row for row in self.html.rows if row.part == "tbody"]
        group: list[int | None] = []
        for i, row in enumerate(source):
            named = "gt_group_heading_row" in row.classes and row.cells[0].runs
            new = i if named else None
            group.append(new if _begins(row) or not i else group[-1])
        more = words(self.says)
        above = parents(list(map(_depth, source)), list(map(_begins, source)))
        main = max(0, _stub(self.html) - 1)
        out = []
        for i, one in enumerate(body):
            open_ = [k for k in (group[i], *above[i]) if k is not None and k != i]
            under = tuple(continued(body[k], more) for k in open_)
            places = (
                (k, 0 if k == group[i] or _reaches(source[k], i - k) else main)
                for k in open_
            )
            out.append(replace(one, under=under, heads=tuple(places)))
        return out

    def rows(
        self, part: Sequence[int], widths: Sequence[float]
    ) -> Iterator[tuple[str, Row]]:
        """The rows with the columns of ``part``, and in which section they are."""
        down: list[HtmlCell] = []
        for i, row in enumerate(self.html.rows):
            down = [c for c in down if c.row + c.rows > i]
            cells: list[Cell] = []
            height = row.height * self.scale
            for cell in sorted((*down, *row.cells), key=lambda c: c.column):
                inside = range(cell.column, cell.column + cell.columns)
                at = [k for k, column in enumerate(part) if column in inside]
                if not at:
                    continue
                look = self.cell_look(cell, sum(widths[k] for k in at))
                if "gt_group_heading_row" in row.classes and not cell.runs:
                    # A browser gives a group without a name only its padding.
                    look = replace(look, size=1.0)
                first = cell.row == i
                text = self.texts[id(cell)] if first else ()
                if look.rotate and first and cell.rows == 1:
                    pads = (look.pad_top or 0) + (look.pad_bottom or 0)
                    height = max(height, self.turned[id(cell)] + pads + 1)
                missing = at[0] - sum(c.columns for c in cells)
                cells += [Cell()] * missing
                cells.append(Cell(text, look, len(at), rows=cell.rows if first else 0))
            cells += [Cell()] * (len(part) - sum(c.columns for c in cells))
            group = "gt_group_heading_row" in row.classes
            yield row.part, Row(tuple(cells), _kind(row), group, height)
            down += [c for c in row.cells if c.rows > 1]


def _begins(row: HtmlRow) -> bool:
    """Is it the first row of a group, or of the summary of all rows?"""
    named = {"gt_group_heading_row", "gt_row_group_first"} & set(row.classes)
    return bool(named) or row.grand


def _reaches(row: HtmlRow, down: int) -> bool:
    """Is its first cell, the name of a group, as high as ``down`` more rows?"""
    return any(c.column == 0 and c.rows > down for c in row.cells)


def _depth(row: HtmlRow) -> float | None:
    """How far to the right the first column starts, in CSS pixels."""
    summary = {"gt_group_heading_row", "gt_summary_row"} & set(row.classes)
    cell = next((c for c in row.cells if c.column == 0 and c.columns == 1), None)
    if summary or row.grand or cell is None:
        return None
    text = "".join(run.text for run in cell.runs)
    if not text.strip():
        return None
    # A space is about a third as wide as the letters are high.
    return cell.pads[3] + cell.style.indent + blanks(text) * cell.style.size / 3


def _kind(row: HtmlRow) -> Kind:
    if "gt_heading" in row.classes:
        return "title"
    if "gt_group_heading_row" in row.classes:
        return "group"
    return "spanner" if row.inset and row.part == "thead" else "body"


def _border(rule: Rule | None) -> Border | None:
    if rule is None or rule.color is None:
        return None
    # CSS counts both lines and the gap of a double line, we count one.
    width = rule.width / 3 if rule.style == "double" else rule.width
    style: Any = _STYLES.get(rule.style, "solid")
    return Border(style, round(width, 3), rule.color)


# ---- text -------------------------------------------------------------------


def _text(cell: HtmlCell, sheet: _Sheet) -> Text:
    around = sheet.run_look(cell.style)
    out: list[Piece] = []
    for run in cell.runs:
        if run.image:
            image = run.image
            size = image.width * sheet.scale, image.height * sheet.scale
            out.append(Piece("", image=replace(image, width=size[0], height=size[1])))
            continue
        own = None if run.style is cell.style else _difference(run, cell, around, sheet)
        font = (own.font if own else None) or around.font or sheet.page.font
        # As wide as a digit. Most fonts do not have it, but every font has this.
        blank = "\u00a0" if font == "Courier New" else "\u00a0\u00a0"
        text = run.text.replace("\u2007", blank)
        piece = Piece(text, own, run.script, run.link)
        if out and replace(out[-1], text="") == replace(piece, text=""):
            piece = replace(piece, text=out.pop().text + text)
        out.append(piece)
    return tuple(out)


def _difference(run: Run, cell: HtmlCell, around: Look, sheet: _Sheet) -> Look | None:
    """What a piece of text has that its cell has not."""
    look = sheet.run_look(run.style)
    said: dict[str, Any] = {}
    for name in ("bold", "italic", "underline", "strike"):
        if bool(getattr(look, name)) != bool(getattr(around, name)):
            said[name] = bool(getattr(look, name))
    if look.color != around.color:
        said["color"] = look.color or "#000000"
    if look.font != around.font:
        said["font"] = look.font or sheet.page.font
    if look.size != around.size and not run.script:
        said["size"] = look.size or sheet.page.font_size
    if run.style.under != cell.style.under:
        said["background"] = run.style.under
    if run.link and not look.underline:
        # The files underline a link by themselves.
        said["underline"] = False
    return Look(**said) if said else None
