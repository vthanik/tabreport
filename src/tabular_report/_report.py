"""``Report``: the data, the steps, and ``save``."""

from __future__ import annotations

import os
import tempfile
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import IO, TYPE_CHECKING, Any, Literal, get_args

import narwhals as nw

from . import _direct, _figure, _values
from ._bands import as_band
from ._colors import as_hex
from ._errors import InputError, TabularReportError, warn
from ._frame import Frame
from ._great_tables import Styled, from_great_tables, lay_out
from ._lines import as_border, as_lines
from ._measure import FAMILIES, family
from ._model import Align, Table, VAlign
from ._quarto import can_click, in_quarto, quarto_target
from ._resolve import notes_page, resolve
from ._settings import (
    COLUMN_ONLY,
    SPACING,
    Note,
    Part,
    Settings,
    Spanner,
    Split,
    Style,
)
from ._text import line

if TYPE_CHECKING:
    import polars as pl
    from great_tables import GT
    from matplotlib.axes import Axes
    from matplotlib.figure import Figure
    from narwhals.typing import IntoDataFrame
    from plotnine import ggplot

    from ._direct import SupportsReport


_SIDES = ("top", "bottom", "left", "right")
_EDGES = tuple(f"border_{side}" for side in _SIDES)
_PADS = tuple(f"pad_{side}" for side in _SIDES)
_TEXT = ("bold", "italic", "underline", "color", "background", "font", "size")
_ACCEPTS: dict[Part, tuple[str, ...]] = {
    "body": (*_TEXT, "align", "valign", *_EDGES, *_PADS, *COLUMN_ONLY),
    "header": (*_TEXT, "align", "valign", *_EDGES, *_PADS),
    "spanner": (*_TEXT, "align", "valign", *_EDGES, *_PADS),
    "group": (*_TEXT, "align", *_EDGES, *_PADS),
    "section": (*_TEXT, "align", *_EDGES[:2], *_PADS),
    "title": (*_TEXT, "align", *_EDGES[:2]),
    "footnote": (*_TEXT, "align", *_EDGES[:2]),
    "page_header": (*_TEXT, "border_bottom"),
    "page_footer": (*_TEXT, "border_top"),
    "table": _EDGES,
}
"""What ``style()`` can change in each part."""
_WITH_ROWS = ("body", "group", "section")
_WITH_COLUMNS = ("body", "header", "spanner", "group")
_AROUND = ("title", "footnote", "page_header", "page_footer")
"""The parts that a figure has too."""


