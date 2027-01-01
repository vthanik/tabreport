"""Widths of text and of columns, with the letter widths R uses."""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Sequence
from functools import lru_cache
from importlib.resources import files
from math import inf
from typing import Any

from ._errors import InputError, warn

FAMILIES = {
    "sans": ("Arial", "Helvetica", "Nimbus Sans", "Liberation Sans"),
    "serif": ("Times New Roman", "Times", "Nimbus Roman", "Liberation Serif"),
    "mono": ("Courier New", "Courier", "Nimbus Mono PS", "Liberation Mono"),
}
"""The first name is what the files say, the rest is what to use instead."""
SYSTEM = "system"
"""The font of the computer, on a screen only."""
_WIDER = 1.15
"""That of a Mac is up to so much wider than Arial, those of Windows and Linux less. A
font that this computer does not have gets the same room."""
FIGURE = "\u2007"
"""A space as wide as a digit."""

_TABLES = {
    "sans": (
        "Helvetica",
        "Helvetica-Bold",
        "Helvetica-Oblique",
        "Helvetica-BoldOblique",
    ),
    "serif": ("Times-Roman", "Times-Bold", "Times-Italic", "Times-BoldItalic"),
    "mono": ("Courier", "Courier-Bold", "Courier-Oblique", "Courier-BoldOblique"),
}
_GENERIC = {"sans-serif": "sans", "monospace": "mono"}
_NO_NAME = re.compile(r"[\\{}<>;,$%#&~^`|\[\]'\"\x00-\x1f]")
"""Signs that mean something else in one of the files."""

SCRIPT_SIZE = 0.65
"""Raised and lowered text, as a part of the normal size."""
MIN_WIDTH = 0.3
"""Narrowest measured column in inches."""
HAIR = 0.2 / 72
"""A column is at least so much wider than its text. Else Word breaks the text."""


def generic(font: str) -> tuple[str, str] | None:
    """The name we use for a font, and its family. None if it is not one of ours."""
    if font == SYSTEM:
        return FAMILIES["sans"][0], "sans"
    low = font.lower()
    for key, names in FAMILIES.items():
        if low == key or low in (name.lower() for name in names):
            return names[0], key
    return None


def named(font: Any) -> str:
    """The name that the files get for a font. Every font can be named."""
    if not isinstance(font, str) or not font.strip() or _NO_NAME.search(font):
        raise InputError(f"{font!r} is not the name of a font, such as 'Arial'.")
    font = " ".join(font.split())
    known = generic(_GENERIC.get(font, font))
    return known[0] if known else font


def family(font: str) -> str:
    """``"sans"``, ``"serif"`` or ``"mono"`` for a font name.

    Another font is ``"mono"`` if all its signs have one width, and ``"serif"`` if its
    file says so. If this computer does not have it, it is ``"sans"``.
    """
    from ._formats.pdf_fonts import serif

    return _kind(font) or (
        "mono" if _mono(font) else "serif" if serif(font) else "sans"
    )


def basic(font: str) -> str:
    """Arial, Times New Roman or Courier New: RTF files have no other font."""
    return FAMILIES[family(font)][0]


@lru_cache(maxsize=256)
def _mono(font: str) -> bool:
    return len({round(em(sign, font)) for sign in " 0iW."}) == 1


@lru_cache(maxsize=1)
def _load() -> dict[str, dict[int, int]]:
    raw = files("tabreport").joinpath("_data/font_widths.json").read_text("utf-8")
    return {
        font: {int(point): width for point, width in table.items()}
        for font, table in json.loads(raw).items()
    }


@lru_cache(maxsize=1 << 16)
def _em(text: str, table: str) -> int:
    widths = _load()[table]
    total = 0
    for char in text:
        point = ord(char)
        width = widths.get(point)
        if width is None:
            if point < 32:
                width = widths[32]
            elif unicodedata.east_asian_width(char) in "WF":
                width = 1000
            elif unicodedata.category(char) in ("Mn", "Me", "Cf"):
                width = 0
            else:
                width = widths[48]
            widths[point] = width
        total += width
    return total


def letters(kind: str, bold: bool, italic: bool) -> dict[int, float]:
    """The width of each letter of one of our fonts, which then needs no file."""
    return {**_load()[_TABLES[kind][bold + 2 * italic]]}


def em(text: str, font: str, bold: bool = False, italic: bool = False) -> float:
    """Width of one line of text in 1/1000 of the font size."""
    kind = _kind(font)
    if kind is None:
        # Another font. If this computer does not have it, nobody knows its widths.
        from ._formats.pdf_fonts import face, installed

        if installed(font):
            return face(font, bold, italic).width(text)
        return _em(text, _TABLES["sans"][bold + 2 * italic]) * _WIDER
    wide = _em(text, _TABLES[kind][bold + 2 * italic])
    return wide * _WIDER if font == SYSTEM else wide


def in_digits(text: str, font: str) -> float:
    """Width of a text on a screen, where digits are the only signs we know well."""
    digit = em("0", font)
    # Points and brackets of the system fonts are narrower than those of Arial.
    other = 0.9 if font == SYSTEM else 1.0
    return sum(
        1.0 if sign.isdigit() or sign == FIGURE else em(sign, font) / digit * other
        for sign in text
    )


@lru_cache(maxsize=256)
def _kind(font: str) -> str | None:
    known = generic(_GENERIC.get(font, font))
    return known[1] if known else None


