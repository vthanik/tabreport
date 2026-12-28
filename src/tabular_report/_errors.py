"""Errors and warnings."""

from __future__ import annotations

import sys
import warnings
from pathlib import Path

_HERE = str(Path(__file__).parent)


class TabularReportError(Exception):
    """Every error of this package."""


class InputError(TabularReportError, ValueError):
    """Something passed to the package is wrong."""


class NotAvailableYet(TabularReportError, NotImplementedError):
    """Planned, but not built yet."""


class TabularReportWarning(UserWarning):
    """Every warning of this package."""


def warn(message: str) -> None:
    """Warn at the line of the user, not at a line of this package."""
    level = 2
    frame = sys._getframe(1)
    while frame.f_back is not None and frame.f_code.co_filename.startswith(_HERE):
        frame = frame.f_back
        level += 1
    warnings.warn(message, TabularReportWarning, stacklevel=level)