class Report:
    """Lay out a data frame or a ``great_tables`` table on pages.

    Every step returns a new report, so steps can be chained::

        (
            tr.Report(sales, columns={"product": "Product", "units": "Units"})
            .title("Sales by product")
            .save("sales.pdf", "sales.docx")
        )

    A ``great_tables`` table keeps its look. ``.title()``, ``.footnote("text")``,
    ``.page()``, ``.pipe()`` and ``.save()`` work on it. Labels, cell styles and
    groups are changed in ``great_tables``.

    Args:
        data: A pandas, Polars or other data frame, with one row for each row of the
            table. Or a finished ``great_tables`` table.
        columns: Which columns to print, in which order, and their labels: ``{"name
            in the data": "Label"}``. With a list of names, or without it, the label is
            the one that a pandas data frame has in ``df.attrs["labels"]``, or else the
            name. Without it, every column is printed.
    """

    __slots__ = ("_figure", "_frame", "_says", "_styled")

    def __init__(
        self,
        data: IntoDataFrame | GT | Report | SupportsReport,
        columns: Mapping[str, str] | Sequence[str] | None = None,
    ) -> None:
        self._figure: _figure.Figure | None = None
        data, said = _direct.unpacked(data, _direct.TABLE)
        columns = said.get("columns") if columns is None else columns
        if isinstance(data, Report):
            self._take(data, said, columns)
            return
        first = _over(Settings(columns=()), said)
        if type(data).__module__.split(".")[0] == "great_tables":
            if columns is not None:
                raise _styled("Report(columns=)")
            self._styled: Styled | None = from_great_tables(data)
            self._says = replace(first, page=self._styled.page)
            return
        self._styled = None
        self._frame = Frame(data)
        self._says = replace(first, columns=self._labelled(columns))

    def _take(
        self,
        other: Report,
        said: Mapping[str, Any],
        columns: Mapping[str, str] | Sequence[str] | None,
    ) -> None:
        """Become a copy of a finished report. What is said here wins."""
        self._styled, self._figure = other._styled, other._figure
        if self._styled is None and self._figure is None:
            self._frame = other._frame
        self._says = _over(other._says, said)
        if columns is not None:
            self._need_frame("Report(columns=)")
            self._says = replace(self._says, columns=self._labelled(columns))

    def _labelled(
        self, columns: Mapping[str, str] | Sequence[str] | None
    ) -> tuple[tuple[str, str], ...]:
        """The columns that are printed, with their labels."""
        if columns is None:
            labels = self._own_labels(self._data.names)
        elif isinstance(columns, Mapping):
            labels = dict(columns)
        elif isinstance(columns, str):
            raise InputError(f"columns= needs a list: columns=[{columns!r}].")
        else:
            labels = self._own_labels(columns)
            if len(labels) != len(columns):
                raise InputError("columns= names a column twice.")
        if not labels:
            raise InputError("columns= is empty, so there is nothing to print.")
        for name, label in labels.items():
            self._data.check(name, "columns=")
            if not isinstance(label, str):
                raise InputError(f"The label of column {name!r} must be text.")
        return tuple(labels.items())

    def _own_labels(self, names: Iterable[str]) -> dict[str, str]:
        return {name: self._data.labels.get(name, name) for name in names}

    def _with(self, **changes: Any) -> Report:
        new = object.__new__(type(self))
        new._styled, new._figure = self._styled, self._figure
        if self._styled is None and self._figure is None:
            new._frame = self._frame
        new._says = replace(self._says, **changes)
        return new

    @property
    def _data(self) -> Frame:
        self._need_frame("This step")
        return self._frame

    def _need_frame(self, step: str) -> None:
        if self._styled is not None:
            raise _styled(step)
        if self._figure is not None:
            raise InputError(f"{step} is for a table, and this is a figure.")

    def __repr__(self) -> str:
        """The table as text. A terminal and ``print()`` show it."""
        from ._formats.console import render

        says = self._says
        if self._figure is not None:
            count = len(self._figure.plots)
            what = f"{count} figures" if count > 1 else "1 figure"
            return "\n".join([f"<Report: {what}>", *(f"  {t}" for t in says.titles)])
        page = replace(says.page, font="Courier New")  # Every letter is equally wide.
        text = render(self._with(page=page)._whole(panels=False), says.view)
        if self._styled is not None:
            return text
        used = {*says.shown, *says.groups, says.split.column if says.split else None}
        hidden = [n for n in self._data.names if n not in used]
        return f"{text}\nColumns not shown: {', '.join(hidden)}" if hidden else text

    def _checked(self, step: str) -> Report:
        """Stop if a step hides too much."""
        says = self._says
        if says.split and says.split.column in says.groups:
            raise InputError(
                f"{step}: column {says.split.column!r} cannot be used in both groups() "
                "and split_by()."
            )
        if not says.shown:
            raise InputError(f"{step}: no other column is left to print.")
        return self

    # ---- steps --------------------------------------------------------------

    def title(self, *lines: str) -> Report:
        """The title lines above the table.

        They are printed again on every page. A second call replaces the first.

        Args:
            lines: Each text is one line. ``{{`` prints a curly bracket.
        """
        return self._with(titles=_lines(lines, "title()"))

    def footnote(
        self,
        *lines: str,
        rows: Mapping[str, Any]
        | pl.Expr
        | Callable[[Any], Any]
        | int
        | Sequence[int]
        | None = None,
        columns: str | Sequence[str] | None = None,
        spanner: str | Sequence[str] | None = None,
        part: Literal["header", "group", "section", "title"] | None = None,
        own_page: bool = False,
    ) -> Report:
        """Lines under the table. Every call adds lines.

        Without a place, the text is a plain line. With a place, the note gets a mark,
        and the mark is printed there too. The same text in two places has one mark.

        Args:
            lines: The text. Each one is a note of its own.
            rows: Marks the first cell of these rows, such as ``{"stat": "Mean"}``. With
                ``columns=``, it marks the cells where both meet.
            columns: Marks the header of these columns. One name or a list.
            spanner: Marks a heading over columns, by its text.
            part: Marks another place: the group headings, the section line or the
                title.
            own_page: Prints these lines on a page of their own after the table, so that
                many long notes do not take the room of its rows. For lines without a
                place.
        """
        texts = _lines(lines, "footnote()")
        plain = all(x is None for x in (rows, columns, spanner, part))
        if own_page:
            if not plain:
                raise InputError("footnote(): own_page= is for lines without a place.")
            return self._with(own_notes=(*self._says.own_notes, *texts))
        if plain:
            return self._with(notes=(*self._says.notes, *texts))
        if part not in (None, "header", "group", "section", "title"):
            raise InputError(
                "footnote(): part= is 'header', 'group', 'section' or 'title'."
            )
        self._need_frame("footnote() with a place")
        if part is None and rows is None and spanner is None:
            part = "header"
        place = self._place("footnote()", rows, columns, spanner, part)
        marked = tuple(Note(text, *place) for text in texts)
        return self._with(marked=(*self._says.marked, *marked))

    def _place(
        self, step: str, rows: Any, columns: Any, spanner: Any, part: Any
    ) -> tuple[Part, tuple[str, ...] | None, Any, tuple[str, ...]]:
        """The part, columns, rows and headings that a step names, checked."""
        if spanner is not None:
            if part is not None:
                raise InputError(f"{step}: use spanner= or part=, not both.")
            part = "spanner"
        where: Part = part or "body"
        if where not in _ACCEPTS or (part == "spanner" and spanner is None):
            known = ", ".join(repr(name) for name in _ACCEPTS if name != "spanner")
            raise InputError(f"{step}: part= is one of {known}.")
        by_line = step == "style()" and where in ("title", "footnote")
        if rows is not None and not by_line and where not in _WITH_ROWS:
            raise InputError(f"{step}: rows= cannot be used with a {where}.")
        if columns is not None and where not in _WITH_COLUMNS:
            raise InputError(f"{step}: columns= cannot be used with a {where}.")
        labels = (spanner,) if isinstance(spanner, str) else tuple(spanner or ())
        if columns is not None:
            columns = (columns,) if isinstance(columns, str) else tuple(columns)
            for name in columns:
                self._data.check(name, step)
        if rows is None:
            return where, columns, None, labels
        if by_line:
            return where, columns, _numbers(rows, where), labels
        return where, columns, self._data.rows(rows), labels

    def big_n(self, counts: Mapping[str, Any], text: str | None = None) -> Report:
        """The number of subjects under a column label, such as ``N=86``.

        A second call changes only what it names.

        Args:
            counts: The number for each column: ``{"placebo": 86, "drug_50": 96}``.
            text: What is printed, with ``{n}`` for the number. Default: ``"N={n}"``.
        """
        self._need_frame("big_n()")
        shown = [name for name, _ in self._says.columns]
        for name in counts:
            self._data.check(name, "big_n()")
            if name not in shown:
                raise InputError(f"big_n(): column {name!r} is not shown.")
        if text is not None and "{n}" not in text:
            raise InputError("big_n(): text= must hold {n}, as in 'N={n}'.")
        return self._with(
            big_n={**self._says.big_n, **counts},
            big_n_text=text or self._says.big_n_text,
        )

    def groups(
        self,
        *columns: str,
        display: Literal["row", "column", "repeat"] = "row",
        blank_line: bool | str | Sequence[str] | None = None,
    ) -> Report:
        """Say which rows belong together, and how the name of their group prints.

        The rows must already be in order. A second call replaces the first.

        Args:
            columns: The columns that hold the groups. With several, the first is the
                outer group.
            display: ``"row"`` prints a heading above each group. ``"column"`` keeps the
                columns and prints each value once, as in a listing. ``"repeat"`` keeps
                the columns and prints the value in every row.
            blank_line: An empty line between two groups. If you do not say, there is
                one between groups with headings, and none in a listing. The name of one
                of the columns puts it only between the groups of that column.
        """
        self._need_frame("groups()")
        if not columns:
            raise InputError("groups() needs the name of a column.")
        for name in columns:
            self._data.check(name, "groups()")
        if len(set(columns)) < len(columns):
            raise InputError("groups() names a column twice.")
        if display not in ("row", "column", "repeat"):
            raise InputError("groups(): display= is 'row', 'column' or 'repeat'.")
        blank: bool | tuple[str, ...]
        if blank_line is None or isinstance(blank_line, bool):
            blank = display == "row" if blank_line is None else blank_line
        else:
            blank = (blank_line,) if isinstance(blank_line, str) else tuple(blank_line)
            for name in blank:
                if name not in columns:
                    raise InputError(
                        f"groups(): blank_line={name!r} is not one of the groups: "
                        f"{', '.join(columns)}."
                    )
        new = self._with(groups=columns, display=display, blank_line=blank)
        return new._checked("groups()")

    def style(
        self,
        *,
        rows: Mapping[str, Any]
        | pl.Expr
        | Callable[[Any], Any]
        | int
        | Sequence[int]
        | None = None,
        columns: str | Sequence[str] | None = None,
        cells: pl.Expr | Callable[[Any], Any] | None = None,
        spanner: str | Sequence[str] | None = None,
        part: Literal[
            "body",
            "header",
            "group",
            "section",
            "title",
            "footnote",
            "page_header",
            "page_footer",
            "table",
        ]
        | None = None,
        bold: bool | None = None,
        italic: bool | None = None,
        underline: bool | None = None,
        color: str | None = None,
        background: str | None = None,
        font: str | None = None,
        font_size: float | None = None,
        align: Literal["left", "center", "right", "decimal"] | None = None,
        valign: Literal["top", "middle", "bottom"] | None = None,
        border: str | None = None,
        border_top: str | None = None,
        border_bottom: str | None = None,
        border_left: str | None = None,
        border_right: str | None = None,
        padding: float | Mapping[str, float] | None = None,
        width: float | str | None = None,
        wrap: bool | None = None,
        indent_by: str | None = None,
        align_by: str | None = None,
        format: str | Callable[[Any], Any] | None = None,
        missing: str | None = None,
    ) -> Report:
        """How cells look. If two styles name the same thing, the later one wins.

        First say which cells, then how they look. Without a place, the style is for
        every cell of the body. What you leave out stays as it is.

        Args:
            rows: Which rows: ``{"column": value}``, a condition such as ``pl.col("n") >
                10``, or a function that gets the data frame. With ``part="title"`` or
                ``part="footnote"``, the number of a line, or a list of numbers.
            columns: Which columns. One name or a list. Also works with
                ``part="header"``.
            cells: Cells picked by their own values, in many columns at once:
                ``cs.numeric() < 0``, or ``lambda df: df[["a", "b"]] < 0``. It is used
                without the other places.
            spanner: One or more headings over columns, by their text.
            part: Another part of the table. ``"table"`` takes only borders, for the
                outer edges.
            bold: Bold text.
            italic: Italic text.
            underline: Underlined text.
            color: The colour of the text: a CSS name such as ``"navy"``, or
                ``"#1f4e79"``.
            background: The colour behind the text.
            font: Courier New, Arial or Times New Roman.
            font_size: In points.
            align: ``"decimal"`` puts the decimal points below each other. Columns of
                numbers and columns named in ``.big_n()`` have it already.
            valign: Where the text stands in a cell that is higher than the text.
            border: A line on all four sides, such as ``"1pt solid navy"``: how thick,
                what kind and which colour, in any order. The kinds are ``solid``,
                ``dashed``, ``dotted``, ``double`` and ``dashdot``. What you leave out
                is ``0.5pt``, ``solid`` and nearly black, so ``"1pt"`` is a solid,
                nearly black line. ``"none"`` takes the line away.
            border_top: The upper side only, written like ``border``, and it wins over
                ``border``.
            border_bottom: The lower side only.
            border_left: The left side only.
            border_right: The right side only.
            padding: The space between the text and the sides of the cell, in points:
                one number for all four sides, or ``{"top": 3, "left": 6}``. Default:
                5.4 left and right, and 3 above and below column labels.
            width: The width of whole columns, in inches, or such as ``"40%"`` of the
                page.
            wrap: ``False`` keeps the text of whole columns on one line. Other columns
                wrap first if the table is too wide.
            indent_by: A column of the data with the level of each row: 0, 1, 2.
            align_by: A column of the data that says which rows line up together, for
                numbers of ``align="decimal"``. Rows with the same value do, such as all
                rows with a mean. Default: all rows of a group.
            format: A number format such as ``",.2f"``, or a function that gets one
                value. For whole columns.
            missing: The text for a missing value. For whole columns.
        """
        if self._figure is None or part not in _AROUND:
            self._need_frame(f"style({'' if part is None else f'part={part!r}'})")
        said = {
            "bold": bold,
            "italic": italic,
            "underline": underline,
            "color": color,
            "background": background,
            "font": font,
            "size": font_size,
            "align": align,
            "valign": valign,
            **dict.fromkeys(_EDGES, border),
            "width": width,
            "wrap": wrap,
            "indent_by": indent_by,
            "align_by": align_by,
            "format": format,
            "missing": missing,
        }
        sides = (border_top, border_bottom, border_left, border_right)
        for name, value in zip(_EDGES, sides, strict=True):
            said[name] = border if value is None else value
        if padding is not None:
            said |= _padding(padding)
        said = {k: v for k, v in said.items() if v is not None}
        if not said:
            raise InputError("style() needs a setting, such as bold=True.")
        self._check_style(said)
        place = self._place("style()", rows, columns, spanner, part)
        if cells is None or place[0] != "body":
            self._check_part(place[0], said)
        whole = [k for k in COLUMN_ONLY if k in said]
        if whole and (rows is not None or cells is not None):
            other = "rows=" if rows is not None else "cells="
            raise InputError(
                f"style(): {whole[0]}= is for whole columns, so it cannot be used "
                f"with {other}."
            )
        if cells is not None:
            if any(x is not None for x in (rows, columns, spanner, part)):
                raise InputError(
                    "style(): cells= is used alone. To mark one column by the values "
                    "of another, use rows= with columns=."
                )
            one = Style(said, cells=self._data.cells(cells))
        else:
            where, names, mask, labels = place
            one = Style(said, names, mask, None, where, labels)
        return self._with(styles=(*self._says.styles, one))

    def _check_part(self, part: Part, said: Mapping[str, Any]) -> None:
        for name in said:
            if name not in _ACCEPTS[part]:
                shown = "font_size" if name == "size" else name
                shown = "padding" if name in _PADS else shown
                raise InputError(f"style(): {shown}= cannot be used with a {part}.")
        if part != "body" and said.get("align") == "decimal":
            raise InputError(f"style(): align='decimal' is not for a {part}.")

    def _check_style(self, said: dict[str, Any]) -> None:
        for name in ("color", "background"):
            if said.get(name) is not None:
                said[name] = as_hex(said[name])
        for name in _EDGES:
            if name in said:
                said[name] = as_border(said[name], f"style(): {name}")
        if said.get("font") is not None:
            said["font"] = FAMILIES[family(said["font"])][0]
        size = said.get("size")
        if size is not None and not (isinstance(size, int | float) and size > 0):
            raise InputError("style(): font_size= must be more than 0.")
        if said.get("valign") not in ("top", "middle", "bottom", None):
            raise InputError("style(): valign= is 'top', 'middle' or 'bottom'.")
        for name in ("bold", "italic", "underline", "wrap"):
            if not isinstance(said.get(name), bool | None):
                raise InputError(f"style(): {name}= must be True or False.")
        sides = ("left", "center", "right", "decimal", None)
        if said.get("align") not in sides:
            raise InputError(f"style(): align= must be one of {sides[:-1]}.")
        if (depth := said.get("indent_by")) is not None:
            self._data.check(depth, "style()")
            if depth not in self._data.numeric:
                raise InputError(f"style(): column {depth!r} must hold numbers.")
        if (kinds := said.get("align_by")) is not None:
            self._data.check(kinds, "style()")
        width = said.get("width")
        if width is not None:
            text = width[:-1] if isinstance(width, str) and width[-1:] == "%" else width
            try:
                good = float(text) > 0 and isinstance(width, str) == (text is not width)
            except (TypeError, ValueError):
                good = False
            if not good:
                raise InputError("style(): width= is in inches, or such as '40%'.")

    def page(
        self,
        *,
        size: Literal["letter", "a4"] | None = None,
        orientation: Literal["landscape", "portrait"] | None = None,
        margins: float | Sequence[float] | None = None,
        font: str | None = None,
        font_size: float | None = None,
        rows_per_page: int | None = None,
        keep_together: str | Sequence[str] | bool | None = None,
        keep_rows: Mapping[str, int] | Sequence[int] | Literal["all"] | None = None,
        continuation: str | None = None,
        repeat_groups: bool | str | None = None,
        panels: int | Sequence[Sequence[str]] | None = None,
        repeat_columns: str | Sequence[str] | None = None,
        page_header: Mapping[str, str | Sequence[str] | None] | None = None,
        page_footer: Mapping[str, str | Sequence[str] | None] | None = None,
        lines: str | Mapping[str, str | None] | None = None,
        spacing: Mapping[str, int | Sequence[int]] | None = None,
        stripe: str | Sequence[str | None] | None = None,
        full_width: bool | None = None,
        place: Literal["left", "center", "right"] | None = None,
        row_height: float | None = None,
        decimal_mark: Literal[".", ","] | None = None,
        footnote_marks: Literal["letters", "numbers", "symbols"] | None = None,
        empty_text: str | None = None,
    ) -> Report:
        """The page layout, the page breaks, and the lines of the table.

        A second call changes only what it names. What you leave out stays as it is.

        Args:
            size: The paper. Default: ``"letter"``.
            orientation: Which way the paper is turned. Default: ``"landscape"``.
            margins: In inches: one number for all sides, or a list with top, right,
                bottom and left. Default: ``1``.
            font: ``"Courier New"``, ``"Arial"`` or ``"Times New Roman"``. Default:
                ``"Courier New"``.
            font_size: In points. Default: ``10``.
            rows_per_page: Starts a new page after so many rows of the data, counted
                again in each section of ``.split_by()``. The headings of a group are
                printed again. Default: as many rows as fit.
            keep_together: ``True`` keeps each group of rows on one page: a page ends
                only between two groups. The groups are those of ``.groups()``, or of
                the ``great_tables`` table. A column, or several, keeps rows with the
                same value in it together. A group that is longer than a page is still
                split. Default: no groups.
            keep_rows: Lets a page end inside a group of ``keep_together=``.
                ``{"before": 3, "after": 2}`` does it if at least 3 rows of the group
                stay before the break and at least 2 come after it. ``[3, 2]`` is short
                for the same. Default: ``"all"``.
            continuation: Text such as ``"(continued)"`` for the pages on which a table
                goes on. Word breaks the pages of Word and RTF files itself, so there it
                is printed only with ``rows_per_page=`` and ``panels=``. Default: no
                text.
            repeat_groups: Where a page ends inside a group, the next page starts with
                the heading of the group and ``(continued)``. A text such as
                ``"(cont.)"`` changes the words, and ``False`` leaves it out. ``True``
                does it also for groups that are only made by an indent. It is for PDF
                files: in Word and RTF files, it needs ``rows_per_page=``. Default: on
                for tables with headings from ``.groups()``, and for the groups of a
                ``great_tables`` table.
            panels: ``2`` splits a wide table into two sets of columns, each on its own
                pages. On a screen they stand below each other. Or the columns of each
                page: ``[["placebo"], ["drug_50", "drug_100"]]``. Default: ``1``.
            repeat_columns: The columns that every panel starts with. Default: the first
                one.
            page_header: Lines at the top edge of the paper, with a ``"left"``,
                ``"center"`` and ``"right"`` side: ``{"right": "Page {page} of
                {npages}"}``. A list has several lines. Also known are ``{program}``,
                ``{program_path}`` and ``{datetime}`` (in UTC). ``{}`` takes the lines
                away. Default: empty.
            page_footer: The same at the bottom edge of the paper. Default: empty.
            lines: ``"default"``, ``"grid"``, ``"frame"`` or ``"none"``. Or a dictionary
                that changes some lines: ``{"top": "none", "header": "1pt navy"}``.
                The names are ``top``, ``header``, ``bottom``, ``spanner``, ``rows``,
                ``footnote``, ``left``, ``right`` and ``columns``. A line is written
                like ``border=`` in ``.style()``: ``"1pt"`` alone is solid and nearly
                black. Default: ``"default"``.
            spacing: The number of empty lines above and below the ``title``, ``body``,
                ``section`` and ``footnote``: ``{"title": (1, 2)}``. Default: ``1`` for
                title and section, ``0`` for the others.
            stripe: A colour for every second row, or two colours. ``"none"`` takes them
                away. Default: no colour.
            full_width: ``True`` makes the table as wide as the page. Default:
                ``False``.
            place: Where a table stands that is not as wide as the page. Default:
                ``"center"``.
            row_height: The least height of the rows, in points. Default: the height of
                the text.
            decimal_mark: Needed only if the numbers do not make it clear. Default: read
                from the numbers.
            footnote_marks: What marks a note: ``a, b, c``, or ``1, 2, 3``, or ``*, †,
                ‡``. Default: ``"letters"``.
            empty_text: What is printed when there are no rows. Default: ``"No data
                available to report"``.
        """
        for name, value in (
            ("rows_per_page", rows_per_page),
            ("row_height", row_height),
            ("repeat_columns", repeat_columns),
            ("lines", lines),
            ("spacing", spacing),
            ("stripe", stripe),
            ("full_width", full_width),
            ("decimal_mark", decimal_mark),
            ("footnote_marks", footnote_marks),
            ("empty_text", empty_text),
        ):
            # A house style for tables can be used for a figure, which has no rows.
            if value is not None and self._figure is None:
                self._need_frame(f"page({name}=)")
        changes: dict[str, Any] = {}
        if size is not None:
            changes["size"] = _one_of(size, ("letter", "a4"), "size")
        if orientation is not None:
            sides = ("landscape", "portrait")
            changes["orientation"] = _one_of(orientation, sides, "orientation")
        if margins is not None:
            four = (
                (margins,) * 4 if isinstance(margins, int | float) else tuple(margins)
            )
            if len(four) != 4 or any(m < 0 for m in four):
                raise InputError("page(): margins= is one number of inches, or four.")
            changes["margins"] = tuple(float(m) for m in four)
        if font is not None:
            changes["font"] = FAMILIES[family(font)][0]
        if font_size is not None:
            if not font_size > 0:
                raise InputError("page(): font_size= must be more than 0.")
            changes["font_size"] = float(font_size)
        page = replace(self._says.page, **changes)
        if page.available <= 1:
            raise InputError("page(): these margins leave no room for the table.")
        breaks: dict[str, Any] = {}
        if keep_together is not None:
            if isinstance(keep_together, bool):
                breaks["keep_together"] = keep_together or ()
            elif self._styled is not None:
                raise InputError(
                    "page(): a great_tables table keeps its own groups together, with "
                    "keep_together=True."
                )
            else:
                names = self._names(keep_together, "keep_together")
                breaks["keep_together"] = names or ()
        if rows_per_page is not None:
            if not _is_count(rows_per_page):
                raise InputError(
                    "page(): rows_per_page= must be a whole number from 1."
                )
            breaks["rows_per_page"] = rows_per_page
        if keep_rows is not None:
            breaks["keep_rows"] = None if keep_rows == "all" else _two(keep_rows)
        if place is not None:
            breaks["place"] = _one_of(place, ("left", "center", "right"), "place")
        if row_height is not None:
            if not row_height > 0:
                raise InputError("page(): row_height= must be more than 0.")
            breaks["row_height"] = row_height
        if continuation is not None:
            breaks["continuation"] = _lines((continuation,), "page()")[0]
        if repeat_groups is not None:
            if not isinstance(repeat_groups, bool | str):
                raise InputError(
                    "page(): repeat_groups= is True, False or text such as '(cont.)'."
                )
            breaks["repeat_groups"] = repeat_groups
        if panels is not None:
            breaks["panels"] = self._panels(panels)
        if repeat_columns is not None:
            breaks["repeat_columns"] = self._names(repeat_columns, "repeat_columns")
        says = self._says
        if page_header is not None:
            breaks["page_header"] = as_band(
                page_header, says.page_header, "page_header"
            )
        if page_footer is not None:
            breaks["page_footer"] = as_band(
                page_footer, says.page_footer, "page_footer"
            )
        if lines is not None:
            breaks["lines"] = as_lines(lines, says.lines)
        if spacing is not None:
            breaks["spacing"] = _spacing(spacing, says.spacing)
        if stripe is not None:
            breaks["stripe"] = _stripe(stripe)
        if full_width is not None:
            breaks["full_width"] = bool(full_width)
        if decimal_mark is not None:
            marks = (".", ",")
            breaks["decimal_mark"] = _one_of(decimal_mark, marks, "decimal_mark")
        if footnote_marks is not None:
            kinds = ("letters", "numbers", "symbols")
            breaks["footnote_marks"] = _one_of(footnote_marks, kinds, "footnote_marks")
        if empty_text is not None:
            breaks["empty_text"] = _lines((empty_text,), "page()")[0]
        return self._with(page=page, **breaks)

    def _panels(self, panels: Any) -> int | tuple[tuple[str, ...], ...]:
        """A number of pages, or the columns of each page."""
        if isinstance(panels, str) or not isinstance(panels, Sequence):
            if not _is_count(panels):
                raise InputError("page(): panels= must be a whole number from 1.")
            return int(panels)
        self._need_frame("page(panels=) with names")
        if not panels or any(isinstance(names, str) for names in panels):
            raise InputError(
                "page(): panels= needs a list of columns for each page: "
                "[['a', 'b'], ['c']]."
            )
        if not all(panels):
            raise InputError("page(): a page of panels= is empty.")
        return tuple(self._names(names, "panels") or () for names in panels)

    def _names(self, names: Any, setting: str) -> tuple[str, ...] | None:
        """One name or a list, checked."""
        if names is None:
            return None
        many = (names,) if isinstance(names, str) else tuple(names)
        return tuple(self._data.check(n, f"page(): {setting}=") for n in many)

    def spanners(self, spanners: Mapping[str, Any] | None) -> Report:
        """Headings over several columns.

        A second call replaces the first.

        Args:
            spanners: ``{"Active drug": ["drug_50", "drug_100"]}``. A dictionary inside
                a dictionary gives two levels, and a list can mix both: ``{"Treatment":
                ["placebo", {"Active drug": ["drug_50", "drug_100"]}]}``. ``None`` takes
                the headings away.
        """
        self._need_frame("spanners()")
        if spanners is not None and not isinstance(spanners, Mapping):
            raise InputError('spanners() needs a dictionary: {"Heading": ["column"]}.')
        tree = tuple(self._spanner(k, v) for k, v in (spanners or {}).items())
        names = [name for spanner in tree for name in spanner.columns()]
        if twice := [name for name in names if names.count(name) > 1]:
            raise InputError(f"spanners(): column {twice[0]!r} has two headings.")
        return self._with(spanners=tree)

    def _spanner(self, label: Any, under: Any) -> Spanner:
        if not isinstance(label, str) or not label.strip():
            raise InputError("spanners(): a heading must be text.")
        parts: list[str | Spanner] = []
        for part in (under,) if isinstance(under, str | Mapping) else tuple(under):
            if isinstance(part, Mapping):
                parts += [self._spanner(k, v) for k, v in part.items()]
                continue
            self._data.check(part, "spanners()")
            if part not in dict(self._says.columns):
                raise InputError(f"spanners(): column {part!r} is not shown.")
            parts.append(part)
        if not parts:
            raise InputError(f"spanners(): no columns are named under {label!r}.")
        return Spanner(label, tuple(parts))

    def split_by(
        self,
        column: str | None,
        *,
        label: str | None = None,
        big_n: Mapping[Any, Mapping[str, Any]] | None = None,
        note: str | None = None,
    ) -> Report:
        """One section for each value of a column. Every section starts a page.

        A second call replaces the first.

        Args:
            column: The column with the values. ``None`` takes the sections away.
            label: The line above each section, such as ``"Sex: {sex}"``. It can name
                any column that has one value in each section.
            big_n: The number of subjects in each section: ``{"F": {"placebo": 53}, "M":
                {"placebo": 33}}``. It wins over ``.big_n()``.
            note: A line under each section, above the footnotes. It can name columns as
                ``label=`` can: ``"{comment}"``.
        """
        self._need_frame("split_by()")
        if column is None:
            return self._with(split=None)
        self._data.check(column, "split_by()")
        if label is None:
            name = dict(self._says.columns).get(column, column)
            label = name.replace("{", "{{").replace("}", "}}") + f": {{{column}}}"
        # A name that is not a column stops here.
        for text, where in ((label, "label="), (note, "note=")):
            if text is not None:
                _lines((text,), "split_by()")
                known = dict.fromkeys(self._data.names, "")
                line(text, f"split_by(): {where}", known)
        counts = {value: dict(n) for value, n in (big_n or {}).items()}
        values = set(self._data.columns[column])
        shown = dict(self._says.columns)
        for value, n in counts.items():
            if value not in values:
                raise InputError(
                    f"split_by(): big_n= names {value!r}, which is not in column "
                    f"{column!r}."
                )
            for name in n:
                self._data.check(name, "split_by()")
                if name not in shown:
                    raise InputError(f"split_by(): column {name!r} is not shown.")
        new = self._with(split=Split(column, label, counts, note))
        return new._checked("split_by()")

    def view(self, *, rows: int | Literal["all"]) -> Report:
        """How many rows a notebook shows at a time. It changes no file.

        Without this step, a table of up to 100 rows is shown whole. A longer one is
        shown 50 rows at a time, with buttons to turn the pages. A Quarto document
        always has the whole table, unless you ask for pages here: a web page then has
        the buttons. A terminal shows the first 25 rows of a table with more than 60,
        or as many as you say here.

        Args:
            rows: The rows on one page, such as ``30``. ``"all"`` always shows the whole
                table.
        """
        if self._figure is not None:
            raise InputError("view() is for a table, and this is a figure.")
        if rows != "all" and not _is_count(rows):
            raise InputError(
                f"view(): rows= is a number from 1 up, such as 30, or 'all', "
                f"not {rows!r}."
            )
        return self._with(view=rows)

    def pipe(
        self, function: Callable[..., Report], *args: Any, **kwargs: Any
    ) -> Report:
        """Put your own function into the chain: ``.pipe(house_style)``.

        Args:
            function: It gets the report and must return a report.
            args: More values for the function.
            kwargs: More values for the function, by name.
        """
        out = function(self, *args, **kwargs)
        if not isinstance(out, Report):
            name = getattr(function, "__name__", "the function")
            raise InputError(f"pipe(): {name} must return the report.")
        return out

    # ---- files --------------------------------------------------------------

    @property
    def frame(self) -> Any:
        """The values as they are printed, as a data frame of the library of your data.

        It has one row for each row of the table, and holds only text: after the labels,
        the hidden columns and the formats. Use it to check a table with a program.
        """
        if self._figure is not None:
            if self._figure.frame is None:
                raise InputError(
                    "A figure has no printed values, so there is no data to give."
                )
            return self._figure.frame
        if self._styled is not None:
            values = _values.of_html(self._styled.table)
            return _values.as_frame(values, self._styled.library)
        says = replace(self._says, marked=(), panels=1, rows_per_page=None)
        values = _values.of_tables(resolve(self._data, says, False, False))
        if not self._data.height:
            values = replace(values, rows=[])  # Else the words that say so.
        return _values.as_frame(values, nw.get_native_namespace(self._data.frame))

    def _whole(self, panels: bool = True) -> tuple[Table, ...]:
        """The table for a screen: no pages, and the panels below each other.

        Without ``panels`` it is one table for Markdown, where a column has no width.
        """
        says = self._says
        says = replace(says, notes=(*says.notes, *says.own_notes), own_notes=())
        if self._figure is not None:
            return _figure.lay_out(self._figure, says)
        if self._styled is not None:
            return lay_out(self._styled, says, screen=True)
        says = replace(says, rows_per_page=None)
        if panels:
            return resolve(self._data, says)
        return resolve(self._data, replace(says, panels=1), fitted=False)

    def _paged(self, says: Settings) -> tuple[Table, ...]:
        if self._figure is not None:
            tables = _figure.lay_out(self._figure, says)
        elif self._styled is not None:
            tables = lay_out(self._styled, says)
        else:
            tables = resolve(self._data, says)
        if says.own_notes:
            tables = (*tables, notes_page(says, tables[-1]))
        return tables

    def _repr_html_(self) -> str | None:
        """What Jupyter and Quarto show when a cell ends with the report."""
        from ._formats.html import by_page, fragment
        from ._formats.html_pages import pages

        target = quarto_target()
        if self._figure is not None:
            _figure.close(self._figure)
        if target == "docx" or (self._figure and target not in ("", "html")):
            return None
        if target in ("pdf", "latex", "beamer"):
            warn(
                "Quarto keeps only words and lines of this table in a PDF made with "
                "LaTeX. Use 'format: typst' for the PDF, or 'format: docx'."
            )
        tables, size = self._whole(), self._says.view
        # A document holds the whole table, so pages are only for who asks for them.
        document = in_quarto() and not (size and can_click())
        if self._figure is None and size != "all" and not document:
            found = pages(tables, size)
            if found:
                return by_page(tables, found)
        return fragment(tables, converted=target not in ("", "html"))

    def _repr_markdown_(self) -> str | None:
        """A real Word table, if Quarto makes a Word file. A figure for all files."""
        target = quarto_target()
        if target in ("", "html") or (self._figure is None and target != "docx"):
            return None
        from ._formats.docx import fragment
        from ._formats.md import figures

        # Quarto's own page is upright, with the same margins as ours.
        page = replace(self._says.page, orientation="portrait")
        tables = self._paged(replace(self._says, page=page))
        if self._figure is not None:
            return figures(tables)
        return f"```{{=openxml}}\n{fragment(tables)}\n```"

    def save(
        self,
        *files: str | os.PathLike[str] | IO[bytes],
        format: Literal["rtf", "docx", "pdf", "html", "md"] | None = None,
        data: bool | str | os.PathLike[str] = False,
    ) -> Report:
        """Write one or more files. The ending decides the format.

        Everything is made before the first file is written, so an error leaves no
        half-finished files.

        Args:
            files: File names ending in ``.pdf``, ``.docx``, ``.rtf``, ``.md`` or
                ``.html``. Or an open file in memory, together with ``format=``.
            format: Needed only for a file in memory, or for a name with another ending.
            data: ``True`` also writes the printed values, to check the table with a
                program: ``t.csv`` beside ``t.pdf``. Or another place and kind:
                ``"qc/t.csv"``, ``"qc/t.parquet"`` or ``"qc/t.json"``. Default:
                ``False``.
        """
        _save([self], files, format, data, numbered=False)
        return self


