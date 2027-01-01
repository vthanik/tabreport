"""Errors and warnings."""

from __future__ import annotations

import re
import sys
import warnings
from collections.abc import Callable, Collection, Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any, TypeVar

T = TypeVar("T")
R = TypeVar("R")
_HERE = str(Path(__file__).parent)


class ReportError(Exception):
    """Base class of all errors raised by this package.

    The message names the parameter that is wrong and says what to write instead. An
    error caused by an argument is also a ``ValueError``.
    """


class InputError(ReportError, ValueError):
    """An argument is not valid."""


class TablesError(InputError):
    """Some tables of a dictionary are wrong. The message names all of them.

    ``failed`` is a dictionary with the error of each such table, by its name. An error
    of another package stands there as it was raised.
    """

    def __init__(
        self,
        failed: Mapping[str, Exception],
        names: Collection[str],
        good: Mapping[str, Any] | None = None,
        saving: bool = False,
    ) -> None:
        self.failed, self.names, self.good = failed, names, good or {}
        self.saving = saving
        count = f"{len(failed)} of {len(names)} table{'s' * (len(names) > 1)}"
        verb = "fail" if len(names) > 1 else "fails"
        lines = [
            f"\n- {name}: {_why(failed[name])}" for name in names if name in failed
        ]
        verb += ", so no file is written" * saving
        super().__init__(f"{count} {verb}:{''.join(lines)}")
        self.__cause__ = next(iter(failed.values()))

    def __reduce__(self) -> tuple[Any, ...]:
        # pickle cannot make each error of another package again, so its text goes.
        failed = {
            name: one if type(one) is InputError else ReportError(_why(one))
            for name, one in self.failed.items()
        }
        return TablesError, (failed, tuple(self.names), None, self.saving)


def _why(error: Exception) -> str:
    """Our own messages say it all. Of another error the kind helps too."""
    own = isinstance(error, ReportError)
    return str(error) if own else f"{type(error).__name__}: {error}"


def each(
    given: Mapping[str, T], do: Callable[[T], R]
) -> tuple[dict[str, R], dict[str, Exception]]:
    """Do it for all tables: what came out, and the errors of those that failed."""
    made: dict[str, R] = {}
    failed: dict[str, Exception] = {}
    for name, one in given.items():
        try:
            made[name] = do(one)
        except Exception as error:  # Also of the package that calculates the table.
            failed[name] = error
    return made, failed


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
