"""Lay out tables and figures on pages, as Word, PDF, RTF, Excel and HTML.

Start with ``tr.Report(df).save("table.docx")``.
"""

from . import data
from ._errors import ReportError, ReportWarning
from ._report import Report, html, one_page
from ._text import markdown
from ._theme import Theme

__all__ = [
    "Report",
    "ReportError",
    "ReportWarning",
    "Theme",
    "data",
    "html",
    "markdown",
    "one_page",
]
__version__ = "0.1.0.dev0"
