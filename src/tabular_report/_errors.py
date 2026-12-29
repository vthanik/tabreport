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


ALONE = "or save each on its own page: tr.save([a, b], 'all.pdf')"


def too_high(missing: float, why: str = "") -> InputError:
    """The error for a page of ``one_page()`` that is too full by so many points."""
    return InputError(
        f"one_page(): the parts are {max(missing / 72, 0.01):.2f} in too high for one "
        f"page. {why}Use a smaller font, .page(font_size=8), smaller margins, portrait "
        f"orientation or fewer rows, {ALONE}."
    )
