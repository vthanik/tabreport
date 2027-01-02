"""The finished table: everything that every file format is written from.

Nothing here knows about data frames, and nothing after here may ask for one.
``None`` in a `Look` means "as the page says". Lengths are in points, column
widths in inches.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Any, Literal

Align = Literal["left", "center", "right"]
VAlign = Literal["top", "middle", "bottom"]
Kind = Literal[
    "body", "group", "blank", "spanner", "section", "title", "figure", "nothing"
]
Script = Literal["super", "sub"]
Field = Literal["page", "pages", "table_page", "table_pages"]

BESIDE = 0.25
"""Inches between two parts beside each other."""
INK = "#212529"
"""Colour of the rules. Formats that have an automatic colour may use that."""
GREY = "#ADB5BD"
"""Colour of the rule under a spanner."""


@dataclass(frozen=True, slots=True)
class Border:
    style: Literal["solid", "dashed", "dotted", "double", "dashdot"] = "solid"
    width: float = 0.5
    color: str = INK


@dataclass(frozen=True, slots=True)
class Look:
    """How a cell, a line or a piece of text looks."""

    font: str | None = None
    size: float | None = None
    color: str | None = None
    background: str | None = None
    bold: bool | None = None
    italic: bool | None = None
    underline: bool | None = None
    strike: bool | None = None
    align: Align | None = None
    valign: VAlign | None = None
    border_top: Border | None = None
    border_bottom: Border | None = None
    border_left: Border | None = None
    border_right: Border | None = None
    pad_top: float | None = None
    pad_bottom: float | None = None
    pad_left: float | None = None
    pad_right: float | None = None
    rotate: Literal[90, 270] | None = None
    """Degrees against the clock: 90 reads up, 270 reads down. For cells."""


PLAIN = Look()


@dataclass(frozen=True, slots=True)
class Image:
    """A PNG or JPEG picture. Its size on the page is in points."""

    data: bytes = field(repr=False)
    width: float
    height: float
    alt: str = ""
    plot: Callable[[Callable[[Any], None]], None] | None = field(
        default=None, repr=False, compare=False
    )
    """Calls a function with the matplotlib figure in its size, for a PDF."""

    @property
    def kind(self) -> Literal["png", "jpeg"]:
        return "jpeg" if self.data[:2] == b"\xff\xd8" else "png"


@dataclass(frozen=True, slots=True)
class Piece:
    """Text with one look. A line break in the text starts a new line.

    A ``field`` is a number that is only known on the page, and has no text. Nor
    has an ``image``. A ``background`` in the look is only behind the text.
    """

    text: str
    look: Look | None = None
    script: Script | None = None
    link: str | None = None
    field: Field | None = None
    image: Image | None = None


Text = tuple[Piece, ...]


@dataclass(frozen=True, slots=True)
class Cell:
    """One cell. ``columns`` and ``rows`` say how many of each it covers.

    A row lists the cells that come down from an upper row too. They have the
    same look and columns, no text, and ``rows`` is 0.
    """

    text: Text = ()
    look: Look = PLAIN
    columns: int = 1
    indent: int = 0
    rows: int = 1
    room: float = 0
    """Width of the widest text in a column of lined up numbers, in digits. 0 where
    all signs are equally wide. A screen starts all texts of the column at one place."""

    @property
    def plain(self) -> str:
        return "".join(p.text for p in self.text)


@dataclass(frozen=True, slots=True)
class Row:
    """One row. ``keep``: it stays on the page of the next row.

    In the header, ``"spanner"`` is a row of labels over several columns and
    ``"section"`` the line that names a section. ``"title"`` is a title that is part
    of the table, as ``great_tables`` has it. A ``"figure"`` is a row with one cell
    that holds a plot, and is all that stands in the body. ``"nothing"`` is the one row
    of a page without data, with the words that say so.
    """

    cells: tuple[Cell, ...]
    kind: Kind = "body"
    keep: bool = False
    height: float | None = None
    """Least height in points. None is one line of the font of the page. A figure has
    this height exactly."""
    under: tuple[Row, ...] = field(default=(), repr=False, compare=False)
    """The labels to print again if this row starts a page."""
    first: Row | None = field(default=None, repr=False, compare=False)
    """The same row with the names of its groups, if it needs them to start a page."""
    heads: tuple[tuple[int, int], ...] = field(default=(), repr=False, compare=False)
    """The labels above this row that hold for it too, from the outside: the row of the
    body and the column where each stands. Like `under`, but all on one page."""
    divided: bool = field(default=False, repr=False, compare=False)
    """It is longer than a page, so Word may end a page inside it."""


@dataclass(frozen=True, slots=True)
class Page:
    """Paper and base font. Margins are top, right, bottom, left in inches."""

    size: Literal["letter", "a4"] = "letter"
    orientation: Literal["landscape", "portrait"] = "landscape"
    margins: tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0)
    font: str = "Courier New"
    font_size: float = 9.0
    screen_font: str | None = "system"
    screen_size: float | None = 10.0
    """On a screen. None if ``font`` or ``font_size`` was set, which then counts."""
    pad_side: float = 5.4
    paper: tuple[float, float] | None = None
    """Width and height in inches, if another document says how large its paper is."""

    @property
    def on_screen(self) -> Page:
        """The same page for a screen: the font of the computer, and larger text."""
        return replace(
            self,
            font=self.screen_font or self.font,
            font_size=self.screen_size or self.font_size,
        )

    @property
    def twips(self) -> tuple[int, int]:
        """Width and height of the paper in 1/20 pt."""
        if self.paper:
            return round(self.paper[0] * 1440), round(self.paper[1] * 1440)
        short, long = {"letter": (12240, 15840), "a4": (11906, 16838)}[self.size]
        return (long, short) if self.orientation == "landscape" else (short, long)

    @property
    def margin_twips(self) -> tuple[int, int, int, int]:
        top, right, bottom, left = (round(m * 1440) for m in self.margins)
        return top, right, bottom, left

    @property
    def available(self) -> float:
        """Room for the columns in inches."""
        paper = {"letter": (8.5, 11.0), "a4": (8.27, 11.69)}[self.size]
        width = paper[1] if self.orientation == "landscape" else paper[0]
        width = self.paper[0] if self.paper else width
        return width - self.margins[1] - self.margins[3]


@dataclass(frozen=True, slots=True)
class Line:
    """One line above or below the table."""

    text: Text
    look: Look = PLAIN


@dataclass(frozen=True, slots=True)
class Band:
    """One line at the top or bottom of the paper."""

    left: Text = ()
    center: Text = ()
    right: Text = ()
    look: Look = PLAIN

    @property
    def slots(self) -> tuple[tuple[Align, Text], ...]:
        """The places that hold text, and all three if the centre has a neighbour."""
        every: tuple[tuple[Align, Text], ...] = (
            ("left", self.left),
            ("center", self.center),
            ("right", self.right),
        )
        if self.center and (self.left or self.right):
            return every  # else the centre is not the middle of the page
        return tuple(slot for slot in every if slot[1])


@dataclass(frozen=True, slots=True)
class Gaps:
    """Empty lines around the parts of a table."""

    title_above: int = 1
    title_below: int = 1
    section_above: int = 1
    section_below: int = 1
    notes_above: int = 0


@dataclass(frozen=True, slots=True)
class Table:
    """One table that starts on a page of its own. A file holds one or more."""

    page: Page
    widths: tuple[float, ...]
    header: tuple[Row, ...] = ()
    body: tuple[Row, ...] = ()
    titles: tuple[Line, ...] = ()
    notes: tuple[Line, ...] = ()
    page_header: tuple[Band, ...] = ()
    page_footer: tuple[Band, ...] = ()
    gaps: Gaps = field(default_factory=Gaps)
    indent: float = field(default=12.0)
    """Points for one level of indent."""
    continued: str = ""
    """Stands behind the label of the page where this table goes on."""
    sheet: str = ""
    """The value of the page columns, for the name of a sheet in Excel."""
    place: Align = "center"
    """Where the table stands between the margins."""
    panel: int = 0
    """0 for a table that starts here, 1 and more for one that goes on: with the
    columns that did not fit beside the first ones, or with more rows."""
    goes_on: bool = False
    """Does it belong to the same report as the table before it in the file? Each value
    of ``pages=`` has a table of its own."""
    thousands: frozenset[int] = frozenset()
    """The columns in which 1,234 is surely 1234. In a text it can be 1.234."""
    commas: frozenset[int] = frozenset()
    """The columns in which 1,5 is one and a half."""
    repeated: bool = False
    """Do the names stand on every line? Then Excel gets no empty rows, which would end
    a filter."""
    labels: int = 0
    """How many of the first columns name the rows."""
    foot: int = 0
    """How many of the last rows of the body are notes, as ``great_tables`` has them."""
    strips: tuple[Strip, ...] = ()
    """The parts of a page from ``one_page()``, from top to bottom. Such a table has
    only titles and notes of its own, no header and no body."""

    @property
    def every(self) -> tuple[Table, ...]:
        """This table and those inside it."""
        return (self, *(table for strip in self.strips for table in strip.tables))

    @property
    def name(self) -> str:
        """The first title, for the properties of a file. ``""`` without one."""
        if self.titles:
            return "".join(piece.text for piece in self.titles[0].text)
        rows = (row for row in self.header if row.kind == "title")
        return next((row.cells[0].plain for row in rows), "")

    @property
    def about(self) -> str:
        """All titles in one line, for readers who hear the table."""
        return " ".join(self._titles)

    @property
    def entry(self) -> str:
        """All titles in one line, for a list of tables: ``Table 1, Age by arm``."""
        return ", ".join(filter(None, (" ".join(t.split()) for t in self._titles)))

    @property
    def _titles(self) -> list[str]:
        rows = [row.cells[0].text for row in self.header if row.kind == "title"]
        texts = [line.text for line in self.titles] or rows
        return ["".join(piece.text for piece in text) for text in texts]

    @property
    def closing(self) -> Border | None:
        """The line below the last row, if it is the same below all its cells.

        Every page on which the table goes on ends with it.
        """
        rows = self.body[: len(self.body) - self.foot]
        found = {cell.look.border_bottom for cell in rows[-1].cells} if rows else set()
        return found.pop() if len(found) == 1 else None

    @property
    def edges(self) -> tuple[int, ...]:
        """Right edge of each column in 1/20 pt, the same for every format."""
        out, at = [], 0.0
        for width in self.widths:
            at += width * 1440
            out.append(round(at))
        return tuple(out)

    @property
    def start(self) -> int:
        """Where the table begins, in 1/20 pt from the left margin.

        A table that is too wide starts at the margin, so nothing is lost on the left.
        """
        _, right, _, left = self.page.margin_twips
        free = self.page.twips[0] - left - right - (self.edges or (0,))[-1]
        part = {"left": 0.0, "right": 1.0}.get(self.place, 0.5)
        return max(0, round(free * part))

    @property
    def label_above(self) -> int:
        """The empty lines above the label of a page. That of a title is enough."""
        return 0 if self.titles and self.gaps.title_below else self.gaps.section_above

    @property
    def notes_start(self) -> int:
        """The notes begin below the left edge of the table, and may go on beside it.

        They have at least half of the page. Without a table they begin at the margin.
        """
        _, right, _, left = self.page.margin_twips
        most = (self.page.twips[0] - left - right) // 2
        return min(self.start, most) if self.widths else 0

    def title_room(self, look: Look) -> tuple[int, int]:
        """Where a title or the label of a page begins and ends, as ``start``.

        Above a narrow table it uses the free width of the page. In the centre that is
        the whole width. Else it begins or ends where the table does, and has at least
        half of the page.
        """
        _, right, _, left = self.page.margin_twips
        page, end = self.page.twips[0] - left - right, self.start + self.edges[-1]
        if self.edges[-1] > page - 20:  # The widths of a full page are rounded.
            return self.start, end
        if look.align == "center":
            return 0, page
        if look.align == "right":
            return 0, max(end, page - page // 2)
        return self.notes_start, page


@dataclass(frozen=True, slots=True)
class Strip:
    """Tables beside each other, or only one.

    The margins of the page of each one are the edges of its place.
    """

    tables: tuple[Table, ...]
    gap: int = 0
    """Empty lines above."""

    @property
    def columns(self) -> tuple[float, ...]:
        """The width of each place in inches, and of the space between two."""
        out: list[float] = []
        for table in self.tables:
            out += [BESIDE] * bool(out) + [table.page.available]
        return tuple(out)