def widest_line(
    texts: Sequence[str], font: str, bold: bool, italic: bool, most: float = inf
) -> float:
    """A text wider than ``most`` will be broken, and needs a quarter of that."""
    lines = {line for text in texts for line in text.split("\n")}
    widths = (em(line, font, bold, italic) for line in lines)
    return max((w if w <= most else most / 4 for w in widths), default=0)


def widest_word(
    texts: Sequence[str], font: str, bold: bool, italic: bool, most: float = inf
) -> float:
    words = {word for text in texts for word in text.replace("\t", " ").split(" ")}
    return widest_line(list(words), font, bold, italic, most)


def widest_part(
    labels: Sequence[str], font: str, bold: bool, italic: bool, most: float = inf
) -> float:
    """As `widest_word` for labels, where Word breaks a line only at one space.

    Spaces at the ends, and all but the last of several, stay with their word.
    """
    parts = {
        part
        for label in labels
        for line in label.split("\n")
        for part in re.sub(r"(?<=[^ ])( *) (?=[^ ])", r"\1\n", line).split("\n")
    }
    return widest_line(list(parts), font, bold, italic, most)


def widest_value(
    texts: Sequence[str], font: str, bold: bool, italic: bool, most: float = inf
) -> float:
    """As `widest_word`, but a date and its time, "2026-04-07 13:05", are one word."""
    joined = [re.sub(r"(?<=[0-9]) (?=[0-9])", "\u00a0", text) for text in texts]
    return widest_word(joined, font, bold, italic, most)


def in_lines(text: str, most: int, font: str, bold: bool, italic: bool) -> float:
    """The least width at which ``text`` needs no more than ``most`` lines."""
    words = text.split(" ")
    ends = range(1, len(words) + 1)
    parts = {
        em(" ".join(words[i:k]), font, bold, italic) for k in ends for i in range(k)
    }

    def lines(room: float) -> int:
        count, start = 1, 0
        for k in ends:
            if em(" ".join(words[start:k]), font, bold, italic) > room:
                count, start = count + 1, k - 1
        return count

    least = widest_part([text], font, bold, italic)
    return next(w for w in sorted(parts) if w >= least and lines(w) <= most)


def squeeze(
    widths: Sequence[float], breaks: Sequence[bool], room: float
) -> list[float]:
    """Make the widest columns that can break a word so narrow that all have room.

    Without room for that, the widths stay as they are.
    """
    out = list(widths)
    free = room - sum(w for w, can in zip(widths, breaks, strict=True) if not can)
    loose = sorted((i for i, can in enumerate(breaks) if can), key=lambda i: out[i])
    for k, i in enumerate(loose):
        out[i] = min(out[i], free / (len(loose) - k))
        free -= out[i]
    return out if min((out[i] for i in loose), default=0) >= MIN_WIDTH else [*widths]


def _more(widths: Sequence[float], available: float) -> float:
    """Up to 1 pt more for each column, from free room only.

    A column exactly as wide as its text gets a second line in Word.
    """
    return min(1 / 72, max(0.0, available - sum(widths)) / len(widths))


def fit(
    natural: Sequence[float],
    least: Sequence[float],
    fixed: Sequence[bool],
    available: float,
    full: bool = False,
) -> tuple[float, ...]:
    """Column widths in inches that fit on the page.

    ``natural`` is the width of a column with every text on one line, ``least``
    the width it can be wrapped to. A ``fixed`` column keeps its width.
    With ``full``, the other columns grow until the table is as wide as the page.
    """
    out = list(natural)
    loose = [i for i, f in enumerate(fixed) if not f]
    if not loose:
        if sum(out) > available + 1e-6:
            _too_wide(sum(out), available, full)
        return tuple(out)
    remaining = available - sum(out[i] for i, f in enumerate(fixed) if f)
    if sum(out[i] + HAIR for i in loose) > remaining:
        low = [min(least[i], out[i]) for i in loose]
        more = _more(low, remaining)
        low = [wide + more for wide in low]
        for i in loose:
            out[i] += more
        spare = [out[i] - low[k] for k, i in enumerate(loose)]
        free = remaining - sum(low)
        if free < -1e-6:
            _too_wide(available - free, available, full)
        share = max(0.0, free) / sum(spare) if sum(spare) > 0 else 0.0
        for k, i in enumerate(loose):
            out[i] = low[k] + spare[k] * share
        return tuple(out)
    share = remaining / sum(out[i] for i in loose)
    if not full or min(out[i] for i in loose) * (share - 1) < 1 / 72:
        more = _more([out[i] for i in loose], remaining)
        for i in loose:
            out[i] += more
    if full:
        share = remaining / sum(out[i] for i in loose)
        for i in loose:
            out[i] *= share
    return tuple(out)


def _too_wide(needs: float, available: float, said: bool) -> None:
    """``said``: the user wrote how wide the table is."""
    if said:
        warn(
            f"The table is wider than width= of .page() allows, even with its text "
            f"wrapped: it needs {needs:.2f} in, and width= gives {available:.2f} in. "
            "Write a larger width=, or use a smaller font or fewer columns."
        )
        return
    warn(
        f"The table is wider than the page, even with its text wrapped: it needs "
        f"{needs:.2f} in, the page has {available:.2f} in. Use a smaller font, "
        f"smaller margins or fewer columns."
    )
