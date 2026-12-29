"""Lay the styles of a report, and the lines of its table, on a look."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from typing import Any

from ._errors import InputError
from ._lines import OFF, without_off
from ._model import Border, Look
from ._settings import COLUMN_ONLY, Part, Settings, Style

SIDES = ("top", "bottom", "left", "right")


def laid(look: Look, said: Mapping[str, Any]) -> Look:
    """``look`` with what a style says."""
    own = {name: value for name, value in said.items() if name not in COLUMN_ONLY}
    return replace(look, **own) if own else look


def side_pads(says: Settings) -> dict[str, float | None]:
    """The space at the sides of the whole body.

    The labels and headings have it too, so that they stay above their columns.
    """
    out: dict[str, float | None] = {}
    for style in says.styles:
        if style.part == "body" and style.hits("") is True:
            for name in ("pad_left", "pad_right"):
                if name in style.settings:
                    out[name] = style.settings[name]
    return out


def lined(look: Look, **lines: Border | None) -> Look:
    """``look`` with the lines of the table where no style says otherwise."""
    changes: dict[str, Any] = {}
    for side in SIDES:
        own = getattr(look, f"border_{side}")
        line = lines.get(side) if own is None else None if own == OFF else own
        if line is not own:
            changes[f"border_{side}"] = line
    return replace(look, **changes) if changes else look


def table_lines(says: Settings) -> Mapping[str, Border]:
    """The lines of ``page(lines=)``, changed by the styles of table and header."""
    out = dict(says.lines)
    for style in says.styles:
        sides: Iterable[tuple[str, str]] = ()
        if style.part == "table":
            sides = zip(SIDES, SIDES, strict=True)
        elif style.part == "header" and style.columns is None:
            sides = (("top", "top"), ("bottom", "header"))
        for side, name in sides:
            if (line := style.settings.get(f"border_{side}")) is not None:
                out[name] = line
    return without_off(out)


def part_look(says: Settings, part: Part, base: Look, row: int | None = None) -> Look:
    """The look of a part that has no columns. ``row`` is a row of the data."""
    for style in says.styles:
        picked = style.rows is None or (row is not None and style.rows[row])
        if style.part == part and picked:
            base = laid(base, style.settings)
    return base


def line_looks(says: Settings, part: Part, base: Look, count: int) -> list[Look]:
    """The look of each line of the title or of the footnotes."""
    out = [base] * count
    for style in says.styles:
        if style.part == part:
            for number in style.rows or range(1, count + 1):
                if not count:  # no title yet, as in a style for all reports
                    break
                if number > count:
                    raise InputError(f"style(): the {part} has no line {number}.")
                out[number - 1] = laid(out[number - 1], style.settings)
    return out


def block(looks: Sequence[Look], top: Border | None = None) -> list[Look]:
    """Lines around several rows: above the first and below the last."""
    out = []
    for i, look in enumerate(looks):
        first, last = i == 0, i == len(looks) - 1
        one = lined(look, top=top)
        if not first:
            one = replace(one, border_top=None)
        out.append(one if last else replace(one, border_bottom=None))
    return out


def covers(style: Style, names: Sequence[str]) -> bool:
    """Whether a style is for every one of these columns."""
    return style.columns is None or set(names) <= set(style.columns)
