"""``Report``: what is printed, the steps, and the ways out."""

from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import IO, TYPE_CHECKING, Any, Literal, cast

from . import _figure, _one_page, _row_counts
from ._build import EVERY, LINES, STYLED, around
from ._errors import ALONE, InputError, TablesError, each, warn
from ._great_tables import Styled, from_html
from ._look import LookSteps
from ._quarto import in_quarto, quarto_target
from ._read import Given, OnePage, Several, read, rows_of_page
from ._ready import Ready
from ._row_counts import says_text
from ._settings import Settings
from ._table import NO_N, Source, has_n, settings
from ._text import line
from ._theme import Step
from ._words import SIDES, Layout, in_small, only_known, wrong_step

if TYPE_CHECKING:
    import pandas as pd
    import polars as pl
    from great_tables import GT
    from matplotlib.axes import Axes
    from matplotlib.figure import Figure
    from narwhals.typing import IntoDataFrame
    from plotnine import ggplot

    from ._read import SupportsReport

    Anything = (
        IntoDataFrame
        | GT
        | Figure
        | Axes
        | ggplot
        | str
        | os.PathLike[str]
        | bytes
        | SupportsReport
        | LookSteps
        | Sequence[Any]
        | Mapping[str, Any]
    )


class Report(LookSteps):
    """Create a report from a table, a figure, or a list of them.

    A report prints what it is given and calculates nothing. Each step returns a new
    report, and ``save()`` writes the files.

    Args:
        data: What is printed.

            - a table or a figure of tabsummary
            - a data frame of pandas, Polars, PyArrow or another library, or a list of
              dictionaries. One row of the data is one row of the table.
            - a ``great_tables`` table, which keeps its look
            - a figure of matplotlib or plotnine, or the name or the bytes of a PNG or
              JPEG file
            - a list of these: one after another in one file, each on a page of its own
            - a dictionary of these, ``{"t_14_1_1": table}``. ``save()`` then writes a
              file for each name, ``"{name}.pdf"``, or one for all.
        row_labels: The column that names the rows. It is the first column.
        indent: The column that says how far each row label is indented: 0, 1, 2.
        row_groups: The column whose values stand above their rows, or a list of
            columns, from the outer to the inner one. The rows of a group are printed
            together, in the order of the data.
        pages: The column whose values each start on a new page, or a list of columns.
            The first one changes slowest. In Excel each value has a sheet.
        columns: The other columns to print, in this order. Default: all of them.
        layout: Where the names of the row groups stand. ``"compact"``: above their
            rows, which are indented. ``"tabular"``: in a column of their own, on the
            line of the first row. For one of several groups:
            ``{"VISIT": "tabular"}``. Default: ``"compact"``.
        width: For a picture: its width in inches, or text such as ``"89mm"``. Default:
            as large as the page allows.
        height: For a picture: its height in inches, or text such as ``"60mm"``.
        align: For a picture: ``"left"``, ``"center"`` or ``"right"``.
        alt: For a picture: a text that says what it shows, for people who cannot see
            it.

    Raises:
        ReportError: If the data cannot be read, or if a column does not exist.

    Examples:
        >>> import pandas as pd
        >>> import tabreport as tr
        >>> events = pd.DataFrame(
        ...     {
        ...         "term": ["Nervous system", "Headache", "Dizziness"],
        ...         "level": [0, 1, 1],
        ...         "placebo": ["8 (9.3)", "7 (8.1)", "2 (2.3)"],
        ...     }
        ... )
        >>> report = tr.Report(events, row_labels="term", indent="level")
        >>> report.column_headers({"placebo": "Placebo"}).title("Table 1")
                Table 1
        ───────────────────────
                        Placebo
        ───────────────────────
        Nervous system  8 (9.3)
          Headache      7 (8.1)
          Dizziness     2 (2.3)
        ───────────────────────
    """

    __slots__ = ("_given", "_made", "_steps")

    @only_known("Report")
    def __init__(
        self,
        data: Anything,
        *,
        row_labels: str | None = None,
        indent: str | None = None,
        row_groups: str | Sequence[str] | None = None,
        pages: str | Sequence[str] | None = None,
        columns: str | Sequence[str] | None = None,
        layout: Layout | Mapping[str, Layout] | None = None,
        width: float | str | None = None,
        height: float | str | None = None,
        align: Literal["left", "center", "right"] | None = None,
        alt: str | None = None,
    ) -> None:
        said = {
            "row_labels": row_labels,
            "indent": indent,
            "row_groups": row_groups,
            "pages": pages,
            "columns": columns,
            "layout": layout,
            "width": width,
            "height": height,
            "align": in_small(align, SIDES),
            "alt": alt,
        }
        self._given: Given
        self._steps: tuple[Step, ...]
        self._given, self._steps = read(data, said)
        self._made: list[Ready] | None = None

    def _add_look(
        self, name: str, args: tuple[Any, ...], words: dict[str, Any]
    ) -> Report:
        given = self._given
        if name == "title" and not isinstance(given, Several):
            pages = given.pages if isinstance(given, Source) else ()
            known = given.values if isinstance(given, _figure.Figure) else pages
            for text in args:  # A name that is no page column stops here.
                line(text, "title()", dict.fromkeys(known, ""))
        return _new(given, (*self._steps, Step(name, args, words)))

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(name)
        raise wrong_step(name, [one for one in dir(Report) if one[0] != "_"])

    # ---- the steps worked out -----------------------------------------------

    def _ready(self) -> list[Ready]:
        """The tables, figures and pages. They are worked out only once."""
        if self._made is None:
            self._made = self._worked_out()
        return self._made

    def _worked_out(self) -> list[Ready]:
        given, steps = self._given, self._steps
        if isinstance(given, Source):
            given, own = given.asked(steps)
            says = settings(given, own)
            used = {*says.shown, *given.row_groups, *given.pages, given.indent}
            names = () if given.told else given.frame.names
            unused = tuple(name for name in names if name not in used)
            numbers, told = given.numbers, given.told
            return [Ready(says, given.frame, numbers=numbers, unused=unused, told=told)]
        if isinstance(given, Styled):
            start = Settings(page=given.page, drawn=tuple(given.texts()))
            says = around(
                steps, start, STYLED, "a great_tables table with its own look"
            )
            return [Ready(says, styled=given)]
        if isinstance(given, _figure.Figure):
            start = Settings(drawn=tuple(_figure.texts(given)))
            says = around(steps, start, EVERY, "a figure")
            return [Ready(says, figure=_figure.titled(given, says.titles))]
        if isinstance(given, Several):
            inside = self._has_row_n()
            anywhere = inside or self._has_n()
            if not anywhere and any(says_text(one, "column_headers") for one in steps):
                warn(NO_N)
            if not inside and any(says_text(one, "row_groups") for one in steps):
                warn(_row_counts.NO_N)
            if pages := self._pages():
                every = [ready for page in pages for ready in page._ready()]
                return [replace(one, goes_on=i > 0) for i, one in enumerate(every)]
            pages = [one._below(steps) for one in given.reports]
            if given.names:
                named = dict(zip(given.names, pages, strict=True))
                made, failed = each(named, Report._ready)
                if failed:
                    raise TablesError(failed, given.names, made)
                return [replace(r, name=name) for name in made for r in made[name]]
            return [ready for page in pages for ready in page._ready()]
        for one in steps:
            if one.name == "add_footnote" and {"rows", "columns"} & set(one.words):
                raise InputError(
                    "add_footnote(): rows= and columns= name a place in one table. "
                    "Write this step for that table, before tr.one_page()."
                )
        down = [one for one in steps if one.name not in _OF_THE_PAGE]
        parts = tuple(
            tuple(one._below(down)._ready()[0] for one in row) for row in given.rows
        )
        own = [
            one
            for one in _without(_without(steps, "decimal_mark"), "dates")
            if (one.name in LINES or one.name == "theme")
            and not {"rows", "columns"} & set(one.words)
        ]
        says = around(own, Settings(), LINES, "a page with several parts")
        return [Ready(_one_page.settings(says, parts), parts=parts)]

    def _has_n(self) -> bool:
        """Whether this report, or one in it, says N."""
        given = self._given
        own = given.own_steps if isinstance(given, Source) else ()
        inside = given.reports if isinstance(given, Several) else ()
        return has_n((*own, *self._steps)) or any(one._has_n() for one in inside)

    def _has_row_n(self) -> bool:
        """Whether N stands inside this table, or inside one of the list."""
        given = self._given
        inside = given.reports if isinstance(given, Several) else ()
        own = isinstance(given, Source) and given.holds_n
        return own or any(one._has_row_n() for one in inside)

    def _pages(self) -> list[Report]:
        """The pages of one object, each with the steps of this report as its own."""
        given = self._given
        if not (isinstance(given, Several) and given.one):
            return []
        return [_new(one._given, (*one._steps, *self._steps)) for one in given.reports]

    def _below(self, steps: Sequence[Step]) -> Report:
        """This report in a list or on a page that has steps too. Its own ones win."""
        given = self._given
        if pages := self._pages():
            return _new(
                Several(tuple(one._below(steps) for one in pages), one=True), ()
            )
        if isinstance(given, Source):
            fits = [new for one in steps if (new := _for_rows(one, given))]
        elif isinstance(given, Several | OnePage):
            fits = list(steps)
        else:
            known = {*(STYLED if isinstance(given, Styled) else EVERY), "theme"}
            fits = [
                one
                for one in steps
                if one.name in known and not {"rows", "columns"} & set(one.words)
            ]
        if any("labels" in one.words for one in self._steps):
            fits = [new for one in fits if (new := _for_own_labels(one))]
        if (
            isinstance(given, Source)
            and not given.holds_n
            and not has_n((*given.own_steps, *fits, *self._steps))
        ):  # The text for N is for the other tables.
            fits = _without(fits, "n_text")
        if not isinstance(given, Several | OnePage) and not (
            isinstance(given, Source) and (given.ask or given.numeric)
        ):  # So is the mark of the numbers.
            fits = _without(fits, "decimal_mark")
        if isinstance(given, Source) and given.stat_labels is None:
            fits = [one for one in fits if one.name != "stat_labels"]
        fits = [new for one in fits for new in _with_dates(one, given)]
        before = [one for one in fits if one.name != "add_footnote"]
        after = [one for one in fits if one.name == "add_footnote"]
        return _new(given, (*before, *self._steps, *after))

    # ---- to look at ---------------------------------------------------------

    @property
    def frame(self) -> pd.DataFrame | pl.DataFrame:
        """Return the printed values as a data frame of text.

        Each value is as it is printed, so the table can be checked by a program. For a
        figure of tabsummary it is the data behind the figure.

        Returns:
            A data frame of the same library as the data. A page or a section is a row
            with only its name.

        Raises:
            ReportError: If the report is a list or a page with several parts, or a
                figure without data.

        Examples:
            >>> import pandas as pd
            >>> import tabreport as tr
            >>> age = pd.DataFrame({"stat": ["n", "Mean"], "drug": ["90", "63.3"]})
            >>> tr.Report(age, row_labels="stat").frame
                     drug
            0     n    90
            1  Mean  63.3
        """
        ready = self._ready()
        if len(ready) > 1:
            raise InputError(
                "This is a list of reports. Use .frame of each of them, or save them "
                "all: .save('all.pdf', data=True)."
            )
        return cast("pd.DataFrame | pl.DataFrame", ready[0].frame)

    def __repr__(self) -> str:
        return "\n\n".join(map(_as_text, self._ready()))

    def _repr_html_(self) -> str | None:
        """What Jupyter and Quarto show when a cell ends with the report."""
        from ._formats.html import by_page, fragment
        from ._formats.html_pages import pages

        ready = self._ready()
        target = quarto_target()
        for part in (part for one in ready for part in one.every):
            if part.figure is not None:
                _figure.close(part.figure)
        drawn = any(one.figure or one.parts for one in ready)
        if target == "docx" or (drawn and target not in ("", "html")):
            return None
        if target in ("pdf", "latex", "beamer"):
            warn(
                "Quarto keeps only words and lines of this table in a PDF made with "
                "LaTeX. Use 'format: typst' for the PDF, or 'format: docx'."
            )
        screen = target in ("", "html")
        tables = [table for one in ready for table in one.whole(paper=not screen)]
        # A document holds the whole table.
        if not drawn and not in_quarto():
            found = pages(tables)
            if found:
                return by_page(tables, found)
        return fragment(tables, converted=not screen)

    def _repr_markdown_(self) -> str | None:
        """A real Word table, if Quarto makes a Word file. A figure for all files."""
        target = quarto_target()
        ready = self._ready()
        drawn = any(one.figure or one.parts for one in ready)
        if target in ("", "html") or (not drawn and target != "docx"):
            return None
        return "\n\n".join(_for_quarto(one, target) for one in ready)

    # ---- the ways out -------------------------------------------------------

    def save(
        self,
        *files: str | os.PathLike[str] | IO[bytes],
        data: bool | str | os.PathLike[str] = False,
        dpi: float | None = None,
        format: Literal["rtf", "docx", "pdf", "html", "md", "tex", "png", "xlsx"]
        | None = None,
    ) -> Report:
        from ._files import failing, save
        from ._words import above_zero

        if dpi is not None:
            above_zero(dpi, "save(): dpi=")
        try:
            ready = self._ready()
        except TablesError as error:  # The others can fail on their pages.
            more = failing(error.good, files, format)
            every = {**error.failed, **more}
            new = TablesError(every, error.names, saving=True)
            raise new from error.__cause__
        save(ready, files, data, dpi, format)
        return self

    save.__doc__ = LookSteps.save.__doc__

    def to_gt(self) -> GT:
        from ._to_gt import convert

        ready = self._ready()
        if len(ready) > 1 or ready[0].data is None:
            raise InputError(
                "to_gt() needs one table of a data frame. Take the tables of "
                "a list or a page one by one."
            )
        return convert(ready[0], {one.name for one in self._steps})

    to_gt.__doc__ = LookSteps.to_gt.__doc__


