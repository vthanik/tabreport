"""``Report``: the data, the steps, and ``save``."""

from __future__ import annotations

import functools
import os
import re
import tempfile
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import replace
from itertools import chain
from pathlib import Path
from typing import IO, TYPE_CHECKING, Any, Literal, TypeVar, cast, get_args

import narwhals as nw

from . import _direct, _figure, _one_page, _values
from ._bands import as_band
from ._colors import as_hex
from ._errors import InputError, ReportError, warn
from ._frame import Frame
from ._great_tables import Styled, from_great_tables, lay_out
from ._lines import as_border, as_lines
from ._measure import basic, generic, named
from ._model import Align, Page, Table, VAlign
from ._quarto import can_click, in_quarto, quarto_target
from ._resolve import notes_below, notes_page, resolve
from ._settings import (
    AROUND,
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
    import pandas as pd
    import polars as pl
    from docx.document import Document
    from docx.text.paragraph import Paragraph
    from great_tables import GT
    from matplotlib.axes import Axes
    from matplotlib.figure import Figure
    from narwhals.typing import IntoDataFrame
    from plotnine import ggplot

    from ._direct import SupportsReport


F = TypeVar("F", bound=Callable[..., Any])


def _words_only(function: F) -> F:
    """People give ``.style()`` the look of a figure, or the name of a style."""

    @functools.wraps(function)
    def call(self: Report, *args: Any, **words: Any) -> Report:
        if args:
            raise InputError(
                'style(): write the names, for example .style(columns="n", bold=True). '
                "It is for tables. The look of a figure belongs to the figure itself: "
                "plot.theme(...)."
            )
        return cast(Report, function(self, **words))

    return cast(F, call)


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
    "footnote": (*_TEXT, "align", *_EDGES[:2], "hanging"),
    "page_header": (*_TEXT, "border_bottom"),
    "page_footer": (*_TEXT, "border_top"),
    "table": _EDGES,
}
"""What ``style()`` can change in each part."""
_WITH_ROWS = ("body", "group", "section")
_WITH_COLUMNS = ("body", "header", "spanner", "group")


