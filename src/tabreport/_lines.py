"""The lines of a table: ``"below column headers"``, and those around single cells."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any

from ._colors import as_hex
from ._conditions import nearest
from ._errors import InputError
from ._model import GREY, Border

OFF = Border(width=0.0)
"""A line that a step takes away."""

STYLES = ("solid", "dashed", "dotted", "double", "dashdot")
WHERE: Mapping[str, tuple[str, ...]] = {
    "above column headers": ("top",),
    "between column headers": ("spanner",),
    "below column headers": ("header",),
    "between rows": ("rows",),
    "between row groups": ("groups",),
    "between columns": ("columns",),
    "below table": ("bottom",),
    "above footnotes": ("footnote",),
    "left": ("left",),
    "right": ("right",),
    "around": ("top", "bottom", "left", "right"),
    # The notes stand at the margin, so a line above them would touch no other line.
    "all": ("top", "header", "bottom", "spanner", "rows", "left", "right", "columns"),
}
"""The lines of a whole table, as a user names them."""
SIDES: Mapping[str, tuple[str, ...]] = {
    "above": ("border_top",),
    "below": ("border_bottom",),
    "left": ("border_left",),
    "right": ("border_right",),
    "around": ("border_top", "border_bottom", "border_left", "border_right"),
}
"""The lines of some cells."""
_INK = Border()
DEFAULT: Mapping[str, Border] = {
    "top": _INK,
    "header": _INK,
    "bottom": _INK,
    "spanner": Border(color=GREY),
}


def check_where(where: Sequence[Any], cells: bool) -> None:
    """``cells``: the lines of some rows or columns, and not of the whole table."""
    known = SIDES if cells else WHERE
    for name in where:
        if not isinstance(name, str):
            raise InputError(
                f"borders(): there is no line {name!r}. Write the names one after "
                'another: .borders("above", "below").'
            )
        if name in known:
            continue
        if cells and name in WHERE:
            raise InputError(
                f"borders(): {name!r} is a line of the whole table. With rows= or "
                f"columns=, write one of {', '.join(map(repr, SIDES))}."
            )
        if not cells and name in SIDES:
            raise InputError(
                f"borders(): {name!r} of what? Add rows= or columns=, or name a line "
                f"of the table: {', '.join(map(repr, WHERE))}."
            )
        if name.endswith(" headings"):
            new = name.replace("headings", "column headers")
            raise InputError(f"borders(): {name!r} is called {new!r} here.")
        raise InputError(
            f"borders(): there is no line {name!r}. {nearest(name, known)}"
        )


def as_border(words: Mapping[str, Any], old: Border | None = None) -> Border:
    """``old`` with what ``linestyle=``, ``linewidth=`` and ``color=`` say."""
    if words.get("visible") is False:
        return OFF
    out = old or Border()
    style, width, color = (words.get(n) for n in ("linestyle", "linewidth", "color"))
    if style is not None:
        if style not in STYLES:
            raise InputError(
                f"borders(): linestyle={style!r} is not known. {nearest(style, STYLES)}"
            )
        out = replace(out, style=style)
    if width is not None:
        good = isinstance(width, int | float) and not isinstance(width, bool)
        if not good or not width > 0:
            raise InputError(
                "borders(): linewidth= is the width of the line in points, such as "
                "0.5. To take a line away, write visible=False."
            )
        out = replace(out, width=float(width))
    return out if color is None else replace(out, color=as_hex(color))


def changed(
    lines: Mapping[str, Border], where: Sequence[str], words: Mapping[str, Any]
) -> Mapping[str, Border]:
    """The lines of a table after ``borders()``. Without a place, all that it has."""
    names = [key for name in where for key in WHERE[name]] or list(lines)
    out = dict(lines)
    for name in names:
        # A grid has one kind of line everywhere.
        out[name] = as_border(words, None if "all" in where else lines.get(name))
    return {name: line for name, line in out.items() if line != OFF}
