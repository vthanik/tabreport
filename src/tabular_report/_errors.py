"""Errors and warnings."""

from __future__ import annotations

import sys
import warnings
from pathlib import Path

_HERE = str(Path(__file__).parent)


class TabularReportError(Exception):
    """Base class of all errors raised by this package.

    The message names the parameter that is wrong and says what to write instead. An
    error caused by an argument is also a ``ValueError``.
    """


class InputError(TabularReportError, ValueError):
    """An argument is not valid."""


class TabularReportWarning(UserWarning):
    """Category of all warnings issued by this package.

    A warning does not stop the program. It reports a result that may differ from what
    you asked for, such as a condition that matches no row, or a table that is wider
    than the page.
    """


def warn(message: str) -> None:
    """Warn at the line of the user, not at a line of this package."""
    level = 2
    frame = sys._getframe(1)
    while frame.f_back is not None and frame.f_code.co_filename.startswith(_HERE):
        frame = frame.f_back
        level += 1
    warnings.warn(message, TabularReportWarning, stacklevel=level)