class Report:
    """Create a report from a data frame or a ``great_tables`` table.

    A report holds the data and the layout. Each method returns a new report, so calls
    can be chained::

        import pandas as pd
        import tabreport as tr

        sales = pd.DataFrame({"product": ["Tea", "Coffee"], "units": [120, 85]})

        (
            tr.Report(sales, columns={"product": "Product", "units": "Units"})
            .title("Sales by product")
            .save("sales.pdf", "sales.docx")
        )

    The data frame needs one row for each row of the printed table. The package does not
    calculate or summarize: it prints the values it receives.

    A ``great_tables`` table keeps its own labels, styles and groups. Only the methods
    for the page around it apply: ``title()``, ``footnote()``, ``page()``, ``view()``,
    ``pipe()``, ``save()`` and ``to_docx()``.

    Args:
        data: The table to print: a pandas, Polars or other data frame that Narwhals
            supports, or a ``great_tables.GT`` object.
        columns: The columns to print, from left to right. If omitted, all columns are
            printed.

            - A dictionary maps each column name to its label, for example
              ``{"age": "Age (years)"}``.
            - A list keeps the labels stored in ``df.attrs["labels"]`` of a pandas data
              frame. A column without a stored label is printed under its own name.

    Raises:
        ReportError: If a column does not exist, if ``columns`` is empty or names
            a column twice, or if ``columns`` is used with a ``great_tables`` table.

    Examples:
        >>> import pandas as pd
        >>> import tabreport as tr
        >>> age = pd.DataFrame(
        ...     {
        ...         "stat": ["Mean (SD)", "Median"],
        ...         "drug": ["63.3 (9.1)", "64.0"],
        ...         "placebo": ["61.1 (8.9)", "61.0"],
        ...     }
        ... )
        >>> columns = {"stat": "", "drug": "Drug", "placebo": "Placebo"}
        >>> report = (
        ...     tr.Report(age, columns=columns)
        ...     .title("Table 1", "Age of the patients")
        ...     .show_n({"drug": 90, "placebo": 90})
        ...     .footnote("SD = standard deviation.")
        ... )
        >>> report.save("table-1.docx")
                     Table 1
               Age of the patients
        ─────────────────────────────────
                      Drug      Placebo
                      N=90        N=90
        ─────────────────────────────────
        Mean (SD)  63.3 (9.1)  61.1 (8.9)
        Median     64.0        61.0
        ─────────────────────────────────
        SD = standard deviation.
    """

    __slots__ = ("_figure", "_frame", "_made", "_parts", "_says", "_styled")

    def __init__(
        self,
        data: IntoDataFrame | GT | Report | SupportsReport,
        columns: Mapping[str, str] | Sequence[str] | None = None,
    ) -> None:
        self._figure: _figure.Figure | None = None
        self._parts: _one_page.Parts = ()
        self._made = _direct.tells(data)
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
        made = self._made or other._made
        self._copy(other)
        self._made = made
        self._says = _over(other._says, said)
        if columns is not None:
            self._need_frame("Report(columns=)")
            self._says = replace(self._says, columns=self._labelled(columns))

    def _copy(self, other: Report) -> None:
        """Take what the other holds."""
        self._styled, self._figure = other._styled, other._figure
        self._parts = other._parts
        self._made = other._made
        if hasattr(other, "_frame"):
            self._frame = other._frame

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
        new._copy(self)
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
        if self._parts:
            raise InputError(
                f"{step} is for a table, and this is a page with several parts. Use "
                "it on the table before tr.one_page()."
            )

    def _inside(self, change: Callable[[Report], Report]) -> Report:
        """The same step for each part of a page."""
        new = self._with()
        new._parts = tuple(tuple(map(change, row)) for row in self._parts)
        return new

    def _with_basic_fonts(self) -> Report:
        """For RTF: with the closest of three fonts, and laid out for them."""
        new = self._inside(Report._with_basic_fonts)
        says = self._says
        new._says = replace(
            says,
            page=replace(says.page, font=basic(says.page.font)),
            styles=tuple(
                replace(s, settings={**s.settings, "font": basic(font)})
                if (font := s.settings.get("font"))
                else s
                for s in says.styles
            ),
            basic_fonts=True,
        )
        return new

    def __repr__(self) -> str:
        """The table as text. A terminal and ``print()`` show it."""
        from ._formats.console import render

        says = self._says
        if self._figure is not None:
            count = len(self._figure.plots)
            what = f"{count} figures" if count > 1 else "1 figure"
            return "\n".join([f"<Report: {what}>", *(f"  {t}" for t in says.titles)])
        page = replace(
            says.page, font="Courier New", screen_font=None
        )  # Every letter is equally wide.
        whole = self._with(page=page)._whole(panels=False, drawn=False)
        text = render(whole, "all" if self._parts else says.view)
        if self._styled is not None or self._parts:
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
        if says.split and says.section:
            raise InputError(
                f"{step}: split_by() prints a line above each section already. Write "
                "the text in label= of split_by(), and leave section() out."
            )
        if not says.shown:
            raise InputError(f"{step}: no other column is left to print.")
        return self

    # ---- steps --------------------------------------------------------------

    def title(self, *lines: str) -> Report:
        """Set the title lines above the table.

        The title is repeated on every page. A second call replaces the first, and a
        call without arguments removes the title.

        Args:
            lines: One string for each line. Write ``{{`` to print a curly bracket. Use
                ``tr.markdown()`` for bold, italic or superscript text.

        Returns:
            A new report with this title.

        Raises:
            ReportError: If a line is not a string.

        Examples:
            >>> import pandas as pd
            >>> import tabreport as tr
            >>> age = pd.DataFrame(
            ...     {
            ...         "stat": ["Mean (SD)", "Median"],
            ...         "drug": ["63.3 (9.1)", "64.0"],
            ...         "placebo": ["61.1 (8.9)", "61.0"],
            ...     }
            ... )
            >>> columns = {"stat": "", "drug": "Drug", "placebo": "Placebo"}
            >>> tr.Report(age, columns=columns).title("Table 1", "Age of the patients")
                         Table 1
                   Age of the patients
            ─────────────────────────────────
                       Drug        Placebo
            ─────────────────────────────────
            Mean (SD)  63.3 (9.1)  61.1 (8.9)
            Median     64.0        61.0
            ─────────────────────────────────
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
        position: Literal["first", "last"] | None = None,
    ) -> Report:
        """Add footnotes below the table.

        Without a target, the text is printed as a plain line. With a target (``rows``,
        ``columns``, ``spanner`` or ``part``), the footnote starts with a raised mark,
        and the same mark is printed at the target. Footnotes with the same text share
        one mark.

        Each call adds footnotes to those already there.

        Args:
            lines: One string for each footnote.
            rows: Mark the first printed cell of the matching rows: a dictionary such as
                ``{"stat": "Mean"}``, a Polars expression, or a function that receives
                the data frame. With ``columns``, mark the cells where rows and columns
                meet.
            columns: Mark the labels of these columns.
            spanner: Mark the spanning headings with this text.
            part: Mark another part of the table: ``"group"`` for the group headings,
                ``"section"`` for the line above each section, ``"title"``, or
                ``"header"`` for all column labels.
            own_page: Print the footnotes on a separate page after the table. Only for
                footnotes without a target.
            position: ``"first"`` prints the footnotes above all others, usual for the
                source of the data. ``"last"`` prints them below all others, also below
                those with a mark. By default, a footnote without a target follows the
                earlier ones, and footnotes with a mark come after it. Only for
                footnotes without a target.

        Returns:
            A new report with the added footnotes.

        Raises:
            ReportError: If a target does not exist, if ``spanner`` and ``part``
                are combined, or if ``own_page`` or ``position`` is used with a target.

        Examples:
            >>> import pandas as pd
            >>> import tabreport as tr
            >>> age = pd.DataFrame(
            ...     {
            ...         "stat": ["Mean (SD)", "Median"],
            ...         "drug": ["63.3 (9.1)", "64.0"],
            ...         "placebo": ["61.1 (8.9)", "61.0"],
            ...     }
            ... )
            >>> columns = {"stat": "", "drug": "Drug", "placebo": "Placebo"}
            >>> tr.Report(age, columns=columns).footnote("SD = standard deviation.")
            ─────────────────────────────────
                       Drug        Placebo
            ─────────────────────────────────
            Mean (SD)  63.3 (9.1)  61.1 (8.9)
            Median     64.0        61.0
            ─────────────────────────────────
            SD = standard deviation.
        """
        texts = _lines(lines, "footnote()")
        plain = all(x is None for x in (rows, columns, spanner, part))
        if position is not None:
            if position not in ("first", "last"):
                raise InputError(
                    f"footnote(): position= is 'first' or 'last', not {position!r}."
                )
            if not plain or own_page:
                raise InputError(
                    "footnote(): position= is for lines below the table without a "
                    "place."
                )
            if position == "first":
                return self._with(first_notes=(*self._says.first_notes, *texts))
            return self._with(last_notes=(*self._says.last_notes, *texts))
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

    def show_n(
        self, counts: Mapping[str, float | str], text: str | None = None
    ) -> Report:
        """Print the number of subjects below the column labels, such as ``N=86``.

        A second call updates the columns it names and keeps the others.

        Args:
            counts: A dictionary with the name of each column and its number, for
                example ``{"placebo": 86, "drug_50": 96}``. A string instead of a number
                is printed unchanged.
            text: The text to print, with ``{n}`` in place of the number. A text without
                ``{n}``, such as ``"n (%)"``, is printed without the number. Default:
                ``"N={n}"``.

        Returns:
            A new report with the numbers in its header.

        Raises:
            ReportError: If a column does not exist or is not printed, or if
                ``text`` holds another word in curly brackets.

        Examples:
            >>> import pandas as pd
            >>> import tabreport as tr
            >>> age = pd.DataFrame(
            ...     {
            ...         "stat": ["Mean (SD)", "Median"],
            ...         "drug": ["63.3 (9.1)", "64.0"],
            ...         "placebo": ["61.1 (8.9)", "61.0"],
            ...     }
            ... )
            >>> columns = {"stat": "", "drug": "Drug", "placebo": "Placebo"}
            >>> tr.Report(age, columns=columns).show_n({"drug": 90, "placebo": 88})
            ─────────────────────────────────
                          Drug      Placebo
                          N=90        N=88
            ─────────────────────────────────
            Mean (SD)  63.3 (9.1)  61.1 (8.9)
            Median     64.0        61.0
            ─────────────────────────────────
        """
        self._need_frame("show_n()")
        if not isinstance(counts, Mapping):
            raise InputError(
                "show_n() needs the number for each column, such as {'placebo': 86}. A "
                "report has only the finished rows and cannot count subjects."
            )
        shown = [name for name, _ in self._says.columns]
        for name in counts:
            self._data.check(name, "show_n()")
            if name not in shown:
                raise InputError(f"show_n(): column {name!r} is not shown.")
        if text is not None and re.search(r"(?<!\{)\{(?!n\})\w*\}", text):
            raise InputError(
                f"show_n(): text={text!r} has another word than n in its brackets. "
                "Write {n}, as in 'N={n}'."
            )
        return self._with(
            show_n={**self._says.show_n, **counts},
            show_n_text=self._says.show_n_text if text is None else text,
        )

    def groups(
        self,
        *columns: str,
        display: Literal["row", "column", "repeat"] = "row",
        blank_line: bool | str | Sequence[str] | None = None,
    ) -> Report:
        """Group rows by the values of one or more columns.

        Rows are not sorted: sort the data first, so that the rows of a group follow one
        another. A second call replaces the first.

        Args:
            columns: The grouping columns, from the outer group to the inner group. They
                do not have to be listed in ``Report(columns=)``.
            display: How the name of a group is printed.

                - ``"row"``: as a heading above the rows of the group. The column itself
                  is not printed.
                - ``"column"``: in its own column, on the first row of the group only.
                  This is the usual form of a listing.
                - ``"repeat"``: in its own column, on every row.
            blank_line: Whether to leave an empty line between groups. The name of a
                grouping column, or a list of names, adds the line only where that
                column changes. Default: ``True`` for ``display="row"``, otherwise
                ``False``.

        Returns:
            A new report with grouped rows.

        Raises:
            ReportError: If a column does not exist or is named twice, if it is
                also used in ``split_by()``, or if no other column is left to print.

        Examples:
            >>> import pandas as pd
            >>> import tabreport as tr
            >>> table = pd.DataFrame(
            ...     {
            ...         "part": ["Age", "Sex", "Sex"],
            ...         "row": ["Mean (SD)", "Women", "Men"],
            ...         "drug": ["63.3 (9.1)", "27 (30%)", "63 (70%)"],
            ...     }
            ... )
            >>> tr.Report(table, columns={"row": "", "drug": "Drug"}).groups("part")
            ───────────────────────
                         Drug
            ───────────────────────
            Age
              Mean (SD)  63.3 (9.1)
            <BLANKLINE>
            Sex
              Women      27 (30%)
              Men        63 (70%)
            ───────────────────────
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

    @_words_only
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
        align: Literal["left", "center", "right", "decimal", "auto"] | None = None,
        valign: Literal["top", "middle", "bottom"] | None = None,
        border: str | None = None,
        border_top: str | None = None,
        border_bottom: str | None = None,
        border_left: str | None = None,
        border_right: str | None = None,
        padding: float | Mapping[str, float] | None = None,
        width: float | str | None = None,
        wrap: bool | None = None,
        hanging: bool | None = None,
        indent_by: str | None = None,
        align_by: str | None = None,
        format: str | Callable[[Any], Any] | None = None,
        missing: str | None = None,
    ) -> Report:
        """Change the appearance of cells and other parts of the table.

        Select the cells with ``rows``, ``columns``, ``cells``, ``spanner`` or ``part``.
        All other parameters set their appearance. Without a selection, the style
        applies to every cell of the table body.

        Properties that are not given stay as they are. If two styles set the same
        property of a cell, the later one wins.

        Args:
            rows: Select rows by a dictionary, a Polars expression or a function.

                - A dictionary with a column name and a value, for example
                  ``{"visit": "Week 8"}``: the rows with this value. A list selects
                  several values. With several columns, all of them must match.
                - A Polars expression, for example ``pl.col("n") > 10``. Only for a
                  Polars data frame.
                - A function that receives the data frame and returns one ``True`` or
                  ``False`` for each row, for example ``lambda df: df["n"] > 10``.
                - With ``part="title"`` or ``part="footnote"``, the number of a line,
                  starting at 1, or a list of numbers.
            columns: Select columns by name. Also works with ``part="header"``.
            cells: Select single cells by their own values, across several columns. Use
                a Polars expression, for example ``cs.numeric() < 0`` with
                ``import polars.selectors as cs``, or a function that receives the data
                frame, for example ``lambda df: df[["a", "b"]] < 0`` for the columns
                ``a`` and ``b``. Cannot be combined with another selection.
            spanner: Select spanning headings by their text.
            part: Select another part of the table. ``"table"`` accepts only borders and
                draws them around the whole table. Default: ``"body"``.
            bold: Print the text in bold.
            italic: Print the text in italics.
            underline: Underline the text.
            color: Text color: a CSS name such as ``"navy"``, or a hex code such as
                ``"#1f4e79"``.
            background: Background color of the cell, written like ``color``.
            font: Font family, such as ``"Arial"``. Any font of your computer can be
                named.
            font_size: Font size in points.
            align: Horizontal alignment. ``"decimal"`` aligns numbers at the decimal
                point; it is the default for columns of numbers. ``"auto"`` does so in
                Courier New and in the system font of a screen, and centers the values
                in Arial and most other fonts; it is the default for the columns named
                in ``show_n()``.
            valign: Vertical alignment, for a cell that is taller than its text.
            border: Border on all four sides, given as width, line style and color in
                any order, for example ``"1pt solid navy"``. The line styles are
                ``solid``, ``dashed``, ``dotted``, ``double`` and ``dashdot``. Omitted
                parts are ``0.5pt``, ``solid`` and nearly black. ``"none"`` removes the
                border.
            border_top: Top border only. Overrides ``border``.
            border_bottom: Bottom border only. Overrides ``border``.
            border_left: Left border only. Overrides ``border``.
            border_right: Right border only. Overrides ``border``.
            padding: Space between the text and the edge of the cell, in points: one
                number for all sides, or a dictionary such as ``{"top": 3, "left": 6}``.
                Default: 5.4 on the left and right, and 3 above and below column labels.
            width: Column width in inches, or a share of the text width such as
                ``"40%"``. Default: fitted to the content.
            wrap: Whether text may wrap onto several lines. ``False`` keeps the column
                on one line and wraps the other columns first. Default: ``True``.
            hanging: Whether the second line of a footnote starts under the second word
                of the first line, so that a mark such as ``[1]`` or ``Note:`` stands
                alone at the left. For ``part="footnote"``, on paper and on a screen.
            indent_by: Name of a column in the data that holds the indent level of each
                row: 0, 1, 2 and so on.
            align_by: Name of a column in the data that says which rows are aligned
                together when ``align="decimal"``. Rows with the same value are aligned
                with each other, such as all rows that show a mean. Default: all rows of
                the column.
            format: Number format for whole columns: a Python format string such as
                ``",.2f"``, or a function that receives one value and returns the text.
            missing: Text for missing values, in whole columns. Default: an empty cell.

        Returns:
            A new report with the added style.

        Raises:
            ReportError: If a column does not exist, if a property does not apply
                to the selected part, or if nothing is set.

        Examples:
            >>> import pandas as pd
            >>> import tabreport as tr
            >>> table = pd.DataFrame(
            ...     {
            ...         "part": ["Age", "Sex", "Sex"],
            ...         "row": ["Mean (SD)", "Women", "Men"],
            ...         "drug": ["63.3 (9.1)", "27 (30%)", "63 (70%)"],
            ...     }
            ... )
            >>> report = tr.Report(table).style(rows={"part": "Age"}, bold=True)
            >>> report = report.style(columns="drug", align="center")
            >>> report.save("table-1.pdf")
            ───────────────────────────
            part  row           drug
            ───────────────────────────
            Age   Mean (SD)  63.3 (9.1)
            Sex   Women       27 (30%)
            Sex   Men         63 (70%)
            ───────────────────────────
        """
        if (self._figure is None and not self._parts) or part not in AROUND:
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
            "hanging": hanging,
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
        if part != "body" and (side := said.get("align")) in ("decimal", "auto"):
            raise InputError(f"style(): align={side!r} is not for a {part}.")

    def _check_style(self, said: dict[str, Any]) -> None:
        for name in ("color", "background"):
            if said.get(name) is not None:
                said[name] = as_hex(said[name])
        for name in _EDGES:
            if name in said:
                said[name] = as_border(said[name], f"style(): {name}")
        if said.get("font") is not None:
            said["font"] = named(said["font"])
        size = said.get("size")
        if size is not None and not (isinstance(size, int | float) and size > 0):
            raise InputError("style(): font_size= must be more than 0.")
        if said.get("valign") not in ("top", "middle", "bottom", None):
            raise InputError("style(): valign= is 'top', 'middle' or 'bottom'.")
        for name in ("bold", "italic", "underline", "wrap", "hanging"):
            if not isinstance(said.get(name), bool | None):
                raise InputError(f"style(): {name}= must be True or False.")
        sides = ("left", "center", "right", "decimal", "auto", None)
        if said.get("align") not in sides:
            raise InputError(f"style(): align= must be one of {sides[:-1]}.")
        if (depth := said.get("indent_by")) is not None:
            self._data.check(depth, "style()")
            if depth not in self._data.numeric:
                raise InputError(f"style(): column {depth!r} must be numeric.")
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
        footnote_place: Literal["page", "table"] | None = None,
        empty_text: str | None = None,
    ) -> Report:
        """Set the paper, page breaks, page header and footer, and table lines.

        Every parameter defaults to ``None``, which leaves the current setting
        unchanged. The defaults listed below are those of a new report.

        Args:
            size: Paper size. Default: ``"letter"``.
            orientation: Page orientation. Default: ``"landscape"``.
            margins: Page margins in inches: one number for all sides, or a list in the
                order top, right, bottom, left. Default: ``1``.
            font: Font family, such as ``"Arial"``. Any font of your computer can be
                named, by the name that it has in Word. A PDF holds the font, and a Word
                file only names it. An RTF file has the closest of ``"Courier New"``,
                ``"Arial"`` and ``"Times New Roman"``. Default: ``"Courier New"`` in
                PDF, Word and RTF, and the system font of the computer on a screen and
                in HTML.
            font_size: Font size in points, in files and on a screen. Default: ``9`` in
                PDF, Word and RTF, and ``10`` on a screen and in HTML.
            rows_per_page: Maximum number of data rows on a page. The count starts again
                in each section of ``split_by()``, and group headings are repeated on
                the new page. Default: as many rows as fit.
            keep_together: Rows that a page break must not separate.

                - ``True``: the rows of each group from ``groups()``, or of each row
                  group in a ``great_tables`` table.
                - A column name or a list of names: neighboring rows with the same
                  value.

                A block longer than a page is still split. Default: ``False``.
            keep_rows: When a page may end inside a block of ``keep_together``. With
                ``{"before": 3, "after": 2}``, or ``[3, 2]`` for short, a block may be
                split if at least 3 rows stay before the break and 2 follow it.
                ``"all"`` never splits a block that fits on a page. Default: ``"all"``.
            continuation: Text for the pages on which a table continues, such as
                ``"(continued)"``. In Word and RTF files it needs ``rows_per_page`` or
                ``panels``, because Word sets the other page breaks itself. Default: no
                text.
            repeat_groups: Whether to repeat the group heading, followed by
                ``(continued)``, when a page starts inside a group. A string replaces
                that word, for example ``"(cont.)"``. In Word and RTF files it needs
                ``rows_per_page``. Default: ``True`` for groups with headings, including
                those of ``great_tables``.
            panels: Split a wide table into sets of columns, each on its own pages: the
                number of sets, or a list with the columns of each set, such as
                ``[["placebo"], ["drug_50", "drug_100"]]``. On a screen the sets are
                shown below one another. Default: ``1``.
            repeat_columns: Columns to repeat at the start of every panel. Default: the
                first column.
            page_header: Lines at the top edge of the paper, as a dictionary with the
                keys ``"left"``, ``"center"`` and ``"right"``, for example
                ``{"right": "Page {page} of {npages}"}``. A list prints several lines.
                The placeholders are ``{page}``, ``{npages}``, ``{program}``,
                ``{program_path}`` and ``{datetime}`` (UTC). ``{}`` removes the header.
                Default: none.
            page_footer: Lines at the bottom edge of the paper, written like
                ``page_header``. Default: none.
            lines: The horizontal and vertical lines of the table.

                - ``"default"``: above and below the header, and below the table. A
                  table that goes on over several pages has the last one on every page.
                - ``"grid"``: around every cell.
                - ``"frame"``: around the table.
                - ``"none"``: no lines.
                - A dictionary changes single lines and keeps the others, for example
                  ``{"top": "none", "header": "1pt navy"}``. The keys are ``top``,
                  ``header``, ``bottom``, ``spanner``, ``rows``, ``footnote``, ``left``,
                  ``right`` and ``columns``. The values are written like ``border`` in
                  ``style()``.

                Default: ``"default"``.
            spacing: Empty lines above and below the ``title``, ``header`` (the column
                labels), ``body``, ``section`` and ``footnote``. One number sets both;
                two numbers set above and below. For example, ``{"header": (0, 1)}``
                leaves an empty line below the column labels, on every page, and
                ``{"title": (1, 2)}`` one line above the title and two below it.
                Default: ``1`` for title and section, ``0`` for the others.
            stripe: Background color of every second row, or a list of two colors that
                alternate. ``"none"`` removes the stripes. Default: ``"none"``.
            full_width: Whether to stretch the table to the full text width. Default:
                ``False``.
            place: Horizontal position of a table that is narrower than the page.
                Default: ``"center"``.
            row_height: Minimum height of the rows in points. Default: the height of the
                text.
            decimal_mark: The decimal mark used in the data. Set it only if a value such
                as ``1,234`` could be read in two ways. Default: detected from the data.
            footnote_marks: Footnote marks: ``"letters"`` (a, b, c), ``"numbers"`` (1,
                2, 3) or ``"symbols"`` (*, †, ‡). Default: ``"letters"``.
            footnote_place: Where the footnotes stand in PDF, Word and RTF files.

                - ``"page"``: at the bottom of every page.
                - ``"table"``: directly below the last row, as wide as the table. A
                  table that goes on over several pages has them once, at its end. With
                  ``rows_per_page``, every page has them.

                Default: ``"page"``.
            empty_text: Text to print when the data frame has no rows. Default:
                ``"No data available to report"``.

        Returns:
            A new report with these settings.

        Raises:
            ReportError: If a value is not allowed, if the margins leave no room
                for the table, or if a setting for tables is used on a ``great_tables``
                table.

        Examples:
            >>> import pandas as pd
            >>> import tabreport as tr
            >>> age = pd.DataFrame(
            ...     {
            ...         "stat": ["Mean (SD)", "Median"],
            ...         "drug": ["63.3 (9.1)", "64.0"],
            ...         "placebo": ["61.1 (8.9)", "61.0"],
            ...     }
            ... )
            >>> columns = {"stat": "", "drug": "Drug", "placebo": "Placebo"}
            >>> report = tr.Report(age, columns=columns).page(
            ...     page_header={"right": "Page {page} of {npages}"}
            ... )
            >>> report.save("table-1.rtf")
            ─────────────────────────────────
                       Drug        Placebo
            ─────────────────────────────────
            Mean (SD)  63.3 (9.1)  61.1 (8.9)
            Median     64.0        61.0
            ─────────────────────────────────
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
            # A page gives these settings to its tables.
            if value is not None and self._figure is None and not self._parts:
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
            changes["font"] = named(font)
            changes["screen_font"] = None
        if font_size is not None:
            if not font_size > 0:
                raise InputError("page(): font_size= must be more than 0.")
            changes["font_size"] = float(font_size)
            changes["screen_size"] = None
        page = replace(self._says.page, **changes)
        if page.available <= 1:
            raise InputError("page(): these margins leave no room for the table.")
        breaks: dict[str, Any] = {}
        if keep_together is not None:
            if keep_together is True and not self._says.groups:
                # A table of tabsummary has named its groups already.
                breaks["keep_together"] = self._says.keep_together or True
            elif isinstance(keep_together, bool):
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
        if footnote_place is not None:
            both = ("page", "table")
            breaks["footnote_place"] = _one_of(footnote_place, both, "footnote_place")
        if empty_text is not None:
            breaks["empty_text"] = _lines((empty_text,), "page()")[0]
        new = self._with(page=page, **breaks)
        if not self._parts:
            return new
        text = {"font": font, "font_size": font_size, "place": place}
        rows = {
            "row_height": row_height,
            "lines": lines,
            "spacing": spacing,
            "stripe": stripe,
            "full_width": full_width,
            "decimal_mark": decimal_mark,
            "empty_text": empty_text,
        }

        def change(one: Report) -> Report:
            # A great_tables table is finished, so it takes only the first three.
            return one.page(**cast(Any, text if one._styled else text | rows))

        return new._inside(change)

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

    def spanners(
        self,
        spanners: Mapping[
            str, str | Sequence[str | Mapping[str, Any]] | Mapping[str, Any]
        ]
        | None,
    ) -> Report:
        """Add headings that span several columns.

        A second call replaces the first.

        Args:
            spanners: A dictionary that maps each heading to its columns, for example
                ``{"Active drug": ["drug_50", "drug_100"]}``. For two levels, put a
                dictionary inside the list, for example ``{"Treatment": ["placebo",
                {"Active drug": ["drug_50", "drug_100"]}]}``. ``None`` removes all
                spanning headings.

        Returns:
            A new report with the headings.

        Raises:
            ReportError: If a column does not exist, is not printed, or is placed
                under two headings.

        Examples:
            >>> import pandas as pd
            >>> import tabreport as tr
            >>> age = pd.DataFrame(
            ...     {
            ...         "stat": ["Mean (SD)", "Median"],
            ...         "drug": ["63.3 (9.1)", "64.0"],
            ...         "placebo": ["61.1 (8.9)", "61.0"],
            ...     }
            ... )
            >>> columns = {"stat": "", "drug": "Drug", "placebo": "Placebo"}
            >>> both = {"Treatment": ["drug", "placebo"]}
            >>> tr.Report(age, columns=columns).spanners(both)
            ─────────────────────────────────
                             Treatment
                       ──────────────────────
                       Drug        Placebo
            ─────────────────────────────────
            Mean (SD)  63.3 (9.1)  61.1 (8.9)
            Median     64.0        61.0
            ─────────────────────────────────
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
        show_n: Mapping[Any, Mapping[str, float | str]] | None = None,
        note: str | None = None,
    ) -> Report:
        """Split the table into sections, one for each value of a column.

        Each section starts on a new page, below a line that names it. Sections appear
        in the order of the data. A second call replaces the first.

        Args:
            column: The column that defines the sections. It is not printed as a column.
                ``None`` removes the sections.
            label: The line above each section, with column names in curly brackets, for
                example ``"Sex: {sex}"``. A column can be used if it has a single value
                in each section. Default: the label of the column, a colon and its
                value.
            show_n: The numbers of subjects in each section: a dictionary with each
                value of ``column`` and its numbers, for example
                ``{"F": {"placebo": 53}, "M": {"placebo": 33}}``. They override those of
                ``show_n()``. Default: the numbers of ``show_n()`` in every section.
            note: A line below each section, above the footnotes. It accepts column
                names in curly brackets, as ``label`` does. Default: no line.

        Returns:
            A new report with sections.

        Raises:
            ReportError: If a column does not exist, if ``show_n`` names a value
                that is not in the data, or if a placeholder has several values in one
                section.

        Examples:
            >>> import pandas as pd
            >>> import tabreport as tr
            >>> table = pd.DataFrame(
            ...     {
            ...         "part": ["Age", "Sex", "Sex"],
            ...         "row": ["Mean (SD)", "Women", "Men"],
            ...         "drug": ["63.3 (9.1)", "27 (30%)", "63 (70%)"],
            ...     }
            ... )
            >>> tr.Report(table).split_by("part")
            part: Age
            ─────────────────────
            row        drug
            ─────────────────────
            Mean (SD)  63.3 (9.1)
            ─────────────────────
            <BLANKLINE>
            part: Sex
            ───────────────
            row    drug
            ───────────────
            Women  27 (30%)
            Men    63 (70%)
            ───────────────
        """
        self._need_frame("split_by()")
        if column is None:
            return self._with(split=None)
        if self._made and column not in self._data.names:
            raise InputError(
                f"split_by(): this table is already made and has no column {column!r}. "
                f"Make one table for each value of {column!r}, print the value with "
                '.section("..."), and save the tables in one file: '
                'tr.save([first, second], "all.pdf"). Each starts on a new page.'
            )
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
        counts = {value: dict(n) for value, n in (show_n or {}).items()}
        values = set(self._data.columns[column])
        shown = dict(self._says.columns)
        for value, n in counts.items():
            if value not in values:
                raise InputError(
                    f"split_by(): show_n= names {value!r}, which is not in column "
                    f"{column!r}."
                )
            for name in n:
                self._data.check(name, "split_by()")
                if name not in shown:
                    raise InputError(f"split_by(): column {name!r} is not shown.")
        new = self._with(split=Split(column, label, counts, note))
        return new._checked("split_by()")

    def section(self, text: str | None) -> Report:
        """Print a line between title and table that says what the table is about.

        It is the line that ``split_by()`` prints above each section, for a table that
        holds one section only. Use it when you make one table for each treatment or
        each sex and save them in one file. A second call replaces the first.

        Args:
            text: The line, for example ``"Sex: Female"``. Write ``{{`` to print a curly
                bracket. ``None`` removes the line.

        Returns:
            A new report with this line.

        Raises:
            ReportError: If the text is empty or not a string, or if the report has
                sections of ``split_by()``.

        Examples:
            >>> import pandas as pd
            >>> import tabreport as tr
            >>> women = pd.DataFrame(
            ...     {"stat": ["Mean (SD)", "Median"], "drug": ["63.3 (9.1)", "64.0"]}
            ... )
            >>> tr.Report(women).title("Age by sex").section("Sex: Female")
                 Age by sex
            Sex: Female
            ─────────────────────
            stat       drug
            ─────────────────────
            Mean (SD)  63.3 (9.1)
            Median     64.0
            ─────────────────────
        """
        self._need_frame("section()")
        if text is not None:
            _lines((text,), "section()")
            if not text.strip():
                raise InputError("section() needs a text. None removes the line.")
            line(text, "section()")
        return self._with(section=text)._checked("section()")

    def view(self, *, rows: int | Literal["all"]) -> Report:
        """Set how many rows are displayed at a time in a notebook or terminal.

        This setting does not affect saved files. Without it, a notebook displays up to
        100 rows at once and a longer table in pages of 50 rows, with buttons to turn
        them. A terminal prints the first 25 rows of a table that has more than 60. A
        Quarto document contains the whole table unless this method is used.

        Args:
            rows: The number of rows in each page. ``"all"`` displays the whole table.

        Returns:
            A new report with this display setting.

        Raises:
            ReportError: If ``rows`` is neither a positive whole number nor
                ``"all"``, or if the report holds a figure or comes from ``one_page()``.

        Examples:
            >>> import pandas as pd
            >>> import tabreport as tr
            >>> table = pd.DataFrame(
            ...     {
            ...         "part": ["Age", "Sex", "Sex"],
            ...         "row": ["Mean (SD)", "Women", "Men"],
            ...         "drug": ["63.3 (9.1)", "27 (30%)", "63 (70%)"],
            ...     }
            ... )
            >>> tr.Report(table).view(rows=2)
            ───────────────────────────
            part  row        drug
            ───────────────────────────
            Age   Mean (SD)  63.3 (9.1)
            Sex   Women      27 (30%)
            ───────────────────────────
            … and 1 more rows. .view(rows="all") shows all of them.
        """
        if self._figure is not None or self._parts:
            self._need_frame("view()")
        if rows != "all" and not _is_count(rows):
            raise InputError(
                f"view(): rows= is a number from 1 up, such as 30, or 'all', "
                f"not {rows!r}."
            )
        return self._with(view=rows)

    def pipe(
        self, function: Callable[..., Report], *args: Any, **kwargs: Any
    ) -> Report:
        """Apply a function to the report.

        ``report.pipe(function, 9)`` is the same as ``function(report, 9)``, but can be
        written inside a chain. Use it to share one house style between tables.

        Args:
            function: A function that receives the report as its first argument and
                returns a report.
            args: Positional arguments passed on to ``function``.
            kwargs: Keyword arguments passed on to ``function``.

        Returns:
            The report that ``function`` returns.

        Raises:
            ReportError: If ``function`` does not return a report.

        Examples:
            >>> import pandas as pd
            >>> import tabreport as tr
            >>> age = pd.DataFrame(
            ...     {
            ...         "stat": ["Mean (SD)", "Median"],
            ...         "drug": ["63.3 (9.1)", "64.0"],
            ...         "placebo": ["61.1 (8.9)", "61.0"],
            ...     }
            ... )
            >>> columns = {"stat": "", "drug": "Drug", "placebo": "Placebo"}
            >>> def house_style(report: tr.Report) -> tr.Report:
            ...     return report.footnote("Source: study A.")
            ...
            >>> tr.Report(age, columns=columns).pipe(house_style)
            ─────────────────────────────────
                       Drug        Placebo
            ─────────────────────────────────
            Mean (SD)  63.3 (9.1)  61.1 (8.9)
            Median     64.0        61.0
            ─────────────────────────────────
            Source: study A.
        """
        out = function(self, *args, **kwargs)
        if not isinstance(out, Report):
            name = getattr(function, "__name__", "the function")
            raise InputError(f"pipe(): {name} must return the report.")
        return out

    # ---- files --------------------------------------------------------------

    @property
    def frame(self) -> pd.DataFrame | pl.DataFrame:
        """Return the printed values as a data frame of strings.

        The data frame has one row for each printed row and one column for each printed
        column. Labels, formats and hidden columns are already applied, so that you can
        compare the printed table with an independent calculation.

        Returns:
            A pandas or Polars data frame, from the same library as the data. For a
            figure, the data that its package stored with the plot.

        Raises:
            ReportError: If the report holds a figure without data, or comes from
                ``one_page()``.

        Examples:
            >>> import pandas as pd
            >>> import tabreport as tr
            >>> table = pd.DataFrame(
            ...     {
            ...         "part": ["Age", "Sex", "Sex"],
            ...         "row": ["Mean (SD)", "Women", "Men"],
            ...         "drug": ["63.3 (9.1)", "27 (30%)", "63 (70%)"],
            ...     }
            ... )
            >>> tr.Report(table, columns={"row": "", "drug": "Drug"}).frame
                                Drug
            0  Mean (SD)  63.3 (9.1)
            1      Women    27 (30%)
            2        Men    63 (70%)
        """
        if self._figure is not None:
            if self._figure.frame is None:
                raise InputError(
                    "A figure has no printed values, so there is no data to give."
                )
            return self._figure.frame
        if self._parts:
            raise InputError(
                "This page has several parts. Use .frame of each table, or save them "
                "all: .save('page.pdf', data=True)."
            )
        if self._styled is not None:
            values = _values.of_html(self._styled.table)
            return _values.as_frame(values, self._styled.library)
        says = replace(self._says, marked=(), panels=1, rows_per_page=None)
        values = _values.of_tables(resolve(self._data, says, False, False))
        if not self._data.height:
            values = replace(values, rows=[])  # Else the words that say so.
        return _values.as_frame(values, nw.get_native_namespace(self._data.frame))

    def _whole(
        self, panels: bool = True, drawn: bool = True, paper: bool = False
    ) -> tuple[Table, ...]:
        """The table for a screen: no pages, and the panels below each other.

        Without ``panels`` it is one table for Markdown, where a column has no width.
        Without ``drawn``, the plots of a page with several parts are only named.
        ``paper`` is for Quarto, which can make a PDF of it: the text of the files.
        """
        says = self._says
        if not paper:
            says = replace(says, page=says.page.on_screen)
        says = replace(
            says, last_notes=(*says.last_notes, *says.own_notes), own_notes=()
        )
        if self._parts:
            says = replace(says, last_notes=(*self._says.last_notes, *self._own_notes))
            return (_one_page.lay_out(self._parts, says, panels, drawn),)
        if self._figure is not None:
            return _figure.lay_out(self._figure, says)
        if self._styled is not None:
            return lay_out(self._styled, says, screen=True)
        says = replace(says, rows_per_page=None)
        if panels:
            return resolve(self._data, says)
        return resolve(self._data, replace(says, panels=1), fitted=False)

    def _drawn(self) -> tuple[Table, ...]:
        """The table for a picture: the text of the files, and nothing of the page."""
        says = replace(
            self._says, page_header={}, page_footer={}, footnote_place="table"
        )
        if self._figure is None and not self._parts:
            paper = says.page.twips[0] / 1440, LONGEST
            says = replace(says, page=replace(says.page, paper=paper))
        tables = self._paged(says, grows=True)
        return tuple(_figure.as_high_as_needed(_wide_paper(one)) for one in tables)

    def _sheets(self) -> tuple[Table, ...]:
        """The table for Excel: the text of the files, as one table without pages.

        Each part of a page is a sheet, with the titles and notes of the page.
        """
        says = replace(
            self._says,
            rows_per_page=None,
            panels=1,
            footnote_place="page",
            last_notes=(*self._says.last_notes, *self._own_notes),
            own_notes=(),
        )
        if not self._parts:
            return self._with()._paged(says, grows=True)
        whole = _one_page.lay_out(self._parts, says, endless=True)
        return tuple(
            replace(
                part,
                page=whole.page,
                page_header=whole.page_header,
                page_footer=whole.page_footer,
                titles=(*whole.titles, *part.titles),
                notes=(*part.notes, *whole.notes),
            )
            for part in whole.every[1:]
        )

    @property
    def _own_notes(self) -> tuple[str, ...]:
        """The notes on a page of their own, first those of the parts."""
        inside = (one._own_notes for row in self._parts for one in row)
        return tuple(dict.fromkeys([*chain(*inside), *self._says.own_notes]))

    def _tables(
        self, says: Settings, known: dict[str, str], fitted: bool
    ) -> tuple[Table, ...]:
        """This table as a part of a page. ``known`` holds the marks of the others."""
        if self._styled is not None:
            return lay_out(self._styled, says, screen=not fitted)
        if not fitted:
            says = replace(says, rows_per_page=None, panels=1)
        return resolve(self._data, says, fitted=fitted, known=known)

    def _paged(self, says: Settings, grows: bool = False) -> tuple[Table, ...]:
        """``grows``: a wide table may be wider than the page."""
        tables: tuple[Table, ...]
        if self._parts:
            says = replace(says, own_notes=self._own_notes)
            tables = (_one_page.lay_out(self._parts, says),)
        elif self._figure is not None:
            tables = _figure.lay_out(self._figure, says)
        elif self._styled is not None:
            tables = lay_out(self._styled, says)
        else:
            tables = resolve(self._data, says, grows=grows)
        more = (notes_page(says, tables[-1]),) if says.own_notes else ()
        if says.footnote_place == "table":
            tables = tuple(map(notes_below, tables))
        return (*tables, *more)

    def _repr_html_(self) -> str | None:
        """What Jupyter and Quarto show when a cell ends with the report."""
        from ._formats.html import by_page, fragment
        from ._formats.html_pages import pages

        target = quarto_target()
        for one in (self, *chain(*self._parts)):
            if one._figure is not None:
                _figure.close(one._figure)
        drawn = self._figure or self._parts
        if target == "docx" or (drawn and target not in ("", "html")):
            return None
        if target in ("pdf", "latex", "beamer"):
            warn(
                "Quarto keeps only words and lines of this table in a PDF made with "
                "LaTeX. Use 'format: typst' for the PDF, or 'format: docx'."
            )
        screen = target in ("", "html")
        tables, size = self._whole(paper=not screen), self._says.view
        # A document holds the whole table, so pages are only for who asks for them.
        document = in_quarto() and not (size and can_click())
        if not drawn and size != "all" and not document:
            found = pages(tables, size)
            if found:
                return by_page(tables, found)
        return fragment(tables, converted=not screen)

    def _repr_markdown_(self) -> str | None:
        """A real Word table, if Quarto makes a Word file. A figure for all files."""
        target = quarto_target()
        drawn = self._figure or self._parts
        if target in ("", "html") or (not drawn and target != "docx"):
            return None
        from ._formats.docx import fragment
        from ._formats.md import figures

        # Quarto's own page is upright, with the same margins as ours.
        page = replace(self._says.page, orientation="portrait")
        if self._parts:
            return self._parts_for_quarto(page, target)
        # There the notes stand below the table anyway.
        tables = self._paged(replace(self._says, page=page, footnote_place="page"))
        if self._figure is not None:
            return figures(tables)
        return f"```{{=openxml}}\n{fragment(tables)}\n```"

    def _parts_for_quarto(self, page: Page, target: str) -> str:
        """The parts below each other, because a table cannot stand beside a figure."""
        from ._formats.docx import fragment
        from ._formats.html import fragment as html
        from ._formats.md import figures, lines_above, lines_below

        parts = tuple((one,) for row in self._parts for one in row)
        says = replace(
            self._says, page=page, last_notes=(*self._says.last_notes, *self._own_notes)
        )
        whole = _one_page.lay_out(parts, says, endless=True)
        out = [lines_above(whole)]
        for table in whole.every[1:]:
            if table.body[0].kind == "figure":
                out.append(figures([table]))
            elif target == "docx":
                out.append(f"```{{=openxml}}\n{fragment([table])}\n```")
            else:  # Quarto makes a table of its own out of it.
                out.append(f"```{{=html}}\n{html([table], converted=True)}\n```")
        return "\n\n".join(filter(None, [*out, *lines_below(whole)]))

    def save(
        self,
        *files: str | os.PathLike[str] | IO[bytes],
        format: Literal["rtf", "docx", "pdf", "html", "md", "png", "xlsx"]
        | None = None,
        data: bool | str | os.PathLike[str] = False,
    ) -> Report:
        """Write the report to one or more files.

        The file extension sets the format. All files are created before the first one
        is written, so an error never leaves incomplete files behind.

        Args:
            files: File names that end in ``.pdf``, ``.docx``, ``.rtf``, ``.xlsx``,
                ``.md``, ``.html`` or ``.png``, or binary file objects such as
                ``io.BytesIO()``. Existing files are overwritten. The folder must exist.
                An ``.xlsx`` file is one sheet with the whole table. A ``.png`` file is
                one picture of the whole table, without the page around it. It needs the
                package ``pypdfium2``.
            format: The file format. Required for a file object, and for a name with
                another extension. If omitted, the extension decides.
            data: Whether to save the printed values as well, for checking the table.

                - ``False``: do not save them.
                - ``True``: save a CSV file next to each file, with the same name, for
                  example ``t.csv`` for ``t.pdf``.
                - A file name ending in ``.csv``, ``.parquet`` or ``.json``: save them
                  there.

        Returns:
            The same report, so that the chain can continue.

        Raises:
            ReportError: If the extension is unknown, if the folder does not
                exist, or if a file cannot be written, for example because it is open in
                Word.

        Examples:
            >>> import pandas as pd
            >>> import tabreport as tr
            >>> age = pd.DataFrame(
            ...     {
            ...         "stat": ["Mean (SD)", "Median"],
            ...         "drug": ["63.3 (9.1)", "64.0"],
            ...         "placebo": ["61.1 (8.9)", "61.0"],
            ...     }
            ... )
            >>> columns = {"stat": "", "drug": "Drug", "placebo": "Placebo"}
            >>> report = tr.Report(age, columns=columns).title("Table 1")
            >>> report.save("table-1.pdf", "table-1.docx")
                         Table 1
            ─────────────────────────────────
                       Drug        Placebo
            ─────────────────────────────────
            Mean (SD)  63.3 (9.1)  61.1 (8.9)
            Median     64.0        61.0
            ─────────────────────────────────
        """
        _save([self], files, format, data, numbered=False)
        return self

    def to_docx(
        self, document: Document, at: str | Paragraph | None = None
    ) -> Document:
        """Insert the report into a Word document of ``python-docx``.

        This is the last step, when the table is final. The table gets the width that
        the text has there, and keeps its own font. The titles are its first rows, and
        the footnotes its last rows. The document keeps its paper, its margins and its
        own page header and footer.

        Args:
            document: The document, for example ``docx.Document("article.docx")``. Save
                it with its own ``save()``.
            at: Where to insert the report.

                - A text, such as ``"[Table 1]"``: in place of the paragraph that holds
                  this text and nothing else.
                - A paragraph of the document: below it.
                - ``None``: at the end.

        Returns:
            The same document.

        Raises:
            ReportError: If ``document`` is not a document of ``python-docx``, or
                if ``at`` is not in it, or is in it more than once.

        Examples:
            >>> import pandas as pd
            >>> import tabreport as tr
            >>> age = pd.DataFrame(
            ...     {
            ...         "stat": ["Mean (SD)", "Median"],
            ...         "drug": ["63.3 (9.1)", "64.0"],
            ...         "placebo": ["61.1 (8.9)", "61.0"],
            ...     }
            ... )
            >>> columns = {"stat": "", "drug": "Drug", "placebo": "Placebo"}
            >>> import docx
            >>> article = docx.Document()
            >>> _ = article.add_paragraph("[Table 1]")
            >>> report = tr.Report(age, columns=columns).title("Table 1")
            >>> article = report.to_docx(article, at="[Table 1]")
            >>> len(article.tables)
            1
        """
        from ._docx_into import insert

        _only_named([self])

        def make(page: Page) -> tuple[Table, ...]:
            says = replace(self._says, page=page, footnote_place="table")
            return tuple(map(_figure.as_high_as_needed, self._paged(says)))

        insert(document, at, self._says.page, make)
        return document


