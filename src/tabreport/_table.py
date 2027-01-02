"""Work the steps of a table out on its data frame."""

from __future__ import annotations

import re
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import partial
from itertools import accumulate, pairwise, product
from typing import Any

from . import _counts, _dates, _names_stay, _row_counts
from ._build import (
    EVERY,
    FIXED,
    SAID_STATS,
    Around,
    decimal_mark,
    finish,
    in_order,
    journal,
    look_of,
    stat_labels,
    theme_decimals,
    theme_of,
)
from ._conditions import (
    USUAL,
    Mask,
    Stats,
    cell_hits,
    is_missing,
    misspelled,
    nearest,
    picked,
    rows_of,
)
from ._errors import InputError, warn
from ._frame import Frame, as_texts
from ._header import holds_n, without_n
from ._lines import SIDES, as_border, changed
from ._nesting import blanks
from ._numbers import formatted, printed_again
from ._settings import Leaf, Note, Path, Settings, Style
from ._text import joined, like, lines_of, swapped
from ._theme import Step
from ._words import RIGHT, as_width

MISSING = "Missing"
"""The name of a page whose value is missing. It is the last one."""


USES = ("row_labels", "indent", "sections", "pages")
"""What a column can be for."""
_DEEPEST = 10
"""Levels of indent. More is a wrong column, such as an age."""


@dataclass(frozen=True, slots=True)
class Source:
    """A data frame, and what each of its columns is for."""

    frame: Frame
    row_labels: str | None = None
    indent: str | None = None
    sections: tuple[str, ...] = ()
    pages: tuple[str, ...] = ()
    numbers: tuple[Mapping[str, Stats], ...] | None = None
    """For each row, the numbers behind its cells, by column."""
    own_decimals: tuple[Mapping[str, Collection[str]], ...] = ()
    """For each row, the statistics of a cell whose decimals a theme leaves."""
    lines: tuple[str, ...] | None = None
    """For each row, what it is about, such as its variable: numbers behind the first
    one line up only in rows with the same text."""
    section_cells: Mapping[str, Mapping[str, Sequence[str | int]]] = field(
        default_factory=dict
    )
    """For a section column, the texts beside its names: by column, one for each row. A
    number is N, and prints as "(N=53)"."""
    row_n: _row_counts.Numbers = field(default_factory=dict)
    """The N that stands in a row of the data, behind the text of this column."""
    labels: Mapping[str, str] = field(default_factory=dict)
    """The labels of columns, pages and sections, if no step says another one."""
    told: bool = False
    """An object said what its columns are for, also those that are not printed."""
    mark: str = "."
    """The decimal mark in the texts of the data."""
    stat_labels: Mapping[str, Any] | None = None
    """How the names of the statistics print now, if the object knows them."""
    theme_decimals: Sequence[Mapping[str, Any]] | None = None
    """The decimals of a theme that are in the texts now, if the object knows them."""
    stat_column: str | None = None
    """The column with these names. It holds no values."""
    ask: Callable[[Mapping[str, Any]], Source] | None = None
    """Gives the same table with another mark, or with other names of statistics."""
    steps: tuple[Step, ...] = ()
    """The steps that an object brought with it. The report has them too."""
    own_steps: tuple[Step, ...] = ()
    """What the object does by itself. Every step of the user comes after it."""
    find_rows: Callable[[str], Sequence[int]] | None = None
    """The rows that the object calls so, also if no row prints this name."""
    row_values: Mapping[str, str] = field(default_factory=dict)
    """The columns that say what a row stands for, each with its text for a missing
    value. A row with an empty text there stands for something else."""
    empty_rows: Collection[int] = ()
    """The rows that only hold the place of a page or a section without data. They print
    the text of ``no_data()``, and a page that has no other row is an empty page."""
    wide_rows: Collection[int] = ()
    """The rows whose label may go over the columns beside it, if nothing stands there.
    So it does not make the first column wider."""
    empty_lines: Mapping[int, bool] = field(default_factory=dict)
    """Does an empty line stand above this row? For all other rows we find out."""
    joined: Mapping[str, Sequence[str]] = field(default_factory=dict)
    """Columns that print several others, each on a line of its own."""

    @property
    def bare(self) -> bool:
        """Is there no row with data? Then no step can name a wrong one."""
        return len({*self.empty_rows}) >= self.frame.height

    @property
    def holds_n(self) -> bool:
        """Does an N stand inside the table?"""
        beside = (
            own for cells in self.section_cells.values() for own in cells.values()
        )
        every = (*beside, *self.row_n.values())
        return any(not isinstance(n, str | None) for own in every for n in own)

    @property
    def numeric(self) -> set[str]:
        """The columns whose numbers we make to text."""
        return {*self.frame.numeric} - {self.indent or ""}

    def asked(self, steps: Sequence[Step]) -> tuple[Source, Sequence[Step]]:
        """This table with the texts that the steps ask for, and the steps.

        Only who made the texts knows which of them are numbers, and which are names
        of statistics.
        """
        words: dict[str, Any] = {}
        if (mark := decimal_mark(steps)) not in (None, self.mark):
            words["decimal_mark"] = mark
        have = self.stat_labels
        if have is not None and (said := stat_labels(steps)) != {**SAID_STATS, **have}:
            words["stat_labels"] = said
        done = self.theme_decimals
        if done is not None and (wanted := theme_decimals(steps)) != [*done]:
            words["theme_decimals"] = wanted
        if self.ask is None or not words:
            return self, steps
        new = self.ask(words)
        # Its own steps can name a row, such as "P2.5, P97.5".
        theirs = {id(a): b for a, b in zip(self.steps, new.steps, strict=False)}
        kept = {word: getattr(self, word) for word in USES}
        return replace(new, **kept), [theirs.get(id(one), one) for one in steps]

    def check(self) -> None:
        """Stop at a column that does not exist or has two uses."""
        used: dict[str, str] = {}
        for word in USES:
            held = getattr(self, word)
            if word in ("row_labels", "indent") and not isinstance(held, str | None):
                raise InputError(
                    f"Report(): {word}= is the name of one column, not {held!r}."
                )
            for name in (held,) if isinstance(held, str) else held or ():
                self.frame.check(name, f"Report(): {word}=")
                if name in used:
                    raise InputError(
                        f"Report(): the column {name!r} cannot be in {used[name]}= and "
                        f"in {word}=."
                    )
                used[name] = word
        if self.indent:
            self._check_indent(self.indent)
        if self.numbers is not None and len(self.numbers) != self.frame.height:
            raise InputError(
                f"Report(): numbers has {len(self.numbers)} rows, and the data have "
                f"{self.frame.height}."
            )
        if self.own_decimals and len(self.own_decimals) != self.frame.height:
            raise InputError(
                f"Report(): own_decimals has {len(self.own_decimals)} rows, and the "
                f"data have {self.frame.height}."
            )
        if self.lines is not None and len(self.lines) != self.frame.height:
            raise InputError(
                f"Report(): lines has {len(self.lines)} text(s), and the data have "
                f"{self.frame.height} rows."
            )
        for name in self.labels:
            self.frame.check(name, "Report(): labels")
        for name in self.row_values:
            self.frame.check(name, "Report(): row_values")
        if self.stat_column is not None:
            self.frame.check(self.stat_column, "Report(): stat_column")
        for word in ("empty_rows", "wide_rows"):
            held = getattr(self, word)
            if isinstance(held, str) or not {*held} <= {*range(self.frame.height)}:
                raise InputError(
                    f"Report(): {word} holds numbers of rows from 0 to "
                    f"{self.frame.height - 1}, not {held!r}."
                )
        self._check_empty_lines()
        self._check_section_cells()
        _row_counts.check(self.frame, self.row_n)

    def _check_empty_lines(self) -> None:
        said, rows = self.empty_lines, range(self.frame.height)
        if not isinstance(said, Mapping) or not all(
            row in rows and isinstance(line, bool) for row, line in said.items()
        ):
            raise InputError(
                "Report(): empty_lines says for the number of a row if an empty line "
                f"stands above it, such as {{1: True}}, not {said!r}."
            )

    def _check_indent(self, name: str) -> None:
        values, said = self.frame.columns[name], f"Report(): indent={name!r}"
        good = name in self.frame.numeric or not any(v is not None for v in values)
        if not good or any(
            v is not None and (v < 0 or not float(v).is_integer()) for v in values
        ):
            raise InputError(
                f"{said} must be a column of whole numbers: 0 for no indent, 1 for one "
                "level."
            )
        for row, value in enumerate(values, 1):
            if value is None:
                raise InputError(
                    f"{said} has no value in row {row} of the data. Write 0 for no "
                    "indent."
                )
            if value > _DEEPEST:
                raise InputError(
                    f"{said} has the value {value:g} in row {row} of the data, and a "
                    f"row can be indented by at most {_DEEPEST} levels."
                )

    def _check_section_cells(self) -> None:
        where = "Report(): section_cells"
        for section, cells in self.section_cells.items():
            if section not in self.sections:
                raise InputError(
                    f"{where} has texts for {section!r}, which is not in sections=, "
                    "so there is no place for them."
                )
            for name, texts in cells.items():
                self.frame.check(name, where)
                if len(texts) != self.frame.height:
                    raise InputError(
                        f"{where}: {name!r} has {len(texts)} text(s), and the data "
                        f"have {self.frame.height} rows."
                    )
                for one in texts:
                    if not isinstance(one, str) and not _row_counts.is_whole(one):
                        raise InputError(
                            f"{where}: {name!r} needs a text or a whole number for "
                            f"each row, not {one!r}."
                        )


