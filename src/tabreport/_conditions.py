"""Which rows and cells a step means: ``">=20"``, ``"zero"``, ``{"SEX": "F"}``."""

from __future__ import annotations

import math
import operator
import re
from collections.abc import Callable, Collection, Mapping, Sequence
from difflib import SequenceMatcher, get_close_matches
from itertools import zip_longest
from typing import Any

from ._errors import InputError

Mask = tuple[bool, ...]

_COMPARE: dict[str, Callable[[Any, Any], bool]] = {
    ">=": operator.ge,
    "<=": operator.le,
    "!=": operator.ne,
    "==": operator.eq,
    ">": operator.gt,
    "<": operator.lt,
    "=": operator.eq,
}
_CONDITION = re.compile(r"\s*(>=|<=|!=|==|>|<|=)\s*(.*?)\s*", re.DOTALL)
_DIGITS = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|\.\d+"
_NUMBER = re.compile(rf"([<>]?)\s*([-+\u2212]?)\s*({_DIGITS})\s*[%*]*")
_ANY_NUMBER = re.compile(_DIGITS)
_COUNT_OF_ZERO = re.compile(r"0(?:\s*\(\s*0(?:\.0+)?\s*%?\s*\))?")
"""``0``, ``0 (0)`` and ``0 (0.0%)``, but not the mean and SD ``0 (1.2)``."""
WORDS = ("zero", "missing", "not missing")
USUAL = frozenset(
    (
        "n", "N", "percent", "cumulative n", "cumulative percent", "missing",
        "missing percent", "events", "cumulative events", "censored", "at risk",
        "event-free", "years", "mean", "trimmed mean", "sd", "se", "variance",
        "median", "q1", "q3", "iqr", "mad", "min", "max", "range", "sum", "mode",
        "cv", "geometric mean", "geometric sd", "geometric se", "geometric cv",
        "skewness", "kurtosis", "estimate", "difference", "ratio", "risk ratio",
        "odds ratio", "hazard ratio", "rate ratio", "mean ratio", "rate",
        "event rate", "mean time", "follow-up", "statistic", "p", "r", "ci", "low",
        "high",
    )
)  # fmt: skip
"""Statistics that many tables have. Nobody knows all of them."""


def nearest(name: object, known: Collection[str]) -> str:
    """The end of an error: the word that was meant, or all that exist."""
    low = {one.lower(): one for one in known}
    near = get_close_matches(str(name).lower(), low, 1, 0.5)
    if near:
        return f"Did you mean {low[near[0]]!r}?"
    some = list(known)[:20]
    more = f" and {len(known) - len(some)} more" if len(known) > len(some) else ""
    return f"Known are: {', '.join(map(repr, some))}{more}."


_WORDS = re.compile(r"[A-Z]?[a-z]+|[A-Z]+|\d+|[^\W\d_]+")
"""The words of a name, also of ``GroupA`` and ``Week1``."""


def misspelled(name: str, known: Collection[str]) -> bool:
    """Is it nearly one of these, as "percnt" and "maen" are, and no usual name?

    The first letter must be the same: "tmax" is not "max".
    """
    name = re.sub(r" ci( low| high)?$", "", name)
    if name in USUAL:
        return False
    return any(_nearly(name, one.strip()) for one in known)


def _nearly(name: str, known: str) -> bool:
    low, one = name.lower(), known.lower()
    if low[:1] != one[:1]:
        return False
    if sorted(low) == sorted(one):
        return True
    words = [*zip_longest(_WORDS.findall(name), _WORDS.findall(known), fillvalue="")]
    apart = [pair for pair in words if pair[0].lower() != pair[1].lower()]
    if len(words) > 1 and len(apart) == 1 and min(map(len, apart[0])) < 3:
        return False  # "Group A" and "Group C", "Cohort II" and "Cohort III"
    other = [x + y for x, y in zip(low, one, strict=False) if x != y]
    if len(low) == len(one) > 3 and len(other) == 1 and other[0].isalpha():
        return True  # "drog" for "drug"
    return SequenceMatcher(None, low, one).ratio() > 0.82


def picked(name: str, known: Collection[str]) -> str | None:
    """``name`` as it is written in ``known``. Capitals do not count."""
    if name in known:
        return name
    same = [one for one in known if one.strip().lower() == name.strip().lower()]
    return same[0] if len(same) == 1 else None


# ---- rows by the values of a column -----------------------------------------