def figure(
    plot: Figure
    | Axes
    | ggplot
    | str
    | os.PathLike[str]
    | bytes
    | SupportsReport
    | Sequence[Any],
    *,
    width: float | None = None,
    height: float | None = None,
    align: Literal["left", "center", "right"] = "center",
    valign: Literal["top", "middle", "bottom"] = "middle",
    dpi: float = 300,
    alt: str | None = None,
) -> Report:
    """Put a plot or a picture on a page, with titles, notes and page lines around it.

    What comes back is a report, so the steps are the same as for a table::

        tr.figure(plot).title("Figure 1").footnote("A note.").save("figure.pdf")

    ``.title()``, ``.footnote("text")``, ``.page()``, ``.pipe()``, ``.save()`` and
    ``.style()`` with ``part=`` work on it. The other steps are for tables.

    A plot is drawn when the file is made, at the size that it has on the page, so its
    letters keep their size.

    Args:
        plot: A matplotlib figure or its axes, as pandas and seaborn make them too. A
            plotnine plot. The name of a PNG or JPEG file, or its bytes. Or a list of
            these, for one page each with the same titles.
        width: In inches. Default: as large as fits on the page. The height follows, so
            the plot keeps its shape.
        height: In inches. With both, the plot gets a new shape. Default: follows from
            the width.
        align: Where the plot stands between the margins. Default: ``"center"``.
        valign: Where it stands between the titles and the notes. Default:
            ``"middle"``.
        dpi: How many dots an inch has. A picture from a file stays as it is. Default:
            ``300``.
        alt: What the plot shows, in words, for people who cannot see it. Default: the
            titles.
    """
    held, said = _direct.unpacked(plot, _direct.FIGURE)
    alt = said.get("alt") if alt is None else alt
    own: dict[str, Any] = {"width": width, "height": height, "alt": alt}
    own = {name: value for name, value in own.items() if value is not None}
    more = {"align": align, "valign": valign, "dpi": dpi}
    usual = {"align": "center", "valign": "middle", "dpi": 300}
    # A finished figure keeps what it says about itself, unless you ask for more.
    own |= {name: value for name, value in more.items() if value != usual[name]}
    for name in ("width", "height", "dpi"):
        if name in own:
            _figure.checked(own[name], name)
    _figure.one_of(own.get("align", "center"), get_args(Align), "align")
    _figure.one_of(own.get("valign", "middle"), get_args(VAlign), "valign")
    if isinstance(held, Report):
        if held._figure is None:
            raise InputError(
                "figure() needs a plot, and this holds a table: use tr.Report()."
            )
        new = Report(held)
        new._figure = replace(held._figure, **own)
        new._says = _over(held._says, said)
        return new
    source = None if held is plot else plot
    new = object.__new__(Report)
    new._styled = None
    new._figure = _figure.Figure(_figure.as_plots(held), source=source, **own)
    new._says = _over(Settings(columns=()), said)
    return new