def figure(
    plot: Figure
    | Axes
    | ggplot
    | str
    | os.PathLike[str]
    | bytes
    | SupportsReport
    | Sequence[
        Figure | Axes | ggplot | str | os.PathLike[str] | bytes | SupportsReport
    ],
    *,
    width: float | None = None,
    height: float | None = None,
    align: Literal["left", "center", "right"] = "center",
    valign: Literal["top", "middle", "bottom"] = "middle",
    dpi: float = 300,
    alt: str | None = None,
) -> Report:
    """Create a report from a plot or an image.

    The figure is placed on a page with titles, footnotes, and a page header and footer,
    like a table::

        tr.figure(plot).title("Figure 1").footnote("A note.").save("figure.pdf")

    ``title()``, ``footnote()`` without a target, ``page()``, ``pipe()`` and ``save()``
    work on a figure. ``style()`` works with ``part="title"``, ``"footnote"``,
    ``"page_header"`` and ``"page_footer"``.

    A plot is drawn when the file is saved, at its final size on the page, so that the
    font sizes of the plot are kept.

    Args:
        plot: What to place on the page.

            - A matplotlib figure or axes, which includes the plots of pandas and
              seaborn.
            - A plotnine plot.
            - The path of a PNG or JPEG file, or its content as ``bytes``.
            - A list of these. Each one is placed on its own page, under the same
              titles.
            - A figure of a package that defines ``__tabreport__()``. It keeps its
              own footnotes, in a list too.
        width: Width in inches. If only one of ``width`` and ``height`` is given, the
            other one keeps the proportions. Default: the largest size that fits on the
            page.
        height: Height in inches. If both are given, a plot is redrawn with these
            proportions. Default: follows from ``width``.
        align: Horizontal position between the margins.
        valign: Vertical position between the titles and the footnotes.
        dpi: Resolution of a plot in dots per inch. An image file keeps its own
            resolution.
        alt: Alternative text that describes the figure, for readers who cannot see it.
            Default: the titles.

    Returns:
        A report that holds the figure.

    Raises:
        ReportError: If ``plot`` is not one of these kinds, if a file cannot be
            read, or if a size is not positive.

    Examples:
        >>> import matplotlib.pyplot as plt
        >>> import tabreport as tr
        >>> plot, axes = plt.subplots(figsize=(6, 3))
        >>> _ = axes.plot([0, 8, 16], [75.7, 73.4, 72.4], marker="o")
        >>> report = tr.figure(plot).title("Figure 1", "Mean blood pressure")
        >>> report.save("figure-1.pdf")
        <Report: 1 figure>
          Figure 1
          Mean blood pressure
    """
    if isinstance(plot, list | tuple) and len(plot) == 1 and _direct.tells(plot[0]):
        plot = plot[0]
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
    new._made = False
    new._styled, new._parts = None, ()
    if isinstance(held, list | tuple) and any(map(_direct.tells, held)):
        pairs = [_direct.unpacked(one, _direct.FIGURE) for one in held]
        many = [(one, each) for some, each in pairs for one in _figure.as_plots(some)]
        held = [one for one, _ in many]
        own["said"] = tuple(each for _, each in many)
    new._figure = _figure.Figure(_figure.as_plots(held), source=source, **own)
    new._says = _over(Settings(columns=()), said)
    return new