_OF_THE_PAGE = ("title", "add_footnote", "page_header", "page_footer")
"""Steps of a page with several parts that are not handed down to the parts."""


def _new(given: Given, steps: tuple[Step, ...]) -> Report:
    new = object.__new__(Report)
    new._given, new._steps, new._made = given, steps, None
    return new


def _without(steps: Sequence[Step], word: str) -> list[Step]:
    """The steps without this word. A step that says nothing else is left out."""
    less = [
        one._replace(words={k: v for k, v in one.words.items() if k != word})
        if word in one.words
        else one
        for one in steps
    ]
    return [one for one in less if one.words or one.args]


def _with_dates(one: Step, given: Given) -> list[Step]:
    """A step of a list. A table in it can be without dates, and a figure has none."""
    if "dates" not in one.words or isinstance(given, Several | OnePage):
        return [one]
    if not isinstance(given, Source):
        return _without([one], "dates")
    words = {("dates_of_list" if k == "dates" else k): v for k, v in one.words.items()}
    return [one._replace(words=words)]


def _for_own_labels(one: Step) -> Step | None:
    """A step of a list, for a table that names its columns itself."""
    return None if "headers" in one.words else one


def _for_rows(one: Step, given: Source) -> Step | None:
    """A step of a list, without the words that this table has no rows for."""
    if one.name != "row_groups":
        return one
    words = {
        word: value
        for word, value in one.words.items()
        if (given.holds_n if word in _row_counts.WORDS else given.grouped)
        and (word != "repeat" or given.in_column)
    }
    return one._replace(words=words) if words else None