def save(
    reports: Sequence[Report | SupportsReport],
    *files: str | os.PathLike[str] | IO[bytes],
    format: Literal["rtf", "docx", "pdf", "html", "md"] | None = None,
    data: bool | str | os.PathLike[str] = False,
) -> None:
    """Write several tables and figures to one file: ``tr.save([a, b], "all.docx")``.

    Each one starts a page, and keeps its own paper, font, titles and notes. The
    page numbers go on from table to table.

    Args:
        reports: The reports, in the order of the file. A result of another package
            that knows how it is printed can stand among them.
        files: As in ``Report.save()``.
        format: As in ``Report.save()``.
        data: As in ``Report.save()``, with one file for each table: ``all-1.csv`` and
            ``all-2.csv`` beside ``all.docx``. The number is the place in the list. A
            figure has no such file. Default: ``False``.
    """
    if (
        not isinstance(reports, Sequence)
        or not reports
        or not all(isinstance(one, Report) or _direct.tells(one) for one in reports)
    ):
        raise InputError("save() needs a list of reports: tr.save([a, b], 'all.pdf').")
    _save([_as_report(one) for one in reports], files, format, data, numbered=True)


def _as_report(one: Any) -> Report:
    if isinstance(one, Report):
        return one
    held, _ = _direct.unpacked(one, (*_direct.TABLE, *_direct.FIGURE))
    return figure(one) if _figure.is_plot(held) else Report(one)


