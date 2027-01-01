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
class Names:
    """What the headings were called at the time of a step."""

    labels: Mapping[str, str]
    paths: Mapping[str, Path]


@dataclass(frozen=True, slots=True)
class Counts:
    """One ``n=``, and the columns whose headings the call named."""

    n: Any
    then: Names
    columns: frozenset[str] | None = None


Node = str | Spanner
"""A column, or a heading over columns."""
Find = Callable[[Node, Leaf], Any]
"""Gives the number of a heading on a page, or raises a `LookupError`."""


def headings(
    draft: Draft, leaves: Sequence[Leaf]
) -> tuple[tuple[Spanner, ...], dict[str, tuple[str, ...]], tuple[str, ...]]:
    """The headings over columns, and the numbers below the headings of columns.

    If the treatment is on the pages, the numbers are those of the pages instead.
    """
    every = _tree(draft.printed, draft.paths, ())
    found: dict[Node, tuple[str, ...]] = {}
    without: dict[Node, tuple[str, ...]] = {}
    """The headings that lost their N, with what an object prints below it."""
    of_pages: tuple[str, ...] = ()
    for one in draft.counts:
        scope = set(draft.values) if one.columns is None else set(one.columns)
        for node in _covered(every, scope):
            for old in _with_all_under(node):
                if found.pop(old, None) and one.n is False and draft.below_n:
                    without[old] = (draft.below_n.format(n=""),) * len(leaves)
        of_pages = ()
        if one.n is False:
            continue
        if not leaves[0].rows and draft.source.pages and not _every_page(draft, one.n):
            continue
        if own := _of_pages(draft, one, every, leaves):
            of_pages = tuple(draft.n_text.format(n=as_text(n, "n=")) for n in own)
            continue
        find, check = _reader(draft, one, every, leaves)
        for node in _covered(every, scope):
            # Without a text it is the column of the row labels, or n= names it.
            by_name = isinstance(one.n, Mapping) and (
                node in one.n or any(k[-1:] == (node,) for k in one.n if k)
            )
            if _label(draft, node).strip() or by_name:
                found |= _numbers(node, find, leaves)
        without = {k: v for k, v in without.items() if k not in found}
        check()
    texts = {
        node: tuple(draft.n_text.format(n=as_text(n, "n=")) for n in numbers)
        for node, numbers in found.items()
    } | without
    spanners = tuple(_with_n(one, texts) for one in every if isinstance(one, Spanner))
    return spanners, {k: v for k, v in texts.items() if isinstance(k, str)}, of_pages


def _every_page(draft: Draft, n: Any) -> bool:
    """Is each number for "all" pages? Then it is right for an empty table too."""
    pages = len(draft.source.pages)
    return isinstance(n, Mapping) and all(
        len(key) > pages and {*key[:pages]} == {EVERY_PAGE} for key in map(_as_key, n)
    )


def _of_pages(
    draft: Draft, one: Counts, every: Sequence[Node], leaves: Sequence[Leaf]
) -> tuple[int, ...]:
    """The number of each page, if ``n=`` counts pages and not headings."""
    pages, n = draft.source.pages, one.n
    if not pages:
        return ()
    if hasattr(type(n), "__counts__"):
        found = [_count_page(draft, n, leaf) for leaf in leaves]
        return () if None in found else tuple(map(_whole, found))
    raw = n if isinstance(n, Mapping) else _from_table(draft, n)
    numbers = {_as_key(k): v for k, v in raw.items()}
    is_page = _page_check(leaves)
    names = {
        (name,) for node in _all_nodes(every) for name in (_label(draft, node), node)
    }
    ways = [{tuple(leaf.values.values()), _page_then(draft, leaf)} for leaf in leaves]
    if any(len(key) != len(pages) for key in numbers):
        return ()
    hits = [{k for k in numbers if any(is_page(k, at) for at in own)} for own in ways]
    # A page and a heading can have the same name, such as the arm and the grade "Low".
    if not any(hits) or (not all(hits) and any(key in names for key in numbers)):
        return ()
    out, used = [], set()
    for own, fits in zip(ways, hits, strict=True):
        if not fits:
            first = next(iter(own))
            raise InputError(
                f"{WHERE} has no number for the page "
                f"{first if len(first) > 1 else first[0]!r}."
            )
        used |= {*fits}
        out.append(_whole(numbers[min(fits, key=lambda key: key not in own)]))
    if (more := [key for key in numbers if key not in used]) and not any(
        draft.gone_rows
    ):
        known = [", ".join(leaf.values.values()) for leaf in leaves]
        raise InputError(
            f"{WHERE} has a number for {', '.join(more[0])!r}, and there is no such "
            f"page. {nearest(', '.join(more[0]), known)}"
        )
    return tuple(out)


