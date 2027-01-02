"""N inside the table: beside the name of a section, or in a row: ``"(N=53)"``."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from copy import copy
from typing import Any

from ._counts import BESIDE, beside, with_number
from ._dates import Format
from ._errors import InputError
from ._frame import Frame, as_texts
from ._text import joined, lines_of
from ._theme import Step

Numbers = Mapping[str, Sequence[int | None]]
"""For a column, the N of each row, or None."""
WORDS = frozenset(("n", "n_text"))
"""The words of ``row_groups()`` for N. They need no sections."""
NO_N = (
    "row_groups(): n_text= says how N is printed inside the table, and no row "
    "has an N there, so it changes nothing."
)


def says_text(step: Step, name: str) -> bool:
    """Does this step of this name have an ``n_text=``?"""
    return step.name == name and "n_text" in step.words


def text_of(steps: Iterable[Step]) -> tuple[str, ...]:
    """How the steps of a theme and of the user print N here. Empty: not at all.

    Without a text of its own it follows that of the headers, in brackets, but not the
    lines below N there, such as "n (%)".
    """
    labels: tuple[str, ...] = BESIDE
    own, shown = None, True
    for step in steps:
        if says_text(step, "column_headers") and "columns" not in step.words:
            lines = lines_of(step.words["n_text"])
            labels = beside(one for one in lines if "{n}" in one)[:1]
        elif step.name == "row_groups":
            if "n_text" in step.words:
                own, shown = tuple(lines_of(step.words["n_text"])), True
            shown = step.words.get("n", shown)
    return (own or labels) if shown else ()


def printed(value: Any, lines: Sequence[str]) -> str:
    """A text as it is, and a number in the text of N."""
    if value is None or isinstance(value, str):
        return value or ""
    return with_number(lines, value)


def behind(text: str, more: str) -> str:
    """``Women (N=53)``."""
    return joined([one for one in (text, more) if one], " ")


def texts(
    frame: Frame,
    name: str,
    numbers: Numbers,
    lines: Sequence[str],
    dates: Sequence[Format] = (),
) -> list[str]:
    """The texts of a column, each with the N of its row."""
    own = as_texts(frame.columns[name], name, dates)
    return [
        behind(text, printed(n, lines))
        for text, n in zip(own, numbers.get(name, (None,) * len(own)), strict=True)
    ]


def filled(frame: Frame, numbers: Numbers) -> Frame:
    """The data that conditions see: a cell with N is neither empty nor a number."""
    out = copy(frame)
    out.columns = frame.columns | {
        name: texts(frame, name, numbers, BESIDE) for name in numbers
    }
    return out


def check(frame: Frame, numbers: Numbers) -> None:
    where = "Report(): row_n"
    for name, own in numbers.items():
        frame.check(name, where)
        if len(own) != frame.height:
            raise InputError(
                f"{where}: {name!r} has {len(own)} number(s), and the data have "
                f"{frame.height} rows."
            )
        for one in own:
            if one is not None and not is_whole(one):
                raise InputError(
                    f"{where}: {name!r} needs a whole number for each row, or None, "
                    f"not {one!r}."
                )


def is_whole(value: Any) -> bool:
    return hasattr(value, "__index__") and not isinstance(value, bool)