def _save(
    reports: Sequence[Report],
    files: Sequence[str | os.PathLike[str] | IO[bytes]],
    format: str | None,
    data: bool | str | os.PathLike[str],
    numbered: bool,
) -> None:
    if not files:
        raise InputError("save() needs the name of a file, such as 'table.pdf'.")
    targets = [_target(f, format) for f in files]
    paths = [t.resolve() for t, _ in targets if isinstance(t, Path)]
    if len(set(paths)) < len(paths):
        raise InputError("save(): the same file is named twice.")
    beside = _beside(data, [t for t, _ in targets if isinstance(t, Path)])
    values = [(p, n, f) for p in beside for n, f in _frames(reports, numbered)]
    tables: list[Table] = []
    made: dict[str, bytes] = {}
    for _, kind in targets:
        if kind == "html":
            made[kind] = _render([t for one in reports for t in one._whole()], kind)
        elif kind == "md":
            # Numbers are lined up by counting characters, not by a font.
            whole = [
                t
                for one in reports
                for t in one._with(
                    page=replace(one._says.page, font="Courier New")
                )._whole(panels=False)
            ]
            made[kind] = _render(whole, kind)
        elif kind not in made:
            tables = tables or [t for one in reports for t in one._paged(one._says)]
            made[kind] = _render(tables, kind)
    written = [
        (
            path.with_stem(f"{path.stem}-{number}") if number else path,
            _values.written(frame, path.suffix[1:].lower()),
        )
        for path, number, frame in values
    ]
    _write([*((target, made[kind]) for target, kind in targets), *written])


