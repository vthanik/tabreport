"""Errors and warnings."""

from __future__ import annotations

import re
import sys
import warnings
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

_HERE = str(Path(__file__).parent)


class ReportError(Exception):
    """Base class of all errors raised by this package.

    The message names the parameter that is wrong and says what to write instead. An
    error caused by an argument is also a ``ValueError``.
    """


class InputError(ReportError, ValueError):
    """An argument is not valid."""


class ReportWarning(UserWarning):
    """Category of all warnings issued by this package.

    A warning does not stop the program. It reports a result that may differ from what
    you asked for, such as a condition that matches no row, or a table that is wider
    than the page.
    """


_SAID: ContextVar[set[str] | None] = ContextVar("said", default=None)


@contextmanager
def once() -> Iterator[None]:
    """Inside of it a warning comes once, also if each file has widths of its own."""
    token = _SAID.set(set())
    try:
        yield
    finally:
        _SAID.reset(token)


def warn(message: str) -> None:
    """Warn at the line of the user, not at a line of this package."""
    said = _SAID.get()
    if said is not None:
        if (short := re.sub(r"[0-9.]+ in\b", "", message)) in said:
            return
        said.add(short)
    level = 2
    frame = sys._getframe(1)
    while frame.f_back is not None and frame.f_code.co_filename.startswith(_HERE):
        frame = frame.f_back
        level += 1
    warnings.warn(message, ReportWarning, stacklevel=level)


ALONE = "or print each on its own page: tr.Report([a, b]).save('all.pdf')"


def too_high(missing: float, why: str = "") -> InputError:
    """The error for a page of ``one_page()`` that is too full by so many points."""
    return InputError(
        f"one_page(): the parts are {max(missing / 72, 0.01):.2f} in too high for one "
        f"page. {why}Use a smaller font, .page(fontsize=8), smaller margins, portrait "
        f"orientation or fewer rows, {ALONE}."
    )