def _count_page(draft: Draft, n: SupportsCounts, leaf: Leaf) -> int | None:
    """The subjects of a page, if one of its values is a treatment."""
    page = {name: draft.frame.columns[name][leaf.rows[0]] for name in leaf.values}
    for value in page.values():
        try:
            n.__counts__({"by": value, **page})
            return n.__counts__(page)
        except (KeyError, ValueError):
            continue
    return None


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
    draft: Draft, one: Counts, every: Sequence[Node], leaves: Sequence[Leaf]
) -> tuple[Find, Callable[[], None]]:
    """How to find a number, and a check for numbers that nobody asked for."""
    n, before = one.n, _before(draft, one.then, every)
    if hasattr(type(n), "__counts__"):
        return _from_object(draft, n, before), lambda: None
    if isinstance(n, Mapping):
        numbers = {_as_key(k): v for k, v in n.items()}
        _only_one(draft, one, numbers)
        find, used = _from_keys(draft, numbers, every, leaves, before)
        return find, lambda: _check_used(draft, one.then, numbers, used, every, leaves)
    return _from_keys(draft, _from_table(draft, n), every, leaves, before)[
        0
    ], lambda: None


def _only_one(draft: Draft, one: Counts, numbers: Iterable[tuple[str, ...]]) -> None:
    """Stop at a number for a heading that several columns have."""
    scope = draft.values if one.columns is None else one.columns
    under: dict[Path, list[str]] = {}
    for name in draft.printed:
        if name in scope:
            under.setdefault(_path(draft, name), []).append(name)
    for key in numbers:
        same = under.get(key[len(draft.source.pages) :], ())
        if len(same) > 1:
            names = ", ".join(f'"{name}": ...' for name in same)
            raise InputError(
                f"{WHERE} has a number for {key[-1]!r}, and {len(same)} columns are "
                f"called so. Write the names of the columns: n={{{names}}}."
            )


def _all_nodes(nodes: Sequence[Node]) -> list[Node]:
    return [node for top in nodes for node in _with_all_under(top)]


def _path(draft: Draft, node: Node) -> Path:
    """A heading with those above it."""
    if isinstance(node, Spanner):
        return node.path
    return (*draft.paths.get(node, ()), draft.label(node))


def _path_then(draft: Draft, then: Names, node: Node) -> Path:
    if isinstance(node, Spanner):
        return node.path
    label = then.labels.get(node, draft.label(node, said=False))
    return (*then.paths.get(node, ()), label)


def _before(
    draft: Draft, then: Names, every: Sequence[Node]
) -> Callable[[Node], list[Path]]:
    """What a heading was called at the time of ``n=``: its paths, the highest first.

    A name that another heading has now is that one's.
    """
    old = _all_nodes(_tree(draft.printed, then.paths, ()))
    taken = {_path(draft, node): node for node in _all_nodes(every)}

    def paths(node: Node) -> list[Path]:
        same = [
            one
            for one in old
            if one == node
            or (
                isinstance(one, Spanner)
                and isinstance(node, Spanner)
                and _columns(one) == _columns(node)
            )
        ]
        found = [_path_then(draft, then, one) for one in same]
        return [path for path in found if taken.get(path, node) == node]

    return paths


_ESCAPE = (
    "If it is not a group of subjects, name its column in a second "
    ".column_headings() without n=."
)


def _label(draft: Draft, node: Node) -> str:
    return draft.label(node) if isinstance(node, str) else node.label