@dataclass(slots=True)
class Draft(Around):
    """A table while its steps are worked out."""

    source: Source = field(kw_only=True)
    labels: dict[str, str] = field(default_factory=dict)
    """The labels that were said, by column. Also those of pages and sections."""
    paths: dict[str, Path] = field(default_factory=dict)
    """The labels above a column, from the top."""
    order: list[str] | None = None
    """The columns that are printed, if a dictionary said so."""
    renamed: list[Mapping[str, str]] = field(default_factory=list)
    """What each ``texts()`` changes."""
    met: list[set[str]] = field(default_factory=list)
    """The texts of each ``texts()`` that a label or a note has."""
    words: list[Mapping[str, str]] = field(default_factory=list)
    """What each ``texts()`` changes inside the cells: short forms of the table."""
    said_n: str = ""
    """The lines below N, which ``texts()`` can change."""
    texts_done: int = 0
    """How many of them the cells already have."""
    said_notes: list[str] = field(default_factory=list)
    """The footnotes as they were written, before ``texts()`` changed them."""
    in_column: set[str] = field(default_factory=set)
    unseen: set[str] = field(default_factory=set)
    texts: dict[str, list[str]] = field(default_factory=dict)
    gone_rows: list[bool] = field(default_factory=list)
    gone_columns: set[str] = field(default_factory=set)
    counts: list[_counts.Counts | _counts.Said] = field(default_factory=list)
    then: list[_counts.Names] = field(default_factory=list)
    """The labels at the time of each ``n=``."""
    row_text: tuple[str, ...] = _counts.LINES
    """How N prints inside the table. Empty: not at all."""
    after: tuple[str, ...] | None = None
    together: bool | tuple[str, ...] = False
    column_groups: list[list[str]] | None = None
    repeat: list[str] | None = None
    comma: bool = False
    """Do our numbers have a decimal comma?"""

    @property
    def frame(self) -> Frame:
        return self.source.frame

    # ---- columns ------------------------------------------------------------

    @property
    def printed(self) -> list[str]:
        """The columns that are printed, from left to right."""
        return [name for name in self.wanted if name not in self.gone_columns]

    @property
    def wanted(self) -> list[str]:
        """The columns that are printed, and those that ``cells()`` hides."""
        source = self.source
        aside = [n for n in source.sections if n in self.in_column]
        host = [source.row_labels] if source.row_labels else []
        other = {*source.sections, *source.pages, *host}
        rest = self.order
        if rest is None:
            inside = {source.indent, *self.home}
            rest = [n for n in self.frame.names if n not in inside]
        return [*aside, *host, *(n for n in rest if n not in other)]

    @property
    def home(self) -> dict[str, str]:
        """The column in which a variable prints together with others."""
        joined = self.source.joined
        return {part: name for name, parts in joined.items() for part in parts}

    def spread(self, names: Iterable[str]) -> list[str]:
        """These columns, with the variables in place of a column that joins them."""
        joined = self.source.joined
        return [part for name in names for part in joined.get(name, (name,))]

    def inside(self, said: str, step: str, hidden: bool = False) -> list[str]:
        """Like ``named``, but one variable of a column can be meant alone."""
        for part in self.home:
            if said in (part, self.label(part)):
                return [part]
        return self.spread(self.named(said, step, hidden)[0])

    @property
    def host(self) -> str:
        """The column that names the rows."""
        aside = self.in_column
        return next((n for n in self.printed if n not in aside), self.printed[0])

    @property
    def values(self) -> list[str]:
        """The columns with the numbers: neither row labels nor sections."""
        aside = {self.source.row_labels, self.source.stat_column, *self.in_column}
        return [name for name in self.printed if name not in aside]

    def label(self, name: str, said: bool = True) -> str:
        """The label of a column. Without ``said``: the one that no step changed."""
        if said and name in self.labels:
            return self.labels[name]
        if name in self.source.joined:
            parts = (self.label(one, said) for one in self.source.joined[name])
            return "/\n".join(one for one in parts if one)
        if name in self.source.labels:
            return self.source.labels[name]
        # A variable without a label can have an empty one in the data.
        return self.frame.labels.get(name) or (
            "" if name == self.source.row_labels else name
        )

    def named(
        self, name: str, step: str, hidden: bool = False
    ) -> tuple[list[str], list[Path]]:
        """The columns of a name or a label, and the labels of several columns.

        With ``hidden``, also the columns that ``cells()`` hides.
        """
        shown = self.wanted if hidden else self.printed
        name = self.home.get(name, name)
        if name in shown:
            return [name], []
        paths = {p[: i + 1] for p in self.paths.values() for i in range(len(p))}
        whole = {one: (*self.paths.get(one, ()), self.label(one)) for one in shown}
        known = [*shown, *(path[-1] for path in (*whole.values(), *paths))]
        found, called = picked(name, known), _last
        if found is None:
            called = _short
            every = [one for p in (*whole.values(), *paths) for one in _short(p)]
            found = picked(name, list(dict.fromkeys(every)))
        if found is None:
            for part, home in self.home.items():
                if name == self.label(part) and home in shown:
                    return [home], []
            after = name
            for new in self.renamed:
                after = new.get(after, after)
            if after != name:
                return self.named(after, step, hidden)
            known = list(dict.fromkeys(one.split("\n")[0] for one in known if one))
            if name in self.frame.names:
                raise InputError(
                    f"{step}: the column {name!r} is not printed. "
                    f"{nearest(name, known)}"
                )
            raise InputError(
                f"{step}: there is no column or label {name!r}. {nearest(name, known)}"
            )
        over = sorted(path for path in paths if found in called(path))
        if over:
            under = [
                one
                for one in shown
                if any(self.paths.get(one, ())[: len(p)] == p for p in over)
            ]
            return under, over
        return [n for n in shown if found == n or found in called(whole[n])], []

    def columns(self, words: Mapping[str, Any], step: str) -> list[str] | None:
        """The columns that ``columns=`` means. None if it was not said."""
        if "columns" not in words:
            return None
        said = words["columns"]
        out: dict[str, None] = {}
        for name in (said,) if isinstance(said, str) else said:
            out |= dict.fromkeys(self.named(name, step, bool(words.get("visible")))[0])
        return list(out)

    # ---- rows ---------------------------------------------------------------

    def _meets(
        self, name: str, values: Sequence[Any], wanted: Any, step: str
    ) -> list[bool]:
        missing = self.source.row_values.get(name)
        if missing is None:
            return rows_of(name, values, wanted, step)
        # A row about the age is not one whose race is missing.
        here = [i for i, value in enumerate(values) if value != ""]
        if isinstance(wanted, list | tuple | set | frozenset):
            wanted = [None if one == missing else one for one in wanted]
        elif wanted in (missing, f"!={missing}"):
            wanted = None if wanted == missing else "not missing"
        held = [None if values[i] == missing else values[i] for i in here]
        out = [False] * len(values)
        for i, hit in zip(here, rows_of(name, held, wanted, step), strict=True):
            out[i] = hit
        return out

    def rows(self, wanted: Any, step: str) -> Mask:
        """The rows that ``rows=`` means."""
        if isinstance(wanted, Mapping):
            mask = [True] * self.frame.height
            for name, one in wanted.items():
                values = self.frame.columns[self.frame.check(name, f"{step}: rows=")]
                hits = (
                    [False] * len(values)
                    if self.source.bare
                    else self._meets(name, values, one, step)
                )
                mask = [a and b for a, b in zip(mask, hits, strict=True)]
            if not any(mask) and not self.source.bare:
                raise InputError(f"{step}: rows={dict(wanted)!r} matches no row.")
            return tuple(mask)
        out = [False] * self.frame.height
        for name in (wanted,) if isinstance(wanted, str) else wanted:
            hits = self.by_text(name, step)[0]
            out = [a or b for a, b in zip(out, hits, strict=True)]
        return tuple(out)

    def by_text(self, name: str, step: str) -> tuple[list[bool], str | None]:
        """The rows with this printed text, and the section if it is a label.

        ``texts()`` can change a text: a step can use the new one and the old one.
        """
        for one in self.also(name) if self.renamed else ():
            hits, section = self._by_text(one)
            if any(hits):
                return hits, section
        hits, section = self._by_text(name)
        if any(hits) or self.source.bare:
            return hits, section
        find = self.source.find_rows or (lambda one: ())
        for one in (name, *self.also(name)):
            if found := {*find(one)}:
                return [i in found for i in range(self.frame.height)], None
        every = [self.texts[n] for n in (self.host, *self.source.sections)]
        known = dict.fromkeys(t.strip() for own in every for t in own if t.strip())
        raise InputError(f"{step}: there is no row {name!r}. {nearest(name, known)}")

    def also(self, name: str) -> list[str]:
        """What a text is called now, if it had this name before or gets it later."""
        done, later = self.renamed[: self.texts_done], self.renamed[self.texts_done :]
        before = {name.strip()}
        for new in reversed(later):
            before |= {old for old, one in new.items() if one.strip() in before}
        after = name.strip()
        for new in done:
            after = new.get(after, after)
        return [one for one in (*before, after) if one != name.strip()]

    def _by_text(self, name: str) -> tuple[list[bool], str | None]:
        texts = [text.strip() for text in self.texts[self.host]]
        sections = {n: self.texts[n] for n in self.source.sections}
        known = dict.fromkeys(texts)
        known |= dict.fromkeys(t.strip() for own in sections.values() for t in own)
        found = picked(name.strip(), [one for one in known if one])
        if found is None:
            return [False] * self.frame.height, None
        if found in texts:
            return [text == found for text in texts], None
        section = next(n for n, own in sections.items() if found in map(str.strip, own))
        return [text.strip() == found for text in self.texts[section]], section

    def stats(self, name: str) -> list[Stats | None]:
        rows = self.source.numbers
        if rows is None:
            return [None] * self.frame.height
        return [row.get(name) for row in rows]


