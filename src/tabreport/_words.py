"""Check the words of a step at once, before anything is known about the data."""

from __future__ import annotations

import functools
import inspect
import re
from collections.abc import Callable, Mapping, Sequence
from typing import Any, Literal, TypeVar, cast

from . import _dates
from ._colors import as_hex
from ._conditions import WORDS, check_when, nearest
from ._errors import InputError
from ._lines import SIDES as CELL_LINES
from ._lines import STYLES, WHERE

F = TypeVar("F", bound=Callable[..., Any])
Layout = Literal["compact", "tabular"]

RIGHT = {
    "title": '.title("Table 1", "Adverse events")',
    "add_footnote": '.add_footnote("Safety population.")',
    "page_header": '.page_header(left="Protocol ABC", right="Page {page} of {pages}")',
    "page_footer": '.page_footer(left="{program}", right="{datetime}")',
    "column_headers": '.column_headers({"placebo": "Placebo"}, n=safety)',
    "row_labels": '.row_labels(header="Characteristic")',
    "row_groups": ".row_groups(bold=True)",
    "stat_labels": ".stat_labels(visible=False)",
    "cells": '.cells(rows="Rash", bold=True)',
    "borders": '.borders("below column headers", linewidth=1)',
    "blank_lines": '.blank_lines(after="VISIT")',
    "replace_text": '.replace_text({"(continued)": "(cont.)"})',
    "formats": '.formats(decimal_mark=",")',
    "no_data": '.no_data("No subject had an event.")',
    "precision": '.precision(".1f", columns="mean")',
    "theme": '.theme("journal")',
    "page": '.page(orientation="portrait", fontsize=8)',
    "page_breaks": ".page_breaks(keep_together=True)",
    "font": '.font("Arial", fontsize=8)',
    "save": '.save("table.docx")',
}
"""One right line for each step, for the errors."""
ABOVE_ROWS = (
    "the text above the row labels is their header: "
    '.row_labels(header="Preferred term")'
)
_TABULAR = 'write layout="tabular" where the table is made'
"""Where the names of the row groups stand is no look."""
CALLED = {
    "column_labels": ".column_headers()",
    "column_headings": ".column_headers()",
    "headings": ".column_headers()",
    "cols_label": ".column_headers()",
    "section_headings": ".row_groups()",
    "row_group_labels": ".row_groups()",
    "row_headings": ".row_labels()",
    "stub": ".row_labels()",
    "stubhead": '.row_labels(header="Preferred term")',
    "tab_stubhead": '.row_labels(header="Preferred term")',
    "tab_header": ".title()",
    "tab_source_note": ".add_footnote()",
    "tab_footnote": ".add_footnote()",
}
"""Steps that have another name here: older ones, and those of ``great_tables``."""
_THEME = 'the font belongs to the theme: .theme(tr.Theme().font("Arial"))'
MEANT = {
    "font_size": "write fontsize=8",
    "size": "write fontsize=8",
    "font": _THEME,
    "font_family": _THEME,
    "fontfamily": _THEME,
    "fontweight": "write bold=True",
    "weight": "write bold=True",
    "fontstyle": "write italic=True",
    "colour": "write color=",
    "fill": "write background=",
    "bg": "write background=",
    "hide": "write visible=False",
    "lw": "write linewidth=",
    "ls": "write linestyle=",
    "font_name": _THEME,
    "titles": 'write .title("Table 1", "Adverse events")',
    "footnotes": 'write .add_footnote("Safety population.")',
    "spanners": 'write .column_headers({"Drug": {"drug_mild": "Mild"}})',
    "groups": "write row_groups=",
    "group_by": "write row_groups=",
    "split_by": "write pages=",
    "page_by": "write pages=",
    "by": "write pages=",
    "indent_by": 'write tr.Report(data, indent="level")',
    "rowname_col": "write row_labels=",
    "groupname_col": "write row_groups=",
    "dpi": 'write .save("figure.png", dpi=600)',
    "missing": 'write .cells(when="missing", text="NE")',
    "format": 'write .precision(".1f", columns=)',
    "spanner": "a header over several columns is a name in columns=",
    "heading": ABOVE_ROWS,
    "row_labels.label": ABOVE_ROWS,
    "column_headers.row_labels": ABOVE_ROWS,
    "column_headers.labels": "write headers=",
    "headings": "write headers=",
    "column_headings": "the word here is column_headers=",
    "place": _TABULAR,
    "own_column": _TABULAR,
    "part": "each part of a table has a step of its own, such as .title(bold=False)",
}
"""Words that people know from elsewhere."""