def _from_object(
    draft: Draft, n: SupportsCounts, before: Callable[[Node], list[Path]]
) -> Find:
    def find(node: Node, leaf: Leaf) -> int:
        pages = {name: draft.frame.columns[name][leaf.rows[0]] for name in leaf.values}
        label = _label(draft, node)
        why: Exception | None = None
        # The heading can be a nicer name for the value that the column is called.
        others = [path[-1] for path in before(node)]
        others += [node] if isinstance(node, str) else []
        for text in dict.fromkeys((label, *others)):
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
    leaves: Sequence[Leaf],
    before: Callable[[Node], list[Path]],
) -> tuple[Find, set[tuple[str, ...]]]:
    """How to find a number, and the keys that were found."""
    labels = [_label(draft, node) for node in _all_nodes(every)]
    is_page = _page_check(leaves)
    printed = {tuple(leaf.values.values()) for leaf in leaves}
    used: set[tuple[str, ...]] = set()

    def ends(node: Node) -> list[tuple[str, ...]]:
        """The ways to write this heading in a key: as it is called now, or was."""
        label, old = _label(draft, node), before(node)
        short = [(label,)] if labels.count(label) == 1 else []
        name = [(node,)] if isinstance(node, str) else []
        shorter = [path[-1:] for path in old if path[-1] not in labels]
        return [_path(draft, node), *short, *name, *old, *shorter]

    def find(node: Node, leaf: Leaf) -> Any:
        page = tuple(leaf.values.values())
        first = _page_then(draft, leaf)
        for at in (page,) if first in printed else (page, first):
            own = ends(node)
            fits = [k for k in numbers if k[len(at) :] in own and is_page(k, at)]
            if fits:
                # A key that says the page wins over one that says "all".
                key = min(
                    fits,
                    key=lambda k: (
                        sum(a != b for a, b in zip(k, at, strict=False)),
                        own.index(k[len(at) :]),
                    ),
                )
                used.update(k for k in fits if k[len(at) :] == key[len(at) :])
                return numbers[key]
        for key in numbers:
            if page and key in ends(node):
                raise InputError(
                    f"{WHERE} says no page for {key[-1]!r}. Write the page first: "
                    f"{(*page, *key)!r}, or {(*(EVERY_PAGE for _ in page), *key)!r} "
                    "for the same number on every page."
                )
        wanted = (*page, *_path(draft, node))
        name = wanted if len(wanted) > 1 else wanted[0]
        raise LookupError(f"{WHERE} has no number for {name!r}. {_ESCAPE}")

    return find, used


def _page_check(
    leaves: Sequence[Leaf],
) -> Callable[[tuple[str, ...], tuple[str, ...]], bool]:
    """Does a key start with this page? It can say "all", if no page is called so."""
    held = {value for leaf in leaves for value in leaf.values.values()}
    every = None if EVERY_PAGE in held else EVERY_PAGE

    def check(key: tuple[str, ...], page: tuple[str, ...]) -> bool:
        return all(a in (b, every) for a, b in zip(key, page, strict=False))

    return check


def _page_then(draft: Draft, leaf: Leaf) -> tuple[str, ...]:
    """The values of a page as the data have them, before any step."""
    if not leaf.rows:
        return tuple(leaf.values.values())
    values = [draft.frame.columns[name][leaf.rows[0]] for name in leaf.values]
    return tuple("Missing" if is_missing(v) else as_text(v, "n=") for v in values)


def _check_used(
    draft: Draft,
    then: Names,
    numbers: Mapping[tuple[str, ...], Any],
    used: set[tuple[str, ...]],
    every: Sequence[Node],
    leaves: Sequence[Leaf],
) -> None:
    """Stop at a number that no heading has, unless ``cells()`` hides its heading."""
    pages = len(draft.source.pages)
    for key in numbers:
        if key in used or _is_hidden(draft, then, key, _page_check(leaves)):
            continue
        names = [" / ".join(_path(draft, node)) for node in _all_nodes(every)]
        known = [one for one in names if one]
        name = key if len(key) > 1 else key[0]
        where = f"on the {len(leaves)} pages of this table " if pages else ""
        raise InputError(
            f"{WHERE} has a number for {name!r}, and no heading {where}is "
            f"called so. {nearest(key[-1], known)}"
        )


def _is_hidden(
    draft: Draft,
    then: Names,
    key: tuple[str, ...],
    is_page: Callable[[tuple[str, ...], tuple[str, ...]], bool],
) -> bool:
    """Is it the number of a page or a column that ``cells(visible=False)`` hides?"""
    pages = draft.source.pages
    if pages:
        gone = []
        for i, hidden in enumerate(draft.gone_rows):
            now = tuple(draft.texts[name][i].strip() or "Missing" for name in pages)
            first = _page_then(draft, Leaf((i,), values=dict.fromkeys(pages, "")))
            if is_page(key, now) or is_page(key, first):
                gone.append(hidden)
        if all(gone):  # No such page at all is an error, and a hidden one is not.
            return bool(gone)
    printed, end = set(draft.printed), key[len(pages) :]
    for paths in (draft.paths, then.paths):
        for node in _all_nodes(_tree(draft.wanted, paths, ())):
            path = _path(draft, node), _path_then(draft, then, node)
            ends = (*path, *(one[-1:] for one in path), (node,))
            if end in ends and not printed & set(_columns(node)):
                return True
    return False


def _from_table(draft: Draft, n: Any) -> dict[tuple[str, ...], Any]:
    """The rows of a table of counts. Its last column holds the numbers."""
    if type(n).__module__.split(".")[0] == "pandas" and hasattr(n, "to_frame"):
        n = n.reset_index(name="__count")
    elif getattr(getattr(n, "index", None), "names", [None]) != [None]:
        n = n.reset_index()  # The groups of groupby(...).agg(...).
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
    if (
        not (rest or pages)
        or len(rest) > deepest
        or not frame[names[-1]].dtype.is_numeric()
    ):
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