def is_missing(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def rows_of(name: str, values: Sequence[Any], wanted: Any, step: str) -> list[bool]:
    """The rows whose value in the column ``name`` is meant by ``wanted``."""
    if wanted is None:
        return list(map(is_missing, values))
    if isinstance(wanted, str):
        if wanted == "not missing":
            return [not is_missing(value) for value in values]
        if found := _CONDITION.fullmatch(wanted):
            return _compared(name, values, found[1], found[2], step)
    many = isinstance(wanted, list | tuple | set | frozenset)
    options = [_as_held(one, values) for one in (wanted if many else [wanted])]
    for one in options:
        if values and one is not None and not any(_same(one, v) for v in values):
            known = dict.fromkeys(str(v) for v in values if not is_missing(v))
            raise InputError(
                f"{step}: the column {name!r} has no value {one!r}. "
                f"{nearest(one, known)}"
            )
    return [any(_same(one, value) for one in options) for value in values]


def _as_held(one: Any, values: Sequence[Any]) -> Any:
    """``"0"`` as the number 0, if the column holds numbers."""
    if not isinstance(one, str) or any(isinstance(v, str) for v in values):
        return one
    return next((v for v in values if is_number(v) and as_said(v) == one.strip()), one)


def as_said(value: Any) -> str:
    """A number as somebody would write it: 1 and not 1.0."""
    return str(int(value)) if float(value).is_integer() else str(value)


def _same(one: Any, value: Any) -> bool:
    if one is None or value is None:
        return one is None and is_missing(value)
    return bool(one == value)


def _compared(
    name: str, values: Sequence[Any], sign: str, text: str, step: str
) -> list[bool]:
    numbers = [value for value in values if not is_missing(value)]
    if any(isinstance(value, str) for value in numbers):
        if sign == "!=":
            if values and text not in numbers:
                known = dict.fromkeys(map(str, numbers))
                raise InputError(
                    f"{step}: the column {name!r} has no value {text!r}. "
                    f"{nearest(text, known)}"
                )
            return [value != text for value in values]
        raise InputError(
            f"{step}: {name!r} is a column of text, so {sign + text!r} cannot be "
            f"compared with it. If this is the exact text, write a list: "
            f"{{{name!r}: [{sign + text!r}]}}."
        )
    limit = _limit(sign + text, text, step)
    return [
        value is not None and _COMPARE[sign](float(value), limit) for value in values
    ]


def _limit(whole: str, text: str, step: str) -> float:
    try:
        return float(text.replace(",", ""))
    except ValueError:
        raise InputError(
            f"{step}: {whole!r} is not a condition. Write a sign and a number, such "
            'as ">=20".'
        ) from None


# ---- cells by their own number ----------------------------------------------

Stats = Mapping[str, Any]
"""The numbers behind one cell, by the name of the statistic."""


def check_when(when: Any, step: str) -> None:
    """Stop at a condition that cannot be read."""
    if isinstance(when, Mapping):
        if not when:
            raise InputError(f'{step}: when= is empty. Write {{"percent": ">=20"}}.')
        for name, one in when.items():
            if not isinstance(name, str):
                raise InputError(f"{step}: {name!r} is not the name of a statistic.")
            _reader(one, step)
        return
    if not (isinstance(when, str) and when in WORDS):
        _reader(when, step)


def _reader(wanted: Any, step: str) -> Callable[[float], bool]:
    """The condition for one number."""
    if isinstance(wanted, int | float) and not isinstance(wanted, bool):
        return lambda value: value == wanted
    found = _CONDITION.fullmatch(wanted) if isinstance(wanted, str) else None
    if not found:
        raise InputError(
            f'{step}: when={wanted!r} is not a condition. Write ">=20", '
            '{"percent": ">=20"}, "zero" or "missing".'
        )
    compare, limit = _COMPARE[found[1]], _limit(wanted, found[2], step)
    return lambda value: compare(value, limit)


def cell_hits(
    when: Any,
    texts: Sequence[str],
    values: Sequence[Any],
    stats: Sequence[Stats | None],
    step: str,
) -> Mask:
    """The cells of one column that ``when=`` means.

    ``texts`` is what is printed, ``values`` what the data hold, and ``stats`` the
    numbers behind each cell, if the table that made it told them.
    """
    if when == "missing":
        return tuple(map(is_missing, values))
    if when == "not missing":
        return tuple(not is_missing(value) for value in values)
    if when == "zero":
        # A 0 between numbers with decimals is measured, not counted.
        counts = all(float(v).is_integer() for v in values if is_number(v))
        return tuple(map(_is_zero, texts, values, stats, [counts] * len(texts)))
    if isinstance(when, Mapping):
        read = {name: _reader(one, step) for name, one in when.items()}
        return tuple(
            stat is not None
            and all(
                name in stat and is_number(stat[name]) and holds(float(stat[name]))
                for name, holds in read.items()
            )
            for stat in stats
        )
    holds = _reader(when, step)
    numbers = map(_the_number, texts, values, stats, [step] * len(texts))
    return tuple(number is not None and holds(number) for number in numbers)


def is_number(value: Any) -> bool:
    """Also a number of numpy, but not a missing one."""
    if value is None or isinstance(value, bool | str):
        return False
    try:
        return not math.isnan(float(value))
    except (TypeError, ValueError):
        return False


COUNTS = ("n", "events")
"""The statistics that count subjects or events."""


def _is_zero(text: str, value: Any, stats: Stats | None, counts: bool) -> bool:
    """Is it a count of nobody? A smallest value of 0 is a measurement, not a count."""
    if stats is not None:
        count = next((stats[name] for name in COUNTS if name in stats), None)
        return is_number(count) and float(count) == 0  # type: ignore[arg-type]
    if is_number(value):
        return counts and float(value) == 0
    return _COUNT_OF_ZERO.fullmatch(text.strip()) is not None


def _the_number(text: str, value: Any, stats: Stats | None, step: str) -> float | None:
    """The one number of a cell. A cell with several stops: which one is meant?"""
    if is_number(value):
        return float(value)
    if stats and len(stats) == 1:
        only = next(iter(stats.values()))
        return float(only) if is_number(only) else None
    if found := _NUMBER.fullmatch(text.strip()):
        number = float(found[3].replace(",", ""))
        number = -number if found[2] and found[2] != "+" else number
        # "<0.001" is a number just below.
        side = {"<": -math.inf, ">": math.inf}.get(found[1])
        return number if side is None else math.nextafter(number, side)
    if len(_ANY_NUMBER.findall(text)) < 2:
        return None
    if stats:
        name = "percent" if "percent" in stats else next(iter(stats))
        raise InputError(
            f"{step}: the cell {text!r} holds several numbers. Name the one you mean, "
            f'such as when={{"{name}": ">=20"}}. It has: {", ".join(stats)}.'
        )
    raise InputError(
        f"{step}: the cell {text!r} holds several numbers, and the data frame does not "
        "say which is which. Put the number in a column of its own, which is not "
        'printed, and choose rows by it: rows={"percent": ">=20"}.'
    )