def one_page(
    parts: Sequence[Report | SupportsReport | Sequence[Report | SupportsReport]],
) -> Report:
    """Print several tables and figures together on one page.

    The parts share one title and one set of footnotes::

        tr.one_page([figure, table]).title("Figure 1").save("figure.pdf")

    The parts of a list stand below each other. A list inside the list puts its parts
    beside each other: ``tr.one_page([[figure, table]])``.

    A figure becomes smaller until the tables fit, but its letters never become smaller
    than 6.5 points. Give a figure its ``width`` and ``height`` to choose the size
    yourself. A table keeps its size. If it stands beside another part, its text may
    wrap.

    - ``title()`` sets the title of the page. A part that has a title of its own keeps
      it, directly above the part.
    - The footnotes of all parts are printed once below the page, and the marks go on
      from part to part. Several lines that start with ``Abbreviations:`` or
      ``Abbreviation:`` become one sorted line, the last one.
    - The paper, the page header and the page footer are those of the first part that
      sets them. ``page()`` on the result changes them, and also the font and the lines
      of all tables.

    Args:
        parts: The tables and figures, from top to bottom. Each one is a report from
            ``tr.Report()`` or ``tr.figure()``, or a result of a package that defines
            ``__tabreport__()``. A list inside the list holds the parts of one row,
            from left to right.

    Returns:
        A report that holds the page. ``title()``, ``footnote()`` without a target,
        ``page()``, ``pipe()`` and ``save()`` work on it, and so does ``style()`` with
        ``part="title"``, ``"footnote"``, ``"page_header"`` or ``"page_footer"``.

    Raises:
        ReportError: If ``parts`` is not a list of tables and figures. When the
            page is saved or displayed: if the parts do not fit on one page, or if a
            part has several pages of its own.

    Examples:
        >>> import pandas as pd
        >>> import tabreport as tr
        >>> age = pd.DataFrame(
        ...     {
        ...         "stat": ["Mean (SD)", "Median"],
        ...         "drug": ["63.3 (9.1)", "64.0"],
        ...         "placebo": ["61.1 (8.9)", "61.0"],
        ...     }
        ... )
        >>> columns = {"stat": "", "drug": "Drug", "placebo": "Placebo"}
        >>> first = tr.Report(age, columns=columns).title("Table 1a", "Women")
        >>> second = tr.Report(age, columns=columns).title("Table 1b", "Men")
        >>> tr.one_page([first, second]).save("table-1.pdf")
                    Table 1a
                      Women
        ─────────────────────────────────
                   Drug        Placebo
        ─────────────────────────────────
        Mean (SD)  63.3 (9.1)  61.1 (8.9)
        Median     64.0        61.0
        ─────────────────────────────────
        <BLANKLINE>
                    Table 1b
                       Men
        ─────────────────────────────────
                   Drug        Placebo
        ─────────────────────────────────
        Mean (SD)  63.3 (9.1)  61.1 (8.9)
        Median     64.0        61.0
        ─────────────────────────────────
    """
    # A result of a package can be a list too, but it is one part.
    alone = _direct.tells(parts) or not isinstance(parts, list | tuple)
    rows = [] if alone else [_beside_each_other(one) for one in parts]
    if not rows or not all(rows):
        raise InputError(
            "one_page() needs a list of tables and figures: tr.one_page([figure, "
            "table]). A list inside the list puts them beside each other: "
            "tr.one_page([[figure, table]])."
        )
    every = tuple(tuple(map(_part, row)) for row in rows)
    new = object.__new__(Report)
    new._made = False
    new._styled, new._figure, new._parts = None, None, every
    new._says = _one_page.settings(every)
    return new


