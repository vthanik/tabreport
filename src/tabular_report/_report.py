"""``Report``: the data, the steps, and ``save``."""

from __future__ import annotations

import os
import tempfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import IO, Any, Final, Literal

from ._bands import as_band
from ._colors import as_hex
from ._errors import InputError, TabularReportError, warn
from ._frame import Frame
from ._great_tables import Styled, from_great_tables, lay_out
from ._lines import as_border, as_lines
from ._measure import FAMILIES, family
from ._model import Table
from ._quarto import quarto_target
from ._resolve import resolve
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


class _NotSaid:
    def __repr__(self) -> str:
        return "<not given>"


_NOT_SAID: Final[Any] = _NotSaid()

_SIDES = ("top", "bottom", "left", "right")
_EDGES = tuple(f"border_{side}" for side in _SIDES)
_TEXT = ("bold", "italic", "underline", "color", "background", "font", "size")
_ACCEPTS: dict[Part, tuple[str, ...]] = {
    "body": (*_TEXT, "align", "valign", *_EDGES, *COLUMN_ONLY),
    "header": (*_TEXT, "align", "valign", *_EDGES),
    "spanner": (*_TEXT, "align", "valign", *_EDGES),
    "group": (*_TEXT, "align", *_EDGES),
    "section": (*_TEXT, "align", *_EDGES[:2]),
    "title": (*_TEXT, "align", *_EDGES[:2]),
    "footnote": (*_TEXT, "align", *_EDGES[:2]),
    "page_header": (*_TEXT, "border_bottom"),
    "page_footer": (*_TEXT, "border_top"),
    "table": _EDGES,
}
"""What ``style()`` can change in each part."""
_WITH_ROWS = ("body", "group", "section")
_WITH_COLUMNS = ("body", "header", "spanner", "group")


