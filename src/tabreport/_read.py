"""Read whatever ``Report()`` is given: a data frame, a figure, a table of a package."""

from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any, Protocol

from . import _figure
from ._conditions import nearest
from ._errors import InputError, TablesError, each
from ._frame import Frame, check_one, from_rows, is_frame
from ._great_tables import Styled, from_great_tables
from ._look import LookSteps
from ._table import USES, Source
from ._theme import Step
from ._words import CALLED, RIGHT, as_layout, check_name, names, one_of

if TYPE_CHECKING:
    from ._report import Report


class SupportsReport(Protocol):
    """An object of any package that says itself how it is printed.

    ``__tabreport__()`` returns a dictionary. Its keys are the arguments of ``Report``
    and the names of its steps, such as ``{"data": frame, "row_labels": "term",
    "title": ["Table 2"]}``. There are more: ``"numbers"`` behind the cells,
    ``"lines"`` that say which rows line up, such as the variable of each row,
    ``"section_cells"`` beside the names of sections, ``"labels"`` of columns,
    ``"own_steps"`` that the object needs by itself, ``"find_rows"``, a function that
    gives the numbers of the rows with a name, ``"empty_rows"``, the numbers of the
    rows that only hold the place of a page or a section without data,
    ``"row_values"``, the columns that say what a row stands for, ``"variables"``, for
    the column of the row labels or of a row group the variable of each row, for
    ``.row_labels("SEX")``, ``"header_over"``, the row group whose column
    ``.row_labels(header=)`` heads, ``"joined_rows"``, the numbers of the rows that only
    name what follows and print on the line of the next row, ``"row_n"``, the
    numbers of subjects that stand in rows, ``"wide_rows"``, the numbers of the rows
    without numbers, whose label may go over the columns beside it, and
    ``"empty_lines"``, ``{4: True, 7: False}``: does an empty line stand above this row?

    An object that can print its numbers with a comma says which mark they have now,
    ``"decimal_mark": "."``. Then a report with ``.formats(decimal_mark=",")`` calls
    ``__tabreport__(decimal_mark=",")``.

    In the same way ``"stat_labels"`` says how the names of its statistics print now:
    ``{"names": {}, "visible": True}``, the words of
    ``.stat_labels()``. For another look it is called with ``stat_labels=``, such a
    dictionary that also has ``"must"``, the names that have to exist.
    ``"own_decimals"`` has a
    dictionary for each row, ``{"placebo": ["mean"]}``: the statistics whose decimals
    a theme leaves as they are. An object that can follow the decimals of a theme says
    ``"theme_decimals": []``. It is called with ``theme_decimals=``, the words of each
    ``.precision()`` of the theme, ``[{"format": ".3f"}]``. ``"joined"`` prints several
    columns of the data as one, with a line for each: ``{"event": ["soc", "term"]}``.
    """

    def __tabreport__(self) -> Mapping[str, Any]: ...


@dataclass(frozen=True, slots=True)
class Several:
    """Reports one after another in one file."""

    reports: tuple[Report, ...]
    one: bool = False
    """Are they the pages of one object? Then a step after it is a step of each page."""
    names: tuple[str, ...] = ()
    """What a dictionary calls them, for the names of their files."""


@dataclass(frozen=True, slots=True)
class OnePage:
    """The parts of one page: rows from the top, with the parts of each row."""

    rows: tuple[tuple[Report, ...], ...]


Given = Source | Styled | _figure.Figure | Several | OnePage
Read = tuple[Given, tuple[Step, ...]]

TABLE = USES
PICTURE = ("width", "height", "align", "alt")
"""The arguments of ``Report()``."""
FRAME = (
    "numbers", "lines", "section_cells", "labels", "own_steps", "find_rows",
    "empty_rows", "row_values", "row_n", "decimal_mark", "empty_lines",
    "wide_rows", "stat_labels", "own_decimals",
    "theme_decimals", "joined", "variables", "header_over", "joined_rows",
)  # fmt: skip
"""What only an object of another package can say about its data frame."""


def read(given: Any, words: Mapping[str, Any]) -> Read:
    """What ``given`` holds, and the steps that it brings with it."""
    from ._report import Report

    said = {name: value for name, value in words.items() if value is not None}
    if isinstance(given, Report):
        return _with(given._given, said), given._steps
    if tells(given):
        return _told(given, said)
    return _with(_plain(given), said), ()


def tells(given: Any) -> bool:
    """Does it say itself how it is printed?"""
    # Of the type, because a pandas data frame can have a column of any name.
    return hasattr(type(given), "__tabreport__")