def _beside_each_other(one: Any) -> Sequence[Any]:
    many = isinstance(one, list | tuple) and not _direct.tells(one)
    return cast(Sequence[Any], one) if many else (one,)


def _part(one: Any) -> Report:
    if not isinstance(one, Report) and not _direct.tells(one):
        raise InputError(
            f"one_page(): {type(one).__name__!r} is not a table or a figure of this "
            "package. Use tr.Report(...) for data and tr.figure(...) for a plot."
        )
    report = _as_report(one)
    if report._parts:
        raise InputError(
            "one_page(): a page cannot stand inside another. Put all parts in one "
            "list: tr.one_page([a, [b, c]])."
        )
    return report


def save(
    reports: Report | SupportsReport | Sequence[Report | SupportsReport],
    *files: str | os.PathLike[str] | IO[bytes],
    format: Literal["rtf", "docx", "pdf", "html", "md", "png", "xlsx"] | None = None,
    data: bool | str | os.PathLike[str] = False,
) -> None:
    """Save several reports to one file.

    Each report starts on a new page and keeps its own paper, font, titles and
    footnotes. Page numbers run through the whole file. In an ``.xlsx`` file, each
    report is a sheet, named after its first title.

    Args:
        reports: The tables and figures, in the order of the file. Results of other
            packages are accepted if they define ``__tabreport__()``. A single
            report needs no list.
        files: File names or binary file objects, as in ``Report.save()``. Several names
            save the same reports in several formats.
        format: The file format, as in ``Report.save()``.
        data: Whether to save the printed values as well, as in ``Report.save()``. Each
            table gets its own file, numbered by its position in the list, for example
            ``all-1.csv`` and ``all-2.csv`` for ``all.docx``.

    Raises:
        ReportError: If ``reports`` is not a list of reports, if the extension is
            unknown, or if a file cannot be written.

    Examples:
        >>> import pandas as pd
        >>> import tabreport as tr
        >>> age = pd.DataFrame(
        ...     {
        ...         "stat": ["Mean (SD)", "Median"],
        ...         "drug": ["63.3 (9.1)", "64.0"],
        ...         "placebo": ["61.1 (8.9)", "61.0"],
        ...     }
        ... )
        >>> columns = {"stat": "", "drug": "Drug", "placebo": "Placebo"}
        >>> first = tr.Report(age, columns=columns).title("Table 1", "Women")
        >>> second = tr.Report(age, columns=columns).title("Table 2", "Men")
        >>> tr.save([first, second], "all.pdf")
    """
    alone = isinstance(reports, Report) or _direct.tells(reports)
    reports = cast(Any, [reports] if alone else reports)
    if (
        not isinstance(reports, Sequence)
        or not reports
        or not all(isinstance(one, Report) or _direct.tells(one) for one in reports)
    ):
        raise InputError(
            "save() needs a report or a list of reports: tr.save([a, b], 'all.pdf')."
        )
    every = [_as_report(one) for one in reports]
    _save(every, files, format, data, numbered=not alone)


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
                    page=replace(one._says.page, font="Courier New", screen_font=None)
                )._whole(panels=False)
            ]
            made[kind] = _render(whole, kind)
        elif kind == "png":
            made[kind] = _render([t for one in reports for t in one._drawn()], kind)
        elif kind == "xlsx":
            made[kind] = _workbook(reports)
        elif kind not in made:
            if kind == "docx":
                _only_named(reports)
            styled = any(part._styled for part in _every(reports))
            if kind == "rtf" and (styled or _other_fonts(reports)):
                own = [one._with_basic_fonts() for one in reports]
                whole = [t for one in own for t in one._paged(one._says)]
            else:
                whole = tables = tables or [
                    t for one in reports for t in one._paged(one._says)
                ]
            made[kind] = _render(whole, kind)
    written = [
        (
            path.with_stem(f"{path.stem}{number}"),
            _values.written(frame, path.suffix[1:].lower()),
        )
        for path, number, frame in values
    ]
    _write([*((target, made[kind]) for target, kind in targets), *written])


