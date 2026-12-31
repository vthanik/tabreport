"""What the steps of a report have said, before any of it is worked out."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any, Literal, cast

from ._frame import Mask
from ._lines import DEFAULT
from ._model import Align, Border, Page

COLUMN_ONLY = ("width", "wrap", "indent_by", "align_by", "format", "missing")
"""Settings of `Style` that are for whole columns."""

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
    "table",
]


@dataclass(frozen=True, slots=True)
class Style:
    """One ``.style()`` step. ``settings`` holds only what the user named."""

    settings: Mapping[str, Any]
    columns: tuple[str, ...] | None = None
    rows: Mask | tuple[int, ...] | None = None
    """For a title or footnote, the numbers of its lines."""
    cells: Mapping[str, Mask] | None = None
    part: Part = "body"
    labels: tuple[str, ...] = ()
    """The headings that ``spanner=`` names."""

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
    labels: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Spanner:
    """A heading over columns, or over other headings."""

    label: str
    parts: tuple[str | Spanner, ...]

    def columns(self) -> Iterator[str]:
        for part in self.parts:
            if isinstance(part, str):
                yield part
            else:
                yield from part.columns()


@dataclass(frozen=True, slots=True)
class Split:
    """One section for each value of a column."""

    column: str
    label: str
    show_n: Mapping[Any, Mapping[str, Any]] = field(default_factory=dict)
    note: str | None = None


AROUND = ("title", "footnote", "page_header", "page_footer")
"""The parts that a figure has too."""
SPACING = {
    "title": (1, 1),
    "header": (0, 0),
    "body": (0, 0),
    "section": (1, 1),
    "footnote": (0, 0),
}
"""Empty lines above and below each part, if the user says nothing."""


@dataclass(frozen=True, slots=True)
class Settings:
    """Everything the steps of a report have said so far."""

    columns: tuple[tuple[str, str], ...]
    titles: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()
    first_notes: tuple[str, ...] = ()
    last_notes: tuple[str, ...] = ()
    """Notes below those with a mark."""
    own_notes: tuple[str, ...] = ()
    """Notes on a page of their own."""
    marked: tuple[Note, ...] = ()
    show_n: Mapping[str, Any] = field(default_factory=dict)
    show_n_text: str = "N={n}"
    groups: tuple[str, ...] = ()
    display: Literal["row", "column", "repeat"] = "row"
    blank_line: bool | tuple[str, ...] = True
    """``True``: between all groups. Names: only between the groups of these columns."""
    spanners: tuple[Spanner, ...] = ()
    split: Split | None = None
    section: str | None = None
    """The section line of a table that is one section."""
    styles: tuple[Style, ...] = ()
    page: Page = field(default_factory=Page)
    basic_fonts: bool = False
    """For RTF: only Arial, Times New Roman and Courier New."""
    page_header: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    page_footer: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    keep_together: tuple[str, ...] | Literal[True] = ()
    keep_rows: tuple[int, int] | None = None
    """Rows of a block before and after a page break in it. None: no break in it."""
    rows_per_page: int | None = None
    continuation: str = ""
    repeat_groups: bool | str | None = None
    """The headings of a group again on the next page, or the words after them. None:
    if the table has rows for its groups."""
    view: int | Literal["all"] | None = None
    """The rows of a page on the screen. None: pages only for a long table."""
    panels: int | tuple[tuple[str, ...], ...] = 1
    """How many sets of columns, or the columns of each."""
    repeat_columns: tuple[str, ...] | None = None
    lines: Mapping[str, Border] = field(default_factory=lambda: DEFAULT)
    spacing: Mapping[str, tuple[int, int]] = field(default_factory=lambda: SPACING)
    stripe: tuple[str | None, str | None] = (None, None)
    full_width: bool = False
    place: Align | None = None
    row_height: float | None = None
    decimal_mark: str | None = None
    footnote_marks: Literal["letters", "numbers", "symbols"] = "letters"
    footnote_place: Literal["page", "table"] = "page"
    """Below what the notes stand. On a screen there is only the table."""
    empty_text: str = "No data available to report"
    numbers: Literal["decimal", "center"] = "decimal"
    """How columns of numbers stand if the user says nothing."""

    @property
    def headings(self) -> tuple[str, ...]:
        """The columns whose values are printed as rows above their group."""
        return self.groups if self.display == "row" else ()

    @property
    def shown(self) -> list[str]:
        """The columns that are printed, in order."""
        hidden = {*self.headings, self.split.column if self.split else None}
        return [name for name, _ in self.columns if name not in hidden]
