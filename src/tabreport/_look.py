"""The steps that say how a table looks, for ``Report`` and tables of other packages.

Each step checks its words at once and is written down. It is worked out when the
report is printed, so that the order of the steps does not matter.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Mapping, Sequence
from typing import IO, TYPE_CHECKING, Any, Literal

from ._bands import as_band
from ._errors import InputError
from ._lines import as_border, check_where
from ._words import RIGHT, step, text

if TYPE_CHECKING:
    from typing import Self

    from great_tables import GT

    from ._theme import Theme

BY_COLUMN = ("width", "wrap")
"""Words of ``cells()`` that are for whole columns."""


class Steps:
    """The steps that a theme has too. They need only ``_add_look``."""

    __slots__ = ()

    def _add_look(
        self, name: str, args: tuple[Any, ...], words: dict[str, Any]
    ) -> Self:
        """A new object with this step at the end of its steps."""
        raise NotImplementedError

    @step
    def title(
        self,
        *lines: str,
        bold: bool | None = None,
        italic: bool | None = None,
        underline: bool | None = None,
        color: str | None = None,
        background: str | None = None,
        fontsize: float | None = None,
        align: Literal["left", "center", "right"] | None = None,
        visible: bool | None = None,
    ) -> Self:
        """Set the title above the table.

        The title is printed on every page. New lines replace the old ones. A call with
        only a look keeps them. Word can make a list of tables from the titles of a
        Word or RTF file.

        Args:
            lines: One text for each line. ``{SEX}`` prints the value of the page column
                ``SEX``, and ``{{`` prints a curly bracket. Use ``tr.markdown()`` for
                bold, italic or raised text inside a line.
            bold: Whether the text is bold.
            italic: Whether the text is italic.
            underline: Whether the text is underlined.
            color: Colour of the text: a name such as ``"navy"``, or ``"#1F4E79"``.
            background: Colour behind the text.
            fontsize: Size of the text in points.
            align: Where the text stands: ``"left"``, ``"center"`` or ``"right"``.
            visible: ``False`` prints no title.

        Returns:
            A new report with this title.

        Raises:
            ReportError: If a line is not text.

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
            >>> report = tr.Report(age, row_labels="stat")
            >>> report.title("Table 1", "Age of the subjects")
                         Table 1
                   Age of the subjects
            ─────────────────────────────────
                          drug      placebo
            ─────────────────────────────────
            Mean (SD)  63.3 (9.1)  61.1 (8.9)
            Median     64.0        61.0
            ─────────────────────────────────
        """
        for line in lines:
            text(line, "title():")
        return self

    @step
    def add_footnote(
        self,
        *lines: str | Mapping[str, str],
        rows: str | Sequence[str] | Mapping[str, Any] | None = None,
        columns: str | Sequence[str] | None = None,
        bold: bool | None = None,
        italic: bool | None = None,
        underline: bool | None = None,
        color: str | None = None,
        background: str | None = None,
        fontsize: float | None = None,
        align: Literal["left", "center", "right"] | None = None,
        visible: bool | None = None,
    ) -> Self:
        """Add a note below the table.

        Each call adds more lines. A note for a row, a label or a cell gets a mark:
        a, b, c, in the order in which people read the table.

        Args:
            lines: One text for each line. A dictionary explains short forms:
                ``{"SD": "standard deviation"}``. All of them stand in one line, from A
                to Z, below the other notes. In a theme the dictionary is a list for
                all tables: a table prints only those that stand in it, with a capital
                or small letter as in the list. ``{SEX}`` prints the value of the page
                column ``SEX`` in a note without a mark. ``{program}``,
                ``{program_path}`` and ``{datetime}`` print the name of the Python
                file and the time, and ``{{`` prints a curly bracket.
            rows: The row that gets the mark: its printed text, or a condition such as
                ``{"PARAM": "Creatinine"}``. The text of a section marks its label.
            columns: The column that gets the mark, by its name or its label. With
                ``rows=`` the cell gets it, and without ``rows=`` the label.
            bold: Whether the text is bold.
            italic: Whether the text is italic.
            underline: Whether the text is underlined.
            color: Colour of the text: a name such as ``"navy"``, or ``"#1F4E79"``.
            background: Colour behind the text.
            fontsize: Size of the text in points.
            align: Where the text stands: ``"left"``, ``"center"`` or ``"right"``.
            visible: ``False`` prints no notes. The look and ``visible=`` are for all
                notes.

        Returns:
            A new report with one more note.

        Raises:
            ReportError: If a line is not text, or if no row or column has this name.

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
            >>> report = tr.Report(age, row_labels="stat")
            >>> report.add_footnote("Safety population.").add_footnote(
            ...     "At the first visit.", rows="Median"
            ... ).add_footnote({"SD": "standard deviation"})
            ─────────────────────────────────
                          drug      placebo
            ─────────────────────────────────
            Mean (SD)  63.3 (9.1)  61.1 (8.9)
            Medianᵃ    64.0        61.0
            ─────────────────────────────────
            Safety population.
            ᵃ At the first visit.
            Abbreviation: SD, standard deviation.
        """
        for line in lines:
            if isinstance(line, Mapping):
                for short, long in line.items():
                    text(short, "add_footnote():")
                    text(long, f"add_footnote(): {short!r}")
            else:
                text(line, "add_footnote():")
        if (rows is not None or columns is not None) and not lines:
            raise InputError(
                "add_footnote(): rows= and columns= say which place gets the mark, so "
                'write the note too: .add_footnote("Fatal.", rows="Rash").'
            )
        return self

    @step
    def page_header(
        self,
        *,
        left: str | Sequence[str] | None = None,
        center: str | Sequence[str] | None = None,
        right: str | Sequence[str] | None = None,
        bold: bool | None = None,
        italic: bool | None = None,
        underline: bool | None = None,
        color: str | None = None,
        background: str | None = None,
        fontsize: float | None = None,
        visible: bool | None = None,
    ) -> Self:
        """Print lines at the top of the paper, in the margin.

        A second call changes only the sides that it names.

        Args:
            left: The text on the left, or a list with one text for each line.
                ``{page}`` is the number of the page and ``{pages}`` how many pages the
                file has. ``{table_page}`` and ``{table_pages}`` count only the pages of
                this table. ``{program}``, ``{program_path}`` and ``{datetime}`` name
                the program and the time in UTC.
            center: The text in the middle, in the same way.
            right: The text on the right, in the same way.
            bold: Whether the text is bold.
            italic: Whether the text is italic.
            underline: Whether the text is underlined.
            color: Colour of the text: a name such as ``"navy"``, or ``"#1F4E79"``.
            background: Colour behind the text.
            fontsize: Size of the text in points.
            visible: ``False`` prints no page header.

        Returns:
            A new report with this page header.

        Raises:
            ReportError: If a text has another word in curly brackets.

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
            >>> report = tr.Report(age, row_labels="stat")
            >>> report = report.page_header(
            ...     left="Protocol ABC", right="Page {page} of {pages}"
            ... )
            >>> report.save("table-1.docx")
            ─────────────────────────────────
                          drug      placebo
            ─────────────────────────────────
            Mean (SD)  63.3 (9.1)  61.1 (8.9)
            Median     64.0        61.0
            ─────────────────────────────────
        """
        _check_band("page_header()", left, center, right)
        return self

    @step
    def page_footer(
        self,
        *,
        left: str | Sequence[str] | None = None,
        center: str | Sequence[str] | None = None,
        right: str | Sequence[str] | None = None,
        bold: bool | None = None,
        italic: bool | None = None,
        underline: bool | None = None,
        color: str | None = None,
        background: str | None = None,
        fontsize: float | None = None,
        visible: bool | None = None,
    ) -> Self:
        """Print lines at the bottom of the paper, in the margin.

        The words are those of ``page_header()``.

        Args:
            left: The text on the left, or a list with one text for each line.
                ``{page}``, ``{pages}``, ``{table_page}``, ``{table_pages}``,
                ``{program}``, ``{program_path}`` and ``{datetime}`` are filled in, as
                in ``page_header()``.
            center: The text in the middle, in the same way.
            right: The text on the right, in the same way.
            bold: Whether the text is bold.
            italic: Whether the text is italic.
            underline: Whether the text is underlined.
            color: Colour of the text: a name such as ``"navy"``, or ``"#1F4E79"``.
            background: Colour behind the text.
            fontsize: Size of the text in points.
            visible: ``False`` prints no page footer.

        Returns:
            A new report with this page footer.

        Raises:
            ReportError: If a text has another word in curly brackets.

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
            >>> report = tr.Report(age, row_labels="stat")
            >>> report = report.page_footer(left="{program}", right="{datetime}")
            >>> report.save("table-1.docx")
            ─────────────────────────────────
                          drug      placebo
            ─────────────────────────────────
            Mean (SD)  63.3 (9.1)  61.1 (8.9)
            Median     64.0        61.0
            ─────────────────────────────────
        """
        _check_band("page_footer()", left, center, right)
        return self

    @step
    def column_headers(
        self,
        headers: Mapping[str, Any] | None = None,
        *,
        columns: str | Sequence[str] | None = None,
        n: Any = None,
        n_text: str | None = None,
        bold: bool | None = None,
        italic: bool | None = None,
        underline: bool | None = None,
        color: str | None = None,
        background: str | None = None,
        fontsize: float | None = None,
        align: Literal["left", "center", "right"] | None = None,
        valign: Literal["top", "middle", "bottom"] | None = None,
        visible: bool | None = None,
    ) -> Self:
        """Print other texts above the columns, and the number of subjects.

        The order of the columns stays. ``tr.Report(data, columns=[...])`` changes it.

        Args:
            headers: The name of a column in your data, then the new text:
                ``{"placebo": "Placebo"}``. A dictionary inside gives several columns
                one text above them:
                ``{"Placebo": {"p_mild": "Mild", "p_severe": "Severe"}}``.
                ``"Placebo (N={n})"`` prints the number on the same line.
            columns: The headers that the look, ``n=`` and ``n_text=`` are for, by the
                name of the column or by the printed text. Default: all.
            n: The number of subjects below each header.

                - The subject data of tabsummary count them, for each page.
                - ``{"Placebo": 86, "Drug": 96}``: your own numbers. With pages, write
                  the page first: ``{("F", "Placebo"): 53}``, or ``("all", "Placebo")``
                  for the same number on every page.
                - With the treatment on the pages, N stands behind the name of the
                  page: ``{"Placebo": 86, "Drug": 96}`` names the pages then.
                - A table of counts, such as ``adsl.groupby("TRT01A").size()``.
                - ``False``: no numbers.
            n_text: The text with the number, such as ``"N = {n}"`` or
                ``"{n} subjects"``. Default: ``"N={n}"``. Beside a name it stands in
                brackets: "Women (N=53)".
            bold: Whether the text is bold.
            italic: Whether the text is italic.
            underline: Whether the text is underlined.
            color: Colour of the text: a name such as ``"navy"``, or ``"#1F4E79"``.
            background: Colour behind the text.
            fontsize: Size of the text in points.
            align: Where the text stands: ``"left"``, ``"center"`` or ``"right"``. The
                headers of the row labels and row groups stay above their text, unless
                ``columns=`` names them.
            valign: ``"top"``, ``"middle"`` or ``"bottom"`` of the header row.
            visible: ``False`` prints no column headers.

        Returns:
            A new report with these headers.

        Raises:
            ReportError: If a column does not exist, if a new text is the name of
                another column, or if a header has no number.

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
            >>> report = tr.Report(age, row_labels="stat")
            >>> report.column_headers(
            ...     {"drug": "Drug A", "placebo": "Placebo"},
            ...     n={"Drug A": 90, "Placebo": 88},
            ... )
            ─────────────────────────────────
                         Drug A     Placebo
                          N=90        N=88
            ─────────────────────────────────
            Mean (SD)  63.3 (9.1)  61.1 (8.9)
            Median     64.0        61.0
            ─────────────────────────────────
        """
        if headers is not None:
            _check_headers(headers)
        if n is True or (n is not None and isinstance(n, int | str) and n is not False):
            raise InputError(
                'column_headers(): n= needs a number for each header: {"Placebo": '
                '86, "Drug": 96}. Subject data of tabsummary count them for you.'
            )
        return self

    @step
    def row_labels(
        self,
        names: str | Sequence[str] | None = None,
        *,
        header: str | Sequence[str] | None = None,
        bold: bool | None = None,
        italic: bool | None = None,
        underline: bool | None = None,
        color: str | None = None,
        background: str | None = None,
        fontsize: float | None = None,
        align: Literal["left", "center", "right"] | None = None,
        width: float | str | None = None,
        wrap: bool | None = None,
    ) -> Self:
        """Set the text above the row labels, their look and their width.

        A row label is the name of one row, such as "Women" or "Mean (SD)". A name with
        rows below it is a row group: ``row_groups()``.

        Args:
            names: The row labels that the look is for, such as ``"Women"``. In a table
                of tabsummary a variable means all its rows: ``"SEX"``. Default: all.
            header: The text above the row labels, such as ``"Characteristic"``. A
                table of tabsummary with ``layout="tabular"`` has several columns here,
                and a list gives each one its text: ``["Characteristic", "Level"]``.
            bold: Whether the text is bold.
            italic: Whether the text is italic.
            underline: Whether the text is underlined.
            color: Colour of the text: a name such as ``"navy"``, or ``"#1F4E79"``.
            background: Colour behind the text.
            fontsize: Size of the text in points.
            align: Where the text stands: ``"left"``, ``"center"`` or ``"right"``.
            width: Width of the column: inches, or text such as ``"40%"``, ``"50mm"``.
            wrap: ``False`` keeps each label on one line.

        Returns:
            A new report with this look.

        Raises:
            ReportError: If no row label has this name, or if it is that of a row group.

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
            >>> report = tr.Report(age, row_labels="stat")
            >>> report = report.row_labels(header="Age (years)")
            >>> report.row_labels("Median", italic=True)
            ───────────────────────────────────
            Age (years)     drug      placebo
            ───────────────────────────────────
            Mean (SD)    63.3 (9.1)  61.1 (8.9)
            Median       64.0        61.0
            ───────────────────────────────────
        """
        whole = {"header": header, "width": width, "wrap": wrap}
        if names is not None and (
            said := next((k for k, v in whole.items() if v is not None), None)
        ):
            raise InputError(
                f"row_labels(): {said}= is for the whole column. Write it in a step of "
                "its own, without the name of a row."
            )
        return self

    @step
    def stat_labels(
        self,
        names: Mapping[str, str] | None = None,
        *,
        visible: bool | None = None,
    ) -> Self:
        """Say how the names of the statistics print, such as "n (%)" and "Mean (SD)".

        It is for the tables of tabsummary, which know these names. A number always
        keeps a name: a row that is called only "Mean (SD)" is never without it.

        Args:
            names: Other texts, by the statistic or by what prints now:
                ``{"n (%)": "No. (%)"}``. They stand wherever this name stands.
            visible: ``False`` leaves the name out behind another one and below a
                treatment: "Severity" in place of "Severity, n (%)". Of different
                statistics only the most frequent one goes, and a footnote names it.

        Returns:
            A new report with these names.

        Raises:
            ReportError: If the table does not say which texts are names of
                statistics, such as a data frame, or if it has no such statistic. In a
                theme, such a name is skipped.

        Examples:
            >>> import pandas as pd
            >>> import tabreport as tr
            >>> import tabsummary as ts  # doctest: +SKIP
            >>> people = pd.DataFrame(dict(id=[1, 2, 3], arm=[*"AAB"], sex=[*"FMF"]))
            >>> study = ts.subject_data(people, id="id", by="arm")  # doctest: +SKIP
            >>> table = study.table().add_count("sex")  # doctest: +SKIP
            >>> tr.Report(table).stat_labels({"n (%)": "No. (%)"})  # doctest: +SKIP
            ─────────────────────────
                       A         B
                      N=2       N=1
            sex     No. (%)   No. (%)
            ─────────────────────────
            F       1 (50.0)  1 (100)
            M       1 (50.0)  0
            ─────────────────────────
        """
        if names is not None:
            _check_names(names)
        return self

    @step
    def row_groups(
        self,
        names: str | Sequence[str] | None = None,
        *,
        repeat: bool | None = None,
        n: bool | None = None,
        n_text: str | None = None,
        bold: bool | None = None,
        italic: bool | None = None,
        underline: bool | None = None,
        color: str | None = None,
        background: str | None = None,
        fontsize: float | None = None,
        align: Literal["left", "center", "right"] | None = None,
        visible: bool | None = None,
    ) -> Self:
        """Say how the names of the row groups look.

        A row group is a name with rows below it: a visit of ``row_groups="visit"``, or
        "Sex" above "Women" and "Men". ``layout=`` of
        ``tr.Report()`` says where the names stand.

        Args:
            names: The row groups that the look is for: a variable, such as
                ``"visit"``, or the name of one group, such as ``"Week 8"``. Default:
                all.
            repeat: ``True`` prints each name on every line, for filters in Excel. The
                names need a column of their own: ``layout="tabular"``. Default: each
                name once, and again at the top of a new page.
            n: ``False`` prints no number of subjects beside the names, as in
                "Women (N=53)". Only a table that counted them has these numbers.
            n_text: The text with this number, such as ``"N = {n}"`` or ``"{n}"``.
                Default: the same as in the column headers.
            bold: Whether the text is bold.
            italic: Whether the text is italic.
            underline: Whether the text is underlined.
            color: Colour of the text: a name such as ``"navy"``, or ``"#1F4E79"``.
            background: Colour behind the text.
            fontsize: Size of the text in points.
            align: Where the text stands: ``"left"``, ``"center"`` or ``"right"``.
            visible: ``False`` prints no names. The empty lines between the groups
                stay. This is for the variables of ``row_groups=``.

        Returns:
            A new report with this look.

        Raises:
            ReportError: If no row group has this name, or if it is that of a single
                row.

        Examples:
            >>> import pandas as pd
            >>> import tabreport as tr
            >>> pressure = pd.DataFrame(
            ...     {
            ...         "visit": ["Baseline", "Baseline", "Week 8", "Week 8"],
            ...         "stat": ["n", "Mean", "n", "Mean"],
            ...         "drug": ["90", "141.2", "81", "138.0"],
            ...     }
            ... )
            >>> report = tr.Report(
            ...     pressure, row_labels="stat", row_groups="visit", layout="tabular"
            ... )
            >>> report.row_groups(repeat=True)
            ─────────────────────
            visit           drug
            ─────────────────────
            Baseline  n      90
            Baseline  Mean  141.2
            <BLANKLINE>
            Week 8    n      81
            Week 8    Mean  138.0
            ─────────────────────
        """
        for word, value in (("n_text", n_text), ("n", n)):
            if names is not None and value is not None:
                raise InputError(
                    f"row_groups(): {word}= is for all row groups. Write it in a step "
                    "of its own, without a name."
                )
        return self

    @step
    def cells(
        self,
        *,
        rows: str | Sequence[str] | Mapping[str, Any] | None = None,
        columns: str | Sequence[str] | None = None,
        when: str | Mapping[str, Any] | float | None = None,
        text: str | None = None,
        bold: bool | None = None,
        italic: bool | None = None,
        underline: bool | None = None,
        color: str | None = None,
        background: str | None = None,
        fontsize: float | None = None,
        align: Literal["left", "center", "right", "decimal"] | None = None,
        width: float | str | Mapping[str, float | str] | None = None,
        wrap: bool | None = None,
        visible: bool | None = None,
    ) -> Self:
        """Change the look or the text of some cells, or hide them.

        Without ``rows=``, ``columns=`` and ``when=`` the step is for all cells.

        Args:
            rows: The rows: the printed row label, the text of a section, or a condition
                on any column of the data: ``{"level": 0}``, ``{"day": ">=2"}``. Several
                conditions must all hold. ``None`` means missing.
            columns: The columns, by their name or their label. Of a label with
                several lines the first one is enough. ``"Placebo > Mild"`` is the
                label Mild below Placebo.
            when: The cells by their own number: ``">=160"``, or ``{"percent": ">=20"}``
                for a cell with several numbers. ``"zero"`` is a count of nobody; for
                a data frame, name its columns or rows too. ``"missing"`` is an empty
                cell and ``"not missing"`` the others; a row that only names the
                indented rows below it has no empty cell. It looks at the value in
                the data, not at the rounded or changed text.
            text: Print this text instead.
            bold: Whether the text is bold.
            italic: Whether the text is italic.
            underline: Whether the text is underlined.
            color: Colour of the text: a name such as ``"navy"``, or ``"#1F4E79"``.
            background: Colour behind the text.
            fontsize: Size of the text in points.
            align: ``"left"``, ``"center"``, ``"right"``, or ``"decimal"`` to put the
                decimal points of the numbers below each other. Row labels keep their
                side: it is set by ``row_labels(align=)``.
            width: Width of the columns: inches, or text such as ``"15%"``, ``"20mm"``.
                A dictionary gives each column its own width:
                ``{"drug": "20%", "placebo": 1.5}``.
            wrap: ``False`` keeps each cell of the columns on one line.
            visible: ``False`` hides the rows or the columns. A single cell becomes
                empty.

        Returns:
            A new report with these cells.

        Raises:
            ReportError: If a row, a column or a value does not exist, or if a cell
                holds several numbers and ``when=`` does not name one.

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
            >>> report = tr.Report(age, row_labels="stat")
            >>> report.cells(rows="Median", columns="drug", text="NE", bold=True)
            ─────────────────────────────────
                          drug      placebo
            ─────────────────────────────────
            Mean (SD)  63.3 (9.1)  61.1 (8.9)
            Median     NE          61.0
            ─────────────────────────────────
        """
        said = {"width": width, "wrap": wrap}
        for name in BY_COLUMN:
            if said[name] is not None and (rows is not None or when is not None):
                other = "when=" if rows is None else "rows="
                raise InputError(
                    f"cells(): {name}= is for whole columns, so it cannot stand with "
                    f"{other}."
                )
        if isinstance(width, Mapping) and columns is not None:
            raise InputError(
                "cells(): this width= names its columns itself, so it cannot stand "
                "with columns=. Write a step of its own for the other columns."
            )
        if text is not None and not isinstance(text, str):
            raise InputError(f"cells(): text= takes text, not {text!r}.")
        if text is not None and rows is None and columns is None and when is None:
            raise InputError(
                "cells(): which cells get this text? Add rows=, columns= or when=, "
                'such as .cells(when="missing", text="NE").'
            )
        return self

    @step
    def borders(
        self,
        *where: str,
        rows: str | Sequence[str] | Mapping[str, Any] | None = None,
        columns: str | Sequence[str] | None = None,
        linestyle: Literal["solid", "dashed", "dotted", "double", "dashdot"]
        | None = None,
        linewidth: float | None = None,
        color: str | None = None,
        visible: bool | None = None,
    ) -> Self:
        """Draw, change or remove lines.

        Args:
            where: The lines of the table: ``"above column headers"``,
                ``"between column headers"``, ``"below column headers"``,
                ``"between rows"``, ``"between row groups"``, ``"between columns"``,
                ``"below table"``, ``"above footnotes"``, ``"left"``, ``"right"``,
                ``"around"`` or ``"all"``. With ``rows=`` or ``columns=``: ``"above"``,
                ``"below"``, ``"left"``, ``"right"`` or ``"around"``. Without a place,
                all lines that the table has.
            rows: The rows with the line, as in ``cells()``.
            columns: The columns with the line, as in ``cells()``.
            linestyle: ``"solid"``, ``"dashed"``, ``"dotted"``, ``"double"`` or
                ``"dashdot"``.
            linewidth: Width of the line in points. Default: ``0.5``.
            color: Colour of the line.
            visible: ``False`` removes the line.

        Returns:
            A new report with these lines.

        Raises:
            ReportError: If there is no line, row or column with this name.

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
            >>> report = tr.Report(age, row_labels="stat")
            >>> report = report.borders("below column headers", linestyle="double")
            >>> report.borders("below", rows="Mean (SD)", linestyle="dotted")
            ─────────────────────────────────
                          drug      placebo
            ─────────────────────────────────
            Mean (SD)  63.3 (9.1)  61.1 (8.9)
            ─────────────────────────────────
            Median     64.0        61.0
            ─────────────────────────────────
        """
        some = rows is not None or columns is not None
        check_where(where, some)
        if some and not where:
            raise InputError(
                'borders(): name the side too, such as .borders("below", rows="Rash").'
            )
        words = {"linestyle": linestyle, "linewidth": linewidth, "color": color}
        as_border({**words, "visible": visible})
        return self

    @step
    def blank_lines(
        self, *, after: str | Sequence[str] | None = None, visible: bool | None = None
    ) -> Self:
        """Say where an empty line stands between rows.

        Without this step it stands between two sections, and between two blocks of
        indented rows.

        Args:
            after: A column of the data, or several. An empty line stands where the
                value changes, and nowhere else.
            visible: ``False`` prints no empty lines, ``True`` the usual ones.

        Returns:
            A new report with these empty lines.

        Raises:
            ReportError: If a column does not exist.

        Examples:
            >>> import pandas as pd
            >>> import tabreport as tr
            >>> pressure = pd.DataFrame(
            ...     {
            ...         "visit": ["Baseline", "Baseline", "Week 8", "Week 8"],
            ...         "stat": ["n", "Mean", "n", "Mean"],
            ...         "drug": ["90", "141.2", "81", "138.0"],
            ...     }
            ... )
            >>> report = tr.Report(pressure, row_labels="stat", row_groups="visit")
            >>> report.blank_lines(visible=False)
            ─────────────
                    drug
            ─────────────
            Baseline
              n      90
              Mean  141.2
            Week 8
              n      81
              Mean  138.0
            ─────────────
        """
        return self

    @step
    def replace_text(self, changes: Mapping[str, str] | None = None) -> Self:
        """Print another text in place of one in the table.

        The text above a column has a step of its own: ``column_headers()``.

        Args:
            changes: The text as it is now, then the new one:
                ``{"(continued)": "(cont.)"}``. It is a whole cell, a row label, a row
                group, a footnote, or ``"(continued)"`` for a table that goes on on the
                next page. An empty text takes a footnote away. All changes are made at
                the same time. A table of tabsummary explains its short forms, such as
                ``"NE"``. They also change inside a cell, ``61.0 (NE)``, and in their
                explanation.

        Returns:
            A new report with the new texts.

        Raises:
            ReportError: If nothing in the table has this text, or if the new text is
                the name of another row.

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
            >>> report = tr.Report(age, row_labels="stat")
            >>> report.replace_text({"Mean (SD)": "Mean and standard deviation"})
            ───────────────────────────────────────────────────
                                            drug      placebo
            ───────────────────────────────────────────────────
            Mean and standard deviation  63.3 (9.1)  61.1 (8.9)
            Median                       64.0        61.0
            ───────────────────────────────────────────────────
        """
        if not isinstance(changes, Mapping) or not changes:
            raise InputError(
                "replace_text() takes a dictionary, the old text first: "
                '.replace_text({"(continued)": "(cont.)"}).'
            )
        for old, new in changes.items():
            text(old, "replace_text():")
            text(new, f"replace_text(): {old!r}")
        return self

    @step
    def formats(
        self,
        *,
        decimal_mark: Literal[".", ","] | None = None,
        dates: str | Callable[[Any], str] | None = None,
    ) -> Self:
        """Print numbers with a decimal comma, or dates in another format.

        Args:
            decimal_mark: ``","`` prints 1,5 and not 1.5. This is for numbers: columns
                of numbers in your data, the formats of ``precision()``, and the cells
                of a table of tabsummary. Two numbers then have a semicolon between
                them, ``45,1; 80,2``, and thousands have a point. Text in your data
                stays as it is, such as ``"10.5% cream"``. Excel still gets numbers.
            dates: How the dates in the data are printed: ``"%d%b%Y"`` prints
                02Jan2027, and ``"%d%b%Y %H:%M"`` prints 02Jan2027 09:05. The letters
                are those of Python's ``strftime``, and months and days are always
                English. A format without a time changes the columns of dates, and one
                with a time the columns with a time of day, so no time gets lost. It
                can also be a function that gets the date and gives the text. Dates
                that are text in your data stay as they are.

        Returns:
            A new report with these formats.

        Raises:
            ReportError: If the table has only finished text and no numbers for
                ``decimal_mark=``, or no dates for ``dates=``.

        Examples:
            >>> import pandas as pd
            >>> import tabreport as tr
            >>> dose = pd.DataFrame({"visit": ["Day 1", "Day 8"], "mg": [2.5, 10.0]})
            >>> tr.Report(dose).precision(".1f").formats(decimal_mark=",")
            ───────────
            visit   mg
            ───────────
            Day 1   2,5
            Day 8  10,0
            ───────────
            >>> starts = pd.DataFrame({"start": pd.to_datetime(["2027-01-02"])})
            >>> tr.Report(starts).formats(dates="%d%b%Y")
            ─────────
            start
            ─────────
            02Jan2027
            ─────────
        """
        return self

    @step
    def no_data(
        self,
        text: str | None = None,
        *,
        valign: Literal["top", "middle"] | None = None,
        column_headers: bool | None = None,
    ) -> Self:
        """Say what a page without data prints, and where.

        It is for pages that have no row at all. All other pages stay as they are, and
        no page is added. If several pages have no data, each of them gets the text. A
        second call changes only what it names.

        Args:
            text: The words on the page. They go on in the next line where the page
                ends. Default: ``"No data"``. A table of tabsummary prints them also
                below the label of a part or section that has no records.
            valign: ``"top"`` puts the text directly below the column headers.
                ``"middle"`` puts it in the middle of the free room, between the column
                labels and the footnotes. It is for PDF, Word and RTF files: in Excel,
                HTML, Markdown, LaTeX and PNG files, in notebooks and in a part of
                ``one_page()`` there is no page to fill, so there the text always stands
                directly below. Default: ``"top"``.
            column_headers: ``False`` leaves out the column headers and the lines of
                the table on such a page. Titles, the page label, footnotes, page header
                and page footer stay. Default: ``True``.

        Returns:
            A new report with these words.

        Raises:
            ReportError: If the text is empty.

        Examples:
            >>> import pandas as pd
            >>> import tabreport as tr
            >>> deaths = pd.DataFrame({"term": [], "placebo": [], "drug": []})
            >>> report = tr.Report(deaths, row_labels="term").title("Deaths")
            >>> report.no_data("No subject died.", valign="middle")
                 Deaths
            ────────────────
               placebo  drug
            ────────────────
            No subject died.
            ────────────────
        """
        if text is not None and not text.strip():
            raise InputError(
                "no_data(): the text is empty, and nobody knows why a page is empty. "
                f"Write, for example, {RIGHT['no_data']}."
            )
        return self

    @step
    def precision(
        self,
        format: str | Callable[[Any], str] | None = None,
        *,
        rows: str | Sequence[str] | Mapping[str, Any] | None = None,
        columns: str | Sequence[str] | None = None,
        **statistics: str | Callable[[Any], str],
    ) -> Self:
        """Set how many decimals the numbers have.

        Halves are rounded away from zero, as in SAS: 0.125 becomes 0.13.

        Args:
            format: How a column of numbers is printed: ``".1f"`` for one decimal,
                ``"{:.1f} %"`` for text around it, or a function that gets the number
                and returns the text. It is for columns of numbers.
            rows: The rows, as in ``cells()``. Default: all.
            columns: The columns, by their name or their label. Default: all.
            statistics: For a table that knows the numbers behind its cells, such as one
                of tabsummary: the statistic and its format, such as ``mean=".2f"``.
                An underscore stands for a space: ``geometric_mean=".3g"``.

        Returns:
            A new report with these decimals.

        Raises:
            ReportError: If a column holds text, or if no cell has the statistic.

        Examples:
            >>> import pandas as pd
            >>> import tabreport as tr
            >>> estimates = pd.DataFrame(
            ...     {
            ...         "model": ["ANCOVA", "MMRM"],
            ...         "estimate": [-2.314, -2.455],
            ...         "p": [0.0042, 0.0061],
            ...     }
            ... )
            >>> report = tr.Report(estimates, row_labels="model")
            >>> report = report.precision(".2f", columns="estimate")
            >>> report.precision(".3f", columns="p")
            ───────────────────────
                    estimate    p
            ───────────────────────
            ANCOVA   -2.31    0.004
            MMRM     -2.46    0.006
            ───────────────────────
        """
        if format is None and not statistics:
            raise InputError(
                'precision() needs a format: .precision(".1f"), or the statistic: '
                '.precision(mean=".2f").'
            )
        for one in (format, *statistics.values()):
            check_format(one)
        return self

    @step
    def page(
        self,
        *,
        size: Literal["letter", "a4"] | None = None,
        orientation: Literal["landscape", "portrait"] | None = None,
        margins: float | Sequence[float] | None = None,
        fontsize: float | None = None,
        width: float | str | None = None,
        align: Literal["left", "center", "right"] | None = None,
    ) -> Self:
        """Set the paper, the size of the text and the width of the table.

        Args:
            size: ``"letter"`` or ``"a4"``. Default: ``"letter"``.
            orientation: ``"landscape"`` or ``"portrait"``. Default: ``"landscape"``.
            margins: Inches: one number for all sides, or a list with top, right, bottom
                and left. Default: ``1``.
            fontsize: Size of all text in points. The font itself belongs to the theme:
                ``tr.Theme().font("Arial")``.
            width: Width of the table: ``"100%"`` of the text width, ``"89mm"``,
                ``"3.5in"``, or inches. Default: as wide as the texts need.
            align: Where a table stands that is narrower than the page. Default:
                ``"center"``.

        Returns:
            A new report with this page.

        Raises:
            ReportError: If a setting is not valid.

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
            >>> report = tr.Report(age, row_labels="stat")
            >>> report = report.page(size="a4", orientation="portrait", fontsize=10)
            >>> report.save("table-1.pdf")
            ─────────────────────────────────
                          drug      placebo
            ─────────────────────────────────
            Mean (SD)  63.3 (9.1)  61.1 (8.9)
            Median     64.0        61.0
            ─────────────────────────────────
        """
        return self

    @step
    def page_breaks(
        self,
        *,
        keep_together: bool | str | Sequence[str] | None = None,
        column_groups: Sequence[Sequence[str]] | None = None,
        repeat_columns: str | Sequence[str] | None = None,
    ) -> Self:
        """Say where a long or wide table goes on on the next page.

        Without this step a page ends where it is full, and never directly below the
        label of a section. Of a section or indented rows, at least two rows stand on a
        page, if they are four or more. A table that is too wide goes on on the next
        page, and its row labels are printed again.

        Args:
            keep_together: ``True`` never divides a section, or a block of indented
                rows, between two pages. A column keeps the rows with the same value
                together. Only a block that is longer than a page is divided.
            column_groups: The columns of each page, by their name or their label:
                ``[["placebo", "low"], ["high", "total"]]``.
            repeat_columns: Columns that are printed on each of these pages. Default:
                the row labels, or else the first column. ``[]`` repeats none.

        Returns:
            A new report with these page breaks.

        Raises:
            ReportError: If a column does not exist or stands on no page.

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
            >>> report = tr.Report(age, row_labels="stat")
            >>> report = report.page_breaks(column_groups=[["drug"], ["placebo"]])
            >>> report.save("table-1.pdf")
            ─────────────────────────────────
                          drug      placebo
            ─────────────────────────────────
            Mean (SD)  63.3 (9.1)  61.1 (8.9)
            Median     64.0        61.0
            ─────────────────────────────────
        """
        return self


def _check_names(names: Any) -> None:
    """The new names of ``stat_labels()``."""
    if not isinstance(names, Mapping):
        raise InputError(
            "stat_labels(): write the new names in a dictionary, such as "
            f'{{"n (%)": "No. (%)"}}, not {names!r}.'
        )
    if not names:
        raise InputError(
            'stat_labels(): the dictionary is empty. Write {"n (%)": "No. (%)"}.'
        )
    for old, new in names.items():
        text(old, "stat_labels(): a name")
        text(new, f"stat_labels(): the name for {old!r}")
        if not new.strip():
            raise InputError(
                f"stat_labels(): the new name for {old!r} is empty. To print no names, "
                "write visible=False."
            )


class LookSteps(Steps):
    """All steps of a report. A class with them needs only ``_add_look``.

    What a report does beside its steps, such as ``save()``, is done by a ``Report`` of
    the object.
    """

    __slots__ = ()

    @step
    def theme(
        self, theme: Theme | Literal["clinical", "journal", "fda"] | None = None
    ) -> Self:
        """Set the look of the whole table.

        A theme lies below all other steps, wherever it is written: a step that says
        something else wins.

        Args:
            theme: ``"clinical"``: Courier New 9 pt, landscape paper, three lines and an
                empty line between blocks. ``"journal"``: Times New Roman 10 pt, upright
                paper, three black lines and no empty lines. The title is one line, such
                as ``Table 1. Age by arm``, and stands below a figure. ``"fda"``: the
                look of the tables in the safety guide of the FDA, in Arial 9 pt, with
                headers and numbers at the right and a line between row groups. Or your
                own ``tr.Theme()``.
                Default without this step: ``"clinical"``.

        Returns:
            A new report with this theme.

        Raises:
            ReportError: If there is no theme with this name.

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
            >>> report = tr.Report(age, row_labels="stat")
            >>> report = report.title("Table 1", "Age").theme("journal")
            >>> report.save("table-1.docx")
            Table 1. Age
            ─────────────────────────────────
                          drug      placebo
            ─────────────────────────────────
            Mean (SD)  63.3 (9.1)  61.1 (8.9)
            Median     64.0        61.0
            ─────────────────────────────────
        """
        from ._theme import check_theme

        check_theme(theme)
        return self

    def pipe(self, function: Callable[..., Any], *args: Any, **words: Any) -> Any:
        """Call a function with the report, as a step of its own.

        Args:
            function: Gets the report as its first argument.
            args: More arguments of the function.
            words: More arguments of the function, by name.

        Returns:
            What the function returns.

        Raises:
            ReportError: If the function returns nothing.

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
            >>> report = tr.Report(age, row_labels="stat")
            >>> def our_style(report, population):
            ...     return report.add_footnote(population).borders("around")
            >>> report.pipe(our_style, "Safety population.")
            ─────────────────────────────────
                          drug      placebo
            ─────────────────────────────────
            Mean (SD)  63.3 (9.1)  61.1 (8.9)
            Median     64.0        61.0
            ─────────────────────────────────
            Safety population.
        """
        if not callable(function):
            raise InputError(f"pipe() takes a function, not {function!r}.")
        out = function(self, *args, **words)
        if out is None:
            name = getattr(function, "__name__", "the function")
            raise InputError(f"pipe(): {name} returns nothing. Add: return report.")
        return out

    def save(
        self,
        *files: str | os.PathLike[str] | IO[bytes],
        data: bool | str | os.PathLike[str] = False,
        dpi: float | None = None,
        format: Literal["rtf", "docx", "pdf", "html", "md", "tex", "png", "xlsx"]
        | None = None,
    ) -> Self:
        """Write the report to one or more files.

        The ending of the name sets the format. All files are written, or none: after an
        error or an interrupt, each old file is as it was.

        Args:
            files: Names that end in ``.docx``, ``.pdf``, ``.rtf``, ``.xlsx``,
                ``.html``, ``.md``, ``.tex`` or ``.png``. ``"ae_{SEX}.docx"`` writes one
                file for each value of the page column ``SEX``, and ``"{name}.docx"``
                one for each table of ``Report({"t_14_1_1": table})``. Existing files
                are replaced, and the folder must exist. A ``.tex`` file holds the table
                for an article in LaTeX. A ``.png`` file is one picture of the whole
                table and needs the package ``pypdfium2``.
            data: ``True`` also saves the printed values as a CSV file beside each
                file, for checking the table. With pages, the row of each page has its
                label and its numbers of subjects. If the table knows the numbers behind
                its cells, they are saved too, in a file that ends in ``-numbers.csv``,
                ``-numbers.parquet`` or ``-numbers.json``.
                A name such as ``"table.parquet"`` saves the printed values there. It
                ends in ``.csv``, ``.parquet`` or ``.json``, and can have ``{name}`` or
                a page column too.
            dpi: Dots per inch of figures, and of a ``.png`` file. Default: ``300``.
            format: The format of a file object such as ``io.BytesIO()``, which has no
                name.

        Returns:
            The report itself.

        Raises:
            ReportError: If the ending is not known, the folder does not exist, or a
                file is open in another program. If tables of a dictionary fail, the
                message lists all of them, and no file is written.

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
            >>> report = tr.Report(age, row_labels="stat")
            >>> report.title("Table 1", "Age").save("table-1.docx", "table-1.xlsx")
                         Table 1
                           Age
            ─────────────────────────────────
                          drug      placebo
            ─────────────────────────────────
            Mean (SD)  63.3 (9.1)  61.1 (8.9)
            Median     64.0        61.0
            ─────────────────────────────────
        """
        from ._report import Report

        Report(self).save(*files, data=data, dpi=dpi, format=format)
        return self

    def to_gt(self) -> GT:
        """Return the table as a ``great_tables`` table, to go on with there.

        Page headers, page breaks, the paper and lines have no place in it. A warning
        says which of them were lost.

        Returns:
            A ``great_tables.GT`` object with the printed values.

        Raises:
            ReportError: If the report is not one table of a data frame, or if
                ``great_tables`` is not installed.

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
            >>> report = tr.Report(age, row_labels="stat")
            >>> table = report.title("Table 1", "Age").to_gt()
            >>> type(table).__name__
            'GT'
        """
        from ._report import Report

        return Report(self).to_gt()

    def __repr__(self) -> str:
        """The table as text. A terminal and ``print()`` show it."""
        from ._report import Report

        return repr(Report(self))

    def _repr_html_(self) -> str | None:
        from ._report import Report

        return Report(self)._repr_html_()

    def _repr_markdown_(self) -> str | None:
        from ._report import Report

        return Report(self)._repr_markdown_()


def _check_band(where: str, *sides: Any) -> None:
    names = ("left", "center", "right")
    said = {n: s for n, s in zip(names, sides, strict=True) if s is not None}
    as_band(said, where)


def _check_headers(headers: Any) -> None:
    """A dictionary of texts, with dictionaries or lists of columns inside."""
    if not isinstance(headers, Mapping) or not headers:
        raise InputError(
            'column_headers() takes a dictionary: {"placebo": "Placebo", "drug": '
            '"Drug"}. A dictionary inside is a header over several columns.'
        )
    for name, under in headers.items():
        text(name, "column_headers():")
        if isinstance(under, Mapping | list | tuple) and not name.strip():
            raise InputError(
                "column_headers(): a header over several columns needs a text."
            )
        if isinstance(under, Mapping):
            _check_headers(under)
        elif isinstance(under, list | tuple):
            for one in under:
                text(one, f"column_headers(): {name!r}")
            if not under:
                raise InputError(f"column_headers(): {name!r} has no columns.")
        elif under is not None:
            text(under, f"column_headers(): {name!r}")


def check_format(value: Any) -> None:
    """A format such as ``".1f"`` or ``"{:.1f} %"``, or a function."""
    if value is None or callable(value):
        return
    text(value, "precision():")
    try:
        value.format(1.5) if "{" in value else format(1.5, value)
    except (ValueError, KeyError, IndexError):
        raise InputError(
            f'precision(): {value!r} is not a format. Write ".1f" for one decimal, '
            'or "{:.1f} %".'
        ) from None