def _last(path: Path) -> set[str]:
    return {path[-1]}


def _short(path: Path) -> set[str]:
    """Other ways to write a label: its first line, or ``Placebo > Mild``.

    ``Placebo (N={n})`` is called "Placebo" too.
    """
    first = [text.split("\n")[0] for text in path]
    names = [without_n(text) for text in first]
    return {" > ".join(p[i:]) for p in (path, first, names) for i in range(len(path))}


# ---- the steps --------------------------------------------------------------
# Those that say which columns and rows there are come first.


def _labels(draft: Draft, args: tuple[Any, ...], words: Mapping[str, Any]) -> None:
    if "labels" in words:
        _new_labels(draft, words["labels"])
    if "n" in words:
        draft.then.append(_counts.Names(dict(draft.labels), dict(draft.paths)))


def _new_labels(draft: Draft, labels: Mapping[str, Any]) -> None:
    new: dict[str, tuple[str | None, Path]] = {}
    _flat(draft, labels, (), new)
    source = draft.source
    for name, (label, path) in new.items():
        if label is not None:
            draft.labels[name] = label
        if name in (*source.pages, *source.sections) and path:
            raise InputError(
                f"column_labels(): {name!r} is a page or a section, so no other "
                f"label can stand above it, and {path[-1]!r} does."
            )
        if path:
            draft.paths[draft.home.get(name, name)] = path
    names = [draft.home.get(name, name) for name in new]
    draft.order = list(dict.fromkeys((*(draft.order or ()), *names)))


def _flat(
    draft: Draft,
    labels: Mapping[str, Any],
    above: Path,
    out: dict[str, tuple[str | None, Path]],
) -> None:
    """Each column with its label and the labels above it."""
    for name, under in labels.items():
        if isinstance(under, Mapping):
            _flat(draft, under, (*above, name), out)
            continue
        many = isinstance(under, list | tuple)
        for column in under if many else (name,):
            draft.frame.check(column, "column_labels()")
            if column in out:
                raise InputError(
                    f"column_labels(): the column {column!r} is named twice."
                )
            out[column] = (None, (*above, name)) if many else (under, above)


def _row_label(draft: Draft, args: tuple[Any, ...], words: Mapping[str, Any]) -> None:
    if "row_labels" in words:
        draft.labels[draft.host] = words["row_labels"]


def _places(draft: Draft, args: tuple[Any, ...], words: Mapping[str, Any]) -> None:
    sections = draft.source.sections
    if not sections and words.keys() <= _row_counts.WORDS:
        return
    if not sections:
        raise InputError(
            "section_labels(): this table has no sections. Name their column first: "
            'tr.Report(data, sections="VISIT").'
        )
    said = words.get("own_column")
    if isinstance(said, bool):
        said = sections if said else ()
    if said is not None:
        draft.in_column = {said} if isinstance(said, str) else {*said}
    for name in draft.in_column:
        if name not in sections:
            raise InputError(
                f"section_labels(): {name!r} is not a section. "
                f"{nearest(name, sections)}"
            )
    seen = [name not in draft.in_column for name in sections]
    if seen != sorted(seen, reverse=True):
        inner = sections[len(seen) - 1 - seen[::-1].index(True)]
        outer = sections[seen.index(False)]
        raise InputError(
            f"section_labels(): {outer!r} has a column of its own, so {inner!r} inside "
            f'it cannot stand in a row. Write own_column=["{inner}"], or '
            "own_column=True for both."
        )


def _precision(draft: Draft, args: tuple[Any, ...], words: Mapping[str, Any]) -> None:
    step = "precision()"
    rows = draft.rows(words["rows"], step) if "rows" in words else None
    named = _formatted(draft, words, step)
    own = {k: v for k, v in words.items() if k not in ("format", "rows", "columns")}
    if "format" in words:
        every = draft.spread(draft.values)
        names = named or [n for n in every if n in draft.frame.numeric]
        if not names and not draft.of_theme:
            raise InputError(
                f"{step}: this table has no column of numbers. Its cells are finished "
                "text, so change them where they are made."
            )
        for name in names:
            old, values = draft.texts[name], draft.frame.columns[name]
            numeric = name in draft.frame.numeric
            new = formatted(values, name, words["format"], numeric, draft.comma)
            draft.texts[name] = _where(rows, new, old)
            if name in draft.frame.numeric and _parts_thousands(words["format"]):
                draft.change(thousands=draft.says.thousands | {name})
    if own:
        if draft.source.numbers is None and not draft.of_theme:
            raise InputError(
                f"{step}: this data frame does not say which numbers are behind its "
                f"cells, so {next(iter(own))}= is not known. For a column of numbers, "
                'write .precision(".1f", columns=...).'
            )
        names = named or draft.values
        known = {k for name in names for one in draft.stats(name) for k in one or ()}
        # An argument has no space: geometric_mean= is the geometric mean.
        own = {k if k in known else k.replace("_", " "): v for k, v in own.items()}
        own = {k: v for k, v in own.items() if not _skips(draft, k, known, step)}
        for statistic in own:
            if statistic not in known:
                raise InputError(
                    f"{step}: no cell has the statistic {statistic!r}. "
                    f"{nearest(statistic, sorted(known))}"
                )
        for name in names:
            old = draft.texts[name]
            comma = draft.source.mark == ","
            new = printed_again(old, draft.stats(name), own, comma)
            if draft.of_theme and draft.source.own_decimals:
                new = _with_own_decimals(draft, name, own, old, new)
            draft.texts[name] = _where(rows, new, old)
            if any(map(_parts_thousands, own.values())):
                draft.change(thousands=draft.says.thousands | {name})


def _with_own_decimals(
    draft: Draft, name: str, wanted: Mapping[str, Any], old: Sequence[str],
    new: Sequence[str],
) -> list[str]:  # fmt: skip
    """A theme lies below the decimals that the table says itself."""
    out, stats = [*new], draft.stats(name)
    for i, row in enumerate(draft.source.own_decimals):
        if its := row.get(name):
            rest = {k: v for k, v in wanted.items() if k not in its}
            comma = draft.source.mark == ","
            out[i] = printed_again([old[i]], [stats[i]], rest, comma)[0]
    return out


def _skips(draft: Draft, statistic: str, known: Collection[str], step: str) -> bool:
    """A theme skips a statistic that only other tables have, but no typing mistake."""
    if not draft.of_theme or statistic in known:
        return False
    some = {*known, *USUAL, "format", "rows", "columns"}
    if misspelled(statistic, some):
        raise InputError(
            f"{step}: there is no statistic {statistic!r}. "
            f"{nearest(statistic, sorted(some))}"
        )
    return True


def _parts_thousands(wanted: Any) -> bool:
    """Does a format such as ``",.0f"`` put a comma between the thousands?"""
    return isinstance(wanted, str) and "," in wanted


def _formatted(draft: Draft, words: Mapping[str, Any], step: str) -> list[str] | None:
    """The columns of ``columns=``. A page or a section can have a format too."""
    said = words.get("columns")
    if said is None:
        return None
    aside = (*draft.source.sections, *draft.source.pages)
    out: dict[str, None] = {}
    for name in (said,) if isinstance(said, str) else said:
        known = name in aside and name not in draft.source.joined
        found = [name] if known else draft.inside(name, step)
        out |= dict.fromkeys(found)
    return list(out)


def _where(rows: Mask | None, new: Sequence[str], old: Sequence[str]) -> list[str]:
    if rows is None:
        return list(new)
    return [n if hit else o for hit, n, o in zip(rows, new, old, strict=True)]


def _cells(draft: Draft, args: tuple[Any, ...], words: Mapping[str, Any]) -> None:
    step = "cells()"
    each = words.get("width")
    if isinstance(each, Mapping):
        words = {word: value for word, value in words.items() if word != "width"}
    else:
        each = {}
    rows = draft.rows(words["rows"], step) if "rows" in words else None
    named = draft.columns(words, step)
    masks = _hit(draft, words, rows, step)
    whole = "when" not in words and rows is None
    if "visible" in words:
        _show(draft, words["visible"], rows, named, masks if "when" in words else None)
    if "text" in words:
        for name, mask in masks.items():
            _replace(draft, name, mask, words["text"])
    look = look_of(words)
    for name in ("width", "wrap"):
        if name in words:
            look[name] = as_width(words[name]) if name == "width" else words[name]
    for name, width in each.items():
        its = tuple(draft.columns({"columns": name}, step) or ())
        its_look = {"width": as_width(width)}
        draft.change(styles=(*draft.says.styles, Style(its_look, its)))
    if look and whole:
        names = None if named is None else tuple(named)
        draft.change(styles=(*draft.says.styles, Style(look, names)))
    elif look:
        for part, home in draft.home.items():
            if part in masks:
                both = zip(
                    masks.pop(part), masks.get(home, ()) or _none(draft), strict=True
                )
                masks[home] = tuple(a or b for a, b in both)
        draft.change(styles=(*draft.says.styles, Style(look, cells=masks)))