def _beside(data: Any, paths: Sequence[Path]) -> list[Path]:
    """The files for the printed values."""
    if data is False:
        return []
    if data is True:
        if not paths:
            raise InputError(
                "save(): data=True puts the data beside a file, and only files in "
                "memory are named. Give it a name: data='table.csv'."
            )
        # A name such as "t_14.1" with format= has no ending.
        names = [p.stem if p.suffix.lower() in _ENDINGS else p.name for p in paths]
        both = zip(paths, names, strict=True)
        return list(dict.fromkeys(path.with_name(f"{name}.csv") for path, name in both))
    if not isinstance(data, str | os.PathLike):
        raise InputError("save(): data= is True, False or the name of a file.")
    path = Path(data).expanduser()
    if path.suffix[1:].lower() not in _values.KINDS:
        raise InputError(
            f"save(): data= does not know the ending {path.suffix!r}. Use .csv, "
            ".parquet or .json."
        )
    return [_in_folder(path)]


def _frames(reports: Sequence[Report], numbered: bool) -> list[tuple[int, Any]]:
    """The printed values of each table, with its place in the list."""
    if not numbered:
        return [(0, reports[0].frame)]
    tables = [
        (i, one)
        for i, one in enumerate(reports, 1)
        if one._figure is None or one._figure.frame is not None
    ]
    return [(i, one.frame) for i, one in tables or [(1, reports[0])]]


