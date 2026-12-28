"""Lay out a data frame on pages, as RTF, Word and PDF.

Start with ``tr.Report(df).save("table.pdf")``.
"""

from . import data
from ._errors import TabularReportError, TabularReportWarning
from ._journal import journal
from ._report import Report
from ._text import markdown

__all__ = [
    "Report",
    "TabularReportError",
    "TabularReportWarning",
    "data",
    "journal",
    "markdown",
]
__version__ = "0.1.0.dev0"
