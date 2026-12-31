"""Numbers as text, with the decimals that ``precision()`` asks for."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from decimal import ROUND_HALF_UP, Context, Decimal, localcontext
from typing import Any

from ._conditions import Stats, is_number
from ._errors import InputError
from ._frame import as_text
from ._text import Markdown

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

    def __init__(self, value: Any) -> None:
        self.value = value

    def __format__(self, spec: str) -> str:
        exact, kind = _decimal(self.value), spec[-1:].lower()
        if kind in ("f", "e", "%"):
            with localcontext(rounding=ROUND_HALF_UP):
                return format(exact, spec)
        if kind != "g":
            return format(self.value, spec)
        digits = re.search(r"\.(\d+)", spec)
        most = Context(int(digits[1]) if digits else 6, ROUND_HALF_UP)
        # A float, because "g" leaves the zeros of a Decimal: 5.0.
        return format(float(most.plus(exact)), spec)


def as_said(value: Any, wanted: Format) -> str:
    """One number in a format. Halves are rounded away from zero, as in SAS."""
    if callable(wanted):
        made = wanted(value)
        return made if isinstance(made, str) else str(made)
    exact = _Exact(value)
    out = wanted.format(exact) if "{" in wanted else format(exact, wanted)
    # Not "-0.0" for a small number below 0.
    return re.sub(r"-(?=0(?:\.0*)?(?![\d.]))", "", out)


def formatted(
    values: Sequence[Any], name: str, wanted: Format, numeric: bool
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
            out.append(_kept(as_said(value, wanted), name))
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
) -> list[str]:
    """The cells with some of their numbers in another format."""
    return [
        _again(text, own, wanted) if own else text
        for text, own in zip(texts, stats, strict=True)
    ]


def _again(text: str, own: Stats, wanted: Mapping[str, Format]) -> str:
    """Find each number of the cell by its value, and print it again."""
    names = [name for name, value in own.items() if is_number(value)]
    free = list(names)
    out, end = [], 0
    for token in _TOKEN.finditer(text):
        name = next((n for n in free if _is_rounded(token[0], own[n])), None)
        if name is None:
            continue
        free.remove(name)
        if name in wanted:
            out += [text[end : token.start()], as_said(own[name], wanted[name])]
            end = token.end()
    made = "".join([*out, text[end:]])
    return type(text)(made) if isinstance(text, Markdown) else made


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


def journal_p(value: Any) -> str:
    """0.35, and three decimals below 0.10: 0.049, <0.001."""
    exact = _decimal(value)
    if exact < Decimal("0.001"):
        return "<0.001"
    return as_said(value, ".3f" if exact < Decimal("0.1") else ".2f")