def _workbook(reports: Sequence[Report]) -> bytes:
    from ._formats.xlsx import render

    sheets: list[tuple[Table, ...]] = []
    for one in reports:
        tables = one._sheets()
        sheets += [(t,) for t in tables] if one._parts else [tables]
    return render(sheets)


def _wide_paper(table: Table) -> Table:
    """A picture ends where the table ends, so its paper can be as wide as that."""
    page, need = table.page, sum(table.widths)
    if need <= page.available:
        return table
    wide, high = (size / 1440 for size in page.twips)
    paper = wide + need - page.available, high
    return replace(table, page=replace(page, paper=paper))


def _every(reports: Sequence[Report]) -> list[Report]:
    """The reports and the parts of their pages."""
    return [part for one in reports for part in (one, *chain(*one._parts))]


def _other_fonts(reports: Sequence[Report]) -> list[str]:
    """The fonts besides Arial, Times New Roman and Courier New."""
    parts = _every(reports)
    fonts: list[str | None] = [part._says.page.font for part in parts]
    fonts += [s.settings.get("font") for part in parts for s in part._says.styles]
    return [f for f in dict.fromkeys(fonts) if f and not generic(f)]


def _only_named(reports: Sequence[Report]) -> None:
    """Say it if a reader of a Word file may not see the chosen font."""
    from ._formats.pdf_fonts import installed

    for font in _other_fonts(reports):
        text = (
            f"A Word file only names the font {font!r}. A computer without it "
            "shows another one. A PDF holds the font itself."
        )
        if not installed(font):
            text += (
                " This computer does not have it either, so the columns were measured "
                "with Arial."
            )
        warn(text)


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