def _in_folder(path: Path) -> Path:
    if not path.parent.is_dir():
        raise InputError(f"The folder {str(path.parent)!r} does not exist.")
    return path


def _over(says: Settings, said: Mapping[str, Any]) -> Settings:
    """``says`` with the settings that a result of another package brings."""
    new: dict[str, Any] = {}
    if "titles" in said:
        new["titles"] = tuple(said["titles"])
    if "footnotes" in said:
        new["notes"] = tuple(said["footnotes"])
    if "keep_together" in said:
        new["keep_together"] = said["keep_together"] or ()
    if "repeat_groups" in said:
        new["repeat_groups"] = said["repeat_groups"]
    return replace(says, **new)


_ENDINGS = (".rtf", ".docx", ".pdf", ".html", ".md")


def _styled(step: str) -> InputError:
    return InputError(
        f"{step} is for a data frame. This table comes from great_tables and is "
        "already finished: change its labels, styles and groups there."
    )


def _spacing(
    value: Mapping[str, int | Sequence[int]], old: Mapping[str, tuple[int, int]]
) -> Mapping[str, tuple[int, int]]:
    out = dict(old)
    for name, gap in value.items():
        if name not in SPACING:
            raise InputError(
                f"page(): spacing= has no {name!r}. Known are {tuple(SPACING)}."
            )
        two = tuple(gap) if isinstance(gap, Sequence) else (gap, gap)
        if len(two) != 2 or not all(isinstance(n, int) and n >= 0 for n in two):
            raise InputError(
                f"page(): spacing[{name!r}] is a number of lines, or two: (1, 0)."
            )
        out[name] = (two[0], two[1])
    return out