def _as_text(one: Ready) -> str:
    from ._formats.console import render

    says = one.says
    if one.figure is not None:
        known = one.figure.values
        titles = [line(text, "title()", known) for text in says.titles]
        said = ("".join(piece.text for piece in title) for title in titles)
        return "\n".join(["<Report: 1 figure>", *(f"  {text}" for text in said)])
    wide = one.all_wide()  # Every letter is equally wide.
    text = render(wide.whole(fitted=False, drawn=False), some=not one.parts)
    unused = ", ".join(one.unused)
    return f"{text}\nColumns not shown: {unused}" if unused else text


def _for_quarto(one: Ready, target: str) -> str:
    """One report as Markdown. In it stands a real Word table, or a picture."""
    from ._formats.docx import fragment
    from ._formats.html import fragment as html
    from ._formats.md import figures, lines_above, lines_below

    # Quarto's own page is upright, with the same margins as ours.
    page = replace(one.says.page, orientation="portrait")
    if not one.parts:
        # There the notes stand below the table anyway.
        says = replace(one.says, page=page, empty_place="top")
        tables = replace(one, says=says).pages()
        if one.figure is not None:
            return figures(tables)
        return f"```{{=openxml}}\n{fragment(tables)}\n```"
    # The parts below each other: a table cannot stand beside a figure there.
    parts = tuple((part,) for row in one.parts for part in row)
    whole = _one_page.lay_out(parts, replace(one.says, page=page), endless=True)
    out = [lines_above(whole)]
    for table in whole.every[1:]:
        if table.body[0].kind == "figure":
            out.append(figures([table]))
        elif target == "docx":
            out.append(f"```{{=openxml}}\n{fragment([table])}\n```")
        else:  # Quarto makes a table of its own out of it.
            out.append(f"```{{=html}}\n{html([table], converted=True)}\n```")
    return "\n\n".join(filter(None, [*out, *lines_below(whole)]))