class Report:
    """Lay out a data frame or a ``great_tables`` table on pages.

    ``data`` is a pandas, Polars or other data frame with one row for each row of
    the table. ``columns`` picks the columns, their order and their labels:
    ``{"name in the data": "Label"}``, or a list of names. Without it every column
    is shown.

    ``data`` can also be a ``great_tables`` table. It keeps its look, and
    ``.title()``, ``.footnote("text")``, ``.page()``, ``.pipe()`` and ``.save()`` work
    on it. Labels, cell styles and groups are changed in ``great_tables``.

    Every step returns a new report, so steps can be chained::

        (
            tr.Report(sales, columns={"product": "Product", "units": "Units"})
            .title("Sales by product")
            .save("sales.pdf", "sales.docx")
        )
    """

    __slots__ = ("_frame", "_says", "_styled")

    def __init__(
        self,
        data: Any,
        columns: Mapping[str, str] | Sequence[str] | None = None,
    ) -> None:
        if type(data).__module__.split(".")[0] == "great_tables":
            if columns is not None:
                raise _styled("Report(columns=)")
            self._styled: Styled | None = from_great_tables(data)
            self._says = Settings(columns=(), page=self._styled.page)
            return
        self._styled = None
        self._frame = Frame(data)
        if columns is None:
            labels = {name: name for name in self._data.names}
        elif isinstance(columns, Mapping):
            labels = dict(columns)
        elif isinstance(columns, str):
            raise InputError(f"columns= needs a list: columns=[{columns!r}].")
        else:
            labels = {name: name for name in columns}
            if len(labels) != len(columns):
                raise InputError("columns= names a column twice.")
        if not labels:
            raise InputError("columns= is empty, so there is nothing to print.")
        for name, label in labels.items():
            self._data.check(name, "columns=")
            if not isinstance(label, str):
                raise InputError(f"The label of column {name!r} must be text.")
        self._says = Settings(columns=tuple(labels.items()))

    def _with(self, **changes: Any) -> Report:
        new = object.__new__(type(self))
        new._styled = self._styled
        if self._styled is None:
            new._frame = self._frame
        new._says = replace(self._says, **changes)
        return new

    @property
    def _data(self) -> Frame:
        if self._styled is not None:
            raise _styled("This step")
        return self._frame

    def _need_frame(self, step: str) -> None:
        if self._styled is not None:
            raise _styled(step)

    def __repr__(self) -> str:
        says = self._says
        if self._styled is not None:
            return "\n".join(
                [f"<Report: {self._styled}>", *(f"  {t}" for t in says.titles)]
            )
        shown = says.shown
        used = {*shown, *says.groups, says.split.column if says.split else None}
        lines = [f"<Report: {self._data.height} rows, {len(shown)} columns>"]
        lines += [f"  {t}" for t in self._says.titles]
        lines.append(f"  shown: {', '.join(shown)}")
        if hidden := [n for n in self._data.names if n not in used]:
            lines.append(f"  not shown: {', '.join(hidden)}")
        return "\n".join(lines)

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
        """The title lines above the table. A second call replaces the first."""
        return self._with(titles=_lines(lines, "title()"))

    def footnote(
        self,
        *lines: str,
        rows: Any = None,
        columns: str | Sequence[str] | None = None,
        spanner: str | Sequence[str] | None = None,
        part: Literal["header", "group", "section", "title"] | None = None,
    ) -> Report:
        """Lines under the table. Every call adds lines.

        With a place, the note gets a mark, which is printed there too:
        ``columns="Total"`` marks a column header, ``rows={"stat": "Mean"}`` the
        first cell of these rows, ``rows=`` with ``columns=`` other cells of them,
        and ``spanner="Active drug"`` a heading over columns. ``part`` names other
        places. The same text in two places has one mark.
        """
        texts = _lines(lines, "footnote()")
        if all(x is None for x in (rows, columns, spanner, part)):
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
        if rows is not None and where not in _WITH_ROWS:
            raise InputError(f"{step}: rows= cannot be used with a {where}.")
        if columns is not None and where not in _WITH_COLUMNS:
            raise InputError(f"{step}: columns= cannot be used with a {where}.")
        labels = (spanner,) if isinstance(spanner, str) else tuple(spanner or ())
        if columns is not None:
            columns = (columns,) if isinstance(columns, str) else tuple(columns)
            for name in columns:
                self._data.check(name, step)
        mask = None if rows is None else self._data.rows(rows)
        return where, columns, mask, labels

    def big_n(self, counts: Mapping[str, Any], text: str | None = None) -> Report:
        """The number of subjects under a column label, such as ``N=86``.

        ``counts`` is ``{"placebo": 86, ...}``. ``text`` is what is printed, with
        ``{n}`` for the number. A second call changes only what it names.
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
        display: Literal["row", "column"] = "row",
        blank_line: bool | None = None,
    ) -> Report:
        """Put a heading above each group of rows with the same value.

        With several columns, the first is the outer group. The rows must already
        be in order. ``display="column"`` keeps the columns and prints each value
        once, as in a listing. ``blank_line`` puts an empty line between two
        groups. If you do not say, there is one between groups with headings.
        """
        self._need_frame("groups()")
        if not columns:
            raise InputError("groups() needs the name of a column.")
        for name in columns:
            self._data.check(name, "groups()")
        if len(set(columns)) < len(columns):
            raise InputError("groups() names a column twice.")
        if display not in ("row", "column"):
            raise InputError("groups(): display= is 'row' or 'column'.")
        blank = display == "row" if blank_line is None else blank_line
        new = self._with(groups=columns, display=display, blank_line=blank)
        return new._checked("groups()")

    def style(
        self,
        *,
        rows: Any = None,
        columns: str | Sequence[str] | None = None,
        cells: Any = None,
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
        bold: bool | None = _NOT_SAID,
        italic: bool | None = _NOT_SAID,
        underline: bool | None = _NOT_SAID,
        color: str | None = _NOT_SAID,
        background: str | None = _NOT_SAID,
        font: str | None = _NOT_SAID,
        font_size: float | None = _NOT_SAID,
        align: Literal["left", "center", "right", "decimal"] | None = _NOT_SAID,
        valign: Literal["top", "middle", "bottom"] | None = _NOT_SAID,
        border: str | None = _NOT_SAID,
        border_top: str | None = _NOT_SAID,
        border_bottom: str | None = _NOT_SAID,
        border_left: str | None = _NOT_SAID,
        border_right: str | None = _NOT_SAID,
        width: float | str | None = _NOT_SAID,
        indent_by: str | None = _NOT_SAID,
        format: str | Callable[[Any], Any] | None = _NOT_SAID,
        missing: str | None = _NOT_SAID,
    ) -> Report:
        """How cells look. The later of two styles wins.

        ``rows`` is ``{"column": value}``, a condition such as
        ``pl.col("n") > 10``, or a function that gets the data frame. ``columns``
        is one name or a list. ``cells`` marks cells by their own values, in many
        columns at once: ``cells=cs.numeric() < 0``. Without a place, the style is
        for every cell of the body.

        ``spanner`` names one or more headings over columns. ``part`` is another
        part of the table. ``columns`` also works for ``"header"``, and ``rows`` for
        ``"group"`` and ``"section"``. ``"table"`` takes borders only, for the outer
        edges.

        A border is text such as ``"1pt solid navy"``. The line can also be
        ``dashed``, ``dotted``, ``double`` or ``dashdot``, and ``None`` takes a line
        away. ``border`` is all four sides, and one side alone wins over it.

        ``width`` (inches, or ``"40%"`` of the page), ``indent_by`` (a column with
        the level of each row), ``format`` (a number format or a function) and
        ``missing`` (text for a missing value) are for whole columns.
        """
        self._need_frame("style()")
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
            "indent_by": indent_by,
            "format": format,
            "missing": missing,
        }
        sides = (border_top, border_bottom, border_left, border_right)
        for name, value in zip(_EDGES, sides, strict=True):
            said[name] = border if value is _NOT_SAID else value
        said = {k: v for k, v in said.items() if v is not _NOT_SAID}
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
        for name in ("bold", "italic", "underline"):
            if not isinstance(said.get(name), bool | None):
                raise InputError(f"style(): {name}= must be True, False or None.")
        sides = ("left", "center", "right", "decimal", None)
        if said.get("align") not in sides:
            raise InputError(f"style(): align= must be one of {sides[:-1]}.")
        if (depth := said.get("indent_by")) is not None:
            self._data.check(depth, "style()")
            if depth not in self._data.numeric:
                raise InputError(f"style(): column {depth!r} must hold numbers.")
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
        size: Literal["letter", "a4"] = _NOT_SAID,
        orientation: Literal["landscape", "portrait"] = _NOT_SAID,
        margins: float | Sequence[float] = _NOT_SAID,
        font: str = _NOT_SAID,
        font_size: float = _NOT_SAID,
        keep_together: str | Sequence[str] | None = _NOT_SAID,
        continuation: str | None = _NOT_SAID,
        panels: int | None = _NOT_SAID,
        repeat_columns: str | Sequence[str] | None = _NOT_SAID,
        page_header: Mapping[str, str | Sequence[str] | None] | None = _NOT_SAID,
        page_footer: Mapping[str, str | Sequence[str] | None] | None = _NOT_SAID,
        lines: str | Mapping[str, str | None] | None = _NOT_SAID,
        spacing: Mapping[str, int | Sequence[int]] | None = _NOT_SAID,
        stripe: str | Sequence[str | None] | None = _NOT_SAID,
        full_width: bool = _NOT_SAID,
        decimal_mark: Literal[".", ","] | None = _NOT_SAID,
        footnote_marks: Literal["letters", "numbers", "symbols"] = _NOT_SAID,
        empty_text: str = _NOT_SAID,
    ) -> Report:
        """The paper, the page breaks, and the rules of the house.

        A second call changes only what it names.

        ``margins`` is in inches: one number, or top, right, bottom and left.

        ``keep_together`` names a column. Rows with the same value in it are one
        block, and a page break never leaves one or two of its first rows, or its
        last row, alone. ``continuation`` is text such as ``"(continued)"`` for the
        pages on which a table goes on. Word breaks the pages of RTF and Word files
        itself, so there it is only printed on panels.

        ``panels=2`` splits a wide table into two sets of columns, each on pages of
        its own. ``repeat_columns`` are the columns that every set starts with. If
        you do not name any, it is the first column.

        ``page_header`` and ``page_footer`` are lines at the edge of the paper, with a
        ``"left"``, ``"center"`` and ``"right"`` side: ``{"right": "Page {page} of
        {npages}"}``. A list has several lines, from the top. Also known are
        ``{program}``, ``{program_path}`` and ``{datetime}`` (in UTC).

        ``lines`` is ``"default"``, ``"grid"``, ``"frame"`` or ``"none"``, or a
        dictionary that changes some lines: ``{"top": None, "header": "1pt solid
        navy"}``. The lines are ``top``, ``header`` (under the column headers),
        ``bottom``, ``spanner``, ``rows``, ``footnote``, ``left``, ``right`` and
        ``columns``. ``spacing`` is the number of empty lines above and below the
        ``title``, ``body``, ``section`` and ``footnote``: ``{"title": (1, 2)}``.
        ``stripe`` is a colour for every second row, or two colours.

        ``full_width`` makes the table as wide as the page. ``decimal_mark`` is only
        needed if the numbers do not make it clear. ``empty_text`` is printed when
        there are no rows.
        """
        for name, value in (
            ("keep_together", keep_together),
            ("repeat_columns", repeat_columns),
            ("lines", lines),
            ("spacing", spacing),
            ("stripe", stripe),
            ("full_width", full_width),
            ("decimal_mark", decimal_mark),
            ("footnote_marks", footnote_marks),
            ("empty_text", empty_text),
        ):
            if value is not _NOT_SAID:
                self._need_frame(f"page({name}=)")
        changes: dict[str, Any] = {}
        if size is not _NOT_SAID:
            changes["size"] = _one_of(size, ("letter", "a4"), "size")
        if orientation is not _NOT_SAID:
            sides = ("landscape", "portrait")
            changes["orientation"] = _one_of(orientation, sides, "orientation")
        if margins is not _NOT_SAID:
            four = (
                (margins,) * 4 if isinstance(margins, int | float) else tuple(margins)
            )
            if len(four) != 4 or any(m < 0 for m in four):
                raise InputError("page(): margins= is one number of inches, or four.")
            changes["margins"] = tuple(float(m) for m in four)
        if font is not _NOT_SAID:
            changes["font"] = FAMILIES[family(font)][0]
        if font_size is not _NOT_SAID:
            if not font_size > 0:
                raise InputError("page(): font_size= must be more than 0.")
            changes["font_size"] = float(font_size)
        page = replace(self._says.page, **changes)
        if page.available <= 1:
            raise InputError("page(): these margins leave no room for the table.")
        breaks: dict[str, Any] = {}
        if keep_together is not _NOT_SAID:
            breaks["keep_together"] = self._names(keep_together, "keep_together") or ()
        if continuation is not _NOT_SAID:
            breaks["continuation"] = _lines((continuation or "",), "page()")[0]
        if panels is not _NOT_SAID:
            count = 1 if panels is None else panels
            if not isinstance(count, int) or isinstance(count, bool) or count < 1:
                raise InputError("page(): panels= must be a whole number from 1.")
            breaks["panels"] = count
        if repeat_columns is not _NOT_SAID:
            breaks["repeat_columns"] = self._names(repeat_columns, "repeat_columns")
        says = self._says
        if page_header is not _NOT_SAID:
            breaks["page_header"] = as_band(
                page_header, says.page_header, "page_header"
            )
        if page_footer is not _NOT_SAID:
            breaks["page_footer"] = as_band(
                page_footer, says.page_footer, "page_footer"
            )
        if lines is not _NOT_SAID:
            breaks["lines"] = as_lines(lines, says.lines)
        if spacing is not _NOT_SAID:
            breaks["spacing"] = _spacing(spacing, says.spacing)
        if stripe is not _NOT_SAID:
            breaks["stripe"] = _stripe(stripe)
        if full_width is not _NOT_SAID:
            breaks["full_width"] = bool(full_width)
        if decimal_mark is not _NOT_SAID:
            marks = (None, ".", ",")
            breaks["decimal_mark"] = _one_of(decimal_mark, marks, "decimal_mark")
        if footnote_marks is not _NOT_SAID:
            kinds = ("letters", "numbers", "symbols")
            breaks["footnote_marks"] = _one_of(footnote_marks, kinds, "footnote_marks")
        if empty_text is not _NOT_SAID:
            breaks["empty_text"] = _lines((empty_text,), "page()")[0]
        return self._with(page=page, **breaks)

    def _names(self, names: Any, setting: str) -> tuple[str, ...] | None:
        """One name or a list, checked."""
        if names is None:
            return None
        many = (names,) if isinstance(names, str) else tuple(names)
        return tuple(self._data.check(n, f"page(): {setting}=") for n in many)

    def spanners(self, spanners: Mapping[str, Any] | None) -> Report:
        """Headings over several columns.

        ``{"Active drug": ["drug_50", "drug_100"]}``. A dictionary inside a
        dictionary gives two levels, and a list can mix both:
        ``{"Treatment": ["placebo", {"Active drug": ["drug_50", "drug_100"]}]}``.
        A second call replaces the first. ``None`` takes the headings away.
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
    ) -> Report:
        """One section for each value of a column. Every section starts a page.

        ``label`` is the line above each section, such as ``"Sex: {sex}"``. It can
        name any column that has one value in each section. ``big_n`` is the number
        of subjects in each section: ``{"F": {"placebo": 53}, "M": ...}``. It wins
        over ``.big_n()``. A second call replaces the first, and ``None`` takes the
        sections away.
        """
        self._need_frame("split_by()")
        if column is None:
            return self._with(split=None)
        self._data.check(column, "split_by()")
        if label is None:
            name = dict(self._says.columns).get(column, column)
            label = name.replace("{", "{{").replace("}", "}}") + f": {{{column}}}"
        _lines((label,), "split_by()")
        # A name in the label that is not a column stops here.
        line(label, "split_by(): label=", dict.fromkeys(self._data.names, ""))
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
        new = self._with(split=Split(column, label, counts))
        return new._checked("split_by()")

    def pipe(
        self, function: Callable[..., Report], *args: Any, **kwargs: Any
    ) -> Report:
        """Put your own function into the chain: ``.pipe(house_style)``."""
        out = function(self, *args, **kwargs)
        if not isinstance(out, Report):
            name = getattr(function, "__name__", "the function")
            raise InputError(f"pipe(): {name} must return the report.")
        return out

    # ---- files --------------------------------------------------------------

    def _whole(self) -> tuple[Table, ...]:
        """The table for a screen, which has no pages and so no panels."""
        if self._styled is not None:
            return lay_out(self._styled, self._says, screen=True)
        return resolve(self._data, replace(self._says, panels=1))

    def _paged(self, says: Settings) -> tuple[Table, ...]:
        if self._styled is not None:
            return lay_out(self._styled, says)
        return resolve(self._data, says)

    def _repr_html_(self) -> str | None:
        """What Jupyter and Quarto show when a cell ends with the report."""
        from ._formats.html import fragment

        target = quarto_target()
        if target == "docx":
            return None
        if target in ("pdf", "latex", "beamer"):
            warn(
                "Quarto keeps only words and lines of this table in a PDF made with "
                "LaTeX. Use 'format: typst' for the PDF, or 'format: docx'."
            )
        return fragment(self._whole(), converted=target not in ("", "html"))

    def _repr_markdown_(self) -> str | None:
        """A real Word table, if Quarto makes a Word file."""
        if quarto_target() != "docx":
            return None
        from ._formats.docx import fragment

        # Quarto's own page is upright, with the same margins as ours.
        page = replace(self._says.page, orientation="portrait")
        tables = self._paged(replace(self._says, page=page))
        return f"```{{=openxml}}\n{fragment(tables)}\n```"

    def save(
        self,
        *files: str | os.PathLike[str] | IO[bytes],
        format: Literal["rtf", "docx", "pdf", "html", "md"] | None = None,
    ) -> Report:
        """Write one or more files. The ending decides the format.

        ``.save(buffer, format="pdf")`` writes to memory. Everything is made before
        the first file is written, so an error leaves no half-finished files.
        A Markdown file (``.md``) holds the words of the table, with bold, italic,
        links and raised text. It has no colours, fonts or lines.
        """
        if not files:
            raise InputError("save() needs the name of a file, such as 'table.pdf'.")
        targets = [_target(f, format) for f in files]
        paths = [t.resolve() for t, _ in targets if isinstance(t, Path)]
        if len(set(paths)) < len(paths):
            raise InputError("save(): the same file is named twice.")
        tables: tuple[Table, ...] = ()
        made: dict[str, bytes] = {}
        for _, kind in targets:
            if kind == "html":
                made[kind] = _render(self._whole(), kind)
            elif kind == "md":
                # Numbers are lined up by counting characters, not by a font.
                page = replace(self._says.page, font="Courier New")
                text = self._with(page=page)
                made[kind] = _render(text._whole(), kind)
            elif kind not in made:
                tables = tables or self._paged(self._says)
                made[kind] = _render(tables, kind)
        _write([(target, made[kind]) for target, kind in targets])
        return self


def _styled(step: str) -> InputError:
    return InputError(
        f"{step} is for a data frame. This table comes from great_tables and is "
        "already finished: change its labels, styles and groups there."
    )


def _spacing(
    value: Mapping[str, int | Sequence[int]] | None, old: Mapping[str, tuple[int, int]]
) -> Mapping[str, tuple[int, int]]:
    if value is None:
        return SPACING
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
    value: str | Sequence[str | None] | None,
) -> tuple[str | None, str | None]:
    two = (None, value) if value is None or isinstance(value, str) else tuple(value)
    if len(two) != 2:
        raise InputError("page(): stripe= is one colour, or two.")
    odd, even = (None if color is None else as_hex(color) for color in two)
    return odd, even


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
        path = Path(file).expanduser()
        ending = "." + format if format else path.suffix.lower()
        if not path.parent.is_dir():
            raise InputError(f"The folder {str(path.parent)!r} does not exist.")
        target: Path | IO[bytes] = path
    else:
        if format is None:
            raise InputError("To write to memory, name the format: format='pdf'.")
        ending, target = "." + format, file
    if ending not in (".rtf", ".docx", ".pdf", ".html", ".md"):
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
