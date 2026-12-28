"""A ready-made look for the tables of journal articles."""

from __future__ import annotations

from ._report import Report

_LINE = "0.5pt solid black"


def journal(report: Report) -> Report:
    """The look of a table in a journal article: ``.pipe(tr.journal)``.

    Portrait, Times New Roman in 10 pt, titles on the left, black horizontal lines
    and no others, no page header or footer. Numbers are centred by the cell and
    not lined up with spaces. A step after it can change each of these.

    Journals differ in small things, so read the rules of yours.
    """
    lines = dict.fromkeys(("top", "header", "bottom", "spanner"), _LINE)
    return (
        report._with(numbers="center")
        .page(
            orientation="portrait",
            font="Times New Roman",
            font_size=10,
            page_header=None,
            page_footer=None,
            lines="none",
            stripe=None,
        )
        .page(lines=lines)
        .style(part="title", align="left")
    )