WRONG = {
    "footnote": "add_footnote",
    "footnotes": "add_footnote",
    "add_note": "add_footnote",
    "note": "add_footnote",
    "add_footnotes": "add_footnote",
    "header": "column_headers",
    "columns": "column_headers",
    "cols": "column_headers",
    "labels": "column_headers",
    "show_n": "column_headers",
    "add_n": "column_headers",
    "titles": "title",
    "add_title": "title",
    "caption": "title",
    "style": "cells",
    "format": "precision",
    "digits": "precision",
    "fmt": "precision",
    "border": "borders",
    "lines": "borders",
    "footer": "page_footer",
    "empty": "no_data",
    "nodata": "no_data",
    "to_docx": "save",
    "write": "save",
    "export": "save",
}
"""Steps as people write them who know another package, and ours."""
_OVER = (
    "a header over several columns is a dictionary in the dictionary: "
    '.column_headers({"Drug": {"drug_mild": "Mild"}})'
)
SAID = {
    "spanner": _OVER,
    "spanners": _OVER,
    "add_spanner": _OVER,
    "tab_spanner": _OVER,
    "split_by": 'say it where the report is made: tr.Report(data, pages="SEX")',
    "page_by": 'say it where the report is made: tr.Report(data, pages="SEX")',
    "pages": 'say it where the report is made: tr.Report(data, pages="SEX")',
    "groups": 'say it where the report is made: tr.Report(data, row_groups="VISIT")',
    "group_by": 'say it where the report is made: tr.Report(data, row_groups="VISIT")',
    "sections": 'say it where the report is made: tr.Report(data, row_groups="VISIT")',
    "level_labels": 'say it where the table is made: layout="tabular"',
    "section": "the label of a page comes by itself from pages=",
    "font": 'write .theme(tr.Theme().font("Arial"))',
    "to_great_tables": "write .to_gt()",
    "gt": "write .to_gt()",
    "add_p": "a report calculates nothing: make the p-values before",
    "add_comparison": "a report calculates nothing: compare the groups before",
    "add_overall": "a report calculates nothing: make this column before",
}


class WrongStepError(InputError, AttributeError):
    """There is no step with this name."""


def wrong_step(name: str, known: Sequence[str]) -> WrongStepError:
    """The error for a step that does not exist. It shows the right line."""
    if name in CALLED:
        return WrongStepError(
            f"There is no step .{name}(): the word here is {CALLED[name]}."
        )
    if name in SAID:
        return WrongStepError(f"There is no step .{name}(): {SAID[name]}.")
    if name in WRONG:
        return WrongStepError(
            f"There is no step .{name}(). Write {RIGHT[WRONG[name]]}."
        )
    return WrongStepError(f"There is no step .{name}(). {nearest(name, known)}")


_OF_MODULE = {
    "save": 'tr.Report([first, second]).save("all.pdf")',
    "figure": "tr.Report(plot)",
    "journal": 'tr.Report(data).theme("journal")',
}


def wrong_name(name: str, known: Sequence[str]) -> WrongStepError:
    """The error for a name that the package does not have."""
    if name in _OF_MODULE:
        return WrongStepError(f"There is no tr.{name}. Write {_OF_MODULE[name]}.")
    return WrongStepError(f"There is no tr.{name}. {nearest(name, known)}")


def known_word(step: str, word: str, words: Sequence[str]) -> InputError:
    """The error for a word that the step does not have."""
    hint = MEANT.get(f"{step}.{word}") or MEANT.get(word)
    if hint is None or (hint.startswith("write ") and hint[6:].split("=")[0] == word):
        return InputError(f"{step}(): there is no {word}=. {nearest(word, words)}")
    return InputError(f"{step}(): there is no {word}=, {hint}.")


def _all_known(name: str, said: Mapping[str, Any], words: Sequence[str]) -> None:
    for word in said:
        if word not in words:
            raise known_word(name, word, words)


def only_known(name: str) -> Callable[[F], F]:
    """Stop at a word that the function does not have, and say which one is meant."""

    def wrap(function: F) -> F:
        words = [w for w in inspect.signature(function).parameters if w != "self"]

        @functools.wraps(function)
        def call(*args: Any, **said: Any) -> Any:
            _all_known(name, said, words)
            return function(*args, **said)

        return cast(F, call)

    return wrap


