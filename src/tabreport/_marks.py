"""Notes with a mark: which mark each gets, and where it is printed."""

from __future__ import annotations

from collections.abc import Hashable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field

from ._bands import program
from ._errors import warn
from ._model import Line, Look, Piece, Text
from ._settings import Note, Settings, Spanner
from ._text import line

Place = tuple[tuple[int, ...], tuple[Hashable, ...]]
"""Where a place stands in reading order, and its name."""


@dataclass(slots=True)
class Marks:
    """The marks by the name of their place, and the notes under the table."""

    at: dict[tuple[Hashable, ...], list[str]] = field(default_factory=dict)
    notes: list[Line] = field(default_factory=list)

    def text(self, *place: Hashable) -> str:
        return ",".join(self.at.get(place, ()))

    def add(self, text: Text, *place: Hashable) -> Text:
        """``text`` with the marks of its place behind it."""
        mark = self.text(*place)
        return (*text, Piece(mark, script="super")) if mark else text


@dataclass(frozen=True, slots=True)
class Body:
    """What the marks must know about the rows, in the order they are printed."""

    order: Sequence[int]
    sections: Sequence[tuple[int, int]]
    starts: Sequence[Sequence[bool]]
    """For each level of groups: whether a label stands above the row."""
    flat: Sequence[bool]
    """Rows that print their group instead of a label."""
    names: Mapping[str, Sequence[str]]
    """The texts of the columns with names. One is empty below a row with this name."""


def find_marks(
    says: Settings,
    shown: Sequence[str],
    levels: Sequence[Sequence[tuple[Spanner | None, tuple[str, ...]]]],
    body: Body,
    look: Look,
    known: dict[str, str] | None = None,
) -> Marks:
    """``known``: notes of other tables on this page, with their marks.

    New ones are added.
    """
    out = Marks()
    found = []
    for note in says.marked:
        places = list(_places(note, says, shown, levels, body))
        if places:
            found.append((min(at for at, _ in places), note, places))
        else:
            warn(f"add_footnote(): {note.text!r} marks nothing, so it is left out.")
    found.sort(key=lambda one: one[0])
    known = {} if known is None else known
    for _, note, places in found:
        mark = known.get(note.text)
        if mark is None:
            mark = known[note.text] = _mark(len(known))
            text = line(note.text, "The footnote", program())
            out.notes.append(Line((*_start(mark), *text), look))
        for _, name in places:
            marks = out.at.setdefault(name, [])
            if mark not in marks:
                marks.append(mark)
    return out


def _start(mark: str) -> Text:
    """The mark before its note, raised as in the table."""
    return Piece(mark, script="super"), Piece(" ")


def _mark(number: int) -> str:
    """a, b, ..., z, aa, ab."""
    out = ""
    number += 1
    while number:
        number, rest = divmod(number - 1, 26)
        out = chr(ord("a") + rest) + out
    return out


def _places(
    note: Note,
    says: Settings,
    shown: Sequence[str],
    levels: Sequence[Sequence[tuple[Spanner | None, tuple[str, ...]]]],
    body: Body,
) -> Iterator[Place]:
    """The labels from the top, then the rows with the names of their sections."""
    if note.part in ("header", "spanner"):
        yield from _in_header(note, shown, levels)
    else:
        for number, (start, stop) in enumerate(body.sections):
            for i in range(start, stop):
                if _hit(note, body.order[i]):
                    yield from _in_row(note, says, shown, body, number, i)


def _in_header(
    note: Note,
    shown: Sequence[str],
    levels: Sequence[Sequence[tuple[Spanner | None, tuple[str, ...]]]],
) -> Iterator[Place]:
    for depth, level in enumerate(levels):
        for spanner, columns in level:
            if spanner is None:
                continue
            if spanner.path in note.paths:
                yield (1, depth, shown.index(columns[0])), ("spanner", *spanner.path)
    if note.part == "header":
        for i, column in enumerate(shown):
            if note.columns is None or column in note.columns:
                yield (1, len(levels), i), ("header", column)


def _in_row(
    note: Note, says: Settings, shown: Sequence[str], body: Body, number: int, i: int
) -> Iterator[Place]:
    count = len(says.in_rows)
    if note.part == "group":
        for level, name in enumerate(says.in_rows):
            if note.columns is None or name in note.columns:
                if body.starts[level][i]:
                    yield (2, number, i, level), ("group", level, i)
                elif body.flat[i]:
                    yield (2, number, i, count), ("body", shown[0], i)
        return
    for name in shown[:1] if note.columns is None else note.columns:
        if name in shown and body.names.get(name, (True,) * (i + 1))[i]:
            yield (2, number, i, count + shown.index(name)), ("body", name, i)


def _hit(note: Note, row: int) -> bool:
    return note.rows is None or note.rows[row]