def _told(
    given: Any, said: Mapping[str, Any], words: Mapping[str, Any] | None = None
) -> Read:
    where = f"__tabreport__() of {type(given).__name__!r}"
    out = type(given).__tabreport__(given, **(words or {}))
    if not isinstance(out, Mapping):
        raise InputError(
            f'{where} must give a dictionary, such as {{"data": frame, "row_labels": '
            f'"term"}}, not {type(out).__name__!r}.'
        )
    if "layout" in said:
        raise InputError(
            "Report(): layout= is for a data frame. Write it where this table is made."
        )
    told = dict(out)
    data = told.pop("data", given)
    own = {k: told.pop(k) for k in (*TABLE, *PICTURE) if k in told}
    more = {k: told.pop(k) for k in FRAME if told.get(k) is not None}
    steps = told.pop("steps", ())
    # An object that says something about itself can still be the thing to draw.
    alone = data is given
    held, first = (_plain(data), ()) if alone else read(data, {})
    if isinstance(held, _figure.Figure):
        held = replace(held, source=given)
    if isinstance(held, Source) and "joined" in more:
        held = _joining(held, more["joined"], where)
    held = _with(held, {**own, **said})
    if isinstance(held, Several):
        held = replace(held, one=True)
    if isinstance(held, Source):
        if "numbers" in more:
            more["numbers"] = tuple(more["numbers"])
        if "lines" in more:
            more["lines"] = tuple(more["lines"])
        if "own_decimals" in more:
            more["own_decimals"] = tuple(more["own_decimals"])
        if "own_steps" in more:
            own_steps = (_checked(one, where) for one in more["own_steps"])
            more["own_steps"] = (*held.own_steps, *own_steps)
        if "decimal_mark" in more:
            more["mark"] = more.pop("decimal_mark")
            one_of(".", ",")(more["mark"], f"{where}: decimal_mark")
        if {"mark", "stat_labels", "theme_decimals"} & {*more}:
            more["ask"] = lambda words: _told(given, said, words)[0]
        held = replace(held, **{"told": True, "ask": None, **more})
        held.check()
    elif more:
        raise InputError(f"{where}: {next(iter(more))} are only for a data frame.")
    new = [_as_step(name, value, where) for name, value in told.items()]
    new += [_checked(one, where) for one in steps]
    if isinstance(held, Source):
        held = replace(held, steps=tuple(new))
    return held, (*first, *new)


def _joining(held: Source, joined: Any, where: str) -> Source:
    """With the new columns of ``"joined"``, which pages and sections can name."""
    frame, used = held.frame, set[str]()
    good = isinstance(joined, Mapping)
    for name, parts in joined.items() if good else ():
        good = good and isinstance(parts, list | tuple) and len(parts) > 1
        for one in parts if good else ():
            frame.check(one, f"{where}: joined")
        if not good or name in frame.names or used & {*parts}:
            good = False
            break
        used |= {*parts}
    if not good:
        raise InputError(
            f"{where}: joined has a new name for two or more columns of the data, "
            'such as {"event": ["soc", "term"]}, and each column once, not '
            f"{joined!r}."
        )
    return replace(held, frame=frame.joining(joined))


_LINES = ("title", "add_footnote", "borders")
_FIRST = {
    "column_headers": "headers",
    "blank_lines": "after",
    "replace_text": "changes",
    "no_data": "text",
    "theme": "theme",
    "precision": "format",
}
"""The word that a plain value of a step stands for."""


def _as_step(name: str, value: Any, where: str) -> Step:
    """A key of ``__tabreport__()`` that is the name of a step."""
    if not hasattr(LookSteps, name) or name.startswith("_"):
        known = [one for one in dir(LookSteps) if one[0] != "_"]
        raise InputError(
            f"{where} has the key {name!r}, which is no argument and no step of "
            f"Report. {nearest(name, [*TABLE, *PICTURE, *FRAME, *known])}"
        )
    if name in _LINES:
        many = isinstance(value, list | tuple)
        return _checked((name, tuple(value) if many else (value,), {}), where)
    if name in ("column_headers", "replace_text") or not isinstance(value, Mapping):
        return _checked((name, (), {_FIRST.get(name, name): value}), where)
    return _checked((name, (), dict(value)), where)


class _Checker(LookSteps):
    """Runs a step only for its checks."""

    __slots__ = ("made",)

    def _add_look(
        self, name: str, args: tuple[Any, ...], words: dict[str, Any]
    ) -> _Checker:
        self.made = Step(name, args, words)
        return self


def _checked(one: Any, where: str) -> Step:
    good = isinstance(one, list | tuple) and len(one) == 3
    if not (good and isinstance(one[1], list | tuple) and isinstance(one[2], Mapping)):
        raise InputError(
            f"{where}: a step is its name, a list of texts and a dictionary of words, "
            f'such as ("title", ["Table 1"], {{}}), not {one!r}.'
        )
    name, args, words = one
    if name not in RIGHT or name in ("font", "save"):  # Those belong to others.
        known = [step for step in RIGHT if step not in ("font", "save")]
        called = CALLED.get(name)
        hint = f"The word here is {called}." if called else nearest(name, known)
        raise InputError(f"{where}: there is no step {name!r}. {hint}")
    try:
        checker = _Checker()
        getattr(checker, name)(*args, **words)
    except InputError as error:
        raise InputError(f"{where}: {error}") from error
    return checker.made


