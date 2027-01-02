"""A printed text never stands on the numbers of something else.

Every column and every row has a name before the steps of the user change its text. If
Placebo prints as "Active" and the column Active prints as something else, a reader
takes the numbers of Placebo for those of Active, and nothing in the table tells. So
the texts at the end are held against the names of the beginning. Whether a free text
such as "Drug" fits, nobody can know here.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Hashable, Iterable, Mapping
from typing import TypeVar

from ._errors import InputError
from ._header import without_n
from ._text import Markdown, pieces

Path = tuple[str, ...]
"""The texts above something, the highest first, and its own text at the end."""
One = TypeVar("One", bound=Hashable)
Kind = Callable[[int], str]
"""What a text of a path is, by its place: a column, a page, a row group, a row."""

_N = re.compile(r"\s*[(\[]\s*N\s*=[^)\]]*[)\]]", re.IGNORECASE)
"""A number of subjects written by hand, as in "Active (N=5)"."""


def check(before: Mapping[One, Path], after: Mapping[One, Path], kind: Kind) -> None:
    """Stop if a text is the name of another one, or if two get the same text.

    Two texts below different ones may be the same: "n" may stand below each treatment.
    """
    changed = [one for one, path in after.items() if path != before[one]]
    if not changed:
        return
    now: dict[Path, set[Path]] = {}
    below: dict[Path, set[One]] = {}
    for one, path in after.items():
        old = before[one]
        more = len(path) - len(old)  # a step can put further texts above
        for i in range(1, len(old) + 1):
            now.setdefault(old[:i], set()).add(path[: i + more])
        for i in range(more):
            below.setdefault(path[: i + 1], set()).add(one)
    _check_moved(now, kind)
    _check_above({**before}, below)
    first: dict[Path, One] = {}
    for one, path in after.items():
        other = first.setdefault(path, one)
        if path[-1] and before[other] != before[one]:
            raise InputError(_both(before[other], before[one], path, kind))


def check_values(texts: Iterable[str], new: Mapping[str, str]) -> None:
    """Stop if the values of one column change places, such as M and F in a list."""
    now = {_key(plain(one)): _key(plain(new.get(one, one))) for one in texts}
    for first in now:
        at, seen = now[first], {first}
        while at in now and at not in seen:
            seen.add(at)
            at = now[at]
        if at == first != now[first]:
            one, other = (
                next(_line(plain(x)) for x in new if _key(plain(x)) == key)
                for key in (first, now[first])
            )
            raise InputError(
                f"replace_text(): {one!r} and {other!r} would change places, so a "
                "reader would take one for the other. Write texts that are no values "
                "of this column."
            )


def _check_moved(now: Mapping[Path, set[Path]], kind: Kind) -> None:
    """Stop if a text is a name whose own numbers stand below another text now."""
    named: dict[str, list[Path]] = {}
    for path in now:
        named.setdefault(_key(path[-1]), []).append(path)

    def moved(path: Path) -> bool:
        return all(_key(one[-1]) != _key(path[-1]) for one in now[path] if one)

    for path, printed in now.items():
        for text in {one[-1] for one in printed if one} - {path[-1], ""}:
            others = [one for one in named.get(_key(text), ()) if one != path]
            # "n" below the same treatment says more than "n" below another one.
            others = [one for one in others if one[:-1] == path[:-1]] or others
            if others and _key(text) != _key(path[-1]) and all(map(moved, others)):
                what, name = kind(len(path) - 1), _line(text)
                raise InputError(
                    f"{_line(path[-1])!r} would print as {name!r}, and "
                    f"{_line(others[0][-1])!r} is the name of another {what}, so its "
                    f"numbers would be read as those of {name!r}. Write a text that is "
                    "no name in this table."
                )


def _check_above(before: Mapping[One, Path], below: Mapping[Path, set[One]]) -> None:
    """Stop if a new header over some columns is the name of a column beside them."""
    top: dict[str, set[One]] = {}
    for one, path in before.items():
        top.setdefault(without_n(path[0]).strip(), set()).add(one)
    for above, under in below.items():
        name = without_n(above[-1]).strip()
        if name and (others := top.get(name)) and not others & under:
            first = before[next(iter(under))]
            raise InputError(
                f"{_line(first[-1])!r} would stand below the text {_line(name)!r}, and "
                f"{_line(name)!r} is the name of another column, so its numbers would "
                f"be read as those of {_line(name)!r}. Write a text that is no name in "
                "this table."
            )


def _both(one: Path, other: Path, new: Path, kind: Kind) -> str:
    """Name the highest texts that differ: 'F' and 'M', and not each row below them."""
    at = -1
    if len(one) == len(other) == len(new):
        at = next(i for i, (a, b) in enumerate(zip(one, other, strict=True)) if a != b)
    return (
        f"{_line(one[at])!r} and {_line(other[at])!r} would both print as "
        f"{_line(new[at])!r}. Give each {kind(at % len(one))} a text of its own."
    )


def plain(text: str) -> str:
    """The words that print, without Markdown and without spaces around them."""
    if isinstance(text, Markdown):
        text = "".join(piece.text for piece in pieces(text, "a text"))
    return text.strip()


def _line(text: str) -> str:
    return without_n(text).strip().split("\n")[0]


def _key(text: str) -> str:
    """What a reader takes as the name: also "ACTIVE (N=5)", or a dose on line two."""
    return " ".join(_N.sub("", _line(text)).split()).casefold()