def _none(draft: Draft) -> Mask:
    return (False,) * draft.frame.height


def _hit(
    draft: Draft, words: Mapping[str, Any], rows: Mask | None, step: str
) -> dict[str, Mask]:
    """The cells that a step means, for each column of the data."""
    when, said = words.get("when"), words.get("columns")
    named = None
    if said is not None:
        said = (said,) if isinstance(said, str) else said
        too = bool(words.get("visible"))
        found = (n for one in said for n in draft.inside(one, step, too))
        named = list(dict.fromkeys(found))
    if when is None:
        every = rows or (True,) * draft.frame.height
        names = draft.spread(draft.printed) if named is None else named
        return dict.fromkeys(names, every)
    names = draft.spread(draft.values) if named is None else named
    if when == "missing" and rows is None:
        rows = tuple(not one for one in _only_names(draft))
    if when == "zero" and draft.source.numbers is None:
        if draft.of_theme:
            return {}
        if rows is None and named is None:
            raise InputError(
                f'{step}: when="zero" means a count of 0, and a data frame does not '
                "say which of its numbers are counts: a minimum can be 0 too. Name the "
                f"columns or the rows: .cells(columns={(names or ['drug'])[0]!r}, "
                'when="zero", text="0").'
            )
        names = [name for name in names if name != draft.source.indent]
    if isinstance(when, Mapping) and not _has_statistics(draft, when, names, step):
        return {}
    out = {}
    for name in names:
        values, stats = draft.frame.columns[name], draft.stats(name)
        texts = as_texts(values, name)
        if draft.source.mark == ",":
            own = zip(texts, stats, strict=True)
            texts = [swapped(text) if stat else text for text, stat in own]
        hits = cell_hits(when, texts, values, stats, step)
        if rows is not None:
            hits = tuple(a and b for a, b in zip(hits, rows, strict=True))
        out[name] = hits
    return out


def _only_names(draft: Draft) -> list[bool]:
    """The rows that only name the indented rows below them. They miss no value."""
    depths, values = _depths(draft), [draft.frame.columns[n] for n in draft.values]
    return [
        after > depth and all(is_missing(own[i]) for own in values)
        for i, (depth, after) in enumerate(pairwise((*depths, 0)))
    ]


def _has_statistics(
    draft: Draft, when: Mapping[str, Any], names: Sequence[str], step: str
) -> bool:
    if draft.source.bare:
        return True
    known = {k for name in names for one in draft.stats(name) for k in one or ()}
    for statistic in when:
        if _skips(draft, statistic, known, step):
            return False
        if draft.source.numbers is None:
            raise InputError(
                f"{step}: this data frame does not say which numbers are behind its "
                f"cells, so {statistic!r} is not known. Put the number in a column of "
                f"its own and choose the rows by it: rows={{{statistic!r}: ...}}."
            )
        if statistic not in known:
            raise InputError(
                f"{step}: no cell has the statistic {statistic!r}. "
                f"{nearest(statistic, sorted(known))}"
            )
    return True


def _show(
    draft: Draft,
    visible: bool,
    rows: Mask | None,
    named: list[str] | None,
    masks: Mapping[str, Mask] | None,
) -> None:
    """Hide rows, columns or the text of single cells, or show them again."""
    if masks is None and named is None and rows is not None:
        for i, hit in enumerate(rows):
            draft.gone_rows[i] = not visible if hit else draft.gone_rows[i]
    elif masks is None and rows is None and named is not None:
        if visible:
            draft.gone_columns -= set(named)
        else:
            draft.gone_columns |= set(named)
    elif not visible:
        if masks is None:
            if rows is None or named is None:
                raise InputError(
                    "cells(visible=False) would hide the whole table. Say what: "
                    "rows= or columns=."
                )
            masks = dict.fromkeys(named, rows)
        for name, mask in masks.items():
            _replace(draft, name, mask, "")
    if not draft.printed:
        raise InputError("cells(visible=False): no column is left to print.")


def _replace(draft: Draft, name: str, mask: Mask, text: str) -> None:
    old = draft.texts[name]
    draft.texts[name] = [text if m else o for m, o in zip(mask, old, strict=True)]


def _borders(draft: Draft, args: tuple[Any, ...], words: Mapping[str, Any]) -> None:
    if "rows" not in words and "columns" not in words:
        draft.change(lines=changed(draft.says.lines, args, words))
        return
    step = "borders()"
    rows = draft.rows(words["rows"], step) if "rows" in words else None
    named = draft.columns(words, step)
    names = draft.printed if named is None else named
    line = as_border(words)
    ends = _ends(draft)
    for side in (one for name in args for one in SIDES[name]):
        columns, mask = names, rows or (True,) * draft.frame.height
        if named is None and side == "border_left":
            columns = names[:1]
        elif named is None and side == "border_right":
            columns = names[-1:]
        elif rows is None and side in ends:
            mask = ends[side]
        style = Style({side: line}, cells=dict.fromkeys(columns, mask))
        draft.change(styles=(*draft.says.styles, style))


def _ends(draft: Draft) -> dict[str, Mask]:
    """The first and the last row of each page."""
    first, last = set(), set()
    for leaf in _leaves(draft):
        first |= set(leaf.rows[:1])
        last |= set(leaf.rows[-1:])
    every = range(draft.frame.height)
    return {
        "border_top": tuple(i in first for i in every),
        "border_bottom": tuple(i in last for i in every),
    }


def _add_footnote(
    draft: Draft, args: tuple[Any, ...], words: Mapping[str, Any]
) -> None:
    if "rows" not in words and "columns" not in words:
        EVERY["add_footnote"](draft, args, words)
        return
    step = "add_footnote()"
    if any(isinstance(one, Mapping) for one in args):
        raise InputError(
            f"{step}: short forms stand in one line below the table and have no mark. "
            "Write them without rows= and columns=."
        )
    notes = [Note(text, *place) for text in args for place in _marked(draft, words)]
    draft.change(marked=(*draft.says.marked, *notes))
    look = {k: v for k, v in words.items() if k not in ("rows", "columns")}
    EVERY["add_footnote"](draft, (), look)


def _marked(draft: Draft, words: Mapping[str, Any]) -> list[tuple[Any, ...]]:
    """The places that get the mark: the arguments of `Note` after the text."""
    step = "add_footnote()"
    if "rows" not in words:
        said = words["columns"]
        out: list[tuple[Any, ...]] = []
        for name in (said,) if isinstance(said, str) else said:
            columns, paths = draft.named(name, step)
            if paths:
                out.append(("spanner", None, None, tuple(paths)))
            else:
                out.append(("header", tuple(columns)))
        return out
    named = draft.columns(words, step)
    wanted = words["rows"]
    if named is not None:
        return [("body", tuple(named), draft.rows(wanted, step))]
    if isinstance(wanted, Mapping):
        rows = draft.rows(wanted, step)
        inner = [n for n in draft.source.sections if n in wanted]
        if len(inner) == len(wanted) and inner[-1] not in draft.in_column:
            return [("group", (inner[-1],), rows)]
        return [("body", (draft.host,), rows)]
    out = []
    for name in (wanted,) if isinstance(wanted, str) else wanted:
        mask, section = draft.by_text(name, step)
        if section is None or section in draft.in_column:
            out.append(("body", (section or draft.host,), tuple(mask)))
        else:
            out.append(("group", (section,), tuple(mask)))
    return out


def _label_look(draft: Draft, args: tuple[Any, ...], words: Mapping[str, Any]) -> None:
    step = "column_labels()"
    named: list[str] | None = None
    paths: list[Path] = []
    if "columns" in words:
        named, said = [], words["columns"]
        for name in (said,) if isinstance(said, str) else said:
            columns, over = draft.named(name, step)
            paths += over
            # The name of a label over columns does not mean those below it.
            named += [] if over else columns
    _label_n(draft, words, step)
    if look := look_of(words):
        if named is None or named:
            where = None if named is None else tuple(named)
            draft.change(styles=(*draft.says.styles, Style(look, where, part="header")))
        if paths:
            style = Style(look, part="spanner", paths=tuple(paths))
            draft.change(styles=(*draft.says.styles, style))
    if "visible" in words:
        if named is not None:
            raise InputError(
                f"{step}: visible= hides all column labels. To print one column "
                'without a label, name it: {"placebo": ""}.'
            )
        draft.hide("header", words)


def _label_n(draft: Draft, words: Mapping[str, Any], step: str) -> None:
    """What a step says about the number of subjects. ``n=False`` is its last word."""
    if "n_text" in words:
        named = draft.columns(words, step)
        lines = _renamed_below(draft, lines_of(words["n_text"]))
        where = None if named is None else frozenset(named)
        draft.counts.append(_counts.Said(tuple(lines), where))
    if held := _holding_n(draft, words.get("labels", {})):
        draft.counts.append(_counts.Said(columns=held))
    if "n" in words:
        then = draft.then.pop(0)
        draft.counts.append(_counts.Counts(words["n"], then, _counted(draft, words)))