def _frames(reports: Sequence[Report], numbered: bool) -> list[tuple[str, Any]]:
    """The printed values of each table, with its place in the list: ``"-2"``.

    In a page with several parts, their place in the page follows: ``"-2-1"``.
    """
    tables = []
    for i, one in enumerate(reports, 1):
        place = f"-{i}" if numbered else ""
        inside = enumerate(chain(*one._parts), 1)
        tables += [(f"{place}-{n}", part) for n, part in inside] or [(place, one)]
    found = [
        (place, one)
        for place, one in tables
        if one._figure is None or one._figure.frame is not None
    ]
    return [(place, one.frame) for place, one in found or tables[:1]]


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
    if "last_footnotes" in said:
        new["last_notes"] = tuple(said["last_footnotes"])
    if "keep_together" in said:
        new["keep_together"] = said["keep_together"] or ()
    if "repeat_groups" in said:
        new["repeat_groups"] = said["repeat_groups"]
    return replace(says, **new)


LONGEST = 100.0
"""Inches of a picture. More is a file that few programs open."""
_ENDINGS = (".rtf", ".docx", ".pdf", ".html", ".md", ".png", ".xlsx")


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
            ".html, .md, .png or .xlsx."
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
    elif kind == "png":
        from ._formats.png import render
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
        raise ReportError(
            f"Not saved: {', '.join(failed)}. Is the file open in another program? "
            f"Saved: {', '.join(saved) or 'none'}."
        )


def _new_mode() -> int:
    mask = os.umask(0)
    os.umask(mask)
    return 0o666 & ~mask
