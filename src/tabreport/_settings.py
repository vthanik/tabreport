"""What a report has been told, worked out on its data, before it is laid out."""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, Literal, cast

from ._conditions import Mask
from ._lines import DEFAULT
from ._model import Align, Border, Page

COLUMN_ONLY = ("width", "wrap")
"""Settings of `Style` that are for whole columns."""
AROUND = ("title", "footnote", "page_header", "page_footer")
"""The parts that a figure has too."""

Part = Literal[
    "body",
    "header",
    "spanner",
    "group",
    "section",
    "title",
    "footnote",
    "page_header",
    "page_footer",
]
Path = tuple[str, ...]
"""The texts of a label and of those above it, from the top."""


@dataclass(frozen=True, slots=True)
class Style:
    """How some cells look. ``settings`` holds only what was said."""

    settings: Mapping[str, Any]
    columns: tuple[str, ...] | None = None
    rows: Mask | tuple[int, ...] | None = None
    """For a title, the numbers of its lines."""
    cells: Mapping[str, Mask] | None = None
    part: Part = "body"
    paths: tuple[Path, ...] = ()
    """The labels over several columns that are meant."""

    def hits(self, column: str) -> Mask | bool:
        if self.cells is not None:
            return self.cells.get(column, False)
        if self.columns is not None and column not in self.columns:
            return False
        return True if self.rows is None else cast(Mask, self.rows)


@dataclass(frozen=True, slots=True)
class Note:
    """A note with a mark, and the place it marks."""

    text: str
    part: Part
    columns: tuple[str, ...] | None = None
    rows: Mask | None = None
    paths: tuple[Path, ...] = ()


@dataclass(frozen=True, slots=True)
class Spanner:
    """A label over columns, or over other labels."""

    path: Path
    parts: tuple[str | Spanner, ...]
    n: tuple[str, ...] = ()
    """The line with the number of subjects, for each page, or the whole label."""

    @property
    def label(self) -> str:
        return self.path[-1]

    def columns(self) -> Iterator[str]:
        for part in self.parts:
            if isinstance(part, str):
                yield part
            else:
                yield from part.columns()

    def texts(self) -> Iterator[str]:
        yield from (self.label, *self.n)
        for part in self.parts:
            if isinstance(part, Spanner):
                yield from part.texts()


@dataclass(frozen=True, slots=True)
class Leaf:
    """The rows that start on a page of their own."""

    rows: tuple[int, ...]
    label: str = ""
    """The line above the column headers, such as ``Sex: F``."""
    values: Mapping[str, str] = field(default_factory=dict)
    """The values of the page columns, for ``{SEX}`` in a title or a file name."""
    whole: str = ""
    """The label with every page column, also those that the title names."""


def _stands_in(short: str, text: str) -> bool:
    """Is it a word of the text? ``AEs`` is the plural of ``AE``."""
    return bool(re.search(rf"(?<!\w){re.escape(short)}s?(?!\w)", text))


def _abbreviations(short: Mapping[str, str]) -> tuple[str, ...]:
    """One line from A to Z: ``Abbreviations: CI, confidence interval; SD, ...``."""
    if not short:
        return ()
    order = sorted(short, key=lambda name: (name.lower(), name.swapcase()))
    head = "Abbreviations" if len(order) > 1 else "Abbreviation"
    texts = "; ".join(f"{name}, {short[name]}" for name in order)
    return (f"{head}: {texts}.".replace("{", "{{").replace("}", "}}"),)