def _stripe(
    value: str | Sequence[str | None],
) -> tuple[str | None, str | None]:
    two = ("none", value) if isinstance(value, str) else tuple(value)
    if len(two) != 2:
        raise InputError("page(): stripe= is one colour, or two.")
    odd, even = (None if color in (None, "none") else as_hex(color) for color in two)
    return odd, even


def _is_count(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _padding(value: Any) -> dict[str, float]:
    sides = value if isinstance(value, Mapping) else dict.fromkeys(_SIDES, value)
    good = all(
        isinstance(pad, int | float) and not isinstance(pad, bool) and pad >= 0
        for pad in sides.values()
    )
    if not sides or not good or not set(sides) <= set(_SIDES):
        raise InputError(
            "style(): padding= is a number of points, or a dictionary with some of the "
            f"sides {_SIDES}, such as {{'top': 3}}."
        )
    return {f"pad_{side}": pad for side, pad in sides.items()}


def _two(value: Any) -> tuple[int, int]:
    if isinstance(value, Mapping) and set(value) == {"before", "after"}:
        value = value["before"], value["after"]
    if (
        not isinstance(value, Sequence)
        or len(value) != 2
        or not all(map(_is_count, value))
    ):
        raise InputError(
            "page(): keep_rows= is 'all', or the least rows of a group on each side of "
            "a page break: {'before': 3, 'after': 2}."
        )
    return value[0], value[1]


def _numbers(value: Any, part: str) -> tuple[int, ...]:
    many = tuple(value) if isinstance(value, list | tuple | range) else (value,)
    if not many or not all(map(_is_count, many)):
        raise InputError(
            f"style(): with part={part!r}, rows= is the number of a line, or a list "
            "of numbers. The first line is 1."
        )
    return many


def _one_of(value: Any, allowed: tuple[Any, ...], name: str) -> Any:
    if value not in allowed:
        raise InputError(f"page(): {name}= must be one of {allowed}, not {value!r}.")
    return value


def _lines(lines: tuple[Any, ...], where: str) -> tuple[str, ...]:
    for one in lines:
        if not isinstance(one, str):
            kind = type(one).__name__
            raise InputError(f"{where} takes lines of text, not {kind!r}.")
    return lines


def _target(
    file: str | os.PathLike[str] | IO[bytes], format: str | None
) -> tuple[Path | IO[bytes], str]:
    if isinstance(file, str | os.PathLike):
        path = _in_folder(Path(file).expanduser())
        ending = "." + format if format else path.suffix.lower()
        target: Path | IO[bytes] = path
    else:
        if format is None:
            raise InputError("To write to memory, name the format: format='pdf'.")
        ending, target = "." + format, file
    if ending not in _ENDINGS:
        raise InputError(
            f"save() does not know the ending {ending!r}. Use .rtf, .docx, .pdf, "
            ".html or .md."
        )
    return target, ending[1:]


def _render(tables: Sequence[Table], kind: str) -> bytes:
    # Loaded here, because ReportLab is only needed for PDF.
    if kind == "rtf":
        from ._formats.rtf import render
    elif kind == "docx":
        from ._formats.docx import render
    elif kind == "html":
        from ._formats.html import render
    elif kind == "md":
        from ._formats.md import render
    else:
        from ._formats.pdf import render
    return render(tables)


def _write(files: Sequence[tuple[Path | IO[bytes], bytes]]) -> None:
    """Write each file next to its place, then swap it in."""
    saved: list[str] = []
    failed: list[str] = []
    for target, content in files:
        if not isinstance(target, Path):
            target.write(content)
            continue
        spare = None
        try:
            handle, spare = tempfile.mkstemp(dir=target.parent, prefix=".tr-")
            with os.fdopen(handle, "wb") as out:
                out.write(content)
            mode = target.stat().st_mode & 0o777 if target.exists() else _new_mode()
            os.chmod(spare, mode)
            os.replace(spare, target)
            saved.append(str(target))
        except OSError as error:
            failed.append(f"{target} ({error.strerror or error})")
            if spare is not None and os.path.exists(spare):
                os.unlink(spare)
    if failed:
        raise TabularReportError(
            f"Not saved: {', '.join(failed)}. Is the file open in another program? "
            f"Saved: {', '.join(saved) or 'none'}."
        )


def _new_mode() -> int:
    mask = os.umask(0)
    os.umask(mask)
    return 0o666 & ~mask
