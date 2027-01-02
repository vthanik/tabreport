"""The look of a whole table: ``"clinical"``, ``"journal"``, ``"fda"``, or your own."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from difflib import get_close_matches
from typing import TYPE_CHECKING, Any, Literal, NamedTuple

from ._bands import program
from ._conditions import WORDS
from ._errors import InputError
from ._look import Steps
from ._measure import generic, named
from ._text import line
from ._words import BASES, in_small, step, text

if TYPE_CHECKING:
    from typing import Self


class Step(NamedTuple):
    """One step, as it was written down."""

    name: str
    args: tuple[Any, ...]
    words: dict[str, Any]


class Theme(Steps):
    """Create a look that many tables can use.

    A theme has the steps of a report that say how something looks. What belongs to
    one table, such as the lines of a title or the rows of ``cells()``, has no place in
    it.

    Args:
        base: The theme to start from: ``"clinical"``, ``"journal"`` or ``"fda"``.

    Raises:
        ReportError: If there is no theme with this name.

    Examples:
        >>> import pandas as pd
        >>> import tabreport as tr
        >>> age = pd.DataFrame({"stat": ["n", "Mean"], "drug": ["90", "63.3"]})
        >>> ours = (
        ...     tr.Theme()
        ...     .font("Arial", fontsize=8)
        ...     .title(align="left")
        ...     .page_header(right="Page {page} of {pages}")
        ... )
        >>> report = tr.Report(age, row_labels="stat").theme(ours)
        >>> report.save("table-1.docx")
        ──────────
              drug
        ──────────
        n     90
        Mean  63.3
        ──────────
    """

    __slots__ = ("base", "of_study", "steps")

    def __init__(
        self, base: Literal["clinical", "journal", "fda"] = "clinical"
    ) -> None:
        base = in_small(base, BASES)
        if base not in BASES:
            raise InputError(f"Theme(): there is no theme {base!r}. Use {_KNOWN}.")
        self.base = base
        self.steps: tuple[Step, ...] = ()
        self.of_study = False

    def _add_look(
        self, name: str, args: tuple[Any, ...], words: dict[str, Any]
    ) -> Self:
        for what, message in _NOT_HERE:
            if what(name, args, words):
                raise InputError(f"Theme(): {message}")
        if name == "add_footnote":
            for one in args:
                if isinstance(one, str):
                    line(one, "Theme(): a footnote", program())
        new = object.__new__(type(self))
        new.base, new.of_study = self.base, self.of_study
        new.steps = (*self.steps, Step(name, args, words))
        return new

    @step
    def font(self, name: str | None = None, *, fontsize: float | None = None) -> Self:
        """Set the font of all text.

        Args:
            name: A font of this computer, by the name that it has in Word. A PDF file
                holds the font, and a Word file only names it.
            fontsize: Size of the text in points.

        Returns:
            A new theme with this font.

        Raises:
            ReportError: If this computer does not have the font.

        Examples:
            >>> import pandas as pd
            >>> import tabreport as tr
            >>> age = pd.DataFrame({"stat": ["n", "Mean"], "drug": ["90", "63.3"]})
            >>> ours = tr.Theme("journal").font("Arial", fontsize=8)
            >>> tr.Report(age, row_labels="stat").theme(ours).save("table-1.pdf")
            ──────────
                  drug
            ──────────
            n     90
            Mean  63.3
            ──────────
        """
        if name is not None:
            text(name, "font():")
            check_font(name)
        return self

    def __repr__(self) -> str:
        steps = "".join(f"\n    .{one.name}(...)" for one in self.steps)
        return f"Theme({self.base!r}){steps}"


_KNOWN = '"clinical", "journal", "fda" or your own tr.Theme()'
Rule = Callable[[str, tuple[Any, ...], dict[str, Any]], bool]
_NOT_HERE: tuple[tuple[Rule, str], ...] = (
    (
        lambda name, args, words: name == "title" and bool(args),
        "the lines of a title belong to one table: tr.Report(data).title(...).",
    ),

    (
        lambda name, args, words: "headers" in words or "header" in words,
        "headers belong to one table: tr.Report(data).column_headers(...).",
    ),
    (
        lambda name, args, words: name == "column_headers"
        and words.get("n", False) is not False,
        "the number of subjects belongs to one table: .column_headers(n=...).",
    ),
    (
        lambda name, args, words: (name != "no_data"
        and any(
            word in words
            for word in (
                "rows", "columns", "after",
                "column_groups", "repeat_columns",
            )
        ))
        or isinstance(words.get("width"), Mapping)
        or (name in ("row_labels", "row_groups") and "names" in words)
        or (name == "page_breaks" and not isinstance(words["keep_together"], bool)),
        "rows and columns belong to one table. Write this step on the report.",
    ),
    (
        lambda name, args, words: name == "cells"
        and not isinstance(words.get("when", {}), Mapping)
        and words["when"] not in WORDS,
        'a table can have several numbers in a cell. Name the one: '
        'cells(when={"percent": ">=20"}).',
    ),
)  # fmt: skip


def check_font(name: str) -> None:
    """Stop at a font that this computer does not have."""
    from ._formats.pdf_fonts import installed

    if generic(name) or installed(named(name)):
        return
    raise InputError(
        f"font(): this computer has no font {name!r}. Write the name that Word shows, "
        "or use 'Courier New', 'Arial' or 'Times New Roman', which always work."
    )


def check_theme(theme: Any) -> None:
    if isinstance(theme, Theme) or theme in BASES:
        return
    meant = get_close_matches(str(theme).lower(), BASES, 1)
    hint = f"Did you mean {meant[0]!r}? " if meant else ""
    raise InputError(f"theme(): {theme!r} is not a theme. {hint}Use {_KNOWN}.")


def for_study(theme: Theme | str) -> Theme:
    """The theme of a whole study. A theme of one table lies on top of it."""
    check_theme(theme)
    own = Theme(theme) if isinstance(theme, str) else theme  # type: ignore[arg-type]
    new = object.__new__(Theme)
    new.base, new.steps, new.of_study = own.base, own.steps, True
    return new