def _holding_n(draft: Draft, labels: Mapping[str, Any]) -> frozenset[str]:
    """The columns with ``{n}`` in their own new label, or in one above them."""
    new: dict[str, tuple[str | None, Path]] = {}
    _flat(draft, labels, (), new)
    return frozenset(
        name
        for name, (label, path) in new.items()
        if any(map(holds_n, (label or "", *path)))
    )


def _renamed_below(draft: Draft, lines: Sequence[str]) -> Sequence[str]:
    """The lines of ``n_text=``, with the new texts of ``texts()``."""
    for new in draft.renamed:
        own = {k: v.replace("{", "{{").replace("}", "}}") for k, v in new.items()}
        pairs = [[one] if "{n}" in one else _lines([one], own) for one in lines]
        lines = [x for pair in pairs for x in pair]
    return lines


def _counted(draft: Draft, words: Mapping[str, Any]) -> frozenset[str] | None:
    """The columns whose labels a call names. None for all of them."""
    out: set[str] = set(draft.columns(words, "column_labels()") or ())
    if "labels" in words:
        new: dict[str, tuple[str | None, Path]] = {}
        _flat(draft, words["labels"], (), new)
        out |= set(new)
    aside = {draft.source.row_labels, *draft.source.sections, *draft.source.pages}
    out -= {one for one in aside if one}
    return frozenset(out) if out else None


def _row_look(draft: Draft, args: tuple[Any, ...], words: Mapping[str, Any]) -> None:
    look = look_of(words)
    if "width" in words:
        look["width"] = as_width(words["width"], "row_labels(): width=")
    if "wrap" in words:
        look["wrap"] = words["wrap"]
    if look:
        draft.change(styles=(*draft.says.styles, Style(look, (draft.host,))))


def _section_look(
    draft: Draft, args: tuple[Any, ...], words: Mapping[str, Any]
) -> None:
    sections, step = draft.source.sections, "section_labels()"
    said = words.get("sections")
    places: list[tuple[str, Mask | None]] = [(name, None) for name in sections]
    if said is not None:
        places = []
        for name in (said,) if isinstance(said, str) else said:
            if name in sections:
                places.append((name, None))
                continue
            texts = [t.strip() for n in sections for t in draft.texts[n]]
            if name.strip() not in texts and not draft.source.bare:
                known = [*sections, *dict.fromkeys(texts)]
                raise InputError(
                    f"{step}: there is no section {name!r}. {nearest(name, known)}"
                )
            for section in sections:
                mask = tuple(t.strip() == name.strip() for t in draft.texts[section])
                if any(mask):
                    places.append((section, mask))
    if "visible" in words:
        if any(mask for _, mask in places):
            raise InputError(f"{step}: visible= is for a column of the sections.")
        names = {name for name, _ in places}
        draft.unseen = (
            draft.unseen - names if words["visible"] else draft.unseen | names
        )
    look = look_of(words)
    for name, where in places if look else ():
        if name in draft.in_column:
            style = Style(look, (name,), where)
        else:
            style = Style(look, (name,), where, part="group")
        draft.change(styles=(*draft.says.styles, style))


def _blank_lines(draft: Draft, args: tuple[Any, ...], words: Mapping[str, Any]) -> None:
    if "after" in words:
        said = words["after"]
        names = (said,) if isinstance(said, str) else tuple(said)
        draft.after = tuple(
            draft.frame.check(n, "blank_lines(): after=") for n in names
        )
    if "visible" in words:
        draft.blank = words["visible"]
        draft.after = draft.after if "after" in words else None


def _texts_of_labels(
    draft: Draft, args: tuple[Any, ...], words: Mapping[str, Any]
) -> None:
    """The labels get their new texts first, so every other step knows them."""
    inside = draft.words[len(draft.renamed)]
    new = {k: v for k, v in words.get("changes", {}).items() if k.strip() not in inside}
    draft.renamed.append({k.strip(): v for k, v in new.items() if k not in FIXED})
    known = {*draft.frame.names, *draft.printed}
    labels = {name: draft.label(name) for name in known}
    parts = {one for path in draft.paths.values() for one in path}
    lines = {x.strip() for one in _labels_of(draft) for x in one.split("\n")}
    draft.met.append({*labels.values(), *parts, *lines, *draft.said_notes} & set(new))
    changed = {name: _line_by_line(old, new) for name, old in labels.items()}
    draft.labels |= {n: one for n, one in changed.items() if one != labels[n]}
    draft.paths = {
        name: tuple(_line_by_line(one, new) for one in path)
        for name, path in draft.paths.items()
    }


def _labels_of(draft: Draft) -> list[str]:
    """The labels that print, with the text below N."""
    over = [one for path in draft.paths.values() for one in path]
    return [*map(draft.label, draft.printed), *over, draft.said_n]


def _line_by_line(label: str, new: Mapping[str, str]) -> str:
    """The new text of a label, or of single lines of it."""
    if label in new:
        return new[label]
    return "\n".join(_lines(label.split("\n"), new))


def _lines(lines: Sequence[str], new: Mapping[str, str]) -> list[str]:
    """The new texts of lines. One with an empty new text goes, and leaves no gap."""
    gone = {old for old, text in new.items() if not text}
    return _renamed([one for one in lines if one.strip() not in gone], new)


def _short_forms(draft: Draft, steps: Sequence[Step]) -> list[Step]:
    """Find the short forms that ``texts()`` changes, and explain the new ones.

    The object explains what stands in its cells. So "NE" is a word there, also in
    ``61.0 (NE)``, and a row or a label called "NE", such as a state, is something
    else. Nobody knows this about a plain data frame.
    """
    cells = [str(x) for name in draft.values for x in draft.frame.columns[name]]
    out: list[Step] = []
    made: set[str] = set()
    for step in steps:
        if step.name == "texts":
            new = {k.strip(): v for k, v in step.words.get("changes", {}).items()}
            forms = [k for one in out for k in _explained(one)] * draft.source.told
            words = {
                old: new[old]
                for old in new
                if old in forms and (old in made or _holds(cells, old))
            }
            made |= {*words.values()}
            draft.words.append(words)
            out = [_explains(one, words) for one in out]
        out.append(step)
    return out


def _explained(step: Step) -> dict[str, str]:
    """The short forms of a footnote, with their meanings."""
    given = step.args if step.name == "add_footnote" else ()
    return {k: v for one in given if isinstance(one, Mapping) for k, v in one.items()}


def _explains(step: Step, words: Mapping[str, str]) -> Step:
    """A footnote with the new short forms. A sign or the meaning itself needs none."""
    if not {*words} & {*_explained(step)}:
        return step
    args = []
    for one in step.args:
        if isinstance(one, Mapping):
            kept = {k: v for k, v in one.items() if k not in words}
            new = {words[k]: v for k, v in one.items() if k in words}
            new = {k: v for k, v in new.items() if re.search(r"\w", k) and k != v}
            one = {**new, **kept}
        args.append(one)
    return step._replace(args=tuple(args))


def _word(names: Collection[str]) -> re.Pattern[str]:
    some = "|".join(map(re.escape, sorted(names, key=len, reverse=True)))
    return re.compile(rf"(?<!\w)(?:{some})(?!\w)")


def _holds(cells: Sequence[str], short: str) -> bool:
    return any(map(_word([short]).search, cells))


def _within(texts: Sequence[str], new: Mapping[str, str]) -> list[str]:
    """Change words of the cells. An empty text takes its brackets with it."""
    if not new:
        return list(texts)
    find = _word(new)
    out = [find.sub(lambda hit: new[hit[0]], text) for text in texts]
    if all(map(str.strip, new.values())):
        return out
    return [re.sub(r"\s*\(\s*\)", "", text) for text in out]


def _texts(draft: Draft, args: tuple[Any, ...], words: Mapping[str, Any]) -> None:
    EVERY["texts"](draft, args, words)
    new, met = draft.renamed[draft.texts_done], draft.met[draft.texts_done]
    inside = draft.words[draft.texts_done]
    draft.texts_done += 1
    names = {*draft.printed, *draft.source.sections, *draft.source.pages}
    names = {*draft.spread(names)}
    known = {t.strip() for name in names for t in draft.texts[name]}
    for old in new:
        if old in met or old in known:
            continue
        if old == Settings().empty_text:
            new_ = new[old].strip() and f'.no_data("{new[old]}")'
            raise InputError(
                f"texts(): {old!r} has a step of its own. Write "
                f"{new_ or RIGHT['no_data']}."
            )
        if not draft.source.bare and not draft.of_theme:
            some = _labels_of(draft)
            some += [x.strip() for one in some for x in one.split("\n")]
            shown = draft.spread(draft.printed)
            some += [t.strip() for n in shown for t in draft.texts[n]]
            some += draft.said_notes
            some = [one for one in dict.fromkeys((*FIXED, *some)) if one]
            raise InputError(
                f"texts(): no cell, label or note is {old!r}. {nearest(old, some)}"
            )
    for name in names:
        draft.texts[name] = _renamed(draft.texts[name], new)
    for name in draft.spread(draft.values):
        draft.texts[name] = _within(draft.texts[name], inside)


def _renamed(texts: Sequence[str], new: Mapping[str, str]) -> list[str]:
    """All changes at the same time, so a swap is a swap."""
    return [
        text.replace(text.strip(), new[text.strip()])
        if text.strip() and text.strip() in new
        else text
        for text in texts
    ]


