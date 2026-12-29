"""Lay out a data frame on pages, as RTF, Word and PDF.

Start with ``tr.Report(df).save("table.pdf")``.
"""

from . import data
from ._errors import TabularReportError, TabularReportWarning
from ._journal import journal
from ._report import Report, figure, one_page, save
from ._text import markdown

__all__ = [
    "Report",
    "TabularReportError",
    "TabularReportWarning",
    "data",
    "figure",
    "journal",
    "markdown",
    "one_page",
    "save",
]
__version__ = "0.1.0.dev0"
