"""A printed text never stands on the numbers of something else.

Every column and every row has a name before the steps of the user change its text. If
Placebo prints as "Active" while there is an Active, a reader takes its numbers for
those of Active, and nothing in the table tells. So the texts at the end are held
against the names of the beginning. Whether a free text such as "Drug" fits, nobody can
know here.
"""

from __future__ import annotations

from collections.abc import Hashable, Mapping
from typing import TypeVar

from ._errors import InputError
from ._header import without_n

Path = tuple[str, ...]
"""The texts above something, the highest first, and its own text at the end."""
One = TypeVar("One", bound=Hashable)


def check(before: Mapping[One, Path], after: Mapping[One, Path], what: str) -> None:
    """Stop if a text is the name of another one, or if two get the same text.

    ``what``: "column" or "row". Names are compared only below the same texts, so "n"
    may stand below each treatment.
    """
    changed = {one for one, path in after.items() if path != before[one]}
    if not changed:
        return
    was: dict[Path, set[One]] = {}
    below: dict[Path, set[One]] = {}
    for one, path in before.items():
        for i, text in enumerate(path):
            for name in {text, text.split("\n")[0]}:
                was.setdefault((*path[:i], _bare(name)), set()).add(one)
    for one, path in after.items():
        for i in range(len(path)):
            below.setdefault(path[: i + 1], set()).add(one)
    first: dict[Path, One] = {}
    for one, path in after.items():
        if one in changed:
            _check_names(before[one], path, one, was, below, what)
        other = first.setdefault(path, one)
        if path[-1].strip() and before[other] != before[one]:
            raise InputError(_both(before[other], before[one], path, what))


def _both(one: Path, other: Path, new: Path, what: str) -> str:
    """Name the highest texts that differ: 'F' and 'M', and not each row below them."""
    at = -1
    if len(one) == len(other) == len(new):
        at = next(i for i, (a, b) in enumerate(zip(one, other, strict=True)) if a != b)
    return (
        f"{_line(one[at])!r} and {_line(other[at])!r} would both print as "
        f"{_line(new[at])!r}. Give each {what} a text of its own."
    )


def _check_names(
    old: Path,
    new: Path,
    one: One,
    was: Mapping[Path, set[One]],
    below: Mapping[Path, set[One]],
    what: str,
) -> None:
    more = len(new) - len(old)  # a step can put further texts above
    for i, text in enumerate(new):
        if not text.strip() or (i >= more and text == old[i - more]):
            continue
        above = old[: i - more] if i >= more else ()
        named = was.get((*above, _bare(text)), set())
        if named and not named & ({one} if i >= more else below[new[: i + 1]]):
            mine = old[i - more] if i >= more else old[-1]
            does = "print as" if i >= more else "stand below the text"
            raise InputError(
                f"{_line(mine)!r} would {does} {_line(text)!r}, and {_line(text)!r} is "
                f"the name of another {what}, so its numbers would be read as those of "
                f"{_line(text)!r}. Write a text that is no name in this table."
            )


def _bare(text: str) -> str:
    """Without the line of N."""
    return without_n(text).strip()


def _line(text: str) -> str:
    return _bare(text).split("\n")[0]
