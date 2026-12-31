"""A ready-made look for the tables of journal articles."""

from __future__ import annotations

from ._report import Report

_LINE = "0.5pt solid black"


def journal(report: Report) -> Report:
    """Apply the usual style of tables in journal articles.

    The page is in portrait orientation, without a page header or footer, in Times New
    Roman 10 pt. Titles are aligned left: the first line in bold, and the lines below it
    in normal type, as a subtitle. The table has black horizontal lines only, and
    numbers are centered. Later methods in the chain can change each of these settings.

    Journals differ in detail, so check the instructions of the journal you submit to.

    Args:
        report: The report to style. Usually supplied by ``Report.pipe()``:
            ``report.pipe(tr.journal)``.

    Returns:
        A new report with the style applied.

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
        >>> report = tr.Report(age, columns=columns).title("Table 1", "Age")
        >>> report.pipe(tr.journal).save("table-1.docx")
        Table 1
        Age
        ─────────────────────────────────
                   Drug        Placebo
        ─────────────────────────────────
        Mean (SD)  63.3 (9.1)  61.1 (8.9)
        Median     64.0        61.0
        ─────────────────────────────────
    """
    lines = dict.fromkeys(("top", "header", "bottom", "spanner"), _LINE)
    return (
        report._with(numbers="center")
        ._inside(lambda one: one._with(numbers="center"))
        .page(
            orientation="portrait",
            font="Times New Roman",
            font_size=10,
            page_header={},
            page_footer={},
            lines="none",
            stripe="none",
        )
        .page(lines=lines)
        .style(part="title", align="left", bold=False)
        .style(part="title", rows=1, bold=True)
    )
