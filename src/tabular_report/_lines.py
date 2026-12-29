"""Lines of a table: ``"1pt double navy"`` and the sets such as ``"grid"``."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from ._colors import as_hex
from ._errors import InputError
from ._model import GREY, Border

OFF = Border(width=0.0)
"""A line that a style takes away."""

STYLES = ("solid", "dashed", "dotted", "double", "dashdot")
NAMES = (
    "top",
    "header",
    "bottom",
    "spanner",
    "rows",
    "footnote",
    "left",
    "right",
    "columns",
)
_INK = Border()
DEFAULT: Mapping[str, Border] = {
    "top": _INK,
    "header": _INK,
    "bottom": _INK,
    "spanner": Border(color=GREY),
}
SETS: Mapping[str, Mapping[str, Border]] = {
    "default": DEFAULT,
    # The notes stand at the margin, so a line above them would touch no other line.
    "grid": {name: _INK for name in NAMES if name != "footnote"},
    "frame": dict.fromkeys(("top", "bottom", "left", "right"), _INK),
    "none": {},
}


def as_border(value: object, where: str) -> Border:
    """``"1pt double navy"`` as a border. What is left out stays as usual."""
    if value is None or value == "none":
        return OFF
    said: dict[str, Any] = {}
    key: str
    found: object
    for word in value.split() if isinstance(value, str) else ():
        if re.fullmatch(r"\d+(\.\d+)?pt", word):
            key, found = "width", float(word[:-2])
        elif word in STYLES:
            key, found = "style", word
        else:
            try:
                key, found = "color", as_hex(word)
            except InputError:
                raise InputError(
                    f"{where}= does not know {word!r}. A line has up to three words: "
                    f"how thick, such as '1pt', what kind ({', '.join(STYLES)}), and a "
                    f"colour, such as 'navy' or '#1F4E79'."
                ) from None
        if key in said:
            raise InputError(f"{where}= has two of the same kind in {value!r}.")
        said[key] = found
    if not said:
        raise InputError(
            f"{where}= is text such as '1pt solid navy', or None for no line, "
            f"not {value!r}."
        )
    return Border(**said) if said.get("width") != 0 else OFF


def as_lines(value: object, old: Mapping[str, Border]) -> Mapping[str, Border]:
    """A set by its name, or ``old`` with the lines that a dictionary names."""
    if value is None:
        return SETS["none"]
    if isinstance(value, str) and value in SETS:
        return SETS[value]
    if not isinstance(value, Mapping):
        raise InputError(
            f"page(): lines= is one of {tuple(SETS)}, or a dictionary such as "
            f"{{'top': '1pt solid black'}}, not {value!r}."
        )
    out = dict(old)
    for name, line in value.items():
        if name not in NAMES:
            raise InputError(f"page(): lines= has no {name!r}. Known are {NAMES}.")
        out[name] = as_border(line, f"page(): lines[{name!r}]")
    return without_off(out)


def without_off(lines: Mapping[str, Border]) -> Mapping[str, Border]:
    return {name: line for name, line in lines.items() if line != OFF}
