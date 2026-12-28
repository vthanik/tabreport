"""What the steps of a report have said, before any of it is worked out."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any, Literal

from ._frame import Mask
from ._lines import DEFAULT
from ._model import Border, Page

COLUMN_ONLY = ("width", "indent_by", "format", "missing")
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
    rows: Mask | None = None
    cells: Mapping[str, Mask] | None = None
    part: Part = "body"
    labels: tuple[str, ...] = ()
    """The headings that ``spanner=`` names."""

    def hits(self, column: str) -> Mask | bool:
        if self.cells is not None:
            return self.cells.get(column, False)
        if self.columns is not None and column not in self.columns:
            return False
        return True if self.rows is None else self.rows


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
    big_n: Mapping[Any, Mapping[str, Any]] = field(default_factory=dict)


SPACING = {"title": (1, 1), "body": (0, 0), "section": (1, 1), "footnote": (0, 0)}
"""Empty lines above and below each part, if the user says nothing."""


@dataclass(frozen=True, slots=True)
class Settings:
    """Everything the steps of a report have said so far."""

    columns: tuple[tuple[str, str], ...]
    titles: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()
    marked: tuple[Note, ...] = ()
    big_n: Mapping[str, Any] = field(default_factory=dict)
    big_n_text: str = "N={n}"
    groups: tuple[str, ...] = ()
    display: Literal["row", "column"] = "row"
    blank_line: bool = True
    spanners: tuple[Spanner, ...] = ()
    split: Split | None = None
    styles: tuple[Style, ...] = ()
    page: Page = field(default_factory=Page)
    page_header: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    page_footer: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    keep_together: tuple[str, ...] = ()
    continuation: str = ""
    panels: int = 1
    repeat_columns: tuple[str, ...] | None = None
    lines: Mapping[str, Border] = field(default_factory=lambda: DEFAULT)
    spacing: Mapping[str, tuple[int, int]] = field(default_factory=lambda: SPACING)
    stripe: tuple[str | None, str | None] = (None, None)
    full_width: bool = False
    decimal_mark: str | None = None
    footnote_marks: Literal["letters", "numbers", "symbols"] = "letters"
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
