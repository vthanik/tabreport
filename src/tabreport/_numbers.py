"""Numbers as text, with the decimals that ``precision()`` asks for."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from decimal import ROUND_HALF_UP, Context, Decimal, localcontext
from typing import Any

from ._conditions import COUNTS, Stats, is_number
from ._errors import InputError
from ._frame import as_text
from ._text import Markdown, swapped

Format = str | Callable[[Any], Any]


def _decimal(value: Any) -> Any:
    """The number as it is written: 0.125 and not the nearest binary number."""
    if isinstance(value, float):
        return Decimal(repr(value))
    if isinstance(value, int | Decimal) and not isinstance(value, bool):
        return Decimal(value)
    return Decimal(repr(float(value))) if is_number(value) else value


class _Exact:
    """A number that a format rounds as it is written, halves away from zero."""

    def __init__(self, value: Any, comma: bool = False) -> None:
        self.value, self.comma = value, comma

    def __format__(self, spec: str) -> str:
        text = self._text(spec)
        return swapped(text) if self.comma else text

    def _text(self, spec: str) -> str:
        exact, kind = _decimal(self.value), spec[-1:].lower()
        digits = re.search(r"\.(\d+)", spec)
        if kind in ("f", "%"):
            with localcontext(rounding=ROUND_HALF_UP):
                return format(exact, spec)
        if kind not in ("g", "e") and not (digits and kind.isdigit()):
            return format(self.value, spec)
        # "e" counts the digits after the point, and the others count all of them.
        count = (int(digits[1]) if digits else 6) + (kind == "e")
        most = Context(max(1, count), ROUND_HALF_UP)
        # A float, because "g" leaves the zeros of a Decimal: 5.0.
        return format(float(most.plus(exact)), spec)


def as_said(value: Any, wanted: Format, comma: bool = False) -> str:
    """One number in a format. Halves are rounded away from zero, as in SAS.

    ``comma``: 1,5 and not 1.5. What a function of the user gives stays as it is.
    """
    if callable(wanted):
        made = wanted(value)
        return made if isinstance(made, str) else str(made)
    exact = _Exact(value, comma)
    out = wanted.format(exact) if "{" in wanted else format(exact, wanted)
    # Not "-0.0" for a small number below 0.
    return re.sub(r"-(?=0+(?:[.,]0*)?(?!\d|[.,]\d))", "", out)


def formatted(
    values: Sequence[Any],
    name: str,
    wanted: Format,
    numeric: bool,
    comma: bool = False,
) -> list[str]:
    """Every value of a column in this format."""
    if not numeric and not callable(wanted):
        raise InputError(
            f"precision(): the column {name!r} holds text and no numbers. Change the "
            "text where it is made, or give a function."
        )
    out = []
    for value in values:
        if value is None:
            out.append("")
            continue
        try:
            out.append(_kept(as_said(value, wanted, comma), name))
        except Exception as error:
            raise InputError(
                f"precision(): the format failed for the column {name!r} on the value "
                f"{value!r}: {error}"
            ) from error
    return out


def _kept(text: str, name: str) -> str:
    done = as_text(text, name)
    return Markdown(done) if isinstance(text, Markdown) else done


# ---- cells that hold several numbers ----------------------------------------

_TOKEN = re.compile(r"[<>]?[-\u2212]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?")


def printed_again(
    texts: Sequence[str],
    stats: Sequence[Stats | None],
    wanted: Mapping[str, Format],
    comma: bool = False,
) -> list[str]:
    """The cells with some of their numbers in another format.

    ``comma``: the cells have a decimal comma, and get one.
    """
    return [
        _again(text, own, wanted, comma) if own else text
        for text, own in zip(texts, stats, strict=True)
    ]


def _again(text: str, own: Stats, wanted: Mapping[str, Format], comma: bool) -> str:
    """Find each number of the cell by its value, and print it again."""
    tokens = list(_TOKEN.finditer(swapped(text) if comma else text))
    fits = [
        (*_distance(token[0], name, value), at, name)
        for at, token in enumerate(tokens)
        for name, value in own.items()
        if is_number(value) and _is_rounded(token[0], value)
    ]
    # The best fit first: 13.2 is the 13.2 of "13 (13.2)", and not the 13.
    names: dict[int, str] = {}
    order = list(own)
    for *_, at, name in sorted(fits, key=lambda one: (*one[:3], order.index(one[3]))):
        if at not in names and name not in names.values():
            names[at] = name
    out, end = [], 0
    for at, token in enumerate(tokens):
        name = names.get(at, "")
        if name in wanted:
            new = as_said(own[name], wanted[name], comma)
            out += [text[end : token.start()], new]
            end = token.end()
    made = "".join([*out, text[end:]])
    return type(text)(made) if isinstance(text, Markdown) else made


def _distance(token: str, name: str, value: Any) -> tuple[Decimal, bool]:
    """How far the printed number is from this one. A count has no decimals."""
    shown = Decimal(token.replace(",", "").replace("\u2212", "-").strip("<>"))
    count = name in COUNTS or isinstance(value, int)
    return abs(shown - _decimal(value)), count == ("." in token)


def _is_rounded(token: str, value: Any) -> bool:
    """Is the printed number this one, with fewer decimals?"""
    text = token.replace(",", "").replace("\u2212", "-")
    exact = _decimal(value)
    if text[0] in "<>":
        limit = Decimal(text[1:])
        return bool(exact < limit if text[0] == "<" else exact > limit)
    shown = Decimal(text)
    step = Decimal(1).scaleb(int(shown.as_tuple().exponent))
    return bool(abs(shown - exact) <= step / 2)


def journal_p(value: Any, comma: bool = False) -> str:
    """0.35, and three decimals below 0.10: 0.049, <0.001."""
    exact = _decimal(value)
    if exact < Decimal("0.001"):
        return "<0,001" if comma else "<0.001"
    return as_said(value, ".3f" if exact < Decimal("0.1") else ".2f", comma)
