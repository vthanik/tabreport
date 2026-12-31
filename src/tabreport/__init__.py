"""Lay out a data frame on pages, as PDF, Word, RTF and Excel.

Start with ``tr.Report(df).save("table.pdf")``.
"""

from . import data
from ._errors import ReportError, ReportWarning
from ._journal import journal
from ._report import Report, figure, one_page, save
from ._text import markdown

__all__ = [
    "Report",
    "ReportError",
    "ReportWarning",
    "data",
    "figure",
    "journal",
    "markdown",
    "one_page",
    "save",
]
__version__ = "0.1.0.dev0"