def step(function: F) -> F:
    """Check the words of a step by their names, and write the step down.

    The body of the function holds only the checks that no other step has.
    """
    name = function.__name__
    named = list(inspect.signature(function).parameters.values())[1:]
    many = any(one.kind is one.VAR_POSITIONAL for one in named)
    places = [one.name for one in named if one.kind is one.POSITIONAL_OR_KEYWORD]
    words = [
        one.name
        for one in named
        if one.kind in (one.POSITIONAL_OR_KEYWORD, one.KEYWORD_ONLY)
    ]
    # precision() takes the name of any statistic.
    free = any(one.kind is one.VAR_KEYWORD for one in named)

    @functools.wraps(function)
    def call(self: Any, *args: Any, **said: Any) -> Any:
        if not free:
            _all_known(name, said, words)
        if not many:
            if len(args) > len(places):
                raise InputError(
                    f"{name}(): write the name of the parameter in front of the "
                    f"value, such as {RIGHT[name]}."
                )
            said, args = {**dict(zip(places, args, strict=False)), **said}, ()
        said = {
            word: in_small(copied(value), FEW.get(f"{name}.{word}", FEW.get(word, ())))
            for word, value in said.items()
            if value is not None
        }
        args = tuple(in_small(copied(one), FEW.get(name, ())) for one in args)
        if not args and not said:
            raise InputError(
                f"{name}() says nothing. Write, for example, {RIGHT[name]}."
            )
        for word, value in said.items():
            if check := CHECKS.get(f"{name}.{word}") or CHECKS.get(word):
                check(value, f"{name}(): {word}=")
        function(self, *args, **said)
        return self._add_look(name, args, said)

    return cast(F, call)


def copied(value: Any) -> Any:
    """Lists and dictionaries as they are now. A later change does no harm."""
    if type(value) is dict:
        return {key: copied(one) for key, one in value.items()}
    return [copied(one) for one in value] if type(value) is list else value


_NOT_IN_A_NAME = re.compile(r'[\\/:*?"<>|\x00-\x1f]+|[. ]+$')
_DEVICE = re.compile(r"^(con|prn|aux|nul|com\d|lpt\d)(?=\.|$)", re.IGNORECASE)


def check_name(name: str, where: str) -> None:
    """Stop at the name of a file that Windows refuses, such as ``CON.pdf``."""
    good = _DEVICE.sub(r"\1_1", _NOT_IN_A_NAME.sub("_", name)) or "t_1"
    if good != name:
        raise InputError(
            f"{where}: {name!r} cannot be the name of a file on Windows. Write another "
            f"name, such as {good!r}."
        )


SIDES = ("left", "center", "right")
BASES = ("clinical", "journal", "fda")
FEW: Mapping[str, Sequence[str]] = {
    "align": SIDES,
    "cells.align": (*SIDES, "decimal"),
    "valign": ("top", "middle", "bottom"),
    "size": ("letter", "a4"),
    "orientation": ("landscape", "portrait"),
    "linestyle": STYLES,
    "borders": (*WHERE, *CELL_LINES),
    "theme": BASES,
    "when": WORDS,
    "decimal_mark": (".", ","),
}
"""What can be written where only a few words are allowed."""


def in_small(value: Any, allowed: Sequence[str]) -> Any:
    """``"A4"`` as ``"a4"``, if that is allowed. Capitals do not count."""
    if allowed and type(value) is dict:
        return {key: in_small(one, allowed) for key, one in value.items()}
    small = value.strip().lower() if isinstance(value, str) else None
    return small if small in allowed else value


# ---- one check for each word ------------------------------------------------


def one_of(*allowed: str) -> Callable[[Any, str], None]:
    def check(value: Any, where: str) -> None:
        if value not in allowed:
            raise InputError(
                f"{where} must be one of {', '.join(map(repr, allowed))}, "
                f"not {value!r}."
            )

    return check


def yes_or_no(value: Any, where: str) -> None:
    if not isinstance(value, bool):
        raise InputError(f"{where} must be True or False, not {value!r}.")


def is_number(value: Any) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def above_zero(value: Any, where: str) -> None:
    if not is_number(value) or not 0 < value < float("inf"):
        raise InputError(f"{where} must be a number above 0, not {value!r}.")


def _colour(value: Any, where: str) -> None:
    try:
        as_hex(value)
    except InputError as error:
        raise InputError(f"{where} {error}") from None


def text(value: Any, where: str) -> None:
    if not isinstance(value, str):
        raise InputError(f"{where} takes text, not {value!r}.")


def _headers(value: Any, where: str) -> None:
    """One text, or a list with one for each column."""
    many = isinstance(value, list | tuple) and value
    for one in value if many else (value,):
        text(one, where)


_WIDTH = re.compile(r"\s*(\d+(?:\.\d+)?|\.\d+)\s*(%|mm|cm|in|pt)\s*")
_INCHES = {"in": 1.0, "mm": 1 / 25.4, "cm": 1 / 2.54, "pt": 1 / 72}


def as_width(value: Any, where: str = "width=") -> float | str:
    """Inches, or a share of the page such as ``"40%"``."""
    if is_number(value) and 0 < value < float("inf"):
        return float(value)
    found = _WIDTH.fullmatch(value) if isinstance(value, str) else None
    if not found or not float(found[1]):
        raise InputError(
            f"{where} is a number of inches, or text such as '89mm', '3.5in' or "
            f"'100%', not {value!r}."
        )
    size = float(found[1])
    if found[2] == "%" and size > 100:
        raise InputError(f"{where}{value!r} is more than the whole width, '100%'.")
    return f"{size:g}%" if found[2] == "%" else size * _INCHES[found[2]]