def one_page(parts: Sequence[Any]) -> Report:
    """Print several tables and figures together on one page.

    Figures get smaller until everything fits. Their letters stay readable.

    Args:
        parts: The tables and figures from top to bottom. A list inside the list stands
            side by side: ``[figure, [table_1, table_2]]``. Each part is anything that
            ``Report()`` takes.

    Returns:
        A report. Its ``title()``, ``add_footnote()``, ``page_header()`` and
        ``page_footer()`` are those of the page.

    Raises:
        ReportError: If the parts do not fit on one page. HTML and Excel have no page.

    Examples:
        >>> import pandas as pd
        >>> import tabreport as tr
        >>> age = pd.DataFrame({"stat": ["n", "Mean"], "drug": ["90", "63.3"]})
        >>> sex = pd.DataFrame({"sex": ["Women", "Men"], "drug": ["50", "40"]})
        >>> page = tr.one_page(
        ...     [tr.Report(age).title("Age"), tr.Report(sex).title("Sex")]
        ... )
        >>> page.title("Table 1").save("table-1.pdf")
          Table 1
           Age
        ──────────
        stat  drug
        ──────────
        n     90
        Mean  63.3
        ──────────
        <BLANKLINE>
            Sex
        ───────────
        sex    drug
        ───────────
        Women  50
        Men    40
        ───────────
    """
    rows = rows_of_page(parts)
    if not rows or not all(rows):
        raise InputError(
            "one_page() needs a list of tables and figures: tr.one_page([figure, "
            "table]). A list inside the list puts them beside each other: "
            "tr.one_page([[figure, table]])."
        )
    every = tuple(tuple(Report(one) for one in row) for row in rows)
    for number, one in enumerate((one for row in every for one in row), 1):
        if pages := one._pages():
            raise InputError(
                f"one_page(): part {number} has {len(pages)} pages of its own, because "
                "of pages=. Give a part that has one page, for example with "
                f'where={{"SEX": "F"}} in the function of the figure, {ALONE}.'
            )
        if isinstance(one._given, Several | OnePage):
            raise InputError(
                "one_page(): a page or a list of reports cannot stand inside a page. "
                "Put all parts in one list: tr.one_page([a, [b, c]])."
            )
    return _new(OnePage(every), ())


def html(text: str) -> Report:
    """Create a report from the first table of an HTML text.

    The table keeps the look that its own style sheet gives it.

    Args:
        text: HTML with a ``<table>``.

    Returns:
        A report with this table.

    Raises:
        ReportError: If the text has no table.

    Examples:
        >>> import tabreport as tr
        >>> text = "<table><tr><th>n</th></tr><tr><td>90</td></tr></table>"
        >>> report = tr.html(text).title("Table 1")
        >>> report.save("table-1.docx")
        Table 1
        ──
        n
        90
        ──
    """
    if not isinstance(text, str):
        raise InputError(f"html() takes HTML as text, not {type(text).__name__!r}.")
    return _new(from_html(text), ())