def _page_breaks(draft: Draft, args: tuple[Any, ...], words: Mapping[str, Any]) -> None:
    step = "page_breaks()"
    if "keep_together" in words:
        said = words["keep_together"]
        if not isinstance(said, bool):
            names = (said,) if isinstance(said, str) else said
            said = tuple(draft.frame.check(n, f"{step}: keep_together=") for n in names)
        draft.together = said
    if "column_groups" in words:
        draft.column_groups = [
            draft.columns({"columns": names}, step) or []
            for names in words["column_groups"]
        ]
    if "repeat_columns" in words:
        draft.repeat = draft.columns({"columns": words["repeat_columns"]}, step)


def _no_data(draft: Draft, args: tuple[Any, ...], words: Mapping[str, Any]) -> None:
    fields = {
        "text": "empty_text",
        "valign": "empty_place",
        "column_labels": "empty_headed",
    }
    draft.change(**{fields[word]: value for word, value in words.items()})


Apply = Callable[[Any, tuple[Any, ...], Mapping[str, Any]], None]
THEN: Mapping[str, Apply] = {
    **EVERY,
    "column_labels": _label_look,
    "row_labels": _row_look,
    "section_labels": _section_look,
    "add_footnote": _add_footnote,
    "borders": _borders,
    "blank_lines": _blank_lines,
    "page_breaks": _page_breaks,
    "no_data": _no_data,
}
"""The steps that come after the cells have their texts."""


# ---- all of them ------------------------------------------------------------


def settings(source: Source, steps: Sequence[Step]) -> Settings:
    """Everything that the layout must know about this table."""
    steps = (*source.own_steps, *steps)
    base, theme, rest = in_order(steps)
    first = len(source.own_steps)
    own, rest = [*rest[:first], *theme], rest[first:]
    data = source.frame
    source = replace(source, frame=_row_counts.filled(data, source.row_n))
    draft = Draft(source=source)
    draft.row_text = _row_counts.text_of([*theme, *rest])
    draft.said_notes = [
        note
        for one in (*steps, *theme_of(steps)[1])
        if one.name == "add_footnote"
        for note in one.args
        if isinstance(note, str)
    ]
    draft.gone_rows = [False] * source.frame.height
    draft.comma = (decimal_mark(steps) or source.mark) == ","
    if base == "journal":
        journal(draft)
    # The line with N itself is for column_labels(n_text=).
    draft.said_n = "\n".join((*_below_n(source.own_steps), *_below_n([*theme, *rest])))
    if not source.sections:
        own, theme = _without_sections(own), _without_sections(theme)
    if source.stat_labels is None and any(one.name == "stat_labels" for one in rest):
        raise InputError(
            "stat_labels(): this table does not say which of its texts are names of "
            'statistics. Write the text itself: .texts({"Mean (SD)": "Mean"}).'
        )
    ordered = [*own, *rest]
    of_theme = range(len(own) - len(theme), len(own))

    def run(known: Mapping[str, Apply], rest: bool = True) -> None:
        """``rest``: also the steps of the user, not only what the object does."""
        for i, (name, args, words) in enumerate(ordered):
            if name in known and (rest or i < first):
                draft.of_theme = i in of_theme
                known[name](draft, args, words)

    # An object with labels of its own, such as "8 persons", has its N in them.
    unsaid = not own and not has_n(ordered) and not source.holds_n
    if unsaid and any(_row_counts.says_text(one, "column_labels") for one in rest):
        warn(NO_N)
    in_rows = any(_row_counts.says_text(one, "section_labels") for one in rest)
    if in_rows and not source.holds_n:
        warn(_row_counts.NO_N)
    run({"column_labels": _labels}, rest=False)
    named = _column_paths(draft)
    run({"column_labels": _labels, "section_labels": _places})
    if not draft.printed:
        raise InputError(
            "column_labels() names no column that can be printed."
            if draft.order is not None
            else "Report(): no column is left to print. Every column is in sections=, "
            "pages= or indent=."
        )
    ordered = _short_forms(draft, ordered)
    run({"column_labels": _row_label, "texts": _texts_of_labels})
    dates = [
        words[word]
        for _, _, words in ordered
        for word in ("dates", "dates_of_list")
        if word in words
    ]
    for name in source.frame.names:
        draft.texts[name] = _row_counts.texts(
            data, name, source.row_n, draft.row_text, dates
        )
    for one in rest:
        if "dates" in one.words and not source.bare:
            _dates.check_use(data.columns, one.words["dates"])
    if draft.comma:
        _commas(draft, asked=any("decimal_mark" in one.words for one in rest))
    for i in source.empty_rows:  # Only no_data() says what they print.
        draft.texts[draft.host][i] = ""
    if base == "journal":
        _p_values(draft)
    run({"precision": _precision})
    # A new text wins over the decimals, wherever the two steps stand.
    run({"cells": _cells})
    above = _row_places(draft) if draft.renamed else []
    rows = _row_paths(draft, above)
    run({"texts": _texts})
    _names_stay.check(rows, _row_paths(draft, above), "row")
    printed = draft.printed
    now = _column_paths(draft)
    _names_stay.check(
        {name: named[name] for name in printed},
        {name: now[name] for name in printed},
        "column",
    )
    for name, parts in source.joined.items():
        each = zip(*(draft.texts[part] for part in parts), strict=True)
        draft.texts[name] = [*map(_below_each_other, each)]
    for name in source.sections if source.joined else ():  # no empty line marks it
        draft.texts[name] = [
            text if text.strip() or i in source.empty_rows else MISSING
            for i, text in enumerate(draft.texts[name])
        ]
    run(THEN)
    names = draft.spread((*source.pages, *source.sections, *draft.printed))
    _dates.warn_left({n: (data.columns[n], draft.texts[n]) for n in names}, dates)
    for i in source.empty_rows:
        draft.texts[draft.host][i] = draft.says.empty_text
    if draft.together is True and not source.sections and not any(_depths(draft)):
        if any(name == "page_breaks" for name, _, _ in rest) and not source.bare:
            raise InputError(
                "page_breaks(): keep_together=True is for sections and indented rows, "
                "and this table has neither. Name a column: "
                'keep_together="subject".'
            )
        draft.together = False
    return _finished(draft)


def _column_paths(draft: Draft) -> dict[str, tuple[str, ...]]:
    """What stands above the numbers of each column, the highest text first."""
    return {
        name: (*draft.paths.get(name, ()), draft.label(name))
        for name in {**dict.fromkeys(draft.wanted), **dict.fromkeys(draft.frame.names)}
    }


def _row_places(draft: Draft) -> list[tuple[int, ...]]:
    """For each row, the rows that it stands below, and the row itself."""
    out: list[tuple[int, ...]] = []
    depths = _depths(draft)
    open_: list[int] = []
    for i, depth in enumerate(depths):
        while open_ and depths[open_[-1]] >= depth:
            open_.pop()
        open_.append(i)
        out.append(tuple(open_))
    return out


def _row_paths(
    draft: Draft, above: Sequence[tuple[int, ...]]
) -> dict[int, tuple[str, ...]]:
    """What stands before the numbers of each row, the page and the sections first.

    In a list without row labels the first column holds values, and no names.
    """
    source = draft.source
    if source.row_labels is None:
        above = [()] * len(above)
    outer = [draft.texts[name] for name in (*source.pages, *source.sections)]
    label = draft.texts[draft.host]
    return {
        i: (*(own[i].strip() for own in outer), *(label[j].strip() for j in places))
        for i, places in enumerate(above)
        if i not in source.empty_rows and (outer or places)
    }


def _below_each_other(texts: Sequence[str]) -> str:
    """Each value on a line of its own.

    The slash says where a long value ends, and that one is missing.
    """
    if not any(map(str.strip, texts)):
        return ""
    lines = [like(text, text.strip()) for text in texts]
    whole = joined(lines, "/\n")
    return like(whole, whole.rstrip("\n"))


def _without_sections(steps: Sequence[Step]) -> list[Step]:
    return [one for one in steps if one.name != "section_labels"]


def _commas(draft: Draft, asked: bool) -> None:
    """A comma in the columns of numbers. ``asked``: by a step of this table."""
    source = draft.source
    numeric = source.numeric
    for name in numeric:
        draft.texts[name] = [*map(swapped, draft.texts[name])]
    done = {*source.frame.names} if source.mark == "," else set()
    draft.change(commas=frozenset(numeric | done))
    if asked and not draft.says.commas and not source.bare:
        raise InputError(
            "texts(): this table has no column of numbers, so decimal_mark= changes "
            "nothing. Its cells are finished text: write the comma where they are made."
        )


NO_N = (
    "column_labels(): n_text= says how N is printed, and nothing says N, so it "
    'changes nothing. Add n=, such as n={"Placebo": 86}.'
)


def has_n(steps: Sequence[Step]) -> bool:
    return any(one.name == "column_labels" and "n" in one.words for one in steps)


def _below_n(steps: Sequence[Step]) -> list[str]:
    """The lines below N of the last ``n_text=``, such as "n (%)".

    An ``n_text=`` for some labels leaves the lines of the others.
    """
    out: list[str] = []
    for step in steps:
        if not _row_counts.says_text(step, "column_labels"):
            continue
        words = step.words
        lines = [one for one in lines_of(words["n_text"]) if "{n}" not in one]
        out = [*out, *lines] if "columns" in words else lines
    return out