def _widths(value: Any, where: str) -> None:
    """One width, or one for each column that the dictionary names."""
    if not isinstance(value, Mapping):
        as_width(value, where)
        return
    if not value:
        raise InputError(f"{where} is empty. Write {{'drug': '20%'}}.")
    for name in names(list(value), where):
        as_width(value[name], f"{where} of {name!r}")


def names(value: Any, where: str) -> tuple[str, ...]:
    """One name, or a list of names."""
    many = (value,) if isinstance(value, str) else value
    if not isinstance(many, list | tuple) or not many:
        raise InputError(f"{where} takes a name or a list of names, not {value!r}.")
    for one in many:
        if not isinstance(one, str):
            raise InputError(f"{where} takes names in quotes, not {one!r}.")
    return tuple(many)


def _rows(value: Any, where: str) -> None:
    if isinstance(value, Mapping):
        if not value:
            raise InputError(f'{where} is empty. Write {{"SEX": "F"}}.')
        names(list(value), where)
        return
    if callable(value) or not isinstance(value, str | list | tuple):
        raise InputError(
            f'{where} takes the printed text of a row, such as "Rash", or a '
            f'dictionary, such as {{"SEX": "F"}}, not {type(value).__name__!r}.'
        )
    names(value, where)


def _when(value: Any, where: str) -> None:
    check_when(value, where.partition(":")[0])


def _together(value: Any, where: str) -> None:
    if not isinstance(value, bool):
        names(value, where)


def _names_or_none(value: Any, where: str) -> None:
    if value not in ([], ()):
        names(value, where)


def _left(value: Any, where: str) -> None:
    """The variable of some texts at the left, or one of these texts."""
    if isinstance(value, Mapping):
        raise InputError(
            f"{where.partition(':')[0]}: a new text has a step of its own: "
            '.replace_text({"F": "Women"}).'
        )
    names(value, where)


def as_layout(value: Any, where: str) -> None:
    """``"compact"``, ``"tabular"``, or one of them for some row groups."""
    each = value if isinstance(value, Mapping) else {"": value}
    if not each:
        raise InputError(f'{where} is empty. Write {{"VISIT": "tabular"}}.')
    for name, one in each.items():
        of = f"{where} of {name!r}" if value is each else where
        one_of("compact", "tabular")(one, of)


def _groups(value: Any, where: str) -> None:
    good = isinstance(value, list | tuple) and all(
        isinstance(one, list | tuple) and one for one in value
    )
    if not good or not value:
        raise InputError(
            f"{where} takes a list of columns for each page: "
            f'[["placebo", "low"], ["high", "total"]], not {value!r}.'
        )
    for one in value:
        names(one, where)


def as_margins(value: Any, where: str) -> tuple[float, float, float, float]:
    """One number of inches for all sides, or top, right, bottom and left."""
    four = (value,) * 4 if is_number(value) else value
    good = isinstance(four, list | tuple) and len(four) == 4
    if not good or not all(is_number(one) and one >= 0 for one in four):
        raise InputError(
            f"{where} is one number of inches, or four: top, right, bottom, left."
        )
    top, right, bottom, left = map(float, four)
    return top, right, bottom, left


def _n_text(value: Any, where: str) -> None:
    text(value, where)
    rest = value.replace("{{", "").replace("}}", "").replace("{n}", "")
    if "{n}" not in value or "{" in rest or "}" in rest:
        raise InputError(f'{where} needs {{n}}, and no other bracket: "(N={{n}})".')


CHECKS: Mapping[str, Callable[[Any, str], object]] = {
    **dict.fromkeys(("bold", "italic", "underline", "visible", "wrap"), yes_or_no),
    "color": _colour,
    "background": _colour,
    "fontsize": above_zero,
    **{
        word: one_of(*FEW[word])
        for word in (
            "align",
            "cells.align",
            "valign",
            "size",
            "orientation",
            "decimal_mark",
        )
    },
    "dates": _dates.check,
    "width": as_width,
    "cells.width": _widths,
    "columns": names,
    "after": names,
    "rows": _rows,
    "when": _when,
    "n_text": _n_text,
    "row_groups.n": yes_or_no,
    "row_groups.names": _left,
    "row_groups.repeat": yes_or_no,
    "row_labels.names": _left,
    "row_labels.header": _headers,
    "no_data.text": text,
    "no_data.valign": one_of("top", "middle"),
    "no_data.column_headers": yes_or_no,
    "margins": as_margins,
    "keep_together": _together,
    "column_groups": _groups,
    "repeat_columns": _names_or_none,
}
