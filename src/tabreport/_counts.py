"""The number of subjects below the headings, for each page: ``n=``."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any, Protocol

import narwhals as nw

from ._conditions import is_missing, nearest
from ._errors import InputError
from ._frame import as_text, plain
from ._settings import Leaf, Path, Spanner

if TYPE_CHECKING:
    from ._table import Draft

WHERE = "column_headings(): n="
EVERY_PAGE = "all"
"""In a key of ``n=``: the same number on every page."""


class SupportsCounts(Protocol):
    """Subject data of another package, which count subjects themselves."""

    def __counts__(self, columns: Mapping[str, Any]) -> int:
        """The number of subjects with these values.

        The value of the heading has the name ``"by"``, because a report does not know
        the name of its column: ``{"by": "Placebo", "SEX": "F"}``.
        """


@dataclass(frozen=True, slots=True)
class Counts:
    """One ``n=``, and the columns whose headings the call named."""

    n: Any
    columns: frozenset[str] | None = None


Node = str | Spanner
"""A column, or a heading over columns."""
Find = Callable[[Node, Leaf], Any]
"""Gives the number of a heading on a page, or raises a `LookupError`."""


def headings(
    draft: Draft, leaves: Sequence[Leaf]
) -> tuple[tuple[Spanner, ...], dict[str, tuple[str, ...]]]:
    """The headings over columns, and the numbers below the headings of columns."""
    every = _tree(draft.printed, draft.paths, ())
    found: dict[Node, tuple[str, ...]] = {}
    for one in draft.counts:
        scope = set(draft.values) if one.columns is None else set(one.columns)
        for node in _covered(every, scope):
            for old in _with_all_under(node):
                found.pop(old, None)
        if one.n is False or (not leaves[0].rows and draft.source.pages):
            continue
        find, unused = _reader(draft, one.n, every)
        for node in _covered(every, scope):
            if _label(draft, node).strip():  # Else it is the column of the row labels.
                found |= _numbers(node, find, leaves)
        unused(leaves)
    texts = {
        node: tuple(draft.n_text.format(n=as_text(n, "n=")) for n in numbers)
        for node, numbers in found.items()
    }
    spanners = tuple(_with_n(one, texts) for one in every if isinstance(one, Spanner))
    return spanners, {k: v for k, v in texts.items() if isinstance(k, str)}


def _tree(
    names: Sequence[str], paths: Mapping[str, Path], above: Path
) -> tuple[Node, ...]:
    """The columns under their headings, in the order of the first column of each."""
    under: dict[str, list[str]] = {}
    order: dict[Node, None] = {}
    for name in names:
        rest = paths.get(name, ())[len(above) :]
        if rest:
            under.setdefault(rest[0], []).append(name)
        order.setdefault(f"\0{rest[0]}" if rest else name)
    out: list[Node] = []
    for one in order:
        if isinstance(one, str) and one.startswith("\0"):
            path = (*above, one[1:])
            out.append(Spanner(path, _tree(under[one[1:]], paths, path)))
        else:
            out.append(one)
    return tuple(out)


def _columns(node: Node) -> list[str]:
    return [node] if isinstance(node, str) else list(node.columns())


def _covered(nodes: Iterable[Node], scope: set[str]) -> Iterable[Node]:
    """The highest headings whose columns are all in ``scope``."""
    for node in nodes:
        if set(_columns(node)) <= scope:
            yield node
        elif isinstance(node, Spanner):
            yield from _covered(node.parts, scope)


def _with_all_under(node: Node) -> Iterable[Node]:
    yield node
    for part in node.parts if isinstance(node, Spanner) else ():
        yield from _with_all_under(part)


def _with_n(node: Spanner, texts: Mapping[Node, tuple[str, ...]]) -> Spanner:
    parts = tuple(
        _with_n(part, texts) if isinstance(part, Spanner) else part
        for part in node.parts
    )
    return replace(node, parts=parts, n=texts.get(node, ()))


def _numbers(
    node: Node, find: Find, leaves: Sequence[Leaf]
) -> dict[Node, tuple[Any, ...]]:
    """The numbers of a heading, or else those of the headings below it."""
    try:
        return {node: tuple(_whole(find(node, leaf)) for leaf in leaves)}
    except LookupError as error:
        failed = error
    if isinstance(node, Spanner):
        out: dict[Node, tuple[Any, ...]] = {}
        try:
            for part in node.parts:
                out |= _numbers(part, find, leaves)
            return out
        except InputError:
            pass
    raise InputError(str(failed.args[0])) from failed


def _whole(value: Any) -> int:
    value = plain(value)
    good = hasattr(value, "__index__") or (
        isinstance(value, float) and value.is_integer()
    )
    if isinstance(value, bool) or not good or value < 0:
        raise InputError(f"{WHERE} needs whole numbers of subjects, not {value!r}.")
    return int(value)


# ---- the kinds of n= --------------------------------------------------------


def _reader(
    draft: Draft, n: Any, every: Sequence[Node]
) -> tuple[Find, Callable[[Sequence[Leaf]], None]]:
    """How to find a number, and a check for numbers that nobody asked for."""
    if hasattr(type(n), "__counts__"):
        return _from_object(draft, n), lambda leaves: None
    if isinstance(n, Mapping):
        return _from_keys(draft, {_as_key(k): v for k, v in n.items()}, every, True)
    return _from_keys(draft, _from_table(draft, n, every), every, False)


_ESCAPE = (
    "If it is not a group of subjects, name its column in a second "
    ".column_headings() without n=."
)


def _label(draft: Draft, node: Node) -> str:
    return draft.label(node) if isinstance(node, str) else node.label


def _from_object(draft: Draft, n: SupportsCounts) -> Find:
    def find(node: Node, leaf: Leaf) -> int:
        pages = {name: draft.frame.columns[name][leaf.rows[0]] for name in leaf.values}
        label = _label(draft, node)
        why: Exception | None = None
        # The heading can be a nicer name for the value that the column is called.
        for text in dict.fromkeys((label, *_columns(node)[: isinstance(node, str)])):
            try:
                return n.__counts__({"by": text, **pages})
            except (KeyError, ValueError) as error:
                why = why or error
        said = why.args[0] if why and why.args else why
        raise LookupError(
            f"{WHERE} cannot count the subjects of {label!r}: {said} {_ESCAPE}"
        )

    return find


def _as_key(key: Any) -> tuple[str, ...]:
    many = key if isinstance(key, tuple) else (key,)
    return tuple(as_text(plain(one), "n=") for one in many)


def _from_keys(
    draft: Draft,
    numbers: Mapping[tuple[str, ...], Any],
    every: Sequence[Node],
    strict: bool,
) -> tuple[Find, Callable[[Sequence[Leaf]], None]]:
    """``strict``: a key that fits no heading is an error."""
    pages = draft.source.pages
    nodes = [node for top in every for node in _with_all_under(top)]
    labels = [_label(draft, node) for node in nodes]
    used: set[tuple[str, ...]] = set()

    def ends(node: Node) -> list[tuple[str, ...]]:
        """The ways to write this heading in a key."""
        label = _label(draft, node)
        path = node.path if isinstance(node, Spanner) else draft.paths.get(node, ())
        whole = path if isinstance(node, Spanner) else (*path, label)
        short = [(label,)] if labels.count(label) == 1 else []
        return [whole, *short, *([(node,)] if isinstance(node, str) else [])]

    def find(node: Node, leaf: Leaf) -> Any:
        page = tuple(leaf.values.values())
        for key in numbers:
            start, end = key[: len(page)], key[len(page) :]
            fits = all(a in (b, EVERY_PAGE) for a, b in zip(start, page, strict=False))
            if fits and end in ends(node):
                used.add(key)
                return numbers[key]
        for key in numbers:
            if page and key in ends(node):
                raise InputError(
                    f"{WHERE} says no page for {key[-1]!r}. Write the page first: "
                    f"{(*page, *key)!r}, or {(*(EVERY_PAGE for _ in page), *key)!r} "
                    "for the same number on every page."
                )
        wanted = (*page, *ends(node)[0])
        name = wanted if len(wanted) > 1 else wanted[0]
        raise LookupError(f"{WHERE} has no number for {name!r}. {_ESCAPE}")

    def unused(leaves: Sequence[Leaf]) -> None:
        for key in numbers if strict else ():
            if key not in used:
                known = [" / ".join(one) for node in nodes for one in ends(node)[:1]]
                name = key if len(key) > 1 else key[0]
                where = f"on the {len(leaves)} pages of this table " if pages else ""
                raise InputError(
                    f"{WHERE} has a number for {name!r}, and no heading {where}is "
                    f"called so. {nearest(key[-1], known)}"
                )

    return find, unused


def _from_table(
    draft: Draft, n: Any, every: Sequence[Node]
) -> dict[tuple[str, ...], Any]:
    """The rows of a table of counts. Its last column holds the numbers."""
    if type(n).__module__.split(".")[0] == "pandas" and hasattr(n, "to_frame"):
        n = n.reset_index(name="__count")
    try:
        frame = nw.from_native(n, eager_only=True)
    except TypeError:
        raise InputError(
            f"{WHERE} takes subject data of tabsummary, a dictionary such as "
            '{"Placebo": 86}, or a table of counts such as '
            f'adsl.groupby("TRT01A").size(), not {type(n).__name__!r}.'
        ) from None
    names, pages = frame.columns, draft.source.pages
    for name in pages:
        if name not in names[:-1]:
            raise InputError(
                f"{WHERE} has no column {name!r}, and the table has a page for each of "
                f"its values. Count by it too: groupby([{name!r}, ...]).size()."
            )
    rest = [name for name in names[:-1] if name not in pages]
    deepest = max((len(p) + 1 for p in draft.paths.values()), default=1)
    if not 1 <= len(rest) <= deepest or not frame[names[-1]].dtype.is_numeric():
        raise InputError(
            f"{WHERE} got a table with the columns {', '.join(map(repr, names[:6]))}"
            f"{', ...' if len(names) > 6 else ''}. It needs one row for each group of "
            "subjects, with the number in the last column, such as "
            'adsl.groupby("TRT01A").size().'
        )
    out: dict[tuple[str, ...], Any] = {}
    columns = [[plain(v) for v in frame[name].to_list()] for name in (*pages, *rest)]
    for key, value in zip(
        zip(*columns, strict=True), frame[names[-1]].to_list(), strict=True
    ):
        texts = tuple("Missing" if is_missing(k) else as_text(k, "n=") for k in key)
        if texts in out:
            raise InputError(f"{WHERE} has two rows for {', '.join(texts)}.")
        out[texts] = value
    return out