def _p_values(draft: Draft) -> None:
    """P-values as journals print them, where the table knows them."""
    from ._numbers import journal_p

    comma = draft.source.mark == ","
    names = ("p", "p-value", "p_value", "p value")
    for name in draft.values if draft.source.numbers is not None else ():
        stats = draft.stats(name)
        said = {k for one in stats for k in one or () if k in names}
        if said:
            new = dict.fromkeys(said, partial(journal_p, comma=comma))
            draft.texts[name] = printed_again(draft.texts[name], stats, new, comma)


def _finished(draft: Draft) -> Settings:
    source, says = draft.source, finish(draft)
    leaves = _leaves(draft)
    printed = draft.printed
    _check_labels(draft)
    headed = "header" not in draft.hidden
    beside = _section_cells(draft, leaves)
    named = _named(draft, leaves, beside)
    alone = _alone(draft, leaves, named, beside)
    below = _renamed_below(draft, _below_n(source.own_steps))
    spanners, n, of_pages = _counts.below_labels(draft, leaves, below)
    titled = [text for text in says.titles]
    empty = {*source.empty_rows}
    leaves = [one if {*one.rows} - empty else replace(one, rows=()) for one in leaves]
    out = replace(
        says,
        columns=tuple((name, draft.label(name)) for name in printed),
        texts={n: draft.texts[n] for n in (*printed, *source.sections)},
        kinds=_kinds(draft, printed),
        sides={name: _side(draft, name, n) for name in printed},
        n=n if headed else {},
        spanners=spanners if headed else (),
        headed=headed,
        leaves=tuple(
            _labelled(draft, leaf, titled, size)
            for leaf, size in zip(leaves, of_pages or [""] * len(leaves), strict=True)
        ),
        indent=_indent(draft),
        groups=source.sections,
        in_column=frozenset(draft.in_column),
        unseen=frozenset(draft.unseen - draft.in_column),
        one_line=alone,
        apart=_apart(draft, leaves, {k: v for k, v in named.items() if k not in alone}),
        blocks=_blocks(draft, leaves),
        section_cells=beside,
        wide=frozenset(source.wide_rows) - alone,
    )
    return _divided(draft, out)


def _kinds(draft: Draft, printed: Sequence[str]) -> dict[str, tuple[str, ...]]:
    """What each cell holds, so that means line up with means of the same variable."""
    if draft.source.numbers is None:
        return {}
    lines = draft.source.lines or ("",) * draft.frame.height
    return {
        name: tuple(
            "\n".join((line, " ".join(map(str, stats or ()))))
            for line, stats in zip(lines, draft.stats(name), strict=True)
        )
        for name in printed
    }


def _section_cells(
    draft: Draft, leaves: Sequence[Leaf]
) -> dict[str, dict[str, Sequence[str]]]:
    """The texts beside the name of a section, also in a column of its own."""
    out: dict[str, dict[str, Sequence[str]]] = {}
    cells: dict[str, Sequence[str]]
    sections = draft.source.sections
    for section, said in draft.source.section_cells.items():
        cells = {
            name: [_row_counts.printed(one, draft.row_text) for one in said[name]]
            for name in (section, *draft.printed)
            if name in said
        }
        within = sections[: sections.index(section) + 1]
        for leaf in leaves:
            blocks = _changes(draft, within, leaf.rows)
            for name, texts in cells.items():
                for k in range(1, len(blocks)):
                    i, before = leaf.rows[k], leaf.rows[k - 1]
                    if blocks[k] == blocks[k - 1] and texts[i] != texts[before]:
                        raise InputError(
                            "Report(): section_cells has two texts for the section "
                            f"{draft.texts[section][i]!r} in the column {name!r}. "
                            "Give all rows of a section the same text."
                        )
        if section in draft.in_column:
            cells = {section: _below(draft, section, cells)}
        out[section] = cells
    return out


def _below(
    draft: Draft, section: str, cells: Mapping[str, Sequence[str]]
) -> Sequence[str]:
    """The one text that stands beside each name, if all columns have the same."""
    out = []
    given = draft.source.section_cells[section].values()
    way = "Write .section_labels(own_column=False)."
    if any(isinstance(one, int) for own in given for one in own):
        way = (
            "Write .section_labels(own_column=True, n=False) without these numbers, "
            "or own_column=False."
        )
    for i, name in enumerate(draft.texts[section]):
        texts = list(dict.fromkeys(own[i] for own in cells.values() if own[i]))
        if len(texts) > 1 and not draft.gone_rows[i]:
            raise InputError(
                f"section_labels(): the section {name!r} has {texts[0]!r} for one "
                f"column and {texts[1]!r} for another, and in a column of its own "
                f"there is room for one. {way}"
            )
        out.append(texts[0] if texts else "")
    return out


def _check_labels(draft: Draft) -> None:
    """A label for a section that prints its names in rows would never be seen."""
    for name in draft.source.sections:
        said = {name, *draft.spread([name])} & {*draft.labels}
        if said and name not in draft.in_column:
            raise InputError(
                f"column_labels(): {name!r} is a section whose names stand in rows, "
                "so its label is not printed. For a column of its own, add "
                ".section_labels(own_column=True)."
            )


def _divided(draft: Draft, says: Settings) -> Settings:
    printed = draft.printed
    repeat = draft.repeat
    if repeat is None:
        aside = [name for name in printed if name in draft.in_column]
        repeat = [*aside, draft.host]
    groups: list[tuple[str, ...]] = []
    if draft.column_groups is not None:
        named = [name for names in draft.column_groups for name in names]
        twice = [n for n in named if named.count(n) > 1 and n not in repeat]
        lost = [n for n in printed if n not in named and n not in repeat]
        if twice or lost:
            name = (twice or lost)[0]
            hidden = draft.source.told and name == draft.source.row_labels
            what = "names {} twice" if twice else "leaves out {}"
            what = what.format("the row labels" if hidden else repr(name))
            if hidden:
                raise InputError(
                    f"page_breaks(): column_groups= {what}. Leave repeat_columns= "
                    "out, then they stand on every page."
                )
            raise InputError(
                f"page_breaks(): column_groups= {what}. "
                "Each column stands on one page. To print it on every page, write "
                "repeat_columns=."
            )
        groups = [
            tuple(n for n in names if n not in repeat) for names in draft.column_groups
        ]
    return replace(
        says,
        repeat_columns=tuple(repeat),
        panels=tuple(names for names in groups if names),
    )


# ---- pages ------------------------------------------------------------------


def _leaves(draft: Draft) -> list[Leaf]:
    """The rows of each page value. The first page column changes slowest."""
    rows = [i for i, gone in enumerate(draft.gone_rows) if not gone]
    pages = draft.source.pages
    if not rows:
        return [Leaf((), values=dict.fromkeys(pages, ""))]
    if not pages:
        return [Leaf(_gathered(draft, rows))]
    own = {name: _page_values(draft, name) for name in pages}
    found: dict[tuple[str, ...], list[int]] = {}
    for i in rows:
        found.setdefault(tuple(own[name][i] for name in pages), []).append(i)
    ranks = []
    for name in pages:
        seen = dict.fromkeys(own[name][i] for i in rows)
        ranks.append(sorted(seen, key=lambda text: text == MISSING))
    return [
        Leaf(_gathered(draft, found[key]), "", dict(zip(pages, key, strict=True)))
        for key in product(*ranks)
        if key in found
    ]


def _gathered(draft: Draft, rows: Sequence[int]) -> tuple[int, ...]:
    """The rows of each section together, in the order in which the sections begin.

    Inside a section the order stays. Rows without a section name are no section.
    """
    names = draft.source.sections
    first: dict[tuple[str | int, ...], int] = {}
    places: dict[int, list[int]] = {}
    last: tuple[str | int, ...] = ()
    for at, i in enumerate(rows):
        key: tuple[str | int, ...] = ()
        for level, name in enumerate(names):
            text = draft.texts[name][i].strip()
            before = last[level] if last[:level] == key and last else at
            # A number stands for rows without a name that follow each other.
            key += (text or (before if isinstance(before, int) else at),)
        last = key
        places[i] = [
            first.setdefault(key[: level + 1], at) for level in range(len(names))
        ]
    return tuple(sorted(rows, key=places.__getitem__))


def _page_values(draft: Draft, name: str) -> list[str]:
    """The name of the page of each row. Two pages never get the same name."""
    texts = [text.strip() or MISSING for text in draft.texts[name]]
    before = as_texts(draft.frame.columns[name], name)
    was: dict[str, str] = {}
    for text, old in zip(texts, before, strict=True):
        old = old.strip() or MISSING
        if was.setdefault(text, old) != old:
            raise InputError(
                f"The pages {was[text]!r} and {old!r} would both be called {text!r}. "
                "Give each page a name of its own."
            )
    return texts


_FIELD = re.compile(r"\{\{|\{([^{}]*)\}")


