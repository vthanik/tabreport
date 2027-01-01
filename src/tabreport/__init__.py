"""Lay out tables and figures on pages, as Word, PDF, RTF, Excel and HTML.

Start with ``tr.Report(df).save("table.docx")``.
"""

from typing import TYPE_CHECKING, Any

from . import data
from ._errors import ReportError, ReportWarning, TablesError
from ._report import Report, html, one_page
from ._text import markdown
from ._theme import Theme
from ._words import wrong_name

__all__ = [
    "Report",
    "ReportError",
    "ReportWarning",
    "TablesError",
    "Theme",
    "data",
    "html",
    "markdown",
    "one_page",
]
__version__ = "0.1.0.dev0"

if not TYPE_CHECKING:  # A type checker finds a wrong name itself.

    def __getattr__(name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(f"module 'tabreport' has no attribute {name!r}")
        raise wrong_name(name, __all__)