# ---- things that say nothing about themselves -------------------------------


def _plain(given: Any) -> Given:
    from ._report import Report

    if type(given).__module__.split(".")[0] == "great_tables":
        return from_great_tables(given)
    if isinstance(given, Mapping):
        return _with_names(given)
    if isinstance(given, list | tuple):
        if not given:
            raise InputError("Report(): the list is empty.")
        if all(isinstance(one, Mapping) for one in given):
            return Source(Frame(from_rows(given)))
        return Several(tuple(Report(one) for one in given))
    if isinstance(given, str) and given.lstrip().startswith("<"):
        raise InputError(
            "Report(): this text looks like HTML. If it is a table, write "
            "tr.html(text)."
        )
    check_one(given)
    if isinstance(given, str) and "\0" in given:
        raise InputError("Report(): the name of a file cannot hold a null character.")
    # A plot of plotnine can be asked for its data too, so plots come first.
    if _figure.is_plot(given) or not is_frame(given):
        return _figure.Figure(_figure.as_plot(given))
    return Source(Frame(given))


def _names_picture(text: str) -> bool:
    """Is it the name of a file, and not the text of a cell?"""
    return text.lower().endswith((".png", ".jpg", ".jpeg")) or os.path.exists(text)


def _with_names(given: Mapping[str, Any]) -> Several:
    """A dictionary of reports. Each name can stand in the name of a file."""
    from ._report import Report

    if not given:
        raise InputError("Report(): the dictionary is empty.")
    for one in given.values():
        many = isinstance(one, list | tuple) and one
        first = one[0] if many else one
        cell = many and isinstance(first, str) and not _names_picture(first)
        if cell or first is None or isinstance(first, int | float):
            raise InputError(
                "Report(): this dictionary holds columns. Make a data frame of it "
                "first: pandas.DataFrame(data)."
            )
    seen: dict[str, str] = {}
    for name in given:
        if not isinstance(name, str):
            raise InputError(
                f"Report(): {name!r} is not a name. Write text, such as "
                '{"t_14_1_1": table}.'
            )
        check_name(name, "Report()")
        if name.lower() in seen:
            raise InputError(
                f"Report(): {seen[name.lower()]!r} and {name!r} would be the same "
                "file. Write another name for one of them."
            )
        seen[name.lower()] = name
    made, failed = each(given, Report)
    if failed:
        raise TablesError(failed | each(made, Report._ready)[1], given)
    return Several(tuple(made.values()), names=tuple(made))


def _with(held: Given, said: Mapping[str, Any]) -> Given:
    """With the arguments of ``Report()``, if this kind of thing has them."""
    if not said:
        return held
    if isinstance(held, Source):
        if wrong := [name for name in said if name in PICTURE]:
            table = wrong[0] in ("width", "align")
            more = f" For a table write .page({wrong[0]}=...)." if table else ""
            raise InputError(f"Report(): {wrong[0]}= is for a picture.{more}")
        new = dict(said)
        for name in ("row_groups", "pages", "columns"):
            if name in said:  # An empty list means none.
                one = said[name]
                new[name] = () if one in ([], ()) else names(one, f"Report(): {name}=")
        if "layout" in said:
            as_layout(said["layout"], "Report(): layout=")
        held = replace(held, **new)
        if held.layout != "compact" and not held.row_groups:
            raise InputError(
                "Report(): layout= says where the names of the row groups stand, and "
                'this report has none. Name their column too: row_groups="VISIT".'
            )
        held.check()
        return held
    if isinstance(held, _figure.Figure):
        if wrong := [name for name in said if name in TABLE]:
            raise InputError(
                f"Report(): {wrong[0]}= is for a data frame, and this is a picture."
            )
        return _figure.sized(held, said)
    what = "a great_tables table" if isinstance(held, Styled) else "a list of reports"
    word = next(iter(said))
    kind = "picture" if word in PICTURE else "data frame"
    raise InputError(f"Report(): {word}= is for a {kind}, and this is {what}.")


def rows_of_page(parts: Sequence[Any]) -> tuple[tuple[Any, ...], ...]:
    """The parts of ``one_page()``. A list inside the list stands side by side."""

    def is_list(one: Any) -> bool:
        many = isinstance(one, list | tuple) and not tells(one)
        return many and not (one and all(isinstance(x, Mapping) for x in one))

    if not is_list(parts):
        return ()
    return tuple(tuple(one) if is_list(one) else (one,) for one in parts)
