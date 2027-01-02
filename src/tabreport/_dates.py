"""Dates as text. The names of months and days are English on every computer."""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any

from ._errors import InputError, warn

Format = str | Callable[[Any], Any]
"""``"%d%b%Y"``, or a function that gets the date."""
_MONTHS = (
    "January", "February", "March", "April", "May", "June", "July", "August",
    "September", "October", "November", "December",
)  # fmt: skip
_DAYS = (
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
)  # fmt: skip
_OF_DATES, _OF_TIMES = "dmyYjbBaA", "HIMSfp"
_PART = re.compile(r"%(-?)(.?)", re.DOTALL)
_RIGHT = "Write '%d%b%Y' for 02Jan2027, or '%d%b%Y %H:%M' with the time"


def check(value: Any, where: str) -> None:
    """Stop at a format that is none, such as ``"date9"``."""
    if callable(value):
        return
    if not isinstance(value, str):
        raise InputError(f"{where} takes a format, not {value!r}. {_RIGHT}.")
    parts = _PART.findall(value)
    for minus, letter in parts:
        if not letter or letter not in f"{_OF_DATES}{_OF_TIMES}%":
            raise InputError(
                f"{where}{value!r}: {'%' + minus + letter!r} is not known. {_RIGHT}."
            )
    if all(letter == "%" for _, letter in parts):
        raise InputError(f"{where}{value!r} is not a format for dates. {_RIGHT}.")


def days(values: Sequence[Any]) -> Sequence[Any]:
    """A column of times that are all midnight is a column of dates."""
    midnight = all(
        isinstance(v, dt.datetime) and v.time() == dt.time() and v.tzinfo is None
        for v in values
        if v is not None
    )
    return [v and v.date() for v in values] if midnight else values


def _fits(value: Any, wanted: Format) -> bool:
    """A format without a time is not for a time of day: no time gets lost."""
    if not isinstance(value, dt.date):
        return False
    timed = isinstance(value, dt.datetime)
    return callable(wanted) or timed == any(
        letter in _OF_TIMES for _, letter in _PART.findall(wanted)
    )


def as_said(value: Any, formats: Sequence[Format]) -> Any:
    """The text of a date in the last format that fits. Other values stay."""
    wanted = next((one for one in reversed(formats) if _fits(value, one)), None)
    if wanted is None:
        return value
    if isinstance(wanted, str):
        return _PART.sub(lambda part: _part(value, *part.groups()), wanted)
    try:
        return wanted(value)
    except Exception as error:
        raise InputError(
            f"formats(): the function in dates= failed on {value!r}: {error}"
        ) from error


def _part(value: Any, minus: str, letter: str) -> str:
    names = {
        "B": _MONTHS[value.month - 1],
        "A": _DAYS[value.weekday()],
        "p": "PM" if getattr(value, "hour", 0) >= 12 else "AM",
        "%": "%",
    }
    names |= {"b": names["B"][:3], "a": names["A"][:3]}
    text = names.get(letter) or value.strftime(f"%{letter}")
    return (text.lstrip("0") or "0") if minus else text


def fit(columns: Iterable[Sequence[Any]], wanted: Format) -> bool:
    """Is there a date that gets this format? The function ``str`` fits every date."""
    return any(_fits(value, wanted) for one in columns for value in days(one))


def check_use(columns: dict[str, list[Any]], wanted: Format) -> None:
    """Stop at a format that changes nothing in this table."""
    if fit(columns.values(), wanted):
        return
    for name, values in columns.items():
        if fit([values], str):
            timed = _fits(dt.date.min, wanted)
            raise InputError(
                f"formats(): the column {name!r} has {'a' if timed else 'no'} time of "
                f"day, and {wanted!r} has {'none' if timed else 'one'}, so dates= "
                f"changes nothing. Write {'%d%b%Y %H:%M' if timed else '%d%b%Y'!r}."
            )
    if all(any(v is not None for v in values) for values in columns.values()):
        raise InputError(
            "formats(): this table has no column of dates, so dates= changes nothing. "
            "If a column holds dates as text, make dates of it first, with "
            "pandas.to_datetime(...)."
        )


Printed = tuple[Sequence[Any], Sequence[str]]
"""The values of a column, and how they print."""


def warn_left(columns: Mapping[str, Printed], formats: Sequence[Format]) -> None:
    """Name the columns whose dates print as in the data: no format is for them."""
    if not formats:
        return
    left = {
        name: same[0]
        for name, (values, texts) in columns.items()
        if (
            same := [
                value
                for value, text in zip(days(values), texts, strict=True)
                if text == str(value)
                and _fits(value, str)
                and not any(_fits(value, one) for one in formats)
            ]
        )
    }
    if left:
        value = next(iter(left.values()))
        timed = isinstance(value, dt.datetime)
        more = "%d%b%Y %H:%M" if timed else "%d%b%Y"
        warn(
            f"formats(): dates={formats[-1]!r} does not fit "
            f"{', '.join(map(repr, left))} with{'out' * (not timed)} a time of "
            f"day, which still prints as {value}. "
            f"Add a second call: .formats(dates={more!r})."
        )