@dataclass(frozen=True, slots=True)
class Settings:
    """Everything that the layout must know."""

    columns: tuple[tuple[str, str], ...] = ()
    """The columns that are printed, from left to right, with their labels."""
    texts: Mapping[str, list[str]] = field(default_factory=dict)
    """The printed text of every row, for each column that is printed or a section."""
    kinds: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    """What each cell of a column holds, if the data say it: ``"mean sd"``."""
    sides: Mapping[str, str] = field(default_factory=dict)
    """How each column stands if the user says nothing."""
    n: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    """The line with the number of subjects of a column, for each page. If the label
    has ``{n}`` itself, the whole label."""
    spanners: tuple[Spanner, ...] = ()
    headed: bool = True
    """Are the labels printed?"""
    leaves: tuple[Leaf, ...] = (Leaf(()),)
    indent: tuple[int, ...] | None = None
    row_labels: str | None = None
    groups: tuple[str, ...] = ()
    """The section columns, from the outer to the inner one."""
    in_column: frozenset[str] = frozenset()
    """Those that print their values in a column of their own."""
    repeated: frozenset[str] = frozenset()
    """Those of them that print each value on every line."""
    unseen: frozenset[str] = frozenset()
    """Those whose values are not printed."""
    section_cells: Mapping[str, Mapping[str, Sequence[str]]] = field(
        default_factory=dict
    )
    """For a section, the texts beside its names, by the column that they stand in."""
    one_line: frozenset[int] = frozenset()
    """The rows that are alone in their section and print its name themselves."""
    apart: frozenset[int] = frozenset()
    """The rows of the data with an empty line above them."""
    ruled: frozenset[int] = frozenset()
    """Those where an outer block starts, for a line between row groups."""
    heads: frozenset[str] = frozenset()
    """The columns of the row labels. Their headers stand above text."""
    wide: frozenset[int] = frozenset()
    """The rows whose label may go over the columns beside it."""
    blocks: tuple[int, ...] | None = None
    """For each row, the block that a page break should not divide."""
    titles: tuple[str, ...] = ()
    title_in_line: bool | Literal["number"] = False
    """The first two lines of the title on one line: ``Table 1. Age by arm``.
    ``"number"``: only if the first one is a number, such as "Table 1"."""
    title_below: bool = False
    """The title of a figure stands below it, as in articles."""
    notes: tuple[str, ...] = ()
    short: Mapping[str, str] = field(default_factory=dict)
    """Short forms and their meanings, for one line below the notes with a mark."""
    listed: Mapping[str, str] = field(default_factory=dict)
    """Short forms of the theme. Only those that stand in the table are printed."""
    drawn: tuple[str, ...] = ()
    """The texts in a plot or in a table with its own look, to look for short forms."""
    theme_notes: tuple[str, ...] = ()
    """Notes of the theme, the last ones: ``Source: ADAE. {program}``."""
    marked: tuple[Note, ...] = ()
    styles: tuple[Style, ...] = ()
    page: Page = field(default_factory=Page)
    basic_fonts: bool = False
    """For RTF: only Arial, Times New Roman and Courier New."""
    page_header: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    page_footer: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    continued: str = "(continued)"
    panels: tuple[tuple[str, ...], ...] = ()
    """The columns of each page. Empty: as many as fit."""
    repeat_columns: tuple[str, ...] | None = None
    lines: Mapping[str, Border] = field(default_factory=lambda: DEFAULT)
    width: float | str | None = None
    """Of the table: inches, or a share of the text width such as ``"100%"``."""
    place: Align | None = None
    footnote_place: Literal["page", "table", "one page"] = "page"
    """Below what the notes stand. On a screen there is only the table. ``"one page"``:
    below the table, and at the foot of every page if it has several."""
    thousands: frozenset[str] = frozenset()
    """Columns of numbers that we printed with a comma between the thousands."""
    commas: frozenset[str] = frozenset()
    """Columns of numbers that we printed with a decimal comma."""
    empty_text: str = "No data"
    """What a page without any row prints, or a section without records."""
    empty_place: Literal["top", "middle"] = "top"
    """Where it stands on such a page of a file."""
    empty_headed: bool = True
    """Does such a page have the column headers?"""
    numbers: Literal["decimal", "bracket", "right"] = "decimal"
    """What stands below each other in columns of numbers if the user says nothing."""

    @property
    def last_notes(self) -> tuple[str, ...]:
        """The line of abbreviations, if there is one."""
        listed = {k: v for k, v in self.listed.items() if k not in self.short}
        if listed:
            printed = "\n".join(self._printed())
            listed = {k: v for k, v in listed.items() if _stands_in(k, printed)}
        return _abbreviations({**listed, **self.short})

    def _printed(self) -> Iterator[str]:
        """Every text that a reader sees, apart from the page header and footer."""
        yield from (*self.titles, *self.notes, *self.theme_notes, *self.drawn)
        yield from (note.text for note in self.marked)
        for leaf in self.leaves:
            yield from (leaf.label, *leaf.values.values())
            yield from () if leaf.rows else (self.empty_text,)
        rows = [i for leaf in self.leaves for i in leaf.rows]
        beside = [
            cells for one in self.section_cells.values() for cells in one.values()
        ]
        cells = [self.texts[name] for name in (*self.shown, *self.in_rows)]
        for texts in (*cells, *beside):
            yield from {texts[i] for i in rows}
        if self.headed:
            yield from (label for _, label in self.columns)
            yield from (line for lines in self.n.values() for line in lines)
            yield from (text for one in self.spanners for text in one.texts())

    @property
    def in_rows(self) -> tuple[str, ...]:
        """The sections whose values are printed as rows above their rows."""
        hidden = self.in_column | self.unseen
        return tuple(name for name in self.groups if name not in hidden)

    @property
    def shown(self) -> list[str]:
        """The columns that are printed, in order."""
        return [name for name, _ in self.columns]

    @property
    def host(self) -> str:
        """The column that names the rows: the first one that is not a section."""
        shown = self.shown
        return next((name for name in shown if name not in self.in_column), shown[0])

    def on_pages(self, at: Sequence[int]) -> Settings:
        """Only these pages, with their numbers of subjects.

        A note for a row of another page goes too.
        """

        def some(spanner: Spanner) -> Spanner:
            parts = tuple(p if isinstance(p, str) else some(p) for p in spanner.parts)
            n = tuple(spanner.n[i] for i in at) if spanner.n else ()
            return replace(spanner, parts=parts, n=n)

        every = {row for leaf in self.leaves for row in leaf.rows}
        leaves = tuple(self.leaves[i] for i in at)
        gone = every.difference(*(leaf.rows for leaf in leaves))

        def only_there(note: Note) -> bool:
            rows = {i for i in every if note.rows is not None and note.rows[i]}
            return bool(rows) and rows <= gone

        return replace(
            self,
            leaves=leaves,
            marked=tuple(one for one in self.marked if not only_there(one)),
            n={name: tuple(lines[i] for i in at) for name, lines in self.n.items()},
            spanners=tuple(map(some, self.spanners)),
        )
