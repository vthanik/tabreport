"""Results of other packages, which say themselves how they are printed."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any, Protocol

from ._errors import InputError


class SupportsReport(Protocol):
    """A result of another package that says itself how it is printed."""

    def __tabreport__(self) -> Any: ...


class Drawing(Protocol):
    """A plot of another package that draws itself in the size that the page has.

    Its letters keep their size, so it is not made smaller as a picture is.
    """

    def fit(self, width: float, height: float) -> tuple[float, float]:
        """The size it takes in a room of this size. All in inches."""

    def least(self, width: float | None = None) -> tuple[float, float]:
        """The smallest size with room for all its texts, at any width or at one."""

    def draw(self, width: float, height: float) -> Any:
        """A matplotlib figure of exactly this size."""


def _is_texts(value: Any) -> bool:
    return isinstance(value, list | tuple) and all(isinstance(v, str) for v in value)


_TEXTS = (_is_texts, "a list of texts")
_KINDS: dict[str, tuple[Callable[[Any], bool], str]] = {
    "titles": _TEXTS,
    "footnotes": _TEXTS,
    "last_footnotes": _TEXTS,
    "keep_together": (lambda value: isinstance(value, bool), "True or False"),
    "repeat_groups": (
        lambda value: isinstance(value, bool | str),
        "True, False or text",
    ),
    "columns": (lambda value: isinstance(value, Mapping), "a dictionary"),
    "alt": (lambda value: isinstance(value, str), "text"),
}
TABLE = (
    "titles",
    "footnotes",
    "last_footnotes",
    "keep_together",
    "repeat_groups",
    "columns",
)
FIGURE = ("titles", "footnotes", "last_footnotes", "alt")
"""What a result can say about itself."""


def tells(given: Any) -> bool:
    """Does it say itself how it is printed?"""
    return hasattr(type(given), "__tabreport__")


def unpacked(given: Any, known: tuple[str, ...]) -> tuple[Any, dict[str, Any]]:
    """What ``given`` holds, and its settings. Most things hold only themselves."""
    # Of the type, because a pandas data frame can have a column of any name.
    tell = getattr(type(given), "__tabreport__", None)
    if tell is None:
        return given, {}
    out = tell(given)
    # A tuple can also hold several plots.
    if not (isinstance(out, tuple) and len(out) == 2 and isinstance(out[1], Mapping)):
        return out, {}
    held, said = out
    where = f"__tabreport__() of {type(given).__name__!r}"
    for name, value in said.items():
        if name == "alt" and known is TABLE:  # only a figure has one
            raise InputError(
                f"This {type(given).__name__!r} is a figure. Use tr.figure() to put it "
                "on a page."
            )
        if name not in known:
            raise InputError(f"{where} has a setting {name!r}. Known are {known}.")
        good, kind = _KINDS[name]
        if not good(value):
            raise InputError(f"{where}: {name} must be {kind}.")
    return held, dict(said)