def _labelled(draft: Draft, leaf: Leaf, titles: Sequence[str], size: str) -> Leaf:
    """With the label of the page. What the title names is not said twice.

    ``size``: the number of subjects of the page, ``"(N=86)"``. Alone it needs no
    brackets.
    """
    said = {m[1] for text in titles for m in _FIELD.finditer(text) if m[1]}
    parts = {
        name: f"{draft.label(name)}: {value}" if draft.label(name) else value
        for name, value in leaf.values.items()
        if value
    }
    label = ", ".join(one for name, one in parts.items() if name not in said)
    if size and not label and size[0] + size[-1] == "()":
        size = like(size, size[1:-1])
    size = like(size, " ".join(size.split()))
    label = joined([one for one in (label, size) if one], " ")
    return replace(leaf, label=label, whole=", ".join(parts.values()))


# ---- blocks -----------------------------------------------------------------


def _indent(draft: Draft) -> tuple[int, ...] | None:
    """How far each row label is indented. Spaces before a label come on top."""
    name = draft.source.indent
    if name is None:
        return None if draft.source.row_labels is None else (0,) * draft.frame.height
    return tuple(int(v) for v in draft.frame.columns[name])


def _depths(draft: Draft) -> list[int]:
    """How deep each row label stands: its indent, and the spaces before it."""
    indent = _indent(draft)
    if indent is None:
        return [0] * draft.frame.height
    texts = draft.texts[draft.host]
    return [2 * i + blanks(text) for i, text in zip(indent, texts, strict=True)]


def _changes(draft: Draft, names: Sequence[str], rows: Sequence[int]) -> list[int]:
    """The number of the block of each row. One ends where a value changes."""
    keys = [tuple(draft.texts[name][i] for name in names) for i in rows]
    out = [0] * len(rows)
    for k in range(1, len(rows)):
        out[k] = out[k - 1] + (keys[k] != keys[k - 1])
    return out


def _parts(draft: Draft, depths: Sequence[int], rows: Sequence[int]) -> list[int]:
    """The number of the block of each row: a section, or indented rows in it."""
    sections = _changes(draft, draft.source.sections, rows)
    found: dict[int, set[int]] = {}
    for i, section in zip(rows, sections, strict=True):
        found.setdefault(section, set()).add(depths[i])
    out = [0] * len(rows)
    for k in range(1, len(rows)):
        section = sections[k]
        own = found[section]
        inside = len(own) > 1 and depths[rows[k]] == min(own)
        out[k] = out[k - 1] + (section != sections[k - 1] or inside)
    return out


def _in_rows(draft: Draft) -> list[str]:
    """The sections that print their names in rows, from the outer to the inner one."""
    hidden = draft.in_column | draft.unseen
    return [name for name in draft.source.sections if name not in hidden]


def _named(
    draft: Draft,
    leaves: Sequence[Leaf],
    beside: Mapping[str, Mapping[str, Sequence[str]]],
) -> dict[int, str]:
    """The rows that begin a section, and the inmost one whose name is printed."""
    out = {}
    names = _in_rows(draft)
    for level, name in enumerate(names):
        for leaf in leaves:
            blocks = _changes(draft, names[: level + 1], leaf.rows)
            for k, i in enumerate(leaf.rows):
                begins = not k or blocks[k] != blocks[k - 1]
                texts = [draft.texts[name][i].strip()]
                texts += [own[i] for own in beside.get(name, {}).values()]
                if begins and any(texts):
                    out[i] = name
    return out


def _alone(
    draft: Draft,
    leaves: Sequence[Leaf],
    named: Collection[int],
    beside: Mapping[str, Mapping[str, Sequence[str]]],
) -> frozenset[int]:
    """The only rows of a section that have its name, or none: one line for both."""
    names = _in_rows(draft)
    if len(names) != 1 or draft.in_column & set(draft.printed):
        return frozenset()
    texts, cells = draft.texts[names[0]], beside.get(names[0], {}).values()
    out = set()
    for leaf in leaves:
        blocks = _changes(draft, names, leaf.rows)
        for i, number in zip(leaf.rows, blocks, strict=True):
            own, name = draft.texts[draft.host][i].strip(), texts[i].strip()
            same = i in named and own in ("", name) and not any(c[i] for c in cells)
            if same and blocks.count(number) == 1:
                out.add(i)
    return frozenset(out)


def _apart(
    draft: Draft, leaves: Sequence[Leaf], named: Mapping[int, str]
) -> frozenset[int]:
    """The rows with an empty line above them.

    ``named`` are the rows with the name of a section on a line of its own above them.
    So a section of one row has two lines, and an empty line sets it apart.
    """
    if draft.after is not None:
        outer = _outer(draft, draft.after)
        parts = [(leaf.rows, _changes(draft, outer, leaf.rows)) for leaf in leaves]
        return frozenset(_starts(parts, every=True))
    if not draft.blank:
        return frozenset()
    depths = _depths(draft)
    parts = [(leaf.rows, _parts(draft, depths, leaf.rows)) for leaf in leaves]
    out = _starts(parts)
    for rows, _ in parts:
        above: str | None = None  # The section that the last name belongs to.
        for before, row in pairwise(rows):
            above = named.get(before, above)
            ends = above and _changes(draft, _outer(draft, [above]), (before, row))[1]
            if row in named or ends:
                out.add(row)
            elif (line := _line_between(draft, before, row)) is not None:
                (out.add if line else out.discard)(row)
    return frozenset(out)


def _line_between(draft: Draft, before: int, row: int) -> bool | None:
    """What the object says about these two rows, also above a hidden row between."""
    said = [draft.source.empty_lines.get(i) for i in range(before + 1, row + 1)]
    return True if True in said else said[-1] if said else None


def _outer(draft: Draft, names: Sequence[str]) -> list[str]:
    """The columns, with the sections that they stand in."""
    sections = list(draft.source.sections)
    last = max((sections.index(n) for n in names if n in sections), default=-1)
    return [*sections[: last + 1], *(n for n in names if n not in sections)]


def _starts(
    parts: Sequence[tuple[Sequence[int], Sequence[int]]], every: bool = False
) -> set[int]:
    """The first row of each block but the first.

    Between two blocks of one row each no empty line is needed.
    """
    out = set()
    for rows, blocks in parts:
        size = {number: blocks.count(number) for number in set(blocks)}
        for k in range(1, len(rows)):
            old, new = blocks[k - 1], blocks[k]
            if old != new and (every or size[old] > 1 or size[new] > 1):
                out.add(rows[k])
    return out


def _can_part(
    depths: Sequence[int], sections: Sequence[int], named: bool
) -> list[bool]:
    """Can a page end above this row, if no step says what stays together?"""
    size = len(depths)
    out = [True] * size
    begins = [i for i in range(size) if i == 0 or sections[i] != sections[i - 1]]
    whole = [*pairwise([*begins, size])]
    runs = whole if named else []  # Without sections the whole page is no block.
    for start, stop in whole[:]:
        for i in range(start + 1, stop):
            if depths[i] > depths[i - 1]:
                out[i] = False
                ends = (k for k in range(i, stop) if depths[k] <= depths[i - 1])
                runs.append((i, next(ends, stop)))
    for start, stop in runs:
        if stop - start >= 4:
            out[start + 1] = out[stop - 1] = False
    return out


def _blocks(draft: Draft, leaves: Sequence[Leaf]) -> tuple[int, ...] | None:
    """The block of each row that a page break should not divide.

    A row that others are indented under never stands alone at the end of a page, so
    without ``keep_together=`` it makes a block with the first of them. So do the first
    two rows of a section or of indented rows, and the last two, if they are four or
    more.
    """
    depths = _depths(draft)
    if not draft.together and not any(depths) and not draft.source.sections:
        return None
    out = [0] * draft.frame.height
    for leaf in leaves:
        if draft.together is True:
            numbers = _parts(draft, depths, leaf.rows)
        elif draft.together:
            numbers = _changes(draft, _outer(draft, draft.together), leaf.rows)
        else:
            sections = _changes(draft, draft.source.sections, leaf.rows)
            own = [depths[i] for i in leaf.rows]
            apart = _can_part(own, sections, bool(draft.source.sections))
            numbers = [*accumulate(apart)]
        for i, number in zip(leaf.rows, numbers, strict=True):
            out[i] = number
    return tuple(out)


# ---- how columns stand ------------------------------------------------------

_LIKE_NUMBERS = re.compile(
    r"[<>\u2264\u2265~]?\s*[(\[]?\s*[-+\u2212]?\s*(\d|\.\d).*", re.DOTALL
)
_DATE = re.compile(r"\d{4}-\d\d.*|\d{1,2}[A-Za-z]{3}\d{4}.*", re.DOTALL)
_NO_NUMBER = (
    "NE", "NR", "NC", "NA", "ND", "-", "--", "\u2013", "\u2014",
    "reference", "Reference",
)  # fmt: skip


def _side(draft: Draft, name: str, n: Mapping[str, Any]) -> str:
    """How a column stands if no step says it."""
    if name in draft.frame.numeric and name not in n:
        return draft.says.numbers
    if name in n:
        return "auto"
    if _dates.fit([draft.frame.columns[name]], str):
        return "left"
    if draft.source.row_labels is None or name not in draft.values:
        return "left"
    if any(n is not None for n in draft.source.row_n.get(name, ())):
        return "left"  # N is a text, also if only its number prints.
    texts = [t.strip() for t in draft.texts[name] if t.strip()]
    numbers = [t for t in texts if t not in _NO_NUMBER]
    if not numbers or not all(map(_LIKE_NUMBERS.fullmatch, numbers)):
        return "left"
    return "left" if any(map(_DATE.fullmatch, numbers)) else "auto"
